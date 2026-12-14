"""Default-deny API authorization regression tests (OD-SEC-001 / TASK 003-A Phase 05).

Every operation must be denied unless an explicit authorizer approves the
explicit context: no authorizer, missing context, unknown action, unapproved
actor or unapproved target all deny.  The allow-all authorizer is test-only
and never implicit.  Every decision (allow and deny) reaches the audit
callback, and the published OpenAPI document matches the code.
"""
from __future__ import annotations

import json
import unittest
from datetime import date, datetime, timezone

from temporal_engine.api import (
    API_VERSION,
    OPENAPI_PATH,
    AllowAllAuthorizationExtension,
    ApiService,
    AuthContext,
    AuthorizationDecision,
    AuthorizationExtension,
    openapi_document,
)
from temporal_engine.domain import (
    EvidenceRecord,
    EvidenceVerificationStatus,
    HumanReviewStatus,
    LegalDate,
    LegalInterval,
    ProvisionVersion,
    TransactionInterval,
)
from temporal_engine.query import TemporalQueryEngine

SYNTHETIC = "SYNTHETIC_NOT_REAL_EGYPTIAN_LAW"


def version(version_id: str, text: str, effective: date, recorded_at: datetime) -> ProvisionVersion:
    return ProvisionVersion(
        version_id=version_id,
        provision_id="p1",
        original_text=text,
        normalized_text=text,
        legal_interval=LegalInterval(start=LegalDate.known(effective), end=LegalDate.not_applicable()),
        transaction=TransactionInterval(recorded_at=recorded_at),
        source_id="synthetic-source",
        evidence_ids=("synthetic-evidence",),
    )


class SelectiveAuthorizer(AuthorizationExtension):
    """Approves only one actor/action/target triple; everything else denies."""

    def __init__(self, actor: str, action: str, target_id: str) -> None:
        self.actor = actor
        self.action = action
        self.target_id = target_id

    def authorize(self, context: AuthContext, action: str, target_id: str) -> bool:
        return context.actor == self.actor and action == self.action and target_id == self.target_id


class DefaultDenyTests(unittest.TestCase):
    def setUp(self) -> None:
        evidence = EvidenceRecord(
            evidence_id="synthetic-evidence",
            source_id="synthetic-source",
            source_reference="synthetic",
            original_source_reference="synthetic",
            document_hash="0" * 64,
            page_or_article_location=None,
            extracted_text_reference=None,
            acquisition_timestamp=datetime(2024, 1, 1, tzinfo=timezone.utc),
            source_version="synthetic",
            evidence_verification_status=EvidenceVerificationStatus.VERIFIED,
            human_review_status=HumanReviewStatus.REVIEWED,
        )
        v1 = version("v1", "original", date(2020, 1, 1), datetime(2024, 1, 1, tzinfo=timezone.utc))
        self.engine = TemporalQueryEngine(versions=[v1], evidence={"synthetic-evidence": evidence})
        self.ctx = AuthContext(actor="reviewer-1")

    def test_no_authorizer_denies_everything(self) -> None:
        service = ApiService(self.engine)
        with self.assertRaises(PermissionError):
            service.retrieve_legal_provision("p1", "2021-01-01", context=self.ctx)
        with self.assertRaises(PermissionError):
            service.health(self.ctx)
        with self.assertRaises(PermissionError):
            service.retrieve_amendment_history("p1", context=self.ctx)

    def test_missing_context_denies_even_with_allow_all(self) -> None:
        service = ApiService(self.engine, authorizer=AllowAllAuthorizationExtension())
        with self.assertRaises(PermissionError) as caught:
            service.retrieve_legal_provision("p1", "2021-01-01")
        self.assertIn("missing authorization context", str(caught.exception))

    def test_unknown_action_denies(self) -> None:
        authorizer = SelectiveAuthorizer("reviewer-1", "retrieve_legal_provision", "p1")
        service = ApiService(self.engine, authorizer=authorizer)
        # Right actor, wrong action.
        with self.assertRaises(PermissionError):
            service.retrieve_amendment_history("p1", context=self.ctx)

    def test_unapproved_target_denies(self) -> None:
        authorizer = SelectiveAuthorizer("reviewer-1", "retrieve_legal_provision", "p1")
        service = ApiService(self.engine, authorizer=authorizer)
        with self.assertRaises(PermissionError):
            service.retrieve_legal_provision("other", "2021-01-01", context=self.ctx)

    def test_unapproved_actor_denies(self) -> None:
        authorizer = SelectiveAuthorizer("reviewer-1", "retrieve_legal_provision", "p1")
        service = ApiService(self.engine, authorizer=authorizer)
        with self.assertRaises(PermissionError):
            service.retrieve_legal_provision("p1", "2021-01-01", context=AuthContext(actor="intruder"))

    def test_anonymous_context_is_not_approved_by_default(self) -> None:
        service = ApiService(self.engine, authorizer=AllowAllAuthorizationExtension())
        # Default actor placeholder still requires an explicit decision path;
        # the base authorizer denies anonymous actors outright.
        base = AuthorizationExtension()
        self.assertFalse(base.authorize(AuthContext(), "retrieve_legal_provision", "p1"))

    def test_explicit_approval_allows(self) -> None:
        authorizer = SelectiveAuthorizer("reviewer-1", "retrieve_legal_provision", "p1")
        service = ApiService(self.engine, authorizer=authorizer)
        response = service.retrieve_legal_provision("p1", "2021-01-01", context=self.ctx)
        self.assertEqual(response.api_version, API_VERSION)
        self.assertEqual(response.data.original_text, "original")  # type: ignore[union-attr]

    def test_allow_all_is_never_implicit(self) -> None:
        # Constructing the service without an authorizer must not behave like
        # AllowAllAuthorizationExtension.
        plain = ApiService(self.engine)
        allow_all = ApiService(self.engine, authorizer=AllowAllAuthorizationExtension())
        with self.assertRaises(PermissionError):
            plain.health(self.ctx)
        self.assertEqual(allow_all.health(self.ctx).data["status"], "ok")  # type: ignore[index]

    def test_health_requires_authorization(self) -> None:
        service = ApiService(self.engine)
        with self.assertRaises(PermissionError):
            service.health(None)
        with self.assertRaises(PermissionError):
            service.health(self.ctx)


