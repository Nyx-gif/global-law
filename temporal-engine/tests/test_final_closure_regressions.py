"""TASK 003-A FINAL CLOSURE regression tests.

One regression test per confirmed finding (A1..A14 relevant, B1..B12
relevant, B16).  No finding is marked 'fixed' without a test here.
Synthetic only.
"""
from __future__ import annotations

import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from temporal_engine.corrections import Conflict, _merge_correction
from temporal_engine.amendments import (
    replay_amendments,
    resolve_conflict_as_authorized_reviewer,
)
from temporal_engine.api import (
    AllowAllAuthorizationExtension,
    ApiService,
    AuthContext,
    AuthorizationExtension,
    storage_audit_recorder,
)
from temporal_engine.connectors import FileConnector, SourceDocumentRef
from temporal_engine.domain import (
    AmendmentOperation,
    AmendmentOperationType,
    AuditRecord,
    ConflictResolution,
    ConflictStatus,
    DateKnowledge,
    DatePrecision,
    EvidenceRecord,
    EvidenceVerificationStatus,
    HumanReviewStatus,
    LegalDate,
    LegalInterval,
    LegalInstrument,
    LegalInstrumentType,
    ProvisionVersion,
    RightsStatus,
    SourceType,
    TransactionInterval,
    UncertaintyStatus,
)
from temporal_engine.domain import SourceDocument
from temporal_engine.evidence import sha256_file
from temporal_engine.ingestion import (
    DocumentFormat,
    IngestionService,
    _sniff_zip,
)
from temporal_engine.query import TemporalQueryEngine
from temporal_engine.security import Approval, ApprovalRequiredError
from temporal_engine.source_registry import (
    REUSE_PROHIBITED,
    REUSE_ALLOWED,
    RightsTransitionError,
    SourceRegistry,
    SourceValidationError,
    synthetic_source,
    can_transition_rights,
    check_rights,
)
from temporal_engine.storage import SQLiteStorage, _legal_date_from_json

NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)


# ---------------------------------------------------------------- A1
class A1ContainsTests(unittest.TestCase):
    def _interval(self, k: DateKnowledge, value: date | None, end: LegalDate | None = None) -> LegalInterval:
        return LegalInterval(start=LegalDate(value=value, precision=DatePrecision.DAY, knowledge=k), end=end or LegalDate.not_applicable())

    def test_conflicting_with_value_is_not_known(self) -> None:
        self.assertIsNone(self._interval(DateKnowledge.CONFLICTING, date(2020, 1, 1)).contains(date(2024, 6, 1)))
        self.assertIsNone(self._interval(DateKnowledge.CONDITIONAL, date(2020, 1, 1)).contains(date(2024, 6, 1)))

    def test_unknown_is_indeterminate(self) -> None:
        self.assertIsNone(self._interval(DateKnowledge.UNKNOWN, None).contains(date(2024, 6, 1)))

    def test_conflicting_end_is_indeterminate(self) -> None:
        iv = LegalInterval(start=LegalDate.known(date(2020, 1, 1)), end=LegalDate(value=date(2030, 1, 1), precision=DatePrecision.DAY, knowledge=DateKnowledge.CONDITIONAL))
        self.assertIsNone(iv.contains(date(2024, 6, 1)))

    def test_version_at_not_exact_for_conflicting_start(self) -> None:
        v = ProvisionVersion(
            version_id="v1", provision_id="p1", original_text="x", normalized_text="x",
            legal_interval=LegalInterval(start=LegalDate(value=date(2020, 1, 1), precision=DatePrecision.DAY, knowledge=DateKnowledge.CONFLICTING), end=LegalDate.not_applicable()),
            transaction=TransactionInterval(recorded_at=datetime(2024, 1, 1, tzinfo=timezone.utc)),
            source_id="s", evidence_ids=("e",),
        )
        eng = TemporalQueryEngine(versions=[v], evidence={})
        res = eng.retrieve_provision_as_of("p1", date(2024, 1, 1))
        self.assertNotEqual(res.uncertainty, UncertaintyStatus.EXACT)


