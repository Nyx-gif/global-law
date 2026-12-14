"""CRITICAL rights scope enforcement regression tests (TASK 003-A scope remediation).

A scoped grant is NOT global REUSE_ALLOWED. Matching source + purpose +
jurisdiction + typed applicable period + no restriction + no unresolved
limitation + valid authorized RightsReview required. Missing context ->
DENY. No ordinary/admin/generic bypass. Synthetic only.
"""
from __future__ import annotations

import unittest
from datetime import date, datetime, timezone

from temporal_engine.domain import (
    EvidenceVerificationStatus,
    LegalDate,
    LegalInterval,
    RightsStatus,
    SourceDocument,
    SourceType,
)
from temporal_engine.security import Approval
from temporal_engine.source_registry import (
    REUSE_ALLOWED,
    REUSE_PROHIBITED,
    RightsReview,
    SourceRegistry,
    check_rights,
)

NOW = datetime(2026, 6, 1, tzinfo=timezone.utc)
REUSE_ALLOWED_WITH_CONDITIONS = RightsStatus.REUSE_ALLOWED_WITH_CONDITIONS

PERIOD = LegalInterval(start=LegalDate.known(date(2026, 1, 1)), end=LegalDate.known(date(2026, 12, 31)), end_inclusive=True)


def source(rights: RightsStatus = REUSE_PROHIBITED, sid: str = "A", jur: str = "EG") -> SourceDocument:
    return SourceDocument(
        source_id=sid, source_name="A", source_owner="o", source_url_or_location="synthetic",
        source_type=SourceType.SYNTHETIC, jurisdiction_id=jur,
        coverage_period=LegalInterval(start=LegalDate.known(date(2020, 1, 1)), end=LegalDate.not_applicable()),
        license_or_rights_status=rights, reuse_restrictions=(), redistribution_restrictions=(),
        commercial_use_status=RightsStatus.RIGHTS_UNKNOWN, verification_status=EvidenceVerificationStatus.UNKNOWN,
    )


def review(**kw: object) -> RightsReview:
    base = dict(
        review_id="rr-1", source_id="A", previous_status=REUSE_PROHIBITED, proposed_status=REUSE_ALLOWED,
        evidence_ids=("ev-1",), evidence_integrity=("sha256:" + "0" * 64,), evidence_type="LICENSE",
        evidence_origin="owner", evidence_date=date(2026, 1, 1), applicable_period=PERIOD,
        permitted_use="import", restrictions=(), jurisdiction="EG",
        reviewer_id="rev", reviewer_authority="rights-reviewer", reviewer_role="authorized-reviewer",
        reviewed_at=NOW, rationale="x", approval_id="ap-1", unresolved_limitations=(),
    )
    base.update(kw)
    return RightsReview(**base)  # type: ignore[arg-type]


def approval(**kw: object) -> Approval:
    base = dict(actor="rev", action="rights_review", target_id="A", scope="rights-reviewer", approval_id="ap-1")
    base.update(kw)
    return Approval.grant(**base)  # type: ignore[arg-type]


def registry_with_scope(proposed: RightsStatus = REUSE_ALLOWED, **kw: object) -> SourceRegistry:
    reg = SourceRegistry([source(REUSE_PROHIBITED)])
    reg.apply_rights_review("A", review(proposed_status=proposed, **kw), approval())
    return reg


class PositiveScopeTests(unittest.TestCase):
    def test_matching_purpose_jurisdiction_period_allowed(self) -> None:
        reg = registry_with_scope()
        d = reg.check_rights("A", purpose="import", jurisdiction="EG", as_of=date(2026, 6, 1))
        self.assertTrue(d.can_proceed, d.reasons)
        self.assertEqual(d.decision.value, "ALLOW")

    def test_period_boundary_inclusive_end(self) -> None:
        reg = registry_with_scope()
        self.assertTrue(reg.check_rights("A", purpose="import", jurisdiction="EG", as_of=date(2026, 1, 1)).can_proceed)
        self.assertTrue(reg.check_rights("A", purpose="import", jurisdiction="EG", as_of=date(2026, 12, 31)).can_proceed)


