"""Regression tests for owner decisions OD-LEGAL (reviewer model) and OD-RET (retention).

Synthetic only: no real Egyptian legal data, no production policy.
"""
from __future__ import annotations

import unittest
from datetime import date, datetime, timezone

from temporal_engine.corrections import Conflict
from temporal_engine.amendments import (
    detect_conflicts,
    replay_amendments,
    resolve_conflict_as_authorized_reviewer,
)
from temporal_engine.domain import (
    DEFAULT_RETENTION_POLICY,
    DEFAULT_VARIANT_KIND,
    AmendmentOperation,
    AmendmentOperationType,
    ConflictResolution,
    ConflictStatus,
    EvidenceRecord,
    EvidenceVerificationStatus,
    HumanReviewStatus,
    LegalDate,
    LegalInterval,
    LegalProvision,
    ProvisionVersion,
    RetentionAction,
    RetentionClass,
    RetentionMode,
    RetentionRule,
    RetentionPolicy,
    TransactionInterval,
)
from temporal_engine.security import Approval, ApprovalRequiredError

SYNTHETIC = "SYNTHETIC_NOT_REAL_EGYPTIAN_LAW"
SOURCE = "synthetic-source"
EVIDENCE_ID = "synthetic-evidence"
AMENDMENT = "synthetic-amendment"
PROVISION = "p1"
NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)


def base(text: str = "original text") -> ProvisionVersion:
    return ProvisionVersion(
        version_id="base",
        provision_id=PROVISION,
        original_text=text,
        normalized_text=text,
        legal_interval=LegalInterval(start=LegalDate.known(date(2020, 1, 1)), end=LegalDate.not_applicable()),
        transaction=TransactionInterval(recorded_at=datetime(2024, 1, 1, tzinfo=timezone.utc)),
        source_id=SOURCE,
        evidence_ids=(EVIDENCE_ID,),
    )


def provision() -> LegalProvision:
    return LegalProvision(
        provision_id=PROVISION,
        instrument_id="synthetic-instrument",
        provision_label="Section 1",
        provision_number="1",
        provision_type="SECTION",
    )


def op(
    operation_id: str,
    operation_type: AmendmentOperationType = AmendmentOperationType.REPLACE_TEXT,
    *,
    effective: date = date(2022, 1, 1),
    new_text: str = "new text",
) -> AmendmentOperation:
    return AmendmentOperation(
        operation_id=operation_id,
        operation_type=operation_type,
        target_id=PROVISION,
        source_amendment_id=AMENDMENT,
        evidence_id=EVIDENCE_ID,
        effective_date=LegalDate.known(effective),
        original_text_reference="synthetic-original",
        resulting_text_reference="synthetic-result",
        new_text=new_text,
        evidence_ids=(EVIDENCE_ID,),
    )


def evidence() -> EvidenceRecord:
    return EvidenceRecord(
        evidence_id=EVIDENCE_ID,
        source_id=SOURCE,
        source_reference="synthetic",
        original_source_reference="synthetic",
        document_hash="0" * 64,
        page_or_article_location=None,
        extracted_text_reference=None,
        acquisition_timestamp=datetime(2024, 1, 1, tzinfo=timezone.utc),
        source_version="synthetic-v1",
        evidence_verification_status=EvidenceVerificationStatus.VERIFIED,
        human_review_status=HumanReviewStatus.REVIEWED,
    )


def conflict(status: ConflictStatus = ConflictStatus.CONFLICTING_SOURCES) -> Conflict:
    return Conflict(
        conflict_id="cf-1",
        kind="TEXT_MISMATCH",
        target_id=PROVISION,
        operation_ids=("op-a", "op-b"),
        description="synthetic mismatch",
        conflict_status=status,
        evidence_ids=(EVIDENCE_ID,),
        source_amendment_ids=(AMENDMENT,),
    )


