"""Source registry, rights states and the rights gate.

This module tracks *sources* (:class:`~temporal_engine.domain.SourceDocument`)
and their **rights states**, and implements a **rights gate** that decides
whether a source may be used for a given purpose (e.g. ingestion/import).

Rights states
-------------
The domain :class:`~temporal_engine.domain.RightsStatus` enum is the canonical
set of rights states (re-exported here as :data:`RightsState`):

* ``RIGHTS_UNKNOWN`` — unknown; **not** usable by default. Unknown != allowed.
* ``RIGHTS_UNDER_REVIEW`` — being assessed; not usable by default.
* ``REUSE_ALLOWED`` — reuse permitted.
* ``REUSE_ALLOWED_WITH_CONDITIONS`` — reuse permitted if conditions are met;
  conditions (terms, attribution, restrictions) are surfaced.
* ``REUSE_PROHIBITED`` — reuse blocked within scope; **not** bypassable by
  ordinary user/admin/generic approval; **not irreversible** — reassessable
  only via an authorized, evidence-backed :class:`RightsReview`
  (``apply_rights_review``); ``check_rights`` still ``DENY`` while prohibited.
* ``OWNER_APPROVAL_REQUIRED`` — requires explicit owner approval
  (:class:`~temporal_engine.security.Approval`).

Rights gate
-----------
:func:`check_rights` returns a :class:`RightsDecision`. **Default-deny**:
unknown / under-review / prohibited are never silently allowed. Owner approval
can satisfy ``OWNER_APPROVAL_REQUIRED`` (and acknowledge conditions) but can
**never** override ``REUSE_PROHIBITED`` reuse-bypass; a prohibition is **not** irreversible but reassessment requires authorized :class:`RightsReview`. Explicit approval is never inferred
from document content. Nothing asserts legal authority.

Registry
--------
:class:`SourceRegistry` stores immutable :class:`SourceDocument` records,
validates them, supports rights-state transitions (some require explicit
approval), lookup, listing/filtering, and exposes the rights gate. No external
dependencies; no real Egyptian (or any other) legal data is embedded; all
callers supply synthetic records.
"""
from __future__ import annotations

import threading
from dataclasses import dataclass, field, replace
from datetime import date, datetime, timezone
from typing import Mapping
from enum import Enum
from typing import Iterable, Iterator, Mapping, Sequence

from .domain import (
    EvidenceVerificationStatus,
    LegalDate,
    LegalInterval,
    RightsStatus,
    SourceDocument,
    SourceType,
    ensure_utc,
    utc_now,
)
from .security import Approval, ApprovalRequiredError

__all__ = [
    # rights states
    "RightsStatus",
    "RightsState",
    "RIGHTS_UNKNOWN",
    "RIGHTS_UNDER_REVIEW",
    "REUSE_ALLOWED",
    "REUSE_ALLOWED_WITH_CONDITIONS",
    "REUSE_PROHIBITED",
    "OWNER_APPROVAL_REQUIRED",
    "RIGHTS_ALLOWING_REUSE",
    "RIGHTS_BLOCKING_REUSE",
    "RIGHTS_REQUIRING_APPROVAL",
    "RIGHTS_ALL",
    "RIGHTS_TRANSITIONS",
    "can_transition_rights",
    # rights gate
    "RightsGateDecision",
    "RightsDecision",
    "RightsGate",
    "check_rights",
    "evaluate_rights",
    "rights_gate",
    # registry
    "SourceRegistry",
    "SourceRegistryError",
    "UnknownSourceError",
    "DuplicateSourceError",
    "SourceValidationError",
    "RightsTransitionError",
    "synthetic_source",
    # re-exports
    "SourceDocument",
    "SourceType",
    "Approval",
    "ApprovalRequiredError",
]

# --------------------------------------------------------------------------
# Rights states
# --------------------------------------------------------------------------
RightsState = RightsStatus  # alias

RIGHTS_UNKNOWN = RightsStatus.RIGHTS_UNKNOWN
RIGHTS_UNDER_REVIEW = RightsStatus.RIGHTS_UNDER_REVIEW
REUSE_ALLOWED = RightsStatus.REUSE_ALLOWED
REUSE_ALLOWED_WITH_CONDITIONS = RightsStatus.REUSE_ALLOWED_WITH_CONDITIONS
REUSE_PROHIBITED = RightsStatus.REUSE_PROHIBITED
OWNER_APPROVAL_REQUIRED = RightsStatus.OWNER_APPROVAL_REQUIRED

RIGHTS_ALL = frozenset(RightsStatus)
RIGHTS_ALLOWING_REUSE = frozenset({REUSE_ALLOWED, REUSE_ALLOWED_WITH_CONDITIONS})
RIGHTS_BLOCKING_REUSE = frozenset({RIGHTS_UNKNOWN, RIGHTS_UNDER_REVIEW, REUSE_PROHIBITED})
RIGHTS_REQUIRING_APPROVAL = frozenset({OWNER_APPROVAL_REQUIRED})

# Allowed rights-state transitions.  Moving *into* allowed reuse, or *out of*
# REUSE_PROHIBITED, additionally requires explicit approval (see set_rights_status).
RIGHTS_TRANSITIONS: Mapping[RightsStatus, frozenset[RightsStatus]] = {
    RIGHTS_UNKNOWN: frozenset(RightsStatus),
    RIGHTS_UNDER_REVIEW: frozenset(RightsStatus),
    REUSE_ALLOWED: frozenset(RightsStatus),
    REUSE_ALLOWED_WITH_CONDITIONS: frozenset(RightsStatus),
    # OD-RIGHTS (2026-12-01 clarification): not irreversible, but NOT cleared
    # by generic transitions; `apply_rights_review` (authorized RightsReview)
    # performs a scoped change independently of this table.
    REUSE_PROHIBITED: frozenset({REUSE_PROHIBITED}),
    OWNER_APPROVAL_REQUIRED: frozenset(RightsStatus),
}


def can_transition_rights(current: RightsStatus, new: RightsStatus) -> bool:
    return new in RIGHTS_TRANSITIONS.get(current, frozenset(RightsStatus))


def _coerce_rights(value: RightsStatus | str) -> RightsStatus:
    if isinstance(value, RightsStatus):
        return value
    try:
        return RightsStatus(str(value))
    except ValueError as exc:
        raise SourceValidationError(f"unknown rights status: {value!r}") from exc


# --------------------------------------------------------------------------
# Rights gate
# --------------------------------------------------------------------------
class RightsGateDecision(str, Enum):
    """Outcome of the rights gate."""

    ALLOW = "ALLOW"
    ALLOW_WITH_CONDITIONS = "ALLOW_WITH_CONDITIONS"
    REQUIRE_APPROVAL = "REQUIRE_APPROVAL"
    DENY = "DENY"


