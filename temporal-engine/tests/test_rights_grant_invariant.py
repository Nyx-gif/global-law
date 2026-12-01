"""TASK 003-A CRITICAL invariant regression tests. SYNTHETIC_NOT_REAL_EGYPTIAN_LAW.

**A rights status alone must NEVER authorize reuse.** Every ALLOW /
ALLOW_WITH_CONDITIONS is backed by an explicit, valid, matching, authorized
`RightsGrant`. No valid grant -> DENY. Applies to direct registration, legacy
snapshot, admin, generic approval, external registry, direct `check_rights`,
restored snapshot, historical allowed. `REUSE_ALLOWED` / `REUSE_ALLOWED_WITH_
CONDITIONS` no grant -> DENY; `REUSE_PROHIBITED` -> DENY; `OWNER_APPROVAL_
REQUIRED` -> DENY until authorized review; `set_rights_status` to allowed
rejected or routed through `apply_rights_review`; generic `Approval` !=
`RightsGrant`; append-only history. Nothing here asserts legal correctness.
"""
from __future__ import annotations

import unittest
from dataclasses import replace
from datetime import date, datetime, timedelta, timezone

from temporal_engine.api import ApiService, AuthContext, AuthorizationExtension
from temporal_engine.domain import (
    EvidenceVerificationStatus, LegalDate, LegalInterval, RightsStatus, SourceDocument, SourceType,
)
from temporal_engine.ingestion import IngestionService, ImportStatus
from temporal_engine.query import TemporalQueryEngine
from temporal_engine.security import Approval, ApprovalRequiredError
from temporal_engine.source_registry import (
    REUSE_ALLOWED, REUSE_ALLOWED_WITH_CONDITIONS, REUSE_PROHIBITED, OWNER_APPROVAL_REQUIRED, RIGHTS_UNKNOWN,
    RightsGateDecision, RightsGrant, RightsReview, RightsTransitionError, SourceRegistry, check_rights, synthetic_source,
)

SYNTHETIC = "SYNTHETIC_NOT_REAL_EGYPTIAN_LAW"
NOW = datetime(2026, 6, 1, tzinfo=timezone.utc)
PERIOD = LegalInterval(start=LegalDate.known(date(2026, 1, 1)), end=LegalDate.known(date(2026, 12, 31)), end_inclusive=True)
JUR = "SYNTHETIC_JURISDICTION"
PURPOSE = "import"


def src(rights=REUSE_ALLOWED, sid="A", jur=JUR) -> SourceDocument:
    return SourceDocument(
        source_id=sid, source_name="SYNTHETIC_NOT_REAL_EGYPTIAN_LAW A", source_owner="o",
        source_url_or_location="synthetic", source_type=SourceType.SYNTHETIC, jurisdiction_id=jur,
        coverage_period=LegalInterval(start=LegalDate.known(date(2020, 1, 1)), end=LegalDate.not_applicable()),
        license_or_rights_status=rights, reuse_restrictions=(), redistribution_restrictions=(),
        commercial_use_status=RightsStatus.RIGHTS_UNKNOWN, verification_status=EvidenceVerificationStatus.UNKNOWN,
    )


def review(**kw) -> RightsReview:
    base = dict(
        review_id="rr-1", source_id="A", previous_status=REUSE_ALLOWED, proposed_status=REUSE_ALLOWED,
        evidence_ids=("ev-1",), evidence_integrity=("sha256:" + "0" * 64,), evidence_type="LICENSE",
        evidence_origin="SYNTHETIC_TEST_OWNER", evidence_date=date(2026, 1, 1), applicable_period=PERIOD,
        permitted_use=PURPOSE, restrictions=(), jurisdiction=JUR, reviewer_id="rev",
        reviewer_authority="rights-reviewer", reviewer_role="authorized-reviewer", reviewed_at=NOW,
        rationale="synthetic scoped grant", approval_id="ap-1", unresolved_limitations=(),
    )
    base.update(kw)
    return RightsReview(**base)  # type: ignore[arg-type]