def approval(actor: str = "reviewer-1", **kwargs: object) -> Approval:
    return Approval.grant(
        actor=actor,
        action=kwargs.pop("action", "resolve_conflict"),  # type: ignore[arg-type]
        target_id=kwargs.pop("target_id", "cf-1"),  # type: ignore[arg-type]
        scope=kwargs.pop("scope", "legal-reviewer"),  # type: ignore[arg-type]
        **kwargs,  # type: ignore[arg-type]
    )


def resolve(c: Conflict, ap: Approval, **overrides: object) -> tuple[Conflict, ConflictResolution]:
    args: dict[str, object] = {
        "reviewer_id": "reviewer-1",
        "reviewer_authority": "legal-reviewer",
        "reviewer_role": "authorized-reviewer",
        "rationale": "newer instrument controls",
        "evidence_refs": (EVIDENCE_ID,),
        "source_versions": ("synthetic-v1",),
        "approval": ap,
        "resolved_at": NOW,
    }
    args.update(overrides)
    return resolve_conflict_as_authorized_reviewer(c, **args)  # type: ignore[arg-type]


class ConflictResolutionModelTests(unittest.TestCase):
    """OD-LEGAL: a resolution records who, under which authority, when, why."""

    def test_complete_record_is_constructed(self) -> None:
        resolved, record = resolve(conflict(), approval())
        self.assertEqual(resolved.conflict_status, ConflictStatus.RESOLVED_BY_AUTHORIZED_REVIEWER)
        self.assertEqual(resolved.resolution, record.resolution_id)
        self.assertEqual(record.reviewer_id, "reviewer-1")
        self.assertEqual(record.reviewer_authority, "legal-reviewer")
        self.assertEqual(record.reviewer_role, "authorized-reviewer")
        self.assertEqual(record.resolved_at, NOW)
        self.assertTrue(record.rationale)
        self.assertEqual(record.evidence_refs, (EVIDENCE_ID,))
        self.assertEqual(record.source_versions, ("synthetic-v1",))
        self.assertEqual(record.previous_status, ConflictStatus.CONFLICTING_SOURCES)
        self.assertTrue(record.approval_id)

    def test_missing_rationale_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            resolve(conflict(), approval(), rationale="   ")

    def test_missing_evidence_refs_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            resolve(conflict(), approval(), evidence_refs=())

    def test_missing_source_versions_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            resolve(conflict(), approval(), source_versions=())

    def test_missing_reviewer_role_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            resolve(conflict(), approval(), reviewer_role=" ")

    def test_previous_status_must_be_unresolved(self) -> None:
        already = ConflictStatus.RESOLVED_BY_OWNER
        with self.assertRaises(ValueError):
            resolve(conflict(already), approval())

    def test_resolved_conflict_cannot_be_resolved_again(self) -> None:
        once, _ = resolve(conflict(), approval())
        with self.assertRaises(ValueError):
            resolve(once, approval())

    def test_non_utc_timestamp_is_rejected(self) -> None:
        with self.assertRaises(Exception):
            resolve(conflict(), approval(), resolved_at=datetime(2026, 1, 1))

    def test_resolution_record_requires_all_fields(self) -> None:
        with self.assertRaises(ValueError):
            ConflictResolution(
                resolution_id="",
                conflict_id="cf-1",
                reviewer_id="reviewer-1",
                reviewer_authority="legal-reviewer",
                reviewer_role="authorized-reviewer",
                resolved_at=NOW,
                rationale="x",
                evidence_refs=(EVIDENCE_ID,),
                source_versions=("v1",),
                previous_status=ConflictStatus.UNRESOLVED,
                approval_id="a1",
            )


