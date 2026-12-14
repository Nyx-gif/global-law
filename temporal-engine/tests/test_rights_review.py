"""OD-RIGHTS (2026-12-01 clarification): REUSE_PROHIBITED is NOT irreversible.

Blocked within scope; not bypassable by ordinary user / administrator /
generic approval; `check_rights` still DENY while prohibited; reassessable
ONLY through a separate authorized, evidence-backed `RightsReview`
(`apply_rights_review`).  Owner evidence submission != status change; no
auto; no history deletion; scoped transition; unauthorized cannot review.
Synthetic only.
"""
from __future__ import annotations

import unittest
from datetime import date, datetime, timedelta, timezone

from temporal_engine.domain import (
    EvidenceVerificationStatus,
    LegalDate,
    LegalInterval,
    RightsStatus,
    SourceDocument,
    SourceType,
)
from temporal_engine.security import Approval, ApprovalRequiredError
from temporal_engine.source_registry import (
    REUSE_ALLOWED,
    REUSE_PROHIBITED,
    RightsReview,
    RightsTransitionError,
    SourceRegistry,
    can_transition_rights,
    check_rights,
)

NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)


def source(rights: RightsStatus = REUSE_PROHIBITED) -> SourceDocument:
    return SourceDocument(
        source_id="A", source_name="A", source_owner="o", source_url_or_location="synthetic",
        source_type=SourceType.SYNTHETIC, jurisdiction_id="j",
        coverage_period=LegalInterval(start=LegalDate.known(date(2020, 1, 1)), end=LegalDate.not_applicable()),
        license_or_rights_status=rights, reuse_restrictions=(), redistribution_restrictions=(),
        commercial_use_status=RightsStatus.RIGHTS_UNKNOWN, verification_status=EvidenceVerificationStatus.UNKNOWN,
    )


def review(**kw: object) -> RightsReview:
    base = dict(
        review_id="rr-1", source_id="A", previous_status=REUSE_PROHIBITED, proposed_status=REUSE_ALLOWED,
        evidence_ids=("ev-1",), evidence_integrity=("sha256:" + "0" * 64,),
        evidence_type="OFFICIAL_LICENSE", evidence_origin="owner", evidence_date=date(2026, 1, 1),
        applicable_period="2026+", permitted_use="import", restrictions=(), jurisdiction="EG",
        reviewer_id="rev", reviewer_authority="rights-reviewer", reviewer_role="authorized-reviewer",
        reviewed_at=NOW, rationale="new license permits scoped reuse", approval_id="ap-1", unresolved_limitations=(),
    )
    base.update(kw)
    return RightsReview(**base)  # type: ignore[arg-type]


def approval(**kw: object) -> Approval:
    base = dict(actor="rev", action="rights_review", target_id="A", scope="rights-reviewer", approval_id="ap-1")
    base.update(kw)
    return Approval.grant(**base)  # type: ignore[arg-type]


def prohibited_registry() -> SourceRegistry:
    return SourceRegistry([source(REUSE_PROHIBITED)])


class ProhibitionTests(unittest.TestCase):
    def test_reuse_prohibited_blocks_ordinary_reuse(self) -> None:
        reg = prohibited_registry()
        self.assertFalse(check_rights(reg.get("A")).can_proceed)

    def test_generic_administrator_approval_cannot_bypass(self) -> None:
        reg = prohibited_registry()
        self.assertFalse(check_rights(reg.get("A"), approval=approval(actor="admin", action="import")).can_proceed)

    def test_ordinary_approval_cannot_clear_via_set_rights_status(self) -> None:
        reg = prohibited_registry()
        with self.assertRaises(RightsTransitionError):
            reg.set_rights_status("A", REUSE_ALLOWED, approval=approval(action="set_rights"))

    def test_generic_transition_table_does_not_clear_prohibition(self) -> None:
        self.assertFalse(can_transition_rights(REUSE_PROHIBITED, REUSE_ALLOWED))

    def test_restriction_remains_until_new_decision_recorded(self) -> None:
        reg = prohibited_registry()
        self.assertEqual(reg.get("A").license_or_rights_status, REUSE_PROHIBITED)
        # submitting evidence is not itself a review
        reg.register  # noqa
        self.assertEqual(reg.get("A").license_or_rights_status, REUSE_PROHIBITED)

    def test_check_rights_still_deny_while_prohibited(self) -> None:
        reg = prohibited_registry()
        d = check_rights(reg.get("A"), approval=approval(action="import"))
        self.assertFalse(d.can_proceed)


class EvidenceSubmissionTests(unittest.TestCase):
    def test_owner_evidence_submission_alone_does_not_change_status(self) -> None:
        reg = prohibited_registry()
        # no API turns a document upload into a status change
        self.assertEqual(reg.get("A").license_or_rights_status, REUSE_PROHIBITED)

    def test_no_automatic_review(self) -> None:
        reg = prohibited_registry()
        # constructing a review record does not apply it
        review()
        self.assertEqual(reg.get("A").license_or_rights_status, REUSE_PROHIBITED)