def approval(**kw) -> Approval:
    base = dict(actor="rev", action="rights_review", target_id="A", scope="rights-reviewer", approval_id="ap-1")
    base.update(kw)
    return Approval.grant(**base)  # type: ignore[arg-type]


def granted(rights=REUSE_ALLOWED, sid="A", **rev_kw) -> SourceRegistry:
    """Registry with source + synthetic authorized review + scoped grant."""
    reg = SourceRegistry([src(rights, sid=sid)])
    cur = reg.get(sid).license_or_rights_status
    rev_kw.pop("source_id", None)
    reg.apply_rights_review(
        sid, review(source_id=sid, previous_status=cur, review_id=f"rr-{sid}", **rev_kw), approval(target_id=sid),
    )
    return reg


def grant_obj(**kw) -> RightsGrant:
    base = dict(
        source_id="A", review_id="rr-1", permitted_use=PURPOSE, jurisdiction=JUR, applicable_period=PERIOD,
        proposed_status=REUSE_ALLOWED, evidence_ids=("ev-1",), evidence_integrity=("sha256:" + "0" * 64,),
        reviewer_id="rev", reviewer_authority="rights-reviewer", reviewer_role="authorized-reviewer",
        approval_id="ap-1", active_period=LegalInterval(start=LegalDate.known(date(2026, 1, 1)), end=LegalDate.not_applicable()),
        revoked=False, granted_at=NOW,
    )
    base.update(kw)
    return RightsGrant(**base)  # type: ignore[arg-type]


def matching_review_for(g: RightsGrant) -> RightsReview:
    return review(
        review_id=g.review_id, source_id=g.source_id, previous_status=g.proposed_status, proposed_status=g.proposed_status,
        permitted_use=g.permitted_use, jurisdiction=g.jurisdiction, applicable_period=g.applicable_period,
        evidence_ids=tuple(g.evidence_ids), evidence_integrity=tuple(g.evidence_integrity),
        reviewer_id=g.reviewer_id, reviewer_authority=g.reviewer_authority, reviewer_role=g.reviewer_role,
        approval_id=g.approval_id, restrictions=tuple(g.restrictions), unresolved_limitations=tuple(g.unresolved_limitations),
    )


def scope(**kw):
    base = dict(purpose=PURPOSE, jurisdiction=JUR, as_of=date(2026, 6, 1), now=datetime.now(timezone.utc))
    base.update(kw)
    return base


class StatusAloneNeverAuthorizes(unittest.TestCase):
    def test_direct_registration_reuse_allowed_no_grant_deny(self) -> None:
        reg = SourceRegistry([src(REUSE_ALLOWED)])
        self.assertFalse(reg.check_rights("A", **scope()).can_proceed)
        self.assertEqual(reg.check_rights("A", **scope()).decision, RightsGateDecision.DENY)
        self.assertEqual(reg.get("A").license_or_rights_status, REUSE_ALLOWED)  # record preserved

    def test_direct_registration_reuse_allowed_with_conditions_no_grant_deny(self) -> None:
        reg = SourceRegistry([src(REUSE_ALLOWED_WITH_CONDITIONS)])
        self.assertFalse(reg.check_rights("A", **scope()).can_proceed)

    def test_direct_check_rights_without_grant_deny(self) -> None:
        self.assertFalse(check_rights(src(REUSE_ALLOWED), **scope()).can_proceed)
        self.assertFalse(check_rights(src(REUSE_ALLOWED_WITH_CONDITIONS), **scope()).can_proceed)
        # generic approval is not a substitute
        self.assertFalse(check_rights(src(REUSE_ALLOWED), approval=approval(action="import", target_id="A"), **scope()).can_proceed)

    def test_reuse_prohibited_deny(self) -> None:
        reg = SourceRegistry([src(REUSE_PROHIBITED)])
        self.assertFalse(reg.check_rights("A", **scope()).can_proceed)
        self.assertFalse(reg.check_rights("A", approval=approval(action="import", target_id="A"), **scope()).can_proceed)

    def test_owner_approval_required_deny_until_authorized_review(self) -> None:
        reg = SourceRegistry([src(OWNER_APPROVAL_REQUIRED)])
        self.assertFalse(reg.check_rights("A", **scope()).can_proceed)
        self.assertFalse(reg.check_rights("A", approval=approval(action="import", target_id="A"), **scope()).can_proceed)
        # historical allowed status on source w/o grant -> deny
        legacy = src(REUSE_ALLOWED)
        self.assertFalse(check_rights(legacy, **scope()).can_proceed)

    def test_rights_unknown_and_under_review_deny(self) -> None:
        self.assertFalse(check_rights(src(RIGHTS_UNKNOWN), **scope()).can_proceed)
        self.assertFalse(check_rights(src(RightsStatus.RIGHTS_UNDER_REVIEW), **scope()).can_proceed)