class AuthorizationGateTests(unittest.TestCase):
    """OD-LEGAL: resolution requires an explicit approval from the reviewer."""

    def test_missing_approval_is_denied(self) -> None:
        with self.assertRaises(ApprovalRequiredError):
            resolve(conflict(), Approval.grant(actor="other", action="resolve_conflict", target_id="cf-1", scope="legal-reviewer"), reviewer_id="reviewer-1")

    def test_wrong_actor_is_denied(self) -> None:
        with self.assertRaises(ApprovalRequiredError):
            resolve(conflict(), approval(actor="someone-else"))

    def test_wrong_action_is_denied(self) -> None:
        with self.assertRaises(ApprovalRequiredError):
            resolve(conflict(), approval(action="delete_record"))

    def test_wrong_target_is_denied(self) -> None:
        with self.assertRaises(ApprovalRequiredError):
            resolve(conflict(), approval(target_id="cf-2"))

    def test_wrong_scope_is_denied(self) -> None:
        with self.assertRaises(ApprovalRequiredError):
            resolve(conflict(), approval(scope="unrelated-authority"), reviewer_authority="legal-reviewer")

    def test_expired_approval_is_denied(self) -> None:
        expired = Approval.grant(
            actor="reviewer-1",
            action="resolve_conflict",
            target_id="cf-1",
            scope="legal-reviewer",
            expires_at=datetime(2020, 1, 1, tzinfo=timezone.utc),
        )
        with self.assertRaises(ApprovalRequiredError):
            resolve(conflict(), expired)


class NoAutoResolutionTests(unittest.TestCase):
    """OD-LEGAL: the engine never resolves conflicts on its own."""

    def test_detect_conflicts_never_resolves(self) -> None:
        a = op("op-a", AmendmentOperationType.REPLACE_TEXT, new_text="aaa")
        b = op("op-b", AmendmentOperationType.REPLACE_TEXT, new_text="bbb")
        found = detect_conflicts((a, b))
        for c in found:
            self.assertNotIn(
                c.conflict_status,
                (ConflictStatus.RESOLVED_BY_AUTHORIZED_REVIEWER, ConflictStatus.RESOLVED_BY_OWNER),
            )
            self.assertIsNone(c.resolution)

    def test_replay_never_resolves(self) -> None:
        a = op("op-a", AmendmentOperationType.REPLACE_TEXT, new_text="aaa")
        b = op("op-b", AmendmentOperationType.REPLACE_TEXT, new_text="bbb")
        result = replay_amendments(
            (base(),),
            (a, b),
            provisions=(provision(),),
            evidence=(evidence(),),
        )
        for conflict_record in result.conflicts:
            self.assertNotIn(
                conflict_record.conflict_status,
                (ConflictStatus.RESOLVED_BY_AUTHORIZED_REVIEWER, ConflictStatus.RESOLVED_BY_OWNER),
            )