@dataclass(frozen=True)
class RightsDecision:
    """Result of :func:`check_rights`."""

    source_id: str
    rights_status: RightsStatus
    decision: RightsGateDecision
    purpose: str
    reasons: tuple[str, ...] = ()
    conditions: tuple[str, ...] = ()
    approval_required: bool = False
    approval_satisfied: bool = False
    approval_id: str | None = None

    @property
    def is_allowed(self) -> bool:
        return self.decision in (RightsGateDecision.ALLOW, RightsGateDecision.ALLOW_WITH_CONDITIONS)

    @property
    def can_proceed(self) -> bool:
        """True if the action may proceed (approval satisfied where required)."""
        if self.decision == RightsGateDecision.REQUIRE_APPROVAL:
            return self.approval_satisfied
        return self.is_allowed

    @property
    def conditions_must_be_met(self) -> bool:
        return self.decision == RightsGateDecision.ALLOW_WITH_CONDITIONS and bool(self.conditions)


def _conditions_for(source: SourceDocument) -> tuple[str, ...]:
    conds: list[str] = []
    if source.terms_of_use:
        conds.append(source.terms_of_use)
    conds.extend(source.reuse_restrictions)
    if source.attribution_requirements:
        conds.append(source.attribution_requirements)
    conds.extend(source.redistribution_restrictions)
    # de-dup, preserve order
    seen: set[str] = set()
    out: list[str] = []
    for c in conds:
        if c and c not in seen:
            seen.add(c)
            out.append(c)
    return tuple(out)


def check_rights(
    source: SourceDocument,
    *,
    purpose: str = "import",
    approval: Approval | None = None,
    now: datetime | None = None,
    jurisdiction: str | None = None,
    as_of: date | None = None,
    grants: tuple[RightsGrant, ...] = (),
    reviews: tuple[RightsReview, ...] = (),
) -> RightsDecision:
    """Evaluate the rights gate for ``source``. Default-deny; no inference.

    **Required security invariant (TASK 003-A):** a rights status alone NEVER
    authorizes reuse. Every ``ALLOW`` / ``ALLOW_WITH_CONDITIONS`` is backed by
    an explicit, valid, matching, authorized :class:`RightsGrant`. No valid
    matching grant -> ``DENY``.

    ``approval`` (explicit :class:`~temporal_engine.security.Approval`) can
    satisfy ``OWNER_APPROVAL_REQUIRED`` and acknowledge conditions for
    ``REUSE_ALLOWED_WITH_CONDITIONS``; it can **never** override
    ``REUSE_PROHIBITED``. Approval is matched on ``target_id == source_id``
    and must not be expired. Content inside a document is never consulted.
    """
    status = _coerce_rights(source.license_or_rights_status)
    current = ensure_utc(now) if now is not None else utc_now()
    sid = source.source_id
    conditions = _conditions_for(source)

    approval_satisfied = False
    approval_id: str | None = None
    if approval is not None:
        approval_id = approval.approval_id
        approval_satisfied = approval.is_valid(target_id=sid, now=current)

    base = dict(source_id=sid, rights_status=status, purpose=purpose,
                approval_id=approval_id, approval_satisfied=approval_satisfied)

    if status == REUSE_PROHIBITED:
        return RightsDecision(
            decision=RightsGateDecision.DENY,
            reasons=("REUSE_PROHIBITED: reuse is blocked; cannot be overridden by approval",),
            approval_required=False,
            **base,
        )

    if status == RIGHTS_UNKNOWN:
        return RightsDecision(
            decision=RightsGateDecision.DENY,
            reasons=("RIGHTS_UNKNOWN: rights unknown; not usable by default; review required",),
            approval_required=False,
            **base,
        )

    if status == RIGHTS_UNDER_REVIEW:
        return RightsDecision(
            decision=RightsGateDecision.DENY,
            reasons=("RIGHTS_UNDER_REVIEW: rights still under review; not usable by default",),
            approval_required=False,
            **base,
        )

    # OWNER_APPROVAL_REQUIRED -> DENY until the required authorized review is
    # completed; a generic Approval is NEVER a substitute for a RightsGrant.
    if status == OWNER_APPROVAL_REQUIRED:
        return RightsDecision(
            decision=RightsGateDecision.DENY,
            reasons=("OWNER_APPROVAL_REQUIRED: authorized RightsReview + scoped RightsGrant required; generic approval insufficient",),
            conditions=conditions,
            approval_required=True,
            **base,
        )

    # ---- single authoritative gate --------------------------------------
    # status here is REUSE_ALLOWED or REUSE_ALLOWED_WITH_CONDITIONS; the
    # status alone NEVER authorizes. Require an explicit, valid, matching,
    # authorized RightsGrant. Missing required scope info -> DENY.
    scoped = _matching_grants(
        source, grants, purpose=purpose, jurisdiction=jurisdiction,
        as_of=as_of, current=current, reviews=reviews,
    )
    if not scoped:
        return RightsDecision(
            decision=RightsGateDecision.DENY,
            reasons=(
                f"{status.value}: rights status alone never authorizes reuse; "
                "no valid matching authorized RightsGrant for "
                f"source={sid!r} purpose={purpose!r} jurisdiction={jurisdiction!r} as_of={as_of!r}; "
                "missing/expired/future/revoked/out-of-scope/unprovenanced scope cannot produce ALLOW",
            ),
            conditions=conditions,
            approval_required=False,
            **base,
        )
    # unresolved limitations cannot authorize reuse.
    unresolved = tuple(sorted({u for g in scoped for u in g.unresolved_limitations}))
    extra = tuple(sorted({r for g in scoped for r in g.restrictions}))
    if unresolved:
        return RightsDecision(
            decision=RightsGateDecision.DENY,
            reasons=("unresolved limitations cannot authorize reuse",) + unresolved,
            conditions=conditions + extra,
            approval_required=False,
            **base,
        )
    # restrictive conditions / restrictions -> ALLOW_WITH_CONDITIONS (conservative).
    if status == REUSE_ALLOWED_WITH_CONDITIONS or extra:
        return RightsDecision(
            decision=RightsGateDecision.ALLOW_WITH_CONDITIONS,
            reasons=("valid matching authorized RightsGrant; conditions + restrictions must be met",),
            conditions=conditions + extra,
            approval_required=False,
            **base,
        )
    return RightsDecision(
        decision=RightsGateDecision.ALLOW,
        reasons=("REUSE_ALLOWED backed by valid matching authorized RightsGrant (source+purpose+jurisdiction+period+active+unrevoked+provenanced)",),
        conditions=conditions,
        approval_required=False,
        **base,
    )