class SetRightsStatusRejected(unittest.TestCase):
    def test_set_rights_status_to_allowed_rejected(self) -> None:
        reg = SourceRegistry([src(RIGHTS_UNKNOWN)])
        with self.assertRaises(ApprovalRequiredError):
            reg.set_rights_status("A", REUSE_ALLOWED)
        with self.assertRaises(RightsTransitionError):
            reg.set_rights_status("A", REUSE_ALLOWED, approval=approval(action="set_rights", target_id="A"))
        self.assertEqual(reg.get("A").license_or_rights_status, RIGHTS_UNKNOWN)
        self.assertFalse(reg.check_rights("A", **scope()).can_proceed)
        self.assertEqual(len(reg.rights_reviews("A")), 0)

    def test_set_rights_status_to_allowed_with_conditions_rejected(self) -> None:
        reg = SourceRegistry([src(RIGHTS_UNKNOWN)])
        with self.assertRaises(Exception):
            reg.set_rights_status("A", REUSE_ALLOWED_WITH_CONDITIONS, approval=approval(action="set_rights", target_id="A"))
        self.assertNotEqual(reg.get("A").license_or_rights_status, REUSE_ALLOWED_WITH_CONDITIONS)

    def test_administrator_approval_without_rights_review_rejected(self) -> None:
        reg = SourceRegistry([src(RIGHTS_UNKNOWN)])
        admin = Approval.grant(actor="admin", action="set_rights", target_id="A", scope="*")
        with self.assertRaises(Exception):
            reg.set_rights_status("A", REUSE_ALLOWED, approval=admin)
        self.assertEqual(len(reg.rights_grants("A")), 0)
        self.assertFalse(reg.check_rights("A", **scope()).can_proceed)

    def test_set_rights_status_reuse_prohibited_still_deny(self) -> None:
        reg = SourceRegistry([src(REUSE_PROHIBITED)])
        with self.assertRaises(RightsTransitionError):
            reg.set_rights_status("A", REUSE_ALLOWED, approval=approval(action="set_rights", target_id="A"))
        self.assertEqual(reg.get("A").license_or_rights_status, REUSE_PROHIBITED)