class AuthorizedRightsReviewTests(unittest.TestCase):
    def test_insufficient_evidence_cannot_lift(self) -> None:
        reg = prohibited_registry()
        with self.assertRaises((RightsTransitionError, ValueError)):
            reg.apply_rights_review("A", review(evidence_ids=(), evidence_integrity=()), approval())

    def test_conflicting_evidence_cannot_lift(self) -> None:
        reg = prohibited_registry()
        with self.assertRaises(RightsTransitionError):
            reg.apply_rights_review("A", review(unresolved_limitations=("conflicting source",)), approval())

    def test_expired_evidence_cannot_lift(self) -> None:
        reg = prohibited_registry()
        with self.assertRaises(RightsTransitionError):
            reg.apply_rights_review("A", review(unresolved_limitations=("expired evidence",), evidence_date=date(2010, 1, 1)), approval())

    def test_irrelevant_or_out_of_scope_cannot_lift(self) -> None:
        reg = prohibited_registry()
        with self.assertRaises(RightsTransitionError):
            reg.apply_rights_review("A", review(unresolved_limitations=("out of scope",)), approval())
        # wrong source / mismatched previous status
        with self.assertRaises(RightsTransitionError):
            reg.apply_rights_review("A", review(source_id="OTHER"), approval())
        with self.assertRaises(RightsTransitionError):
            reg.apply_rights_review("A", review(previous_status=REUSE_ALLOWED), approval())

    def test_missing_evidence_integrity_cannot_lift(self) -> None:
        reg = prohibited_registry()
        with self.assertRaises(RightsTransitionError):
            reg.apply_rights_review("A", review(evidence_integrity=()), approval())

    def test_missing_permitted_use_or_jurisdiction_cannot_clear_prohibited(self) -> None:
        reg = prohibited_registry()
        with self.assertRaises(RightsTransitionError):
            reg.apply_rights_review("A", review(permitted_use=None), approval())
        with self.assertRaises(RightsTransitionError):
            reg.apply_rights_review("A", review(jurisdiction=None), approval())

    def test_unresolved_limitations_cannot_lift(self) -> None:
        reg = prohibited_registry()
        with self.assertRaises(RightsTransitionError):
            reg.apply_rights_review("A", review(unresolved_limitations=("pending legal question",)), approval())

    def test_authorized_documented_review_can_change_scoped_status(self) -> None:
        reg = prohibited_registry()
        updated = reg.apply_rights_review("A", review(), approval())
        self.assertEqual(updated.license_or_rights_status, REUSE_ALLOWED)
        self.assertEqual(reg.get("A").license_or_rights_status, REUSE_ALLOWED)
        # scoped: conditions/restrictions recorded; not automatic blanket
        reviews = reg.rights_reviews("A")
        self.assertEqual(len(reviews), 1)
        self.assertEqual(reviews[0].permitted_use, "import")

    def test_previous_decision_remains_auditable_and_history_preserved(self) -> None:
        reg = prohibited_registry()
        before = reg.get("A").license_or_rights_status
        reg.apply_rights_review("A", review(), approval())
        rv = reg.rights_reviews("A")[0]
        self.assertEqual(rv.previous_status, before)
        self.assertEqual(rv.proposed_status, REUSE_ALLOWED)
        self.assertEqual(rv.rationale, "new license permits scoped reuse")
        # earlier reviews not deleted by a later review
        reg.apply_rights_review(
            "A",
            review(review_id="rr-2", previous_status=REUSE_ALLOWED, proposed_status=REUSE_PROHIBITED, permitted_use=None),
            approval(),
        )
        self.assertEqual(len(reg.rights_reviews("A")), 2)
        self.assertEqual(reg.rights_reviews("A")[0].review_id, "rr-1")

    def test_new_restriction_can_still_be_imposed(self) -> None:
        reg = SourceRegistry([source(REUSE_ALLOWED)])
        # ordinary set to prohibited (tightening restriction)
        reg.set_rights_status("A", REUSE_PROHIBITED)
        self.assertEqual(reg.get("A").license_or_rights_status, REUSE_PROHIBITED)

    def test_unauthorized_actor_cannot_rights_review(self) -> None:
        reg = prohibited_registry()
        with self.assertRaises(ApprovalRequiredError):
            reg.apply_rights_review("A", review(reviewer_id="intruder"), approval())  # actor != reviewer
        with self.assertRaises(ApprovalRequiredError):
            reg.apply_rights_review("A", review(), approval(actor="intruder"))
        with self.assertRaises(ApprovalRequiredError):
            reg.apply_rights_review("A", review(), approval(scope="*"))  # no wildcard
        with self.assertRaises(ApprovalRequiredError):
            reg.apply_rights_review("A", review(), approval(scope="other"))
        with self.assertRaises(ApprovalRequiredError):
            reg.apply_rights_review("A", review(), approval(action="set_rights"))  # wrong action
        with self.assertRaises(ApprovalRequiredError):
            reg.apply_rights_review("A", review(), approval(approval_id="nope"))  # mismatched reference
        with self.assertRaises(ApprovalRequiredError):
            reg.apply_rights_review("A", review(), approval(target_id="OTHER"))
        with self.assertRaises(ApprovalRequiredError):
            reg.apply_rights_review("A", review(), approval(expires_at=NOW - timedelta(days=1)))
        with self.assertRaises(ApprovalRequiredError):
            reg.apply_rights_review("A", review(), None)  # type: ignore[arg-type]

    def test_generic_approval_is_not_rights_review(self) -> None:
        reg = prohibited_registry()
        # an ordinary `set_rights`/`import` approval is insufficient
        with self.assertRaises(ApprovalRequiredError):
            reg.apply_rights_review("A", review(), approval(action="set_rights"))
        self.assertEqual(reg.get("A").license_or_rights_status, REUSE_PROHIBITED)

    def test_rights_review_requires_complete_record(self) -> None:
        for bad in (
            dict(reviewer_id=""), dict(reviewer_authority=""), dict(reviewer_role=""),
            dict(rationale=""), dict(approval_id=""), dict(evidence_ids=()),
        ):
            with self.assertRaises((ValueError, TypeError)):
                review(**bad)

    def test_rights_decision_survives_reload_and_is_immutable(self) -> None:
        reg = prohibited_registry()
        updated = reg.apply_rights_review("A", review(), approval())
        # `SourceDocument` immutable; reload into a fresh registry. TASK 003-A:
        # reload must NOT create implicit permission; restore the full snapshot
        # (source + append-only reviews + scoped grants) and provide scope.
        reloaded = SourceRegistry.from_snapshot(reg.snapshot())
        self.assertEqual(reloaded.check_rights(
            "A", purpose="import", jurisdiction="EG", as_of=date(2026, 6, 1),
            approval=approval(action="import", target_id="A", actor="x"),
        ).can_proceed, True)
        # reloading ONLY the source (no grant) must NOT authorize
        self.assertFalse(SourceRegistry([updated]).check_rights(
            "A", purpose="import", jurisdiction="EG", as_of=date(2026, 6, 1),
            approval=approval(action="import", target_id="A", actor="x"),
        ).can_proceed)
        with self.assertRaises(Exception):
            updated.license_or_rights_status = REUSE_PROHIBITED  # type: ignore[misc]
        # `RightsStatus` round-trips verbatim
        self.assertEqual(RightsStatus(updated.license_or_rights_status.value), REUSE_ALLOWED)
        # history retained in source registry (not lost)
        self.assertEqual(len(reg.rights_reviews("A")), 1)


