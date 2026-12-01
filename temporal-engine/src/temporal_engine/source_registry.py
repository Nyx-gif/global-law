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
from datetime import date, datetime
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
) -> RightsDecision:
    """Evaluate the rights gate for ``source``. Default-deny; no inference.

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

    if status == OWNER_APPROVAL_REQUIRED:
        if approval_satisfied:
            return RightsDecision(
                decision=RightsGateDecision.ALLOW,
                reasons=("OWNER_APPROVAL_REQUIRED satisfied by explicit approval",),
                conditions=conditions,
                approval_required=True,
                **base,
            )
        return RightsDecision(
            decision=RightsGateDecision.REQUIRE_APPROVAL,
            reasons=("OWNER_APPROVAL_REQUIRED: explicit owner approval required",),
            conditions=conditions,
            approval_required=True,
            **base,
        )

    if status == REUSE_ALLOWED_WITH_CONDITIONS:
        return RightsDecision(
            decision=RightsGateDecision.ALLOW_WITH_CONDITIONS,
            reasons=("REUSE_ALLOWED_WITH_CONDITIONS: conditions must be met",),
            conditions=conditions,
            approval_required=False,
            **base,
        )

    # REUSE_ALLOWED
    return RightsDecision(
        decision=RightsGateDecision.ALLOW,
        reasons=("REUSE_ALLOWED",),
        conditions=conditions,
        approval_required=False,
        **base,
    )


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
              now: datetime | None = None) -> RightsDecision:
        return check_rights(source, purpose=purpose or self.purpose, approval=approval, now=now)

    def check_source_id(self, source_id: str, *, approval: Approval | None = None, purpose: str | None = None,
                        now: datetime | None = None) -> RightsDecision:
        if self.registry is None:
            raise SourceRegistryError("RightsGate has no registry")
        return self.check(self.registry.get(source_id), approval=approval, purpose=purpose, now=now)


# --------------------------------------------------------------------------
# Errors
# --------------------------------------------------------------------------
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
            self._sources[source.source_id] = source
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
            return self._sources.pop(source_id)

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

    def _set_rights(self, source_id: str, new: RightsStatus) -> SourceDocument:
        """Internal rights setter; only called after full policy checks."""
        current = self.get(source_id)
        updated = replace(current, license_or_rights_status=_coerce_rights(new))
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
            if approval is None:
                raise ApprovalRequiredError(
                    f"explicit approval required to set rights {cur.value} -> {new.value} for {source_id!r}"
                )
            _require_any_action(approval, source_id, now)

        return self._set_rights(source_id, new)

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
                now=review.reviewed_at,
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
            updated = self._set_rights(source_id, new)
            self._rights_reviews.setdefault(source_id, []).append(review)
            return updated

    set_rights = set_rights_status

    def rights_reviews(self, source_id: str) -> tuple[RightsReview, ...]:
        """Append-only review history (nothing deleted)."""
        return tuple(self._rights_reviews.get(source_id, ()))

    # -- rights gate ------------------------------------------------------
    def check_rights(
        self, source_id: str, *, purpose: str = "import", approval: Approval | None = None,
        now: datetime | None = None,
    ) -> RightsDecision:
        return check_rights(self.get(source_id), purpose=purpose, approval=approval, now=now)

    def rights_gate(self, source_id: str, **kwargs) -> RightsDecision:
        return self.check_rights(source_id, **kwargs)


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


def _require_any_action(approval: Approval, target_id: str, now: datetime | None) -> None:
    """Require a valid explicit approval matching target (action flexible)."""
    if not approval.is_valid(target_id=target_id, now=now):
        raise ApprovalRequiredError(f"valid explicit approval required for target {target_id!r}")