class RightsGrantMatching(unittest.TestCase):
    def _reg_with_manual_grant(self, grant: RightsGrant, rev: RightsReview | None = None) -> SourceRegistry:
        # build registry then inject grant+review directly (synthetic; no real auth)
        reg = granted()
        reg._rights_grants["A"] = [grant]  # type: ignore[attr-defined]
        reg._rights_reviews["A"] = [rev or matching_review_for(grant)]  # type: ignore[attr-defined]
        return reg

    def test_valid_matching_grant_allows_positive_control(self) -> None:
        reg = granted()
        self.assertTrue(reg.check_rights("A", **scope()).can_proceed, reg.check_rights("A", **scope()).reasons)

    def test_missing_purpose_denied(self) -> None:
        reg = granted()
        self.assertFalse(reg.check_rights("A", purpose="", jurisdiction=JUR, as_of=date(2026, 6, 1), now=NOW).can_proceed)

    def test_out_of_scope_purpose_denied(self) -> None:
        reg = granted(permitted_use="import")
        self.assertFalse(reg.check_rights("A", purpose="commercial", jurisdiction=JUR, as_of=date(2026, 6, 1), now=NOW).can_proceed)
        self.assertFalse(reg.check_rights("A", purpose="redistribution", jurisdiction=JUR, as_of=date(2026, 6, 1), now=NOW).can_proceed)

    def test_missing_jurisdiction_denied(self) -> None:
        reg = granted()
        self.assertFalse(reg.check_rights("A", purpose=PURPOSE, jurisdiction=None, as_of=date(2026, 6, 1), now=NOW).can_proceed)

    def test_out_of_scope_jurisdiction_denied(self) -> None:
        reg = granted(jurisdiction="EG")
        self.assertFalse(reg.check_rights("A", purpose=PURPOSE, jurisdiction="US", as_of=date(2026, 6, 1), now=NOW).can_proceed)

    def test_missing_legal_interval_denied(self) -> None:
        reg = granted(applicable_period=None)
        self.assertFalse(reg.check_rights("A", **scope()).can_proceed)
        # as_of missing cannot match
        reg2 = granted()
        self.assertFalse(reg2.check_rights("A", purpose=PURPOSE, jurisdiction=JUR, as_of=None, now=NOW).can_proceed)

    def test_missing_as_of_denied(self) -> None:
        reg = granted()
        self.assertFalse(reg.check_rights("A", purpose=PURPOSE, jurisdiction=JUR, as_of=None, now=NOW).can_proceed)

    def test_expired_grant_denied(self) -> None:
        reg = granted(applicable_period="2025+", **{})  # legal interval ok; but grant active period expired below
        # granted() applies review; now ask far future beyond active period? active end not_applicable...
        # use manual grant with bounded active_period in the past
        g = grant_obj(active_period=LegalInterval(start=LegalDate.known(date(2020, 1, 1)), end=LegalDate.known(date(2021, 1, 1))))
        reg = self._reg_with_manual_grant(g)
        self.assertFalse(reg.check_rights("A", **scope()).can_proceed)
        # also legal interval expired (as_of after applicable_period)
        reg2 = granted(applicable_period=PERIOD)
        self.assertFalse(reg2.check_rights("A", purpose=PURPOSE, jurisdiction=JUR, as_of=date(2027, 1, 1), now=NOW).can_proceed)

    def test_future_grant_denied(self) -> None:
        g = grant_obj(active_period=LegalInterval(start=LegalDate.known(date(2030, 1, 1)), end=LegalDate.not_applicable()))
        reg = self._reg_with_manual_grant(g)
        self.assertFalse(reg.check_rights("A", **scope()).can_proceed)
        # applicable_period in the future -> as_of before start denied
        reg2 = granted(applicable_period=LegalInterval(start=LegalDate.known(date(2030, 1, 1)), end=LegalDate.not_applicable()))
        self.assertFalse(reg2.check_rights("A", **scope()).can_proceed)

    def test_revoked_grant_denied(self) -> None:
        g = grant_obj(revoked=True, revocation_recorded_at=NOW)
        reg = self._reg_with_manual_grant(g)
        self.assertFalse(reg.check_rights("A", **scope()).can_proceed)

    def test_newer_revocation_overrides_older_broad_grant(self) -> None:
        # ordering by granted_at; a newer revoked entry of same identity wins
        older = grant_obj(granted_at=NOW - timedelta(days=10))
        newer_revoked = grant_obj(granted_at=NOW, revoked=True, revocation_recorded_at=NOW)
        reg = granted()
        reg._rights_grants["A"] = [older, newer_revoked]  # type: ignore[attr-defined]
        reg._rights_reviews["A"] = [matching_review_for(older)]  # type: ignore[attr-defined]
        self.assertFalse(reg.check_rights("A", **scope()).can_proceed)

    def test_conflicting_grants_conservative(self) -> None:
        # one matching grant w/o restriction + one matching w/ restriction -> restriction applies (not unrestricted)
        g_clean = grant_obj(granted_at=NOW - timedelta(days=5))
        g_restricted = grant_obj(granted_at=NOW, restrictions=("attribution required",))
        reg = granted()
        reg._rights_grants["A"] = [g_clean, g_restricted]  # type: ignore[attr-defined]
        reg._rights_reviews["A"] = [matching_review_for(g_clean), matching_review_for(g_restricted)]  # type: ignore[attr-defined]
        d = reg.check_rights("A", **scope())
        self.assertTrue(d.can_proceed)
        self.assertEqual(d.decision, RightsGateDecision.ALLOW_WITH_CONDITIONS)
        self.assertIn("attribution required", d.conditions)

    def test_overlapping_grants_no_escalation(self) -> None:
        g1 = grant_obj(granted_at=NOW - timedelta(days=5))
        g2 = grant_obj(granted_at=NOW)  # identical scope, no extra restriction
        reg = granted()
        reg._rights_grants["A"] = [g1, g2]  # type: ignore[attr-defined]
        reg._rights_reviews["A"] = [matching_review_for(g1), matching_review_for(g2)]  # type: ignore[attr-defined]
        d = reg.check_rights("A", **scope())
        self.assertTrue(d.can_proceed)
        self.assertEqual(d.decision, RightsGateDecision.ALLOW)  # not escalated; still requires match
        self.assertFalse(reg.check_rights("A", purpose="commercial", jurisdiction=JUR, as_of=date(2026, 6, 1), now=NOW).can_proceed)

    def test_restrictive_conditions(self) -> None:
        reg = granted(restrictions=("attribution", "no-modification"))
        d = reg.check_rights("A", **scope())
        self.assertEqual(d.decision, RightsGateDecision.ALLOW_WITH_CONDITIONS)
        self.assertIn("attribution", d.conditions)
        self.assertIn("no-modification", d.conditions)

    def test_unresolved_limitations_block(self) -> None:
        # apply_rights_review rejects unresolved; manual grant w/ unresolved blocks at check_rights
        g = grant_obj(unresolved_limitations=("pending legal question",))
        reg = self._reg_with_manual_grant(g)
        self.assertFalse(reg.check_rights("A", **scope()).can_proceed)

    def test_missing_provenance_denied(self) -> None:
        for field, val in (("reviewer_authority", ""), ("approval_id", ""), ("review_id", ""), ("evidence_ids", ()), ("evidence_integrity", ()), ("reviewer_id", "")):
            with self.subTest(field=field):
                reg = self._reg_with_manual_grant(grant_obj(**{field: val}), rev=review())
                self.assertFalse(reg.check_rights("A", **scope()).can_proceed, field)

    def test_missing_rights_review_provenance_denied(self) -> None:
        g = grant_obj()
        reg = self._reg_with_manual_grant(g, rev=None)
        reg._rights_reviews["A"] = []  # no review backing the grant  # type: ignore[attr-defined]
        self.assertFalse(reg.check_rights("A", **scope()).can_proceed)

    def test_source_identity_mismatch_denied(self) -> None:
        reg = granted()
        reg.register(src(REUSE_ALLOWED, sid="B"))
        self.assertFalse(reg.check_rights("B", **scope()).can_proceed)  # grant on A doesn't match B