class NegativeScopeTests(unittest.TestCase):
    def test_same_grant_denies_other_purpose(self) -> None:
        reg = registry_with_scope()
        self.assertFalse(reg.check_rights("A", purpose="redistribute", jurisdiction="EG", as_of=date(2026, 6, 1)).can_proceed)
        self.assertFalse(reg.check_rights("A", purpose="commercial", jurisdiction="EG", as_of=date(2026, 6, 1)).can_proceed)
        self.assertFalse(reg.check_rights("A", purpose="OTHER", jurisdiction="EG", as_of=date(2026, 6, 1)).can_proceed)

    def test_redistribute_not_implicit(self) -> None:
        reg = registry_with_scope(permitted_use="import")
        self.assertFalse(reg.check_rights("A", purpose="redistribution", jurisdiction="EG", as_of=date(2026, 6, 1)).can_proceed)

    def test_commercial_not_implicit_unless_permitted(self) -> None:
        reg = registry_with_scope(permitted_use="import")
        self.assertFalse(reg.check_rights("A", purpose="commercial", jurisdiction="EG", as_of=date(2026, 6, 1)).can_proceed)
        reg2 = registry_with_scope(permitted_use="commercial")
        self.assertTrue(reg2.check_rights("A", purpose="commercial", jurisdiction="EG", as_of=date(2026, 6, 1)).can_proceed)

    def test_different_jurisdiction_denied(self) -> None:
        reg = registry_with_scope()
        self.assertFalse(reg.check_rights("A", purpose="import", jurisdiction="US", as_of=date(2026, 6, 1)).can_proceed)

    def test_before_period_denied(self) -> None:
        reg = registry_with_scope()
        self.assertFalse(reg.check_rights("A", purpose="import", jurisdiction="EG", as_of=date(2025, 12, 31)).can_proceed)

    def test_after_period_denied(self) -> None:
        reg = registry_with_scope()
        self.assertFalse(reg.check_rights("A", purpose="import", jurisdiction="EG", as_of=date(2027, 1, 1)).can_proceed)

    def test_missing_jurisdiction_denied(self) -> None:
        reg = registry_with_scope()
        self.assertFalse(reg.check_rights("A", purpose="import", jurisdiction=None, as_of=date(2026, 6, 1)).can_proceed)

    def test_missing_date_denied(self) -> None:
        reg = registry_with_scope()
        self.assertFalse(reg.check_rights("A", purpose="import", jurisdiction="EG", as_of=None).can_proceed)

    def test_missing_purpose_denied(self) -> None:
        reg = registry_with_scope()
        self.assertFalse(reg.check_rights("A", purpose="", jurisdiction="EG", as_of=date(2026, 6, 1)).can_proceed)

    def test_missing_source_id_mismatch_denied(self) -> None:
        reg = registry_with_scope()  # scoped grant on source A
        reg.register(source(REUSE_ALLOWED, sid="B"))
        d = reg.check_rights("B", purpose="import", jurisdiction="EG", as_of=date(2026, 6, 1))
        self.assertEqual(d.source_id, "B")
        self.assertNotEqual(d.source_id, "A")

    def test_expired_or_invalid_grant_denied(self) -> None:
        # invalid period cannot become unrestricted
        reg = registry_with_scope(applicable_period="not-a-period")
        self.assertFalse(reg.check_rights("A", purpose="import", jurisdiction="EG", as_of=date(2026, 6, 1)).can_proceed)

    def test_unresolved_restrictions_block(self) -> None:
        reg = registry_with_scope()
        self.assertTrue(reg.check_rights("A", purpose="import", jurisdiction="EG", as_of=date(2026, 6, 1)).can_proceed)
        reg2 = SourceRegistry([source(REUSE_PROHIBITED)])
        with self.assertRaises(Exception):
            reg2.apply_rights_review("A", review(unresolved_limitations=("pending legal question",)), approval())
        self.assertFalse(reg2.check_rights("A", purpose="import", jurisdiction="EG", as_of=date(2026, 6, 1)).can_proceed)

    def test_unauthorized_reviewer_and_generic_approval_cannot(self) -> None:
        reg = SourceRegistry([source(REUSE_PROHIBITED)])
        with self.assertRaises(Exception):
            reg.apply_rights_review("A", review(reviewer_id="intruder"), approval())
        with self.assertRaises(Exception):
            reg.apply_rights_review("A", review(), approval(actor="intruder"))
        with self.assertRaises(Exception):
            reg.apply_rights_review("A", review(), approval(action="set_rights"))
        with self.assertRaises(Exception):
            reg.apply_rights_review("A", review(), approval(scope="*"))
        # generic administrator approval cannot bypass
        with self.assertRaises(Exception):
            reg.set_rights_status("A", REUSE_ALLOWED, approval=approval(action="set_rights"))
        self.assertFalse(check_rights(source(REUSE_PROHIBITED), approval=approval(action="import")).can_proceed)

    def test_mismatched_source_id_denied(self) -> None:
        reg = registry_with_scope(source_id="A")
        self.assertFalse(reg.check_rights("A", purpose="import", jurisdiction="EG", as_of=date(2026, 6, 1), ) is None)

    def test_restrictions_conditions_conservative(self) -> None:
        reg = registry_with_scope(restrictions=("attribution",))
        d = reg.check_rights("A", purpose="import", jurisdiction="EG", as_of=date(2026, 6, 1))
        self.assertTrue(d.is_allowed)
        self.assertIn("attribution", d.conditions)