def _interval_to_dict(iv: LegalInterval) -> dict:
    def _d(d):
        return {"value": (d.value.isoformat() if d.value else None), "precision": d.precision.value,
                "knowledge": d.knowledge.value, "uncertainty": d.uncertainty, "original_text": d.original_text}
    return {"start": _d(iv.start), "end": _d(iv.end),
            "start_inclusive": iv.start_inclusive, "end_inclusive": iv.end_inclusive}


def _interval_from_dict(d) -> LegalInterval:
    if not isinstance(d, dict):
        return _parse_period(d)
    from temporal_engine.domain import DateKnowledge, DatePrecision
    def _ld(x):
        x = x or {}
        v = x.get("value")
        if isinstance(v, str):
            val = date.fromisoformat(v)
        elif isinstance(v, date):
            val = v
        else:
            val = None
        knowledge_raw = x.get("knowledge", "UNKNOWN")
        knowledge = knowledge_raw if isinstance(knowledge_raw, DateKnowledge) else DateKnowledge(knowledge_raw)
        if knowledge == DateKnowledge.KNOWN and val is None:
            knowledge = DateKnowledge.UNKNOWN
        precision_raw = x.get("precision", "UNKNOWN")
        precision = precision_raw if isinstance(precision_raw, DatePrecision) else DatePrecision(precision_raw)
        return LegalDate(
            value=val,
            precision=precision,
            knowledge=knowledge,
            uncertainty=x.get("uncertainty"), original_text=x.get("original_text"))
    return LegalInterval(start=_ld(d.get("start")), end=_ld(d.get("end")),
                         start_inclusive=d.get("start_inclusive", True), end_inclusive=d.get("end_inclusive", False))


def _grant_time(g: RightsGrant) -> datetime:
    t = getattr(g, "granted_at", None) or datetime.min.replace(tzinfo=timezone.utc)
    try:
        return ensure_utc(t)
    except Exception:
        return datetime.min.replace(tzinfo=timezone.utc)


def _grant_identity(g: RightsGrant) -> tuple:
    return (g.source_id, g.permitted_use, g.jurisdiction)


def _grant_revocation_time(g: RightsGrant) -> datetime:
    base = _grant_time(g)
    if g.revocation_recorded_at is not None:
        try:
            return max(base, ensure_utc(g.revocation_recorded_at))
        except Exception:
            return base
    return base


def _review_backs(g: RightsGrant, reviews: tuple[RightsReview, ...], current: datetime) -> bool:
    """RightsReview provenance: grant must reference an authorized matching review.

    Fail closed on any mismatch. Requires full scope match (source, purpose,
    jurisdiction, legal interval, restrictions, unresolved, reviewer identity/
    authority/role, approval reference, evidence); review not in the future.
    """
    try:
        g_period = g.applicable_period
    except Exception:
        g_period = None
    for r in reviews:
        try:
            r_period = _parse_period(r.applicable_period)
        except Exception:
            r_period = None
        try:
            reviewed_at = ensure_utc(r.reviewed_at)
        except Exception:
            continue
        if (
            r.review_id == g.review_id
            and r.source_id == g.source_id
            and r.proposed_status == g.proposed_status
            and r.reviewer_id == g.reviewer_id
            and r.reviewer_authority == g.reviewer_authority
            and r.reviewer_role == g.reviewer_role
            and r.approval_id == g.approval_id
            and r.permitted_use == g.permitted_use
            and r.jurisdiction == g.jurisdiction
            and tuple(r.restrictions) == tuple(g.restrictions)
            and tuple(r.unresolved_limitations) == tuple(g.unresolved_limitations)
            and tuple(r.evidence_ids) == tuple(g.evidence_ids)
            and tuple(r.evidence_integrity) == tuple(g.evidence_integrity)
            and r_period == g_period
            and reviewed_at <= current
        ):
            return True
    return False


def _matching_grants(
    source: SourceDocument,
    grants: tuple[RightsGrant, ...],
    *,
    purpose: str,
    jurisdiction: str | None,
    as_of: date | None,
    current: datetime,
    reviews: tuple[RightsReview, ...] = (),
) -> tuple[RightsGrant, ...]:
    """Valid matching authorized grants. **Fail closed**; no implicit permission.

    Validates: source identity; authorized purpose (no wildcard); jurisdiction;
    legal interval (``applicable_period`` contains ``as_of``); grant active
    period (``active_period`` contains evaluation time ``current``); revocation
    status; evaluation-time validity; required evidence; reviewer authority;
    ``RightsReview`` provenance; conditions/restrictions (unresolved block).
    Missing required scope -> no match. An older broad grant never overrides a
    newer revocation or narrower restriction (recency + revocation + conservative
    union of restrictions).  ``reviews`` (if provided) cross-checks provenance.
    """
    sid = source.source_id
    try:
        source_status = _coerce_rights(source.license_or_rights_status)
    except Exception:
        source_status = None
    # recency order (stable by insertion index for ties)
    ordered = sorted(enumerate(grants), key=lambda p: (_grant_time(p[1]), p[0]))
    revocations = [(_grant_revocation_time(g), _grant_identity(g)) for _, g in ordered if g.source_id == sid and g.revoked]
    out: list[RightsGrant] = []
    for _, g in ordered:
        if g.source_id != sid:
            continue
        if g.revoked:
            continue
        if g.proposed_status not in (REUSE_ALLOWED, REUSE_ALLOWED_WITH_CONDITIONS):
            continue
        # grant's proposed status must match the source's actual allowed status
        if source_status is not None and g.proposed_status != source_status:
            continue
        # authorized purpose (no wildcard; explicit; missing purpose -> no match)
        if not purpose or not g.permitted_use or purpose != g.permitted_use:
            continue
        if purpose in ("commercial", "redistribution", "redistribute") and purpose != g.permitted_use:
            continue
        # jurisdiction must match; missing jurisdiction cannot match
        if not g.jurisdiction or not jurisdiction or jurisdiction != g.jurisdiction:
            continue
        # legal interval: missing as_of cannot match; interval must contain; unknown->None->deny
        if as_of is None:
            continue
        try:
            inside = g.applicable_period.contains(as_of)
        except Exception:
            inside = None
        if inside is not True:
            continue
        # grant active period at evaluation time `current`; missing/invalid -> deny
        if g.active_period is None:
            continue
        try:
            active = g.active_period.contains(current.date())
        except Exception:
            active = None
        if active is not True:
            continue
        # evaluation-time validity: a grant not yet in force cannot authorize
        t = _grant_time(g)
        if t > current:
            continue
        # revocation status + newer revocation of same identity (revocation time
        # = max(granted_at, revocation_recorded_at)); older broad cannot override
        if g.revoked:
            continue
        ident = _grant_identity(g)
        if any(rt >= t and ident2 == ident for rt, ident2 in revocations):
            continue
        # required provenance fields (missing scope -> fail closed)
        if not g.review_id or not g.approval_id or not g.reviewer_id or not g.reviewer_authority or not g.reviewer_role:
            continue
        if not g.evidence_ids or not g.evidence_integrity:
            continue
        # RightsReview provenance cross-check (always; missing review -> deny)
        if not _review_backs(g, reviews, current):
            continue
        out.append(g)
    return tuple(out)