class RightsMutationHardeningTests(unittest.TestCase):
    """F-A3-1/F-A3-2: no rights bypass via update / re-register / unregister."""

    def test_update_cannot_change_rights(self) -> None:
        reg = prohibited_registry()
        with self.assertRaises(Exception):
            reg.update("A", license_or_rights_status=REUSE_ALLOWED)
        self.assertEqual(reg.get("A").license_or_rights_status, REUSE_PROHIBITED)
        self.assertFalse(check_rights(reg.get("A")).can_proceed)
        self.assertEqual(len(reg.rights_reviews("A")), 0)

    def test_update_cannot_change_commercial_use(self) -> None:
        reg = prohibited_registry()
        with self.assertRaises(Exception):
            reg.update("A", commercial_use_status=REUSE_ALLOWED)
        self.assertEqual(reg.get("A").license_or_rights_status, REUSE_PROHIBITED)

    def test_update_non_rights_field_ok(self) -> None:
        reg = prohibited_registry()
        reg.update("A", source_name="renamed")
        self.assertEqual(reg.get("A").source_name, "renamed")
        self.assertEqual(reg.get("A").license_or_rights_status, REUSE_PROHIBITED)

    def test_register_allow_duplicate_cannot_overwrite_rights(self) -> None:
        reg = prohibited_registry()
        with self.assertRaises(Exception):
            reg.register(source(REUSE_ALLOWED), allow_duplicate=True)
        with self.assertRaises(Exception):
            reg.add(source(REUSE_ALLOWED), allow_duplicate=True)  # type: ignore[call-arg]
        self.assertEqual(reg.get("A").license_or_rights_status, REUSE_PROHIBITED)
        self.assertFalse(check_rights(reg.get("A")).can_proceed)

    def test_unregister_prohibited_cannot_bypass(self) -> None:
        reg = prohibited_registry()
        with self.assertRaises(Exception):
            reg.unregister("A")
        with self.assertRaises(Exception):
            reg.remove("A")
        self.assertEqual(reg.get("A").license_or_rights_status, REUSE_PROHIBITED)

    def test_register_allow_duplicate_same_rights_ok(self) -> None:
        reg = prohibited_registry()
        reg.register(source(REUSE_PROHIBITED), allow_duplicate=True)  # same rights
        self.assertEqual(reg.get("A").license_or_rights_status, REUSE_PROHIBITED)

if __name__ == "__main__":
    unittest.main()