class LegacyAndSnapshot(unittest.TestCase):
    def test_legacy_source_allowed_status_no_grant_deny(self) -> None:
        legacy = src(REUSE_ALLOWED)
        self.assertFalse(check_rights(legacy, **scope()).can_proceed)

    def test_snapshot_reload_no_implicit_permission(self) -> None:
        reg = SourceRegistry([src(REUSE_ALLOWED)])
        snap = reg.snapshot()
        reloaded = SourceRegistry.from_snapshot(snap)
        self.assertEqual(reloaded.get("A").license_or_rights_status, REUSE_ALLOWED)  # preserved
        self.assertFalse(reloaded.check_rights("A", **scope()).can_proceed)  # but no grant -> deny

    def test_snapshot_with_grant_restores_scoped_not_global(self) -> None:
        reg = granted()
        reloaded = SourceRegistry.from_snapshot(reg.snapshot())
        self.assertTrue(reloaded.check_rights("A", **scope()).can_proceed)
        self.assertFalse(reloaded.check_rights("A", purpose="commercial", jurisdiction=JUR, as_of=date(2026, 6, 1), now=NOW).can_proceed)
        self.assertFalse(reloaded.check_rights("A", purpose=PURPOSE, jurisdiction="US", as_of=date(2026, 6, 1), now=NOW).can_proceed)
        self.assertGreaterEqual(len(reloaded.rights_grants("A")), 1)
        self.assertGreaterEqual(len(reloaded.rights_reviews("A")), 1)

    def test_snapshot_dropping_grants_denies(self) -> None:
        reg = granted()
        snap = reg.snapshot()
        snap["rights_grants"] = {}
        reloaded = SourceRegistry.from_snapshot(snap)
        self.assertFalse(reloaded.check_rights("A", **scope()).can_proceed)