def evaluate_rights(source: SourceDocument, **kwargs) -> RightsDecision:
    return check_rights(source, **kwargs)


def rights_gate(source: SourceDocument, **kwargs) -> RightsDecision:
    return check_rights(source, **kwargs)


class RightsGate:
    """Stateless rights-gate helper bound to a :class:`SourceRegistry`."""

    def __init__(self, registry: "SourceRegistry | None" = None, *, purpose: str = "import") -> None:
        self.registry = registry
        self.purpose = purpose

    def check(self, source: SourceDocument, *, approval: Approval | None = None, purpose: str | None = None,
              now: datetime | None = None, jurisdiction: str | None = None, as_of: date | None = None) -> RightsDecision:
        grants: tuple[RightsGrant, ...] = ()
        reviews: tuple[RightsReview, ...] = ()
        if self.registry is not None:
            grants = tuple(self.registry._rights_grants.get(source.source_id, ()))
            reviews = tuple(self.registry._rights_reviews.get(source.source_id, ()))
        return check_rights(
            source, purpose=purpose or self.purpose, approval=approval, now=now,
            jurisdiction=jurisdiction, as_of=as_of, grants=grants, reviews=reviews,
        )

    def check_source_id(self, source_id: str, *, approval: Approval | None = None, purpose: str | None = None,
                        now: datetime | None = None, jurisdiction: str | None = None, as_of: date | None = None) -> RightsDecision:
        if self.registry is None:
            raise SourceRegistryError("RightsGate has no registry")
        return self.check(
            self.registry.get(source_id), approval=approval, purpose=purpose, now=now,
            jurisdiction=jurisdiction, as_of=as_of,
        )


# --------------------------------------------------------------------------
# Errors
# --------------------------------------------------------------------------
# private sentinel: only apply_rights_review may pass authorized-review
_AUTHORIZED_REVIEW = object()


class SourceRegistryError(Exception):
    """Base error for source registry operations."""


class UnknownSourceError(SourceRegistryError):
    """No source with the given id is registered."""


class DuplicateSourceError(SourceRegistryError):
    """A source with the given id is already registered."""


class SourceValidationError(SourceRegistryError):
    """A source record failed validation."""


class RightsTransitionError(SourceRegistryError):
    """An invalid rights-state transition was attempted."""


# --------------------------------------------------------------------------
# Source validation
# --------------------------------------------------------------------------
def _validate_source(source: SourceDocument) -> None:
    if not isinstance(source, SourceDocument):
        raise SourceValidationError("source must be a SourceDocument")
    if not source.source_id or not source.source_id.strip():
        raise SourceValidationError("source_id is required")
    if not source.source_name or not source.source_name.strip():
        raise SourceValidationError("source_name is required")
    if not source.source_owner or not source.source_owner.strip():
        raise SourceValidationError("source_owner is required")
    if not source.source_url_or_location or not source.source_url_or_location.strip():
        raise SourceValidationError("source_url_or_location is required")
    if not isinstance(source.source_type, SourceType):
        raise SourceValidationError("source_type must be a SourceType")
    # B9: OFFICIAL_PRIMARY requires evidence-backed classification.
    if source.source_type == SourceType.OFFICIAL_PRIMARY and not source.supporting_evidence:
        raise SourceValidationError(
            "OFFICIAL_PRIMARY requires evidence-backed classification (non-empty supporting_evidence)"
        )
    if not source.jurisdiction_id or not source.jurisdiction_id.strip():
        raise SourceValidationError("jurisdiction_id is required")
    if not isinstance(source.coverage_period, LegalInterval):
        raise SourceValidationError("coverage_period must be a LegalInterval")
    _coerce_rights(source.license_or_rights_status)
    if not isinstance(source.verification_status, EvidenceVerificationStatus):
        raise SourceValidationError("verification_status must be EvidenceVerificationStatus")
    if source.content_hash is not None and source.content_hash != "":
        # loose check: 64-hex sha256 or other non-empty digest string allowed, but flag invalid sha256
        ch = source.content_hash
        if len(ch) == 64 and not all(c in "0123456789abcdefABCDEF" for c in ch):
            raise SourceValidationError("content_hash looks like sha256 but contains non-hex characters")


def synthetic_source(
    *,
    source_id: str,
    source_name: str | None = None,
    source_owner: str = "SYNTHETIC_TEST_OWNER",
    source_url_or_location: str | None = None,
    source_type: SourceType = SourceType.SYNTHETIC,
    jurisdiction_id: str = "SYNTHETIC_JURISDICTION",
    rights_status: RightsStatus = REUSE_ALLOWED,
    coverage_period: LegalInterval | None = None,
    **kwargs,
) -> SourceDocument:
    """Build a **synthetic** SourceDocument for tests; no real legal data."""
    return SourceDocument(
        source_id=source_id,
        source_name=source_name or f"SYNTHETIC_TEST_SOURCE {source_id}",
        source_owner=source_owner,
        source_url_or_location=source_url_or_location or f"synthetic://{source_id}",
        source_type=source_type,
        jurisdiction_id=jurisdiction_id,
        coverage_period=coverage_period or LegalInterval(start=LegalDate.not_applicable()),
        license_or_rights_status=rights_status,
        **kwargs,
    )


