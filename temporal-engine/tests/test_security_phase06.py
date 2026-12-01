"""Phase 06 security review regression tests (TASK 003-A).

Two groups:

1. Authorization decisions are bridged into the append-only audit log
   (allow, deny, missing-context), with unique ids and recorded *before*
   the PermissionError is raised.
2. Static security-posture guards over ``src/temporal_engine``: no dynamic
   execution or unsafe deserialization, no network/process imports, no
   shell execution, no f-string SQL, zero runtime dependencies.
"""
from __future__ import annotations

import ast
import subprocess
import unittest
from datetime import date, datetime, timezone
from pathlib import Path

from temporal_engine.api import (
    AllowAllAuthorizationExtension,
    ApiService,
    AuthContext,
    AuthorizationDecision,
    storage_audit_recorder,
)
from temporal_engine.domain import (
    LegalDate,
    LegalInterval,
    ProvisionVersion,
    TransactionInterval,
)
from temporal_engine.query import TemporalQueryEngine
from temporal_engine.storage import SQLiteStorage

SRC = Path(__file__).resolve().parents[1] / "src" / "temporal_engine"
PYPROJECT = Path(__file__).resolve().parents[1] / "pyproject.toml"

BANNED_IMPORTS = frozenset({
    "socket", "subprocess", "pickle", "marshal", "shelve",
    "urllib", "requests", "httpx", "ftplib", "smtplib", "telnetlib",
    "pty", "ctypes", "multiprocessing", "paramiko",
})
BANNED_CALL_NAMES = frozenset({"eval", "exec", "compile", "__import__"})
BANNED_OS_ATTRS = frozenset({"system", "popen", "execv", "execve", "fork"})


def engine() -> TemporalQueryEngine:
    v1 = ProvisionVersion(
        version_id="v1",
        provision_id="p1",
        original_text="synthetic",
        normalized_text="synthetic",
        legal_interval=LegalInterval(
            start=LegalDate.known(date(2020, 1, 1)), end=LegalDate.not_applicable()
        ),
        transaction=TransactionInterval(recorded_at=datetime(2024, 1, 1, tzinfo=timezone.utc)),
        source_id="synthetic-source",
        evidence_ids=("synthetic-evidence",),
    )
    return TemporalQueryEngine(versions=[v1], evidence={})


def decision(
    action: str = "retrieve_legal_provision",
    *,
    allowed: bool = True,
    actor: str | None = "reviewer-1",
    reason: str = "granted by authorizer",
    context: AuthContext | None = None,
) -> AuthorizationDecision:
    return AuthorizationDecision(
        action=action,
        target_id="p1",
        actor=actor,
        allowed=allowed,
        reason=reason,
        context=context if context is not None else AuthContext(actor=actor or "anonymous"),
    )


class AuditBridgeTests(unittest.TestCase):
    """Every authorization decision lands in the append-only audit log."""

    def setUp(self) -> None:
        self.store = SQLiteStorage(":memory:")
        self.recorder = storage_audit_recorder(self.store.append_audit)

    def tearDown(self) -> None:
        self.store.close()

    def test_allow_decision_is_recorded(self) -> None:
        self.recorder(decision(allowed=True))
        records = self.store.audit_records()
        self.assertEqual(len(records), 1)
        record = records[0]
        self.assertEqual(record.action, "authorization.retrieve_legal_provision")
        self.assertEqual(record.target_id, "p1")
        self.assertEqual(record.actor, "reviewer-1")
        self.assertEqual(dict(record.details)["decision"], "ALLOW")
        self.assertEqual(dict(record.details)["reason"], "granted by authorizer")

    def test_deny_decision_is_recorded(self) -> None:
        self.recorder(decision(allowed=False, reason="denied by authorizer"))
        records = self.store.audit_records()
        self.assertEqual(len(records), 1)
        self.assertEqual(dict(records[0].details)["decision"], "DENY")
        self.assertEqual(dict(records[0].details)["reason"], "denied by authorizer")

    def test_missing_context_is_recorded(self) -> None:
        self.recorder(
            decision(actor=None, allowed=False, reason="missing authorization context",
                     context=None)
        )
        record = self.store.audit_records()[0]
        self.assertEqual(record.actor, "missing-context")
        self.assertEqual(dict(record.details)["actor"], "missing-context")

    def test_context_identity_carried_in_details(self) -> None:
        ctx = AuthContext(actor="reviewer-1", tenant_id="t1", roles=("admin",), scopes=("read",))
        self.recorder(decision(context=ctx))
        details = dict(self.store.audit_records()[0].details)
        self.assertEqual(details["tenant_id"], "t1")
        self.assertEqual(details["roles"], "admin")
        self.assertEqual(details["scopes"], "read")

    def test_audit_ids_are_unique(self) -> None:
        self.recorder(decision())
        self.recorder(decision())
        self.recorder(decision())
        ids = [r.audit_id for r in self.store.audit_records()]
        self.assertEqual(len(ids), len(set(ids)))

    def test_records_are_append_only(self) -> None:
        self.recorder(decision())
        with self.assertRaises(Exception):
            self.store.connection.execute(
                "UPDATE audit_records SET action='tampered'"
            )
            self.store.connection.commit()