class ImportGate(unittest.TestCase):
    def _svc(self, reg: SourceRegistry) -> IngestionService:
        return IngestionService(reg, require_explicit_approval=False)

    def test_import_preview_blocked_without_grant(self) -> None:
        svc = self._svc(SourceRegistry([src(REUSE_ALLOWED, sid="S1")]))
        p = svc.preview_import(source_id="S1", data=b"SYNTHETIC_NOT_REAL_EGYPTIAN_LAW x", filename="x.txt")
        self.assertTrue(p.would_block_rights)
        self.assertFalse(p.would_import)

    def test_import_preview_allowed_with_grant(self) -> None:
        reg = granted(sid="S1", source_id="S1", jurisdiction=JUR)
        reg._sources["S1"].source_type  # noqa
        # ensure grant jurisdiction matches source jurisdiction
        svc = self._svc(reg)
        p = svc.preview_import(source_id="S1", data=b"SYNTHETIC_NOT_REAL_EGYPTIAN_LAW x", filename="x.txt")
        self.assertFalse(p.would_block_rights, p.rights.reasons)
        self.assertTrue(p.would_import)

    def test_commit_import_blocked_without_grant(self) -> None:
        svc = self._svc(SourceRegistry([src(REUSE_ALLOWED, sid="S1")]))
        p = svc.preview_import(source_id="S1", data=b"SYNTHETIC_NOT_REAL_EGYPTIAN_LAW x", filename="x.txt")
        r = svc.commit_import(p, require_explicit_approval=False)
        self.assertEqual(r.status, ImportStatus.BLOCKED_RIGHTS)
        self.assertFalse(r.committed)

    def test_commit_import_allowed_with_grant(self) -> None:
        reg = granted(sid="S1", source_id="S1", jurisdiction=JUR)
        svc = self._svc(reg)
        p = svc.preview_import(source_id="S1", data=b"SYNTHETIC_NOT_REAL_EGYPTIAN_LAW x", filename="x.txt")
        r = svc.commit_import(p, require_explicit_approval=False)
        self.assertNotEqual(r.status, ImportStatus.BLOCKED_RIGHTS)
        self.assertTrue(r.committed, r.notes)

    def test_commit_rechecks_rights_and_cannot_be_bypassed(self) -> None:
        # caller-constructed preview claiming would_import cannot bypass the gate
        svc = self._svc(SourceRegistry([src(REUSE_ALLOWED, sid="S1")]))
        p = svc.preview_import(source_id="S1", data=b"SYNTHETIC_NOT_REAL_EGYPTIAN_LAW x", filename="x.txt")
        forged = replace(p, would_import=True, would_block_rights=False)
        r = svc.commit_import(forged, require_explicit_approval=False)
        self.assertEqual(r.status, ImportStatus.BLOCKED_RIGHTS)
        self.assertFalse(r.committed)