# --------------------------------------------------------------------------
# SourceRegistry
# --------------------------------------------------------------------------
class SourceRegistry:
    """Thread-safe in-memory registry of immutable :class:`SourceDocument`."""

    def __init__(self, sources: Iterable[SourceDocument] = ()) -> None:
        self._sources: dict[str, SourceDocument] = {}
        self._rights_reviews: dict[str, list[RightsReview]] = {}
        self._rights_grants: dict[str, list[RightsGrant]] = {}
        self._lock = threading.RLock()
        for s in sources:
            self.register(s)

    # -- registration -----------------------------------------------------
    def register(self, source: SourceDocument, *, allow_duplicate: bool = False) -> SourceDocument:
        _validate_source(source)
        with self._lock:
            if source.source_id in self._sources:
                if not allow_duplicate:
                    raise DuplicateSourceError(f"source already registered: {source.source_id!r}")
                # F-A3-2: re-register cannot silently overwrite rights/status;
                # rights changes go through set_rights_status/apply_rights_review.
                existing = self._sources[source.source_id]
                if _coerce_rights(existing.license_or_rights_status) != _coerce_rights(source.license_or_rights_status):
                    raise SourceRegistryError(
                        "cannot change license_or_rights_status via register(allow_duplicate); "
                        "use set_rights_status or apply_rights_review"
                    )
                if existing.commercial_use_status != source.commercial_use_status:
                    raise SourceRegistryError(
                        "cannot change commercial_use_status via register(allow_duplicate)"
                    )
            is_new = source.source_id not in self._sources
            self._sources[source.source_id] = source
            if is_new:
                # no orphan grant/review can carry over to a freshly registered id
                self._rights_grants.pop(source.source_id, None)
                self._rights_reviews.pop(source.source_id, None)
            return source

    add = register

    def unregister(self, source_id: str) -> SourceDocument:
        with self._lock:
            if source_id not in self._sources:
                raise UnknownSourceError(source_id)
            # F-A3-2: cannot silently drop a prohibited source to re-register;
            # preserve rights-review history.
            if _coerce_rights(self._sources[source_id].license_or_rights_status) == REUSE_PROHIBITED:
                raise SourceRegistryError(
                    "cannot unregister a REUSE_PROHIBITED source to bypass rights; "
                    "reassess via apply_rights_review"
                )
            popped = self._sources.pop(source_id)
            self._rights_grants.pop(source_id, None)  # F6: no stale scoped grant reuse on re-register
            return popped

    remove = unregister

    # -- lookup -----------------------------------------------------------
    def get(self, source_id: str) -> SourceDocument:
        with self._lock:
            try:
                return self._sources[source_id]
            except KeyError as exc:
                raise UnknownSourceError(source_id) from exc

    def find(self, source_id: str) -> SourceDocument | None:
        with self._lock:
            return self._sources.get(source_id)

    def __contains__(self, source_id: object) -> bool:
        with self._lock:
            return source_id in self._sources

    def __len__(self) -> int:
        with self._lock:
            return len(self._sources)

    def __iter__(self) -> Iterator[SourceDocument]:
        with self._lock:
            return iter(list(self._sources.values()))

    def list_sources(
        self,
        *,
        rights_status: RightsStatus | None = None,
        source_type: SourceType | None = None,
        jurisdiction_id: str | None = None,
    ) -> list[SourceDocument]:
        with self._lock:
            items = list(self._sources.values())
        out = items
        if rights_status is not None:
            out = [s for s in out if s.license_or_rights_status == _coerce_rights(rights_status)]
        if source_type is not None:
            out = [s for s in out if s.source_type == source_type]
        if jurisdiction_id is not None:
            out = [s for s in out if s.jurisdiction_id == jurisdiction_id]
        return out

    def source_ids(self) -> list[str]:
        with self._lock:
            return list(self._sources.keys())

    # -- mutation ---------------------------------------------------------
    def update(self, source_id: str, **changes) -> SourceDocument:
        with self._lock:
            # F-A3-1: rights status cannot be changed here; no approval,
            # no RightsReview, no transition check, no history. Use
            # set_rights_status / apply_rights_review.
            if "license_or_rights_status" in changes or "commercial_use_status" in changes:
                raise SourceRegistryError(
                    "rights fields cannot be set via update; "
                    "use set_rights_status or apply_rights_review"
                )
            current = self.get(source_id)
            new = replace(current, **changes)
            _validate_source(new)
            self._sources[source_id] = new
            return new

    def _set_rights(self, source_id: str, new: RightsStatus, *, _authorized_review: object = False) -> SourceDocument:
        """Internal rights setter; only called after full policy checks.

        F1/F2 defense-in-depth: re-check `can_transition_rights` and the
        `REUSE_PROHIBITED` hard line on a freshly-read, locked `current`;
        held under `self._lock`.  TASK 003-A: `_authorized_review` requires a
        **private sentinel** (`_AUTHORIZED_REVIEW`), passed solely by
        `apply_rights_review` AFTER it has verified an authorized,
        evidence-backed, scoped `RightsReview`. A truthy value like `True`
        does NOT authorize; the invariant is enforced at `check_rights`
        regardless (a status alone never authorizes; no grant -> DENY).
        """
        new = _coerce_rights(new)
        authorized_review = _authorized_review is _AUTHORIZED_REVIEW
        with self._lock:
            current = self.get(source_id)
            cur = _coerce_rights(current.license_or_rights_status)
            if not authorized_review:
                # F1: cannot clear prohibition here; only apply_rights_review
                # (authorized scoped RightsReview) may, and it appends history.
                if cur == REUSE_PROHIBITED and new != REUSE_PROHIBITED:
                    raise RightsTransitionError(
                        "cannot clear REUSE_PROHIBITED via _set_rights; use apply_rights_review"
                    )
                if not can_transition_rights(cur, new):
                    raise RightsTransitionError(f"invalid rights transition {cur.value} -> {new.value}")
                # defense-in-depth: entering allowed reuse requires authorized review
                if new in RIGHTS_ALLOWING_REUSE:
                    raise RightsTransitionError(
                        "entering allowed reuse requires an authorized scoped RightsReview; "
                        "use apply_rights_review (a status alone never authorizes; no grant -> DENY)"
                    )
            updated = replace(current, license_or_rights_status=new)
            _validate_source(updated)
            self._sources[source_id] = updated
            return updated

    def set_rights_status(
        self,
        source_id: str,
        rights_status: RightsStatus | str,
        *,
        approval: Approval | None = None,
        now: datetime | None = None,
    ) -> SourceDocument:
        """Change a source's rights state with validation + approval rules.

        Entering allowed reuse (``REUSE_ALLOWED`` /
        ``REUSE_ALLOWED_WITH_CONDITIONS``) from a non-allowed state requires
        explicit :class:`~temporal_engine.security.Approval` matching
        ``target_id == source_id``.  ``REUSE_PROHIBITED`` cannot be cleared by
        generic approval; it is **not irreversible** — only an authorized
        evidence-backed :class:`RightsReview` (``apply_rights_review``)
        reassesses it.
        """
        new = _coerce_rights(rights_status)
        current = self.get(source_id)
        cur = _coerce_rights(current.license_or_rights_status)
        if not can_transition_rights(cur, new):
            raise RightsTransitionError(f"invalid rights transition {cur.value} -> {new.value}")

        # OD-RIGHTS: a prohibition cannot be cleared by generic approval;
        # only an authorized evidence-backed RightsReview may reassess it.
        if cur == REUSE_PROHIBITED and new != REUSE_PROHIBITED:
            raise RightsTransitionError(
                "REUSE_PROHIBITED cannot be cleared by set_rights_status; "
                "use apply_rights_review with an authorized RightsReview"
            )

        entering_allowed = new in RIGHTS_ALLOWING_REUSE and cur not in RIGHTS_ALLOWING_REUSE
        if entering_allowed:
            # TASK 003-A: generic Approval is NEVER a substitute for an
            # authorized scoped RightsGrant. Entering allowed reuse is rejected
            # here; use apply_rights_review (authorized RightsReview).
            if approval is None:
                raise ApprovalRequiredError(
                    f"explicit authorized RightsReview required to set rights {cur.value} -> {new.value} for {source_id!r}"
                )
            raise RightsTransitionError(
                "entering allowed reuse requires an authorized scoped RightsReview; "
                "generic Approval is not a RightsGrant; use apply_rights_review"
            )

        # any move OUT of allowed reuse revokes active grants (append-only:
        # revoked copies retained; history not deleted; no implicit permission)
        if new not in RIGHTS_ALLOWING_REUSE:
            self._revoke_grants(source_id, utc_now())
        return self._set_rights(source_id, new)

    def _revoke_grants(self, source_id: str, revoked_at: datetime) -> None:
        existing = self._rights_grants.get(source_id, [])
        for i, g in enumerate(existing):
            if not g.revoked:
                existing[i] = replace(g, revoked=True, revocation_recorded_at=revoked_at)

    def apply_rights_review(self, source_id: str, review: RightsReview, approval: Approval) -> SourceDocument:
        """Apply an authorized, evidence-backed :class:`RightsReview`.

        OD-RIGHTS: distinct from ``check_rights`` approval and generic
        ``set_rights_status``; ordinary/admin approval cannot bypass a
        prohibition; evidence submission alone does not change status;
        incomplete/conflicting/expired/irrelevant/out-of-scope evidence
        cannot lift a restriction; previous prohibition + history are
        preserved; the new scoped decision is recorded append-only.
        """
        if approval is None:
            raise ApprovalRequiredError("authorized RightsReview requires an explicit approval")
        with self._lock:
            current = self.get(source_id)
            cur = _coerce_rights(current.license_or_rights_status)
            if review.source_id != source_id:
                raise RightsTransitionError("review source_id does not match source")
            if review.previous_status != cur:
                raise RightsTransitionError(
                    f"review previous_status {review.previous_status.value} != current {cur.value}"
                )
            # no ordinary bypass; reviewer must match approval actor + scope
            approval.require(
                action="rights_review",
                target_id=source_id,
                actor=review.reviewer_id,
                require_scope=review.reviewer_authority,
                now=review.reviewed_at,  # approval valid at resolution time...
            )
            # F4: ...and not currently expired; `reviewed_at` cannot revive an expired approval.
            if approval.expires_at is not None and ensure_utc(approval.expires_at) <= utc_now():
                raise ApprovalRequiredError("approval is currently expired")
            if review.reviewed_at > utc_now():
                raise ApprovalRequiredError("reviewed_at cannot be in the future")
            approval.require(
                action="rights_review",
                target_id=source_id,
                actor=review.reviewer_id,
                require_scope=review.reviewer_authority,
                now=utc_now(),
            )
            if approval.scope == "*" or approval.scope != review.reviewer_authority:
                raise ApprovalRequiredError("approval scope must match reviewer authority (no wildcard)")
            if approval.approval_id != review.approval_id:
                raise ApprovalRequiredError("approval reference does not match review approval_id")
            # evidence sufficiency: nothing incomplete/conflicting/irrelevant lifts
            if review.unresolved_limitations:
                raise RightsTransitionError("unresolved limitations cannot lift a restriction")
            if not review.evidence_integrity:
                raise RightsTransitionError("evidence integrity references are required")
            # no automatic approval; no ordinary-user bypass of prohibition
            if cur == REUSE_PROHIBITED and review.proposed_status in RIGHTS_ALLOWING_REUSE:
                if not review.permitted_use or not review.jurisdiction or not review.applicable_period:
                    raise RightsTransitionError(
                        "clearing REUSE_PROHIBITED requires scoped permitted_use + jurisdiction + applicable_period"
                    )
                if review.proposed_status == REUSE_ALLOWED and review.restrictions:
                    # restrictions allowed, but must be recorded; not blanket
                    pass
            new = _coerce_rights(review.proposed_status)
            # append-only: revoke superseded active grants for this source
            # (older broad can never override a newer revocation / narrower);
            # nothing is deleted; revoked copies + review history are retained.
            revoked_at = utc_now()
            existing = self._rights_grants.setdefault(source_id, [])
            for i, g in enumerate(existing):
                if not g.revoked:
                    existing[i] = replace(g, revoked=True, revocation_recorded_at=revoked_at)
            updated = self._set_rights(source_id, new, _authorized_review=_AUTHORIZED_REVIEW)
            self._rights_reviews.setdefault(source_id, []).append(review)
            # CRITICAL scope: record an explicit scoped grant; NOT global allow.
            if new in (REUSE_ALLOWED, REUSE_ALLOWED_WITH_CONDITIONS):
                self._rights_grants.setdefault(source_id, []).append(
                    RightsGrant(
                        source_id=source_id,
                        review_id=review.review_id,
                        permitted_use=review.permitted_use or "",
                        jurisdiction=review.jurisdiction or "",
                        applicable_period=_parse_period(review.applicable_period),
                        restrictions=tuple(review.restrictions),
                        unresolved_limitations=tuple(review.unresolved_limitations),
                        proposed_status=new,
                        evidence_ids=tuple(review.evidence_ids),
                        evidence_integrity=tuple(review.evidence_integrity),
                        reviewer_id=review.reviewer_id,
                        reviewer_authority=review.reviewer_authority,
                        reviewer_role=review.reviewer_role,
                        approval_id=review.approval_id,
                        active_period=LegalInterval(
                            start=LegalDate.known(review.reviewed_at.date()),
                            end=LegalDate.not_applicable(),
                        ),
                        revoked=False,
                        granted_at=utc_now(),
                    )
                )
            return updated

    set_rights = set_rights_status

    def rights_reviews(self, source_id: str) -> tuple[RightsReview, ...]:
        """Append-only review history (nothing deleted)."""
        return tuple(self._rights_reviews.get(source_id, ()))

    def rights_grants(self, source_id: str) -> tuple[RightsGrant, ...]:
        return tuple(self._rights_grants.get(source_id, ()))

    def snapshot(self) -> dict:
        """Durable state: sources + append-only reviews + scoped grants."""
        import dataclasses
        return {
            "sources": [dataclasses.asdict(s) for s in self._sources.values()],
            "rights_reviews": {k: [dataclasses.asdict(r) for r in v] for k, v in self._rights_reviews.items()},
            "rights_grants": {k: [g.to_dict() for g in v] for k, v in self._rights_grants.items()},
        }

    @classmethod
    def from_snapshot(cls, snap: dict) -> "SourceRegistry":
        """Restore incl. scoped grants; scoped grants do NOT become global."""
        reg = cls()
        # register sources without rights mutation
        for sd in snap.get("sources", []):
            src = _source_from_dict(sd)
            _validate_source(src)  # F15: re-validate restored source
            reg._sources[src.source_id] = src
        known = set(reg._sources)
        reg._rights_reviews = {
            k: [_review_from_dict(r) for r in v]
            for k, v in snap.get("rights_reviews", {}).items() if k in known
        }
        reg._rights_grants = {
            k: [RightsGrant.from_dict(g) for g in v]
            for k, v in snap.get("rights_grants", {}).items() if k in known
        }
        return reg

    # -- rights gate ------------------------------------------------------
    def check_rights(
        self, source_id: str, *, purpose: str = "import", approval: Approval | None = None,
        now: datetime | None = None, **kwargs,
    ) -> RightsDecision:
        return check_rights(
            self.get(source_id), purpose=purpose, approval=approval, now=now,
            jurisdiction=kwargs.pop("jurisdiction", None),
            as_of=kwargs.pop("as_of", None),
            grants=tuple(self._rights_grants.get(source_id, ())),
            reviews=tuple(self._rights_reviews.get(source_id, ())),
        )

    def rights_gate(self, source_id: str, **kwargs) -> RightsDecision:
        return self.check_rights(source_id, **kwargs)