class AuditDecisionTests(unittest.TestCase):
    def setUp(self) -> None:
        v1 = version("v1", "original", date(2020, 1, 1), datetime(2024, 1, 1, tzinfo=timezone.utc))
        self.engine = TemporalQueryEngine(versions=[v1], evidence={})
        self.decisions: list[AuthorizationDecision] = []

    def test_deny_decision_is_audited(self) -> None:
        service = ApiService(self.engine, audit=self.decisions.append)
        with self.assertRaises(PermissionError):
            service.retrieve_legal_provision("p1", "2021-01-01", context=AuthContext(actor="reviewer-1"))
        self.assertEqual(len(self.decisions), 1)
        decision = self.decisions[0]
        self.assertFalse(decision.allowed)
        self.assertEqual(decision.action, "retrieve_legal_provision")
        self.assertEqual(decision.target_id, "p1")
        self.assertEqual(decision.actor, "reviewer-1")
        self.assertTrue(decision.reason)

    def test_allow_decision_is_audited(self) -> None:
        service = ApiService(
            self.engine,
            authorizer=AllowAllAuthorizationExtension(),
            audit=self.decisions.append,
        )
        service.retrieve_legal_provision("p1", "2021-01-01", context=AuthContext(actor="reviewer-1"))
        self.assertEqual(len(self.decisions), 1)
        decision = self.decisions[0]
        self.assertTrue(decision.allowed)
        self.assertEqual(decision.actor, "reviewer-1")
        self.assertIn("granted", decision.reason)

    def test_missing_context_decision_is_audited(self) -> None:
        service = ApiService(
            self.engine,
            authorizer=AllowAllAuthorizationExtension(),
            audit=self.decisions.append,
        )
        with self.assertRaises(PermissionError):
            service.health(None)
        self.assertEqual(len(self.decisions), 1)
        self.assertFalse(self.decisions[0].allowed)
        self.assertIsNone(self.decisions[0].actor)
        self.assertIn("missing authorization context", self.decisions[0].reason)

    def test_no_authorizer_decision_is_audited(self) -> None:
        service = ApiService(self.engine, audit=self.decisions.append)
        with self.assertRaises(PermissionError):
            service.retrieve_amendment_history("p1", context=AuthContext(actor="reviewer-1"))
        self.assertEqual(len(self.decisions), 1)
        self.assertIn("no authorizer", self.decisions[0].reason)

    def test_every_decision_carries_action_target_and_context(self) -> None:
        service = ApiService(
            self.engine,
            authorizer=AllowAllAuthorizationExtension(),
            audit=self.decisions.append,
        )
        ctx = AuthContext(actor="reviewer-1", tenant_id="t1")
        service.retrieve_legal_provision("p1", "2021-01-01", context=ctx)
        service.health(ctx)
        self.assertEqual({d.action for d in self.decisions}, {"retrieve_legal_provision", "health"})
        for decision in self.decisions:
            self.assertEqual(decision.context, ctx)
            self.assertTrue(decision.target_id)


class OpenApiConsistencyTests(unittest.TestCase):
    def test_published_openapi_matches_code(self) -> None:
        doc = openapi_document()
        golden = json.loads(OPENAPI_PATH.read_text(encoding="utf-8"))
        self.assertEqual(doc, golden)

    def test_openapi_documents_default_deny(self) -> None:
        doc = openapi_document()
        authorization = str(doc["x-authorization"])  # type: ignore[index]
        self.assertIn("Default deny", authorization)
        self.assertIn("test-only", authorization)
        audit = str(doc["x-audit-logs"])  # type: ignore[index]
        self.assertIn("allow and deny", audit)

    def test_every_operation_documents_403(self) -> None:
        doc = openapi_document()
        paths = doc["paths"]  # type: ignore[index]
        for path, item in paths.items():
            for method, op in item.items():
                responses = op.get("responses", {})  # type: ignore[union-attr]
                self.assertIn("403", responses, f"{method.upper()} {path} lacks 403")
                self.assertIn("401", responses, f"{method.upper()} {path} lacks 401")

    def test_openapi_security_scheme_present(self) -> None:
        doc = openapi_document()
        self.assertIn("bearerAuth", doc["components"]["securitySchemes"])  # type: ignore[index]
        self.assertEqual(doc["security"], [{"bearerAuth": []}])  # type: ignore[index]


if __name__ == "__main__":
    unittest.main()