class ApiAuthorizationFailsClosed(unittest.TestCase):
    def test_api_default_deny(self) -> None:
        svc = ApiService(TemporalQueryEngine(versions=[], evidence={}))
        with self.assertRaises(PermissionError):
            svc.health(context=AuthContext(actor="x"))  # no authorizer -> deny
        with self.assertRaises(PermissionError):
            svc.health()  # no context
        # unknown action denied
        with self.assertRaises(PermissionError):
            svc._check(AuthContext(actor="x"), "not_a_known_action", "t")  # type: ignore[arg-type]

    def test_api_only_explicit_boolean_true_allows(self) -> None:
        class Bad(AuthorizationExtension):
            def authorize(self, context, action, target_id):  # type: ignore[override]
                return "false"  # type: ignore[return-value]
        svc = ApiService(TemporalQueryEngine(versions=[], evidence={}), authorizer=Bad())
        with self.assertRaises(PermissionError):
            svc.health(context=AuthContext(actor="x"))


class ReviewerBHardening(unittest.TestCase):
    def test_set_rights_private_sentinel_cannot_clear_prohibited(self) -> None:
        reg = granted()
        reg.set_rights_status("A", REUSE_PROHIBITED)
        with self.assertRaises(RightsTransitionError):
            reg._set_rights("A", REUSE_ALLOWED, _authorized_review=True)  # type: ignore[arg-type]
        self.assertEqual(reg.get("A").license_or_rights_status, REUSE_PROHIBITED)
        self.assertFalse(reg.check_rights("A", **scope()).can_proceed)

    def test_set_rights_status_prohibited_revokes_grants(self) -> None:
        reg = granted()
        self.assertTrue(reg.check_rights("A", **scope()).can_proceed)
        reg.set_rights_status("A", REUSE_PROHIBITED)
        self.assertFalse(reg.check_rights("A", **scope()).can_proceed)
        self.assertTrue(all(g.revoked for g in reg.rights_grants("A")))
        # history preserved, nothing deleted
        self.assertGreaterEqual(len(reg.rights_grants("A")), 1)

    def test_future_granted_at_denied(self) -> None:
        g = grant_obj(granted_at=datetime.now(timezone.utc) + timedelta(days=30))
        reg = SourceRegistry([src(REUSE_ALLOWED)])
        reg._rights_grants["A"] = [g]  # type: ignore[attr-defined]
        reg._rights_reviews["A"] = [matching_review_for(g)]  # type: ignore[attr-defined]
        self.assertFalse(reg.check_rights("A", **scope()).can_proceed)

    def test_future_reviewed_at_denied(self) -> None:
        g = grant_obj()
        reg = SourceRegistry([src(REUSE_ALLOWED)])
        reg._rights_grants["A"] = [g]  # type: ignore[attr-defined]
        reg._rights_reviews["A"] = [matching_review_for(g).__class__(**{**matching_review_for(g).__dict__, "reviewed_at": datetime.now(timezone.utc) + timedelta(days=30)})]  # type: ignore[attr-defined]
        self.assertFalse(reg.check_rights("A", **scope()).can_proceed)

    def test_review_scope_must_match_grant(self) -> None:
        g = grant_obj()
        reg = SourceRegistry([src(REUSE_ALLOWED)])
        reg._rights_grants["A"] = [g]  # type: ignore[attr-defined]
        rv = matching_review_for(g)
        for field, val in (("permitted_use", "commercial"), ("jurisdiction", "US"), ("restrictions", ("x",)), ("reviewer_role", "nobody"), ("approval_id", "nope"), ("evidence_ids", ("other",))):
            with self.subTest(field=field):
                bad = review(**{**rv.__dict__, field: val})  # type: ignore[arg-type]
                reg._rights_reviews["A"] = [bad]  # type: ignore[attr-defined]
                self.assertFalse(reg.check_rights("A", **scope()).can_proceed, field)

    def test_grant_proposed_status_must_match_source(self) -> None:
        reg = granted()  # source REUSE_ALLOWED + grant REUSE_ALLOWED
        g = reg.rights_grants("A")[0]
        reg._rights_grants["A"] = [replace(g, proposed_status=REUSE_ALLOWED_WITH_CONDITIONS)]  # type: ignore[attr-defined]
        self.assertFalse(reg.check_rights("A", **scope()).can_proceed)

    def test_newer_revocation_recorded_at_wins(self) -> None:
        t1 = NOW - timedelta(days=10); t2 = NOW; t3 = NOW + timedelta(days=1)
        old = grant_obj(granted_at=t2, revoked=False)
        rev = grant_obj(granted_at=t1, revoked=True, revocation_recorded_at=t3)
        reg = SourceRegistry([src(REUSE_ALLOWED)])
        reg._rights_grants["A"] = [old, rev]  # type: ignore[attr-defined]
        reg._rights_reviews["A"] = [matching_review_for(old)]  # type: ignore[attr-defined]
        self.assertFalse(reg.check_rights("A", purpose=PURPOSE, jurisdiction=JUR, as_of=date(2026, 6, 1), now=NOW + timedelta(days=2)).can_proceed)

    def test_orphan_snapshot_grant_denied(self) -> None:
        snap = {"sources": [], "rights_grants": {"A": [grant_obj().to_dict()]}, "rights_reviews": {"A": [matching_review_for(grant_obj()).__dict__]}}
        reg = SourceRegistry.from_snapshot(snap)
        reg.register(src(REUSE_ALLOWED, sid="A"))
        self.assertFalse(reg.check_rights("A", **scope()).can_proceed)