@dataclass(frozen=True)
class RightsGrant:
    """A scoped, recorded permission linked to an authorized RightsReview.

    A grant is NOT global `REUSE_ALLOWED`: reuse is allowed only when the
    requested source, purpose, jurisdiction, and temporal context match, no
    restriction blocks, and no unresolved limitation exists.  A scoped grant
    never silently becomes unrestricted permission.
    """

    source_id: str
    review_id: str
    permitted_use: str
    jurisdiction: str
    applicable_period: LegalInterval
    restrictions: tuple[str, ...] = ()
    unresolved_limitations: tuple[str, ...] = ()
    proposed_status: RightsStatus = REUSE_ALLOWED
    evidence_ids: tuple[str, ...] = ()
    evidence_integrity: tuple[str, ...] = ()
    reviewer_id: str = ""
    reviewer_authority: str = ""
    reviewer_role: str = ""
    approval_id: str = ""
    # grant active period (when the grant itself is valid); evaluation-time validity
    active_period: LegalInterval | None = None
    # revocation status; a revoked grant never authorizes; newer revocation wins
    revoked: bool = False
    revocation_recorded_at: datetime | None = None
    granted_at: datetime = field(default_factory=utc_now)

    def __post_init__(self) -> None:
        if not isinstance(self.applicable_period, LegalInterval):
            object.__setattr__(self, "applicable_period", _parse_period(self.applicable_period))
        # F8: proposed_status typed; invalid rejected.
        if not isinstance(self.proposed_status, RightsStatus):
            object.__setattr__(self, "proposed_status", RightsStatus(self.proposed_status))
        # active_period typed; missing -> None -> fail closed in matching
        if self.active_period is not None and not isinstance(self.active_period, LegalInterval):
            object.__setattr__(self, "active_period", _parse_period(self.active_period))
        object.__setattr__(self, "granted_at", ensure_utc(self.granted_at))
        if self.revocation_recorded_at is not None:
            object.__setattr__(self, "revocation_recorded_at", ensure_utc(self.revocation_recorded_at))

    def to_dict(self) -> dict:
        return {
            "source_id": self.source_id, "review_id": self.review_id,
            "permitted_use": self.permitted_use, "jurisdiction": self.jurisdiction,
            "applicable_period": _interval_to_dict(self.applicable_period),
            "restrictions": list(self.restrictions),
            "unresolved_limitations": list(self.unresolved_limitations),
            "proposed_status": self.proposed_status.value,
            "evidence_ids": list(self.evidence_ids),
            "evidence_integrity": list(self.evidence_integrity),
            "reviewer_id": self.reviewer_id, "reviewer_authority": self.reviewer_authority,
            "reviewer_role": self.reviewer_role, "approval_id": self.approval_id,
            "active_period": _interval_to_dict(self.active_period) if self.active_period is not None else None,
            "revoked": self.revoked,
            "revocation_recorded_at": self.revocation_recorded_at.isoformat() if self.revocation_recorded_at else None,
            "granted_at": self.granted_at.isoformat(),
        }

    @classmethod
    def from_dict(cls, d: dict) -> "RightsGrant":
        ap = d.get("active_period")
        active_period = _interval_from_dict(ap) if ap is not None else None
        gra = d.get("granted_at")
        granted_at = ensure_utc(datetime.fromisoformat(gra)) if isinstance(gra, str) and gra else utc_now()
        rra = d.get("revocation_recorded_at")
        revocation_recorded_at = ensure_utc(datetime.fromisoformat(rra)) if isinstance(rra, str) and rra else None
        return cls(
            source_id=d["source_id"], review_id=d["review_id"],
            permitted_use=d.get("permitted_use", ""), jurisdiction=d.get("jurisdiction", ""),
            applicable_period=_interval_from_dict(d.get("applicable_period")),
            restrictions=tuple(d.get("restrictions", ())),
            unresolved_limitations=tuple(d.get("unresolved_limitations", ())),
            proposed_status=RightsStatus(d.get("proposed_status", "REUSE_ALLOWED")),
            evidence_ids=tuple(d.get("evidence_ids", ())),
            evidence_integrity=tuple(d.get("evidence_integrity", ())),
            reviewer_id=d.get("reviewer_id", ""), reviewer_authority=d.get("reviewer_authority", ""),
            reviewer_role=d.get("reviewer_role", ""), approval_id=d.get("approval_id", ""),
            active_period=active_period,
            revoked=bool(d.get("revoked", False)),
            revocation_recorded_at=revocation_recorded_at,
            granted_at=granted_at,
        )