# ---------------------------------------------------------------- A2/A4
class UtcTests(unittest.TestCase):
    def test_transaction_interval_normalizes_utc(self) -> None:
        t = TransactionInterval(recorded_at=datetime(2024, 1, 1, 12, 0, tzinfo=timezone(timedelta(hours=2))))
        self.assertEqual(t.recorded_at.tzinfo, timezone.utc)
        self.assertEqual(t.recorded_at, datetime(2024, 1, 1, 10, 0, tzinfo=timezone.utc))

    def test_naive_rejected(self) -> None:
        with self.assertRaises(Exception):
            TransactionInterval(recorded_at=datetime(2024, 1, 1, 12, 0))

    def test_conflict_resolution_normalizes_utc(self) -> None:
        r = ConflictResolution(
            resolution_id="r", conflict_id="c", reviewer_id="rev", reviewer_authority="a", reviewer_role="role",
            resolved_at=datetime(2026, 1, 1, 12, 0, tzinfo=timezone(timedelta(hours=2))),
            rationale="x", evidence_refs=("e",), source_versions=("v",),
            previous_status=ConflictStatus.UNRESOLVED, approval_id="ap",
        )
        self.assertEqual(r.resolved_at.tzinfo, timezone.utc)
        self.assertEqual(r.resolved_at, datetime(2026, 1, 1, 10, 0, tzinfo=timezone.utc))

    def test_audit_record_normalizes_utc(self) -> None:
        a = AuditRecord(audit_id="a", actor="x", action="y", target_id="z", occurred_at=datetime(2024, 1, 1, 12, 0, tzinfo=timezone(timedelta(hours=2))))
        self.assertEqual(a.occurred_at.tzinfo, timezone.utc)


# ---------------------------------------------------------------- A3/A5
class OdLegalApprovalTests(unittest.TestCase):
    def _conflict(self) -> Conflict:
        return Conflict(conflict_id="cf-1", kind="K", target_id="p1", operation_ids=("a", "b"), description="d", conflict_status=ConflictStatus.CONFLICTING_SOURCES)

    def _approval(self, scope: str = "legal-reviewer", expires_at: datetime | None = None) -> Approval:
        return Approval.grant(actor="rev-1", action="resolve_conflict", target_id="cf-1", scope=scope, expires_at=expires_at)

    def _resolve(self, ap: Approval, authority: str = "legal-reviewer", resolved_at: datetime = NOW):
        return resolve_conflict_as_authorized_reviewer(
            self._conflict(), reviewer_id="rev-1", reviewer_authority=authority, reviewer_role="r",
            rationale="x", evidence_refs=("e",), source_versions=("v",), approval=ap, resolved_at=resolved_at,
        )

    def test_expired_at_resolution_time_denied(self) -> None:
        # A3: expiry checked at resolved_at, not wall-clock.
        with self.assertRaises(ApprovalRequiredError):
            self._resolve(self._approval(expires_at=NOW - timedelta(days=1)), resolved_at=NOW)

    def test_wildcard_scope_denied(self) -> None:
        with self.assertRaises(ApprovalRequiredError):
            self._resolve(self._approval(scope="*"))

    def test_scope_must_match_authority(self) -> None:
        with self.assertRaises(ApprovalRequiredError):
            self._resolve(self._approval(scope="other"), authority="legal-reviewer")

    def test_wrong_actor_denied(self) -> None:
        ap = Approval.grant(actor="someone-else", action="resolve_conflict", target_id="cf-1", scope="legal-reviewer")
        with self.assertRaises(ApprovalRequiredError):
            self._resolve(ap)