class CommitQuarantineRecompute(unittest.TestCase):
    def test_commit_recomputes_quarantine_cannot_be_forged(self) -> None:
        reg = granted(sid="S1", source_id="S1", jurisdiction=JUR)
        svc = IngestionService(reg, require_explicit_approval=True)
        data = b"#!/bin/sh\necho pwned\n"
        p = svc.preview_import(source_id="S1", data=data, filename="x.sh")
        self.assertTrue(p.would_quarantine)  # server-computed
        forged = replace(p, would_quarantine=False, would_import=True, quarantine_reasons=(), safe_format=True)
        r = svc.commit_import(forged, approval=Approval.grant(actor="h", action="import", target_id="S1", scope="*"))
        self.assertNotEqual(r.status, ImportStatus.IMPORTED)
        self.assertFalse(r.committed)

    def test_commit_sha256_must_match_artifact(self) -> None:
        reg = granted(sid="S1", source_id="S1", jurisdiction=JUR)
        svc = IngestionService(reg, require_explicit_approval=False)
        p = svc.preview_import(source_id="S1", data=b"SYNTHETIC_NOT_REAL_EGYPTIAN_LAW x", filename="x.txt")
        forged = replace(p, sha256="f" * 64)
        r = svc.commit_import(forged, require_explicit_approval=False)
        self.assertFalse(r.committed)
        self.assertNotEqual(r.status, ImportStatus.IMPORTED)


    def test_commit_reapplies_allowed_formats_cannot_forge(self) -> None:
        from temporal_engine.ingestion import DocumentFormat
        reg = granted(sid="S1", source_id="S1", jurisdiction=JUR)
        svc = IngestionService(reg, require_explicit_approval=True, allowed_formats=[DocumentFormat.TEXT])
        data = b"# Title\n\nSYNTHETIC markdown body\n"  # benign but MARKDOWN not allowed
        p = svc.preview_import(source_id="S1", data=data, filename="x.md")
        self.assertTrue(p.would_quarantine)
        forged = replace(p, would_quarantine=False, would_import=True, safe_format=True, quarantine_reasons=())
        r = svc.commit_import(forged, approval=Approval.grant(actor="h", action="import", target_id="S1", scope="*"))
        self.assertNotEqual(r.status, ImportStatus.IMPORTED)
        self.assertFalse(r.committed)


if __name__ == "__main__":
    unittest.main()