class RetentionTests(unittest.TestCase):
    """OD-RET: configurable retention, no unconditional permanent retention."""

    def test_default_variant_kind_is_indefinite_not_permanent(self) -> None:
        self.assertEqual(DEFAULT_VARIANT_KIND, RetentionMode.RETAIN_INDEFINITE.value)
        self.assertEqual(DEFAULT_VARIANT_KIND, "RETAIN_INDEFINITE")
        self.assertNotEqual(DEFAULT_VARIANT_KIND, "permanent")
        self.assertEqual(base().variant_kind, "RETAIN_INDEFINITE")

    def test_schema_default_is_indefinite(self) -> None:
        from pathlib import Path

        sql = Path(__file__).resolve().parents[1] / "migrations" / "001_initial.sql"
        text = sql.read_text(encoding="utf-8")
        self.assertIn("variant_kind TEXT NOT NULL DEFAULT 'RETAIN_INDEFINITE'", text)
        self.assertNotIn("DEFAULT 'permanent'", text)

    def test_no_permanent_literal_in_domain_or_amendments(self) -> None:
        from pathlib import Path

        src = Path(__file__).resolve().parents[1] / "src" / "temporal_engine"
        banned = (
            'variant_kind="permanent"',
            "variant_kind='permanent'",
            'variant_kind: str = "permanent"',
        )
        for name in ("domain.py", "amendments.py"):
            text = (src / name).read_text(encoding="utf-8")
            for needle in banned:
                self.assertNotIn(needle, text, name)

    def test_policy_is_configurable(self) -> None:
        policy = RetentionPolicy(
            policy_id="owner-policy",
            rules=(RetentionRule(RetentionClass.DERIVED, RetentionMode.RETAIN_UNTIL, retain_until=date(2030, 1, 1)),),
        )
        self.assertEqual(
            policy.action_for(RetentionClass.DERIVED, as_of=date(2031, 1, 1)),
            RetentionAction.ELIGIBLE_FOR_AUTHORIZED_DELETION,
        )
        self.assertEqual(
            policy.action_for(RetentionClass.DERIVED, as_of=date(2029, 12, 31)),
            RetentionAction.RETAIN,
        )

    def test_evidence_and_audit_retained_by_default(self) -> None:
        for cls in (RetentionClass.EVIDENCE, RetentionClass.AUDIT):
            self.assertEqual(
                DEFAULT_RETENTION_POLICY.action_for(cls, as_of=date(2099, 1, 1)),
                RetentionAction.RETAIN,
            )

    def test_legal_hold_wins_over_expiry(self) -> None:
        held = RetentionPolicy(
            policy_id="held",
            rules=(RetentionRule(RetentionClass.ORIGINAL, RetentionMode.RETAIN_UNTIL, retain_until=date(2020, 1, 1)),),
            legal_hold=True,
        )
        self.assertEqual(
            held.action_for(RetentionClass.ORIGINAL, as_of=date(2099, 1, 1)),
            RetentionAction.RETAIN,
        )
        per_class = RetentionPolicy(
            policy_id="held-2",
            rules=(RetentionRule(RetentionClass.ORIGINAL, RetentionMode.RETAIN_UNTIL, retain_until=date(2020, 1, 1)),),
        )
        self.assertEqual(
            per_class.action_for(
                RetentionClass.ORIGINAL,
                as_of=date(2099, 1, 1),
                hold_classes=frozenset({RetentionClass.ORIGINAL}),
            ),
            RetentionAction.RETAIN,
        )

    def test_unknown_class_retains_conservatively(self) -> None:
        policy = RetentionPolicy(policy_id="empty")
        self.assertEqual(
            policy.action_for(RetentionClass.ORIGINAL, as_of=date(2099, 1, 1)),
            RetentionAction.RETAIN,
        )

    def test_policy_reports_but_never_deletes(self) -> None:
        # The policy API only returns a decision value; it exposes no delete.
        actions = set(RetentionAction)
        self.assertEqual(actions, {RetentionAction.RETAIN, RetentionAction.ELIGIBLE_FOR_AUTHORIZED_DELETION})

    def test_retain_until_requires_date(self) -> None:
        with self.assertRaises(ValueError):
            RetentionRule(RetentionClass.DERIVED, RetentionMode.RETAIN_UNTIL)

    def test_retain_until_date_only_for_retain_until(self) -> None:
        with self.assertRaises(ValueError):
            RetentionRule(RetentionClass.DERIVED, RetentionMode.RETAIN_INDEFINITE, retain_until=date(2030, 1, 1))

    def test_legal_hold_rule_carries_no_date(self) -> None:
        with self.assertRaises(ValueError):
            RetentionRule(RetentionClass.DERIVED, RetentionMode.LEGAL_HOLD, retain_until=date(2030, 1, 1))

    def test_duplicate_rules_rejected(self) -> None:
        with self.assertRaises(ValueError):
            RetentionPolicy(
                policy_id="dup",
                rules=(
                    RetentionRule(RetentionClass.ORIGINAL, RetentionMode.RETAIN_INDEFINITE),
                    RetentionRule(RetentionClass.ORIGINAL, RetentionMode.RETAIN_INDEFINITE),
                ),
            )

    def test_policy_id_required(self) -> None:
        with self.assertRaises(ValueError):
            RetentionPolicy(policy_id=" ")


if __name__ == "__main__":
    unittest.main()