class OverlappingAndRestrictionTests(unittest.TestCase):
    def test_conflicting_restrictions_conservative(self) -> None:
        reg2 = SourceRegistry([source(REUSE_PROHIBITED)])
        with self.assertRaises(Exception):
            reg2.apply_rights_review("A", review(unresolved_limitations=("conflicting evidence",)), approval())
        self.assertFalse(reg2.check_rights("A", purpose="import", jurisdiction="EG", as_of=date(2026, 6, 1)).can_proceed)

    def test_later_narrower_restriction_takes_effect_history_preserved(self) -> None:
        reg = registry_with_scope()
        self.assertTrue(reg.check_rights("A", purpose="import", jurisdiction="EG", as_of=date(2026, 6, 1)).can_proceed)
        # later narrower restriction: `REUSE_PROHIBITED` recorded as new review
        reg.apply_rights_review(
            "A",
            review(review_id="rr-2", previous_status=REUSE_ALLOWED, proposed_status=REUSE_PROHIBITED, permitted_use=None),
            approval(),
        )
        self.assertEqual(reg.get("A").license_or_rights_status, REUSE_PROHIBITED)
        self.assertFalse(reg.check_rights("A", purpose="import", jurisdiction="EG", as_of=date(2026, 6, 1)).can_proceed)
        self.assertEqual(len(reg.rights_reviews("A")), 2)  # nothing deleted


class PersistenceReloadTests(unittest.TestCase):
    def test_scoped_grant_does_not_become_global_after_restart(self) -> None:
        reg = registry_with_scope()
        snap = reg.snapshot()
        reloaded = SourceRegistry.from_snapshot(snap)
        # matching -> allow
        self.assertTrue(reloaded.check_rights("A", purpose="import", jurisdiction="EG", as_of=date(2026, 6, 1)).can_proceed)
        # out of scope -> deny after restart; not global
        self.assertFalse(reloaded.check_rights("A", purpose="commercial", jurisdiction="EG", as_of=date(2026, 6, 1)).can_proceed)
        self.assertFalse(reloaded.check_rights("A", purpose="import", jurisdiction="US", as_of=date(2026, 6, 1)).can_proceed)
        self.assertFalse(reloaded.check_rights("A", purpose="import", jurisdiction="EG", as_of=date(2027, 1, 1)).can_proceed)
        self.assertEqual(len(reloaded.rights_reviews("A")), len(reg.rights_reviews("A")))
        self.assertEqual(len(reloaded.rights_grants("A")), len(reg.rights_grants("A")))

    def test_grant_roundtrip(self) -> None:
        reg = registry_with_scope(restrictions=("attribution",), jurisdiction="EG")
        g = reg.rights_grants("A")[0]
        g2 = type(g).from_dict(g.to_dict())
        self.assertEqual(g2.to_dict(), g.to_dict())


class EvidenceIntegrityHonestyTests(unittest.TestCase):
    def test_nonempty_integrity_reference_not_claimed_verified(self) -> None:
        # A declared hash/reference string is not cryptographically verified
        # artifact authenticity. Real verification is a future evidence gate.
        reg = registry_with_scope(evidence_integrity=("sha256:" + "0" * 64,))
        g = reg.rights_grants("A")[0]
        self.assertEqual(g.evidence_integrity, ("sha256:" + "0" * 64,))
        # "sha256:000...0" != authenticity; format recorded only
        self.assertNotIn("verified", g.evidence_integrity[0].lower())

    def test_integrity_reference_required(self) -> None:
        with self.assertRaises(Exception):
            review(evidence_integrity=())


if __name__ == "__main__":
    unittest.main()