class BridgeIntegrationTests(unittest.TestCase):
    """Denials are persisted before the PermissionError propagates."""

    def setUp(self) -> None:
        self.store = SQLiteStorage(":memory:")
        self.recorder = storage_audit_recorder(self.store.append_audit)
        self.engine = engine()

    def tearDown(self) -> None:
        self.store.close()

    def test_deny_with_no_authorizer_is_audited_then_raised(self) -> None:
        service = ApiService(self.engine, audit=self.recorder)
        with self.assertRaises(PermissionError):
            service.retrieve_legal_provision("p1", "2021-01-01", context=AuthContext(actor="r1"))
        records = self.store.audit_records()
        self.assertEqual(len(records), 1)
        self.assertEqual(dict(records[0].details)["decision"], "DENY")

    def test_allow_is_audited_and_served(self) -> None:
        service = ApiService(
            self.engine,
            authorizer=AllowAllAuthorizationExtension(),
            audit=self.recorder,
        )
        response = service.retrieve_legal_provision(
            "p1", "2021-01-01", context=AuthContext(actor="r1")
        )
        self.assertEqual(response.data.original_text, "synthetic")  # type: ignore[union-attr]
        records = self.store.audit_records()
        self.assertEqual(len(records), 1)
        self.assertEqual(dict(records[0].details)["decision"], "ALLOW")

    def test_missing_context_denies_and_is_audited(self) -> None:
        service = ApiService(
            self.engine,
            authorizer=AllowAllAuthorizationExtension(),
            audit=self.recorder,
        )
        with self.assertRaises(PermissionError):
            service.health(None)
        records = self.store.audit_records()
        self.assertEqual(len(records), 1)
        self.assertEqual(dict(records[0].details)["decision"], "DENY")
        self.assertEqual(records[0].actor, "missing-context")


class StaticSecurityPostureTests(unittest.TestCase):
    """Source-level guards that keep the security review honest over time."""

    def _modules(self) -> list[ast.Module]:
        trees = []
        for path in sorted(SRC.glob("*.py")):
            trees.append(ast.parse(path.read_text(encoding="utf-8"), filename=str(path)))
        return trees

    def test_no_dangerous_imports(self) -> None:
        for tree in self._modules():
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    names = [alias.name.split(".")[0] for alias in node.names]
                elif isinstance(node, ast.ImportFrom) and node.module:
                    names = [node.module.split(".")[0]]
                else:
                    continue
                for name in names:
                    self.assertNotIn(
                        name, BANNED_IMPORTS,
                        f"{name} imported at line {node.lineno}",
                    )

    def test_no_dynamic_execution_calls(self) -> None:
        for tree in self._modules():
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                func = node.func
                if isinstance(func, ast.Name):
                    self.assertNotIn(
                        func.id, BANNED_CALL_NAMES,
                        f"{func.id}() at line {node.lineno}",
                    )
                elif isinstance(func, ast.Attribute):
                    if func.attr == "loads":
                        owner = func.value.id if isinstance(func.value, ast.Name) else ""
                        self.assertNotIn(
                            owner, {"pickle", "marshal", "shelve"},
                            f"{owner}.loads() at line {node.lineno}",
                        )
                    self.assertNotIn(
                        func.attr, BANNED_OS_ATTRS,
                        f".{func.attr}() at line {node.lineno}",
                    )

    def test_sql_is_parameterized(self) -> None:
        for tree in self._modules():
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                func = node.func
                if not (isinstance(func, ast.Attribute) and func.attr == "execute"):
                    continue
                for arg in node.args:
                    self.assertNotIsInstance(
                        arg, ast.JoinedStr,
                        f"f-string SQL at line {node.lineno}",
                    )

    def test_no_runtime_dependencies(self) -> None:
        text = PYPROJECT.read_text(encoding="utf-8")
        self.assertIn("dependencies = []", text)

    def test_no_tracked_bytecode(self) -> None:
        # __pycache__ artifacts are local-only and must never be committed.
        result = subprocess.run(
            ["git", "ls-files", "*.pyc"],
            cwd=str(SRC.parents[1]), capture_output=True, text=True, timeout=60,
        )
        self.assertEqual(result.stdout.strip(), "", "bytecode files are tracked by git")


if __name__ == "__main__":
    unittest.main()