def _parse_period(value) -> LegalInterval:
    """Best-effort typed temporal scope; never silently unrestricted."""
    if isinstance(value, LegalInterval):
        return value
    if isinstance(value, str) and value.strip():
        # e.g. "2026+", "2026..2030", "2026"; conservative fallback UNKNOWN.
        s = value.strip()
        try:
            if s.endswith("+"):
                y = s[:-1].strip()
                return LegalInterval(start=LegalDate.known(date(int(y), 1, 1)), end=LegalDate.not_applicable())
            if ".." in s:
                a, b = s.split("..", 1)
                return LegalInterval(
                    start=LegalDate.known(date(int(a.strip()), 1, 1)),
                    end=LegalDate.known(date(int(b.strip()) + 1, 1, 1)),  # half-open [start,end)
                )
            y = int(s)
            return LegalInterval(start=LegalDate.known(date(y, 1, 1)), end=LegalDate.known(date(y + 1, 1, 1)))  # half-open
        except (ValueError, TypeError):
            pass
    # Unknown/invalid scope cannot become unrestricted: indeterminate interval.
    return LegalInterval(start=LegalDate.unknown(), end=LegalDate.unknown())


@dataclass(frozen=True)
class RightsReview:
    """Authorized, auditable reassessment of a source's rights status (OD-RIGHTS).

    Reassessment is explicit, attributed and evidence-backed.  Owner
    submission of a document is NOT a review; no review is automatic.
    Previous prohibition, decision, evidence and review history are
    preserved, never deleted.  A scoped transition is recorded; it does
    not itself grant reuse beyond ``permitted_use``.
    """

    review_id: str
    source_id: str
    previous_status: RightsStatus
    proposed_status: RightsStatus
    evidence_ids: tuple[str, ...]
    evidence_integrity: tuple[str, ...]
    evidence_type: str
    evidence_origin: str
    evidence_date: date | None
    applicable_period: str | None
    permitted_use: str | None
    restrictions: tuple[str, ...] = ()
    jurisdiction: str | None = None
    reviewer_id: str = ""
    reviewer_authority: str = ""
    reviewer_role: str = ""
    reviewed_at: datetime = field(default_factory=utc_now)
    rationale: str = ""
    approval_id: str = ""
    unresolved_limitations: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not self.review_id or not self.source_id:
            raise ValueError("RightsReview requires review_id and source_id")
        if not isinstance(self.previous_status, RightsStatus):
            object.__setattr__(self, "previous_status", RightsStatus(self.previous_status))
        if not isinstance(self.proposed_status, RightsStatus):
            object.__setattr__(self, "proposed_status", RightsStatus(self.proposed_status))
        object.__setattr__(self, "reviewed_at", ensure_utc(self.reviewed_at))
        if not self.reviewer_id.strip() or not self.reviewer_authority.strip() or not self.reviewer_role.strip():
            raise ValueError("RightsReview requires reviewer identity, authority and role")
        if not self.rationale.strip():
            raise ValueError("RightsReview requires reasoned rationale")
        if not self.approval_id.strip():
            raise ValueError("RightsReview requires an approval/authorization reference")
        if not self.evidence_ids:
            raise ValueError("RightsReview requires at least one evidence id")
        if not self.evidence_integrity:
            raise RightsTransitionError("RightsReview requires evidence integrity references (not claimed verified)")