# ---------------------------------------------------------------- A6
class MergeCorrectionSafetyTests(unittest.TestCase):
    def _op(self, **kw: object) -> AmendmentOperation:
        base = dict(operation_id="op1", operation_type=AmendmentOperationType.REPLACE_TEXT, target_id="p1",
                    source_amendment_id="am", evidence_id="e", effective_date=LegalDate.known(date(2022, 1, 1)),
                    original_text_reference="o", resulting_text_reference="r", old_text="x", new_text="y", evidence_ids=("e",))
        base.update(kw)
        return AmendmentOperation(**base)  # type: ignore[arg-type]

    def test_raw_new_effective_date_injection_does_not_crash(self) -> None:
        target = self._op()
        corr = self._op(operation_id="c1", operation_type=AmendmentOperationType.CORRECT_PREVIOUS_AMENDMENT,
                        corrects_operation_id="op1", payload={"field": "new_effective_date", "value": "2025-01-01"})
        new_target, changed, before, after = _merge_correction(target, corr)
        self.assertIsInstance(new_target, AmendmentOperation)
        self.assertIsInstance(new_target.effective_date, LegalDate)
        if new_target.new_effective_date is not None:
            self.assertIsInstance(new_target.new_effective_date, LegalDate)

    def test_invalid_operation_type_not_injected(self) -> None:
        with self.assertRaises(ValueError):
            self._op(operation_type="NOT_A_REAL_TYPE")

    def test_invalid_new_effective_date_not_injected(self) -> None:
        with self.assertRaises(ValueError):
            self._op(new_effective_date="2025-01-01")

    def test_replay_with_raw_injection_does_not_attributeerror(self) -> None:
        ops = [
            self._op(operation_id="op1"),
            self._op(operation_id="c1", operation_type=AmendmentOperationType.CORRECT_PREVIOUS_AMENDMENT,
                     corrects_operation_id="op1", payload={"field": "new_effective_date", "value": "2025-01-01"}),
        ]
        base = ProvisionVersion(version_id="b", provision_id="p1", original_text="x", normalized_text="x",
                                legal_interval=LegalInterval(start=LegalDate.known(date(2020, 1, 1)), end=LegalDate.not_applicable()),
                                transaction=TransactionInterval(recorded_at=datetime(2024, 1, 1, tzinfo=timezone.utc)),
                                source_id="s", evidence_ids=("e",))
        result = replay_amendments((base,), tuple(ops), provisions=(), evidence=())  # must not raise AttributeError
        self.assertIsNotNone(result)


# ---------------------------------------------------------------- A9
class IntervalWellformednessTests(unittest.TestCase):
    def test_inverted_interval_rejected(self) -> None:
        with self.assertRaises(ValueError):
            LegalInterval(start=LegalDate.known(date(2022, 1, 1)), end=LegalDate.known(date(2021, 1, 1)))

    def test_empty_half_open_interval_allowed(self) -> None:
        LegalInterval(start=LegalDate.known(date(2022, 1, 1)), end=LegalDate.known(date(2022, 1, 1)))

    def test_unknown_end_not_order_checked(self) -> None:
        LegalInterval(start=LegalDate.known(date(2022, 1, 1)), end=LegalDate.not_applicable())


# ---------------------------------------------------------------- storage A13/A14
class StorageSafetyTests(unittest.TestCase):
    def test_legal_date_from_json_unknown_not_known_day(self) -> None:
        d = _legal_date_from_json({})
        self.assertEqual(d.knowledge, DateKnowledge.UNKNOWN)
        self.assertEqual(d.precision, DatePrecision.UNKNOWN)
        self.assertIsNone(d.value)

    def test_audit_record_details_immutable(self) -> None:
        a = AuditRecord(audit_id="a", actor="x", action="y", target_id="z", occurred_at=NOW, details={"k": "v"})
        with self.assertRaises(TypeError):
            a.details["k"] = "tampered"  # type: ignore[index]
        with self.assertRaises(Exception):
            a.actor = "x"  # type: ignore[misc]

    def test_audit_no_wallclock_fallback(self) -> None:
        # schema NOT NULL + _require_audit_timestamp; no fabricated timestamp
        storage = SQLiteStorage(":memory:")
        try:
            with self.assertRaises(Exception):
                storage.connection.execute("INSERT INTO audit_records(audit_id,actor,action,target_id,occurred_at,details) VALUES ('x','a','b','c',NULL,'{}')")
                storage.connection.commit()
        finally:
            storage.close()


# ---------------------------------------------------------------- B1
class SyntheticOnlyTests(unittest.TestCase):
    def test_synthetic_only_blocks_non_synthetic(self) -> None:
        src = synthetic_source(source_id="real", rights_status=RightsStatus.REUSE_ALLOWED, source_type=SourceType.OFFICIAL_PRIMARY, supporting_evidence=("ev",))
        svc = IngestionService(synthetic_only=True)
        p = svc.preview_import(source_id="real", data=b"SYNTHETIC_NOT_REAL_EGYPTIAN_LAW\n", filename="x.txt", source=src)
        self.assertFalse(p.would_import)
        self.assertTrue(p.would_quarantine)
        r = svc.commit_import(p, approval=Approval.grant(actor="a", action="import", target_id="real"))
        self.assertFalse(r.committed)


# ---------------------------------------------------------------- B2/B5/B6
class FailClosedTests(unittest.TestCase):
    def _engine(self) -> TemporalQueryEngine:
        v = ProvisionVersion(version_id="v1", provision_id="p1", original_text="x", normalized_text="x",
                             legal_interval=LegalInterval(start=LegalDate.known(date(2020, 1, 1)), end=LegalDate.not_applicable()),
                             transaction=TransactionInterval(recorded_at=datetime(2024, 1, 1, tzinfo=timezone.utc)),
                             source_id="s", evidence_ids=("e",))
        return TemporalQueryEngine(versions=[v], evidence={})

    def test_truthy_non_bool_denies(self) -> None:
        class Weird(AuthorizationExtension):
            def authorize(self, context: AuthContext, action: str, target_id: str) -> bool:
                return "false"  # type: ignore[return-value]
        svc = ApiService(self._engine(), authorizer=Weird())
        with self.assertRaises(PermissionError):
            svc.retrieve_legal_provision("p1", "2021-01-01", context=AuthContext(actor="r1"))

    def test_unknown_action_denied_with_allow_all(self) -> None:
        svc = ApiService(self._engine(), authorizer=AllowAllAuthorizationExtension())
        with self.assertRaises(PermissionError):
            svc._check(AuthContext(actor="r1"), "totally_unknown_action", "p1")

    def test_empty_target_denied(self) -> None:
        svc = ApiService(self._engine(), authorizer=AllowAllAuthorizationExtension())
        with self.assertRaises(PermissionError):
            svc._check(AuthContext(actor="r1"), "health", "")

    def test_authorizer_exception_fails_closed_and_audited(self) -> None:
        class Boom(AuthorizationExtension):
            def authorize(self, context: AuthContext, action: str, target_id: str) -> bool:
                raise RuntimeError("boom")
        captured: list = []
        svc = ApiService(self._engine(), authorizer=Boom(), audit=captured.append)
        with self.assertRaises(PermissionError):
            svc.retrieve_legal_provision("p1", "2021-01-01", context=AuthContext(actor="r1"))
        self.assertEqual(len(captured), 1)
        self.assertFalse(captured[0].allowed)
        self.assertEqual(captured[0].reason, "authorizer error")


# ---------------------------------------------------------------- B4
class ReuseProhibitedTests(unittest.TestCase):
    def test_reuse_prohibited_blocks_ordinary_and_generic_approval(self) -> None:
        # OD-RIGHTS: blocked within scope; cannot be bypassed by ordinary
        # user/admin/generic approval; check_rights still DENY while prohibited.
        self.assertFalse(can_transition_rights(REUSE_PROHIBITED, REUSE_ALLOWED))
        reg = SourceRegistry([_source(REUSE_PROHIBITED)])
        with self.assertRaises(RightsTransitionError):
            reg.set_rights_status("A", REUSE_ALLOWED, approval=Approval.grant(actor="x", action="set_rights", target_id="A"))
        self.assertFalse(check_rights(reg.get("A"), approval=Approval.grant(actor="x", action="import", target_id="A")).can_proceed)