def _require_any_action(approval: Approval, target_id: str, now: datetime | None) -> None:
    """Require a valid explicit approval matching target (action flexible)."""
    if not approval.is_valid(target_id=target_id, now=now):
        raise ApprovalRequiredError(f"valid explicit approval required for target {target_id!r}")


def _source_from_dict(d: dict) -> SourceDocument:
    """Rebuild immutable SourceDocument from a snapshot dict (synthetic-only)."""
    import dataclasses
    fields = {f.name for f in dataclasses.fields(SourceDocument)}
    kwargs = {k: v for k, v in d.items() if k in fields}
    # nested coverage_period
    cp = kwargs.get("coverage_period")
    if isinstance(cp, dict):
        kwargs["coverage_period"] = _interval_from_dict(cp)
    # re-tuple sequence fields
    for k in ("reuse_restrictions", "redistribution_restrictions", "supporting_evidence", "documented_rights", "rights_evidence"):
        if k in kwargs and isinstance(kwargs[k], list):
            kwargs[k] = tuple(kwargs[k])
    # `RightsStatus` coercion for license + commercial
    if "license_or_rights_status" in kwargs and isinstance(kwargs["license_or_rights_status"], str):
        kwargs["license_or_rights_status"] = _coerce_rights(kwargs["license_or_rights_status"])
    if "commercial_use_status" in kwargs and isinstance(kwargs["commercial_use_status"], str):
        kwargs["commercial_use_status"] = kwargs["commercial_use_status"]  # F14: `str`, default "UNKNOWN"; NOT RightsStatus
    if "source_type" in kwargs and isinstance(kwargs["source_type"], str):
        kwargs["source_type"] = SourceType(kwargs["source_type"])
    if "verification_status" in kwargs and isinstance(kwargs["verification_status"], str):
        from temporal_engine.domain import EvidenceVerificationStatus
        kwargs["verification_status"] = EvidenceVerificationStatus(kwargs["verification_status"])
    return SourceDocument(**kwargs)


def _review_from_dict(d: dict) -> "RightsReview":
    """Rebuild immutable RightsReview from snapshot dict (not left as raw dict)."""
    d = dict(d)
    if isinstance(d.get("previous_status"), str):
        d["previous_status"] = RightsStatus(d["previous_status"])
    if isinstance(d.get("proposed_status"), str):
        d["proposed_status"] = RightsStatus(d["proposed_status"])
    for k in ("evidence_ids", "evidence_integrity", "restrictions", "unresolved_limitations"):
        if k in d and isinstance(d[k], list):
            d[k] = tuple(d[k])
    if "applicable_period" in d and isinstance(d["applicable_period"], dict):
        d["applicable_period"] = _interval_from_dict(d["applicable_period"])
    if isinstance(d.get("reviewed_at"), str):
        d["reviewed_at"] = datetime.fromisoformat(d["reviewed_at"])
    if isinstance(d.get("evidence_date"), str):
        d["evidence_date"] = date.fromisoformat(d["evidence_date"])
    fields = {f for f in RightsReview.__dataclass_fields__}
    return RightsReview(**{k: v for k, v in d.items() if k in fields})