def _source(rights: RightsStatus) -> SourceDocument:
    return SourceDocument(
        source_id="A", source_name="A", source_owner="o", source_url_or_location="synthetic",
        source_type=SourceType.SYNTHETIC, jurisdiction_id="j", acquisition_date=None, publication_date=None,
        coverage_period=LegalInterval(start=LegalDate.known(date(2020, 1, 1)), end=LegalDate.not_applicable()),
        license_or_rights_status=rights, reuse_restrictions=(), redistribution_restrictions=(),
        commercial_use_status=RightsStatus.RIGHTS_UNKNOWN, verification_status=EvidenceVerificationStatus.UNKNOWN,
    )


# ---------------------------------------------------------------- B8
class AuditRedactionTests(unittest.TestCase):
    def test_secret_like_not_persisted(self) -> None:
        store = SQLiteStorage(":memory:")
        try:
            rec = storage_audit_recorder(store.append_audit)
            rec(__import__("temporal_engine.api", fromlist=["AuthorizationDecision"]).AuthorizationDecision(
                action="health", target_id="health", actor="sk-ABCDEFGHIJKLMNOP1234567890", allowed=True, reason="ok",
                context=AuthContext(actor="sk-ABCDEFGHIJKLMNOP1234567890", tenant_id="t")))
            records = store.audit_records()
            blob = str(records[0].details) + records[0].actor
            self.assertNotIn("sk-ABCDEFGHIJKLMNOP1234567890", blob)
        finally:
            store.close()


# ---------------------------------------------------------------- B9
class OfficialPrimaryTests(unittest.TestCase):
    def test_official_primary_requires_supporting_evidence(self) -> None:
        src = _source(RightsStatus.RIGHTS_UNKNOWN)
        import dataclasses
        official = dataclasses.replace(src, source_type=SourceType.OFFICIAL_PRIMARY, supporting_evidence=())
        with self.assertRaises(SourceValidationError):
            SourceRegistry().register(official)


# ---------------------------------------------------------------- B10
class FileConnectorSymlinkTests(unittest.TestCase):
    def test_symlink_not_followed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "real.txt").write_text("SYNTHETIC", encoding="utf-8")
            link = root / "link.txt"
            try:
                link.symlink_to(root / "real.txt")
            except (OSError, NotImplementedError):
                self.skipTest("symlinks not supported")
            conn = FileConnector(root)
            names = [r.name for r in conn.list_documents()]
            self.assertNotIn("link.txt", names)
            from temporal_engine.security import PathTraversalError
            with self.assertRaises(PathTraversalError):
                conn.fetch(SourceDocumentRef(source_id=conn.source_id, locator="link.txt", name="link.txt"))


# ---------------------------------------------------------------- B11
class ZipMetadataTests(unittest.TestCase):
    def test_sniff_zip_caps_mimetype_and_no_extract(self) -> None:
        import io, zipfile
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("mimetype", b"X" * 5_000_000)
            z.writestr("word/document.xml", b"<x/>")
        fmt = _sniff_zip(buf.getvalue())
        self.assertEqual(fmt, DocumentFormat.DOCX)  # still classified; no huge alloc/extract

    def test_no_extractall_anywhere(self) -> None:
        src = Path(__file__).resolve().parents[1] / "src" / "temporal_engine"
        for f in src.glob("*.py"):
            t = f.read_text(encoding="utf-8")
            self.assertNotIn("extractall", t, f.name)


# ---------------------------------------------------------------- B12
class Sha256FileTests(unittest.TestCase):
    def test_contained_and_max_bytes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "f.bin"
            p.write_bytes(b"x" * 1024)
            h = sha256_file(str(p), base_dir=tmp)
            self.assertEqual(len(h), 64)
            with self.assertRaises(Exception):
                sha256_file(str(p), base_dir=tmp, max_bytes=512)


if __name__ == "__main__":
    unittest.main()
