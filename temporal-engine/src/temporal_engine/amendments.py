"""Deterministic amendment replay engine.

Replays :class:`~temporal_engine.domain.AmendmentOperation` objects over base
:class:`~temporal_engine.domain.ProvisionVersion` /
:class:`~temporal_engine.domain.InstrumentVersion` records to reconstruct
temporal versions, fully on the public value objects of
:mod:`temporal_engine.domain`.

Guarantees
----------
* **Deterministic.**  Same inputs -> same outputs, byte for byte.  No wall
  clock, no randomness, no input-order dependence.  Corrections are resolved
  first (fixed point, cycle-safe); operations are then applied in a total
  order ``(known effective date, effective date, legal_order,
  source_amendment_id, operation_id, operation_type, target_id)``.  System
  time is *explicit* (``recorded_at``; default :data:`REPLAY_EPOCH`); an
  explicit ``recorded_at``/``transaction_time`` is not a stamp only -- it
  also enters the call's unified known-at ceiling (``min`` with
  ``as_of_transaction`` when both are present), and every known-at
  question in the call -- base-version visibility included -- is judged
  at that ceiling (``None`` = no ceiling).  No version in a result is
  ever stamped after the call's ceiling: a reconstructed version takes
  the explicit system time, and a baseline synthesized for a registered
  provision that carries no version takes it clamped to the ceiling.
  Nothing calls ``utc_now()``.
* **Invalid targets are reported, never silently dropped.**  Operations whose
  ``target_id`` names no known provision/instrument, or that lack required
  payload, get ``ExecutionStatus.INVALID`` + ``ValidationStatus.INVALID``.
* **Conflicts are reported, never silently resolved.**  Incompatible
  operations sharing target + effective slot, ``old_text`` mismatches,
  duplicate operation ids, and contradictory/cyclic corrections get
  ``ExecutionStatus.CONFLICT`` + :class:`ConflictStatus`; conflicting
  operations are not applied; the conflicted target's uncertainty is
  ``UncertaintyStatus.CONFLICTING_SOURCES``.
* **Missing commencement / unknown dates are explicit.**
  ``ExecutionStatus.NOT_APPLIED_UNKNOWN_DATE`` +
  ``UncertaintyStatus.UNKNOWN_EFFECTIVE_DATE``; see
  :class:`CommencementStatus`.  Nothing is applied "just in case".
* **Evidence is preserved.**  Every operation carries evidence (enforced by
  the domain model); evidence ids are propagated; unresolved evidence ids are
  listed in ``missing_evidence``; ``UncertaintyStatus.INSUFFICIENT_EVIDENCE``.
* **Corrections replay deterministically without rewriting history.**
  ``AmendmentOperationType.CORRECT_PREVIOUS_AMENDMENT`` +
  ``corrects_operation_id`` are resolved for validation/conflicts, but the
  legal chain is built from the original operations and each known correction
  appends an overlay version linked by ``correction_of_version_id`` at the
  correction operation's own recorded time.  Correction chains are supported;
  earlier transaction-time beliefs remain reconstructable.  See
  :func:`apply_corrections` for the metadata resolver.
* No real Egyptian (or any other jurisdiction's) legal data; synthetic only.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from enum import Enum
from typing import Mapping, Sequence

from .domain import (
    AddressSource,
    AmendmentInstrument,
    AmendmentOperation,
    AmendmentOperationType,
    CommencementEvent,
    ConditionFulfillment,
    ConflictResolution,
    ConflictStatus,
    DateKnowledge,
    DatePrecision,
    DEFAULT_VARIANT_KIND,
    EvidenceRecord,
    ExecutionStatus,
    InstrumentVersion,
    LegalDate,
    LegalInstrument,
    LegalInterval,
    LegalProvision,
    ProvisionVersion,
    SlotAddress,
    SlotRelation,
    WHOLE_TARGET,
    legal_date_span,
    RepealEvent,
    Reversibility,
    TransactionInterval,
    TransitionalProvision,
    UncertaintyStatus,
    ValidationStatus,
    ensure_utc,
)
# Names preserved by alias: the gate lives in .commencement (single home).
from .commencement import (
    COMMENCEMENT_TYPES as _COMMENCEMENT_TYPES,
    GATE_DATE_STATUSES,
    CommencementStatus,
    commencement_events_after_ceiling as _count_commencement_events_after_ceiling,
    commencement_gate as _commencement_gate,
    condition_fulfillments_after_ceiling as _count_condition_fulfillments_after_ceiling,
    legal_date_kind as _legal_date_kind,
    verified_condition_event_ids,
)
from .corrections import (
    Conflict,
    Correction,
    CorrectionResolution,
    _merge_correction,
    apply_corrections,
    correct_operation,
    resolve_corrections,
)
from .security import Approval, ApprovalRequiredError
from .storage import commencement_events_for, condition_fulfillments_for
from .temporal import (
    MIN_TRANSACTION_TIME,
    REPLAY_EPOCH,
    _op_evidence,
    _operation_dedup_key,
    _operation_recorded_at,
    _require_commencement_sources,
    _require_condition_fulfillment_sources,
    _require_commencements,
    effective_order_date,
    ensure_system_time,
    is_known,
    known_date,
    normalize_text,
    not_applicable_date,
    operation_sort_key,
    unknown_date,
)

__all__ = [
    "ConflictResolution",
    "DEFAULT_VARIANT_KIND",
    "resolve_conflict_as_authorized_reviewer",
    "AmendmentOperationType",
    "ExecutionStatus",
    "ValidationStatus",
    "ConflictStatus",
    "UncertaintyStatus",
    "CommencementStatus",
    "ValidationIssue",
    "OperationApplication",
    "AppliedOperation",
    "Conflict",
    "Correction",
    "CorrectionResolution",
    "CommencementResult",
    "ReplayedProvision",
    "ReplayResult",
    "REPLAY_EPOCH",
    "replay_amendments",
    "replay",
    "replay_operations",
    "apply_amendments",
    "apply_operation",
    "apply_operations",
    "apply_amendment",
    "apply_corrections",
    "resolve_corrections",
    "correct_operation",
    "order_operations",
    "sort_operations",
    "operation_sort_key",
    "effective_order_date",
    "detect_conflicts",
    "validate_operation",
    "is_valid_operation",
    "commencement_of",
    "ordered_operations",
    "PartialOrder",
    "UnorderablePair",
    "OrderingCause",
    "OrderRelation",
    "OrderingDateStrategy",
    "TotalizationStrategy",
    "operation_partial_order",
    "operation_ordering_date",
]


_TEXT_MUTATING = frozenset(
    {
        AmendmentOperationType.REPLACE_TEXT,
        AmendmentOperationType.INSERT_TEXT,
        AmendmentOperationType.DELETE_TEXT,
        AmendmentOperationType.RETROACTIVE_EFFECT,
    }
)

# Operation types that do not mutate provision text.
_NON_TEXT = frozenset(
    {
        AmendmentOperationType.REPEAL_PROVISION,
        AmendmentOperationType.REPEAL_INSTRUMENT,
        AmendmentOperationType.RENUMBER_PROVISION,
        AmendmentOperationType.MOVE_PROVISION,
        AmendmentOperationType.MODIFY_SCOPE,
        AmendmentOperationType.DELAY_COMMENCEMENT,
        AmendmentOperationType.SET_EFFECTIVE_DATE,
        AmendmentOperationType.CORRECT_PREVIOUS_AMENDMENT,
    }
)


# ---------------------------------------------------------------------------
# Result value objects
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ValidationIssue:
    """A single validation problem."""

    code: str
    message: str
    field_name: str | None = None


@dataclass(frozen=True)
class OperationApplication:
    """Outcome of one amendment operation during replay."""

    operation_id: str
    operation_type: AmendmentOperationType
    target_id: str
    source_amendment_id: str
    status: ExecutionStatus
    validation_status: ValidationStatus
    conflict_status: ConflictStatus
    effective_date: LegalDate
    legal_order: int
    evidence_ids: tuple[str, ...]
    evidence_verified: bool
    reason: str = ""
    issues: tuple[ValidationIssue, ...] = ()
    resulting_version_id: str | None = None
    prior_version_id: str | None = None
    corrects_operation_id: str | None = None
    applied_correction_ids: tuple[str, ...] = ()
    commencement_status: CommencementStatus | None = None
    original_text_reference: str | None = None
    resulting_text_reference: str | None = None
    old_text: str | None = None
    new_text: str | None = None
    unknown_effective: bool = False

    @property
    def applied(self) -> bool:
        return self.status == ExecutionStatus.APPLIED


@dataclass(frozen=True)
class AppliedOperation:
    """A standalone :func:`apply_operation` result."""

    application: OperationApplication
    resulting_version: ProvisionVersion | None = None
    resulting_instrument_version: InstrumentVersion | None = None


@dataclass(frozen=True)
class CommencementResult:
    """Commencement analysis for one target.

    ``commencement_date`` is the known legal date, or ``None`` for a
    ``CONDITIONAL`` result: an unresolved conditioned event (or another
    conditional source) has no known commencement date to claim.  The
    conditioned event's appointed date, when representable as a single
    calendar day, is carried separately in ``provisional_date`` as a
    plain ``datetime.date`` with no knowledge/precision semantics, so
    no temporal calculation can consume it as a ``LegalDate``; it is
    display-only provenance for the unresolved condition (STEP12 C1).
    """

    target_id: str
    status: CommencementStatus
    commencement_date: LegalDate | None = None
    condition: str | None = None
    event_ids: tuple[str, ...] = ()
    evidence_ids: tuple[str, ...] = ()
    source_amendment_ids: tuple[str, ...] = ()
    delayed: bool = False
    retroactive: bool = False
    reason: str = ""

    # Structural cause codes, sorted and deduplicated: EVENT_UNKNOWN,
    # OPERATION_UNKNOWN, INSTRUMENT_UNKNOWN, MISSING_AMENDMENT,
    # CONDITION_UNRESOLVED.
    missing_causes: tuple[str, ...] = ()

    # Display-only appointed date of an unresolved conditioned event,
    # as a plain calendar date (STEP12 C1) — never a LegalDate, so no
    # temporal calculation can read it as a known date.  Set only from
    # an unverified conditioned explicit event with a single-DAY date;
    # None when no such event exists or none is representable.
    provisional_date: date | None = None

    # STEP13 ceiling visibility (all five fields display-only; the verdict
    # above already reflects the cut):
    # - ``known_at_ceiling``: the call's ``known_at`` cutoff itself
    #   (``None`` = no ceiling, open analysis).
    # - ``operations_after_ceiling``: target-scoped count of this target's
    #   operations passed in with an explicit ``recorded_at`` after that
    #   ceiling; undated operations are not counted.
    # - ``commencement_events_after_ceiling``: target-scoped count of this
    #   target's commencement events passed in whose explicit
    #   ``recorded_at`` fell after the ceiling (the gate's event cut,
    #   mirrored); undated events are not counted here -- they are not
    #   cut, they surface as ``EVENT_UNKNOWN`` instead.
    # - ``condition_fulfillments_after_ceiling``: target-scoped (through
    #   ``condition_event_id`` naming one of this target's events) count
    #   of the ``ConditionFulfillment`` records passed in whose explicit
    #   ``recorded_at`` fell after the ceiling; undated fulfillments are
    #   not counted here -- they never verify, but not by this cut.
    # - ``base_versions_after_ceiling``: target-scoped count of this
    #   target's base ``ProvisionVersion`` records passed in that the
    #   ceiling filtered out -- ``transaction.known_at(ceiling)`` is
    #   ``False`` for an explicit ``transaction.recorded_at`` after the
    #   ceiling (the same predicate as the replay base filter).  Base
    #   ``InstrumentVersion`` records are not counted: an instrument
    #   version is not attributable to a single target.
    # Every count is 0 when there is no ceiling.
    # Counted cuts and the one cut that cannot occur: the four counts
    # above report every truncation here -- operations, commencement
    # events, condition fulfillments and base versions.  A DELAY
    # overlay stamp above the ceiling cannot be built at all: the
    # overlay stamp is ``max(delay stamp, candidate stamp)`` at
    # ``amendments.py:2445``; a DELAY operation recorded after the
    # ceiling is cut at ``amendments.py:2170`` (an undated operation's
    # sort key only falls back to ``recorded_sys`` at
    # ``amendments.py:2371``); a candidate's clamped implicit stamp
    # never exceeds its predecessor's stamp (``amendments.py:1702``);
    # and base versions are themselves filtered on the ceiling
    # (``amendments.py:1829``) -- as pinned in the docstring of
    # ``test_overlay_stamp_after_the_ceiling_is_impossible_by_construction``.
    known_at_ceiling: datetime | None = None
    operations_after_ceiling: int = 0
    commencement_events_after_ceiling: int = 0
    condition_fulfillments_after_ceiling: int = 0
    base_versions_after_ceiling: int = 0

    @property
    def missing(self) -> bool:
        return self.status in {
            CommencementStatus.MISSING_COMMENCEMENT,
            CommencementStatus.UNKNOWN_COMMENCEMENT,
        }


@dataclass(frozen=True)
class ReplayedProvision:
    """Final reconstructed state of one provision after deterministic replay."""

    provision_id: str
    instrument_id: str
    provision_label: str
    provision_number: str | None
    provision_type: str
    container: str | None
    scope: str | None
    original_text: str
    normalized_text: str
    repealed: bool
    repeal_text: str | None
    repeal_date: LegalDate | None
    partial_repeal: bool
    version_id: str
    base_version_id: str
    applied_operation_ids: tuple[str, ...]
    conflicting_operation_ids: tuple[str, ...]
    invalid_operation_ids: tuple[str, ...]
    correction_operation_ids: tuple[str, ...]
    evidence_ids: tuple[str, ...]
    source_ids: tuple[str, ...]
    uncertainty: UncertaintyStatus
    version_chain: tuple[ProvisionVersion, ...]


@dataclass(frozen=True)
class ReplayResult:
    """Deterministic replay output.  Nothing is hidden; nothing is silent."""

    provisions: tuple[ReplayedProvision, ...]
    versions: tuple[ProvisionVersion, ...]
    applications: tuple[OperationApplication, ...]
    applied: tuple[OperationApplication, ...]
    invalid: tuple[OperationApplication, ...]
    unresolved: tuple[OperationApplication, ...]
    pending: tuple[OperationApplication, ...]
    conflicting: tuple[OperationApplication, ...]
    conflicts: tuple[Conflict, ...]
    corrections: tuple[Correction, ...]
    commencement: tuple[CommencementResult, ...]
    repeals: tuple[RepealEvent, ...]
    transitional: tuple[TransitionalProvision, ...]
    evidence: tuple[EvidenceRecord, ...]
    evidence_ids: tuple[str, ...]
    missing_evidence: tuple[str, ...]
    renumbered: Mapping[str, str]
    moved: Mapping[str, str]
    scope_changes: Mapping[str, str]
    instruments_repealed: tuple[str, ...]
    uncertainty: UncertaintyStatus
    as_of_legal: date | None
    as_of_transaction: datetime | None
    recorded_at: datetime

    def provision(self, provision_id: str) -> ReplayedProvision | None:
        for p in self.provisions:
            if p.provision_id == provision_id:
                return p
        return None

    def evidence_for(self, operation_id: str) -> tuple[str, ...]:
        for a in self.applications:
            if a.operation_id == operation_id:
                return a.evidence_ids
        return ()


# ---------------------------------------------------------------------------
# Ordering + correction resolution
# ---------------------------------------------------------------------------


def _effective_known(op: AmendmentOperation) -> bool:
    d = effective_order_date(op)
    return is_known(d) and d.value is not None


_CORRECT_EFFECTIVE_FROM = "new_effective_date"  # correction overrides target effective


def _operation_known_at(op: AmendmentOperation, fallback: datetime | None) -> datetime | None:
    """Recorded time usable for filtering, or ``None`` when unknown.

    ``fallback`` is only a known time when replay was given an explicit
    ``recorded_at``/``transaction_time``.  Deriving the fallback from an
    ``as_of_transaction`` cutoff would make filtering vacuous for legacy
    operations whose recorded time is unknown.
    """

    recorded = getattr(op, "recorded_at", None)
    if recorded is not None:
        return ensure_system_time(recorded, "operation.recorded_at")
    return fallback


class OrderingDateStrategy(str, Enum):
    """Which date an operation takes when it is ordered."""
    NOMINAL = "NOMINAL"      # the operation's own effective_date
    ADJUSTED = "ADJUSTED"    # retroactive / commencement-adjusted legal effect


class OrderingCause(str, Enum):
    UNKNOWN = "UNKNOWN"
    CONDITIONAL = "CONDITIONAL"
    CONFLICTING = "CONFLICTING"
    NOT_APPLICABLE = "NOT_APPLICABLE"
    BEFORE_RECORD = "BEFORE_RECORD"
    OVERLAPPING_RANGE = "OVERLAPPING_RANGE"


class OrderRelation(str, Enum):
    BEFORE = "BEFORE"
    AFTER = "AFTER"
    EQUAL = "EQUAL"
    UNORDERABLE = "UNORDERABLE"


class TotalizationStrategy(str, Enum):
    """Explicit policy for turning a partial order into a total sequence.

    Only the legacy deterministic tiebreak is implemented.  ``RECORDED`` was
    considered and is deliberately deferred: no caller needs it, and the
    missing-``recorded_at`` policy would be a new owner decision.
    """
    TIEBREAK = "TIEBREAK"


@dataclass(frozen=True)
class UnorderablePair:
    first_id: str
    second_id: str
    cause: OrderingCause


@dataclass(frozen=True)
class PartialOrder:
    operations: tuple[AmendmentOperation, ...]              # canonical identity order, input-order independent
    spans: tuple[tuple[str, date | None, date | None, OrderingCause | None], ...]
    ordered: tuple[AmendmentOperation, ...]                  # deterministic linear extension, not a comparability claim
    unorderable: tuple[UnorderablePair, ...]                 # every undecided pair, with cause; never dropped

    def relation(self, first_id: str, second_id: str) -> tuple[OrderRelation, OrderingCause | None]:
        """Temporal relation of two operations.

        ``EQUAL`` for an operation against itself and for two distinct
        operations only when both carry identical DAY dates.
        """
        spans = {s[0]: (s[1], s[2], s[3]) for s in self.spans}
        try:
            a = spans[first_id]
            b = spans[second_id]
        except KeyError as exc:
            raise KeyError(f"operation {exc.args[0]!r} is not in this partial order") from None
        if first_id == second_id:
            return (OrderRelation.EQUAL, None)
        return _compare_order_spans(a, b)

    def total(self, *, strategy: TotalizationStrategy = TotalizationStrategy.TIEBREAK) -> tuple[AmendmentOperation, ...]:
        """Opt-in total sequence.  ``TIEBREAK`` is the only policy implemented.

        This is a presentation policy, not a legal claim: consult
        ``fully_ordered``/``unorderable`` before treating the order as law.
        Unknown/conditional/... operations sort last exactly as the legacy
        key did and are never applied by replay.
        """
        if strategy is not TotalizationStrategy.TIEBREAK:
            raise ValueError(f"unsupported totalization strategy: {strategy!r}")
        return self.ordered

    @property
    def fully_ordered(self) -> bool:
        return not self.unorderable


def operation_ordering_date(
    op: AmendmentOperation,
    *,
    strategy: OrderingDateStrategy = OrderingDateStrategy.ADJUSTED,
    operations: Sequence[AmendmentOperation] = (),
    commencements: Sequence[CommencementEvent] = (),
    known_at: datetime | None = None,
    gate_cache: dict[tuple[str, str | None], tuple[CommencementStatus | None, LegalDate | None, datetime | None]] | None = None,
    fulfillments: Sequence[ConditionFulfillment] = (),
) -> LegalDate:
    """The date an operation takes under the named strategy.

    ADJUSTED: RETROACTIVE_EFFECT and commencement operations order by a known
    new_effective_date; text operations move to the commencement gate date when
    the gate carries one -- ``KNOWN_COMMENCED`` for a settled commencement and
    ``CONFLICTING`` for a disputed one, whose latest safe date still places the
    text -- and that date is later than their own; corrections never move.
    NOMINAL: effective_order_date (legacy view).

    A ``gate_cache`` must not outlive one fulfillment set: its key does not
    include ``fulfillments``, so a cache built for one set of condition
    records must never be reused for another.
    """
    nominal = effective_order_date(op)
    if strategy is OrderingDateStrategy.NOMINAL:
        return nominal
    if strategy is not OrderingDateStrategy.ADJUSTED:
        raise ValueError(f"unknown ordering date strategy: {strategy!r}")
    if op.operation_type is AmendmentOperationType.RETROACTIVE_EFFECT or op.operation_type in _COMMENCEMENT_TYPES:
        nd = op.new_effective_date
        if nd is not None and is_known(nd):
            return nd
        return nominal
    if op.operation_type is AmendmentOperationType.CORRECT_PREVIOUS_AMENDMENT:
        return nominal
    cache = gate_cache if gate_cache is not None else {}
    op_known_at = _operation_known_at(op, known_at)
    # STEP13 unified ceiling: ``known_at`` caps the per-operation cutoff
    # (``min`` when both are present), it is not only a fallback.  This is
    # the same effective key ``replay_amendments._gate_for`` computes, so
    # the shared gate cache never holds two different verdicts for one
    # (target, effective known_at) pair.
    if op_known_at is not None and known_at is not None:
        op_known_at = min(op_known_at, known_at)
    cache_key = (op.target_id, op_known_at.isoformat() if op_known_at is not None else None)
    if cache_key not in cache:
        cache[cache_key] = _commencement_gate(op.target_id, operations, commencements, known_at=op_known_at, fulfillments=fulfillments)
    gate_status, gate_date, _gate_recorded = cache[cache_key]
    if (
        gate_status in GATE_DATE_STATUSES
        and gate_date is not None
        and is_known(gate_date)
        and is_known(nominal)
        and gate_date.value is not None
        and nominal.value is not None
        and gate_date.value > nominal.value
    ):
        return gate_date
    return nominal


_ORDERING_CAUSE_BY_KNOWLEDGE = {
    DateKnowledge.UNKNOWN: OrderingCause.UNKNOWN,
    DateKnowledge.CONDITIONAL: OrderingCause.CONDITIONAL,
    DateKnowledge.CONFLICTING: OrderingCause.CONFLICTING,
    DateKnowledge.NOT_APPLICABLE: OrderingCause.NOT_APPLICABLE,
    DateKnowledge.BEFORE_RECORD: OrderingCause.BEFORE_RECORD,
}

_CAUSE_PRIORITY: tuple[OrderingCause, ...] = (
    OrderingCause.OVERLAPPING_RANGE,   # highest; only possible with two concrete coarse spans
    OrderingCause.CONFLICTING,
    OrderingCause.CONDITIONAL,
    OrderingCause.UNKNOWN,
    OrderingCause.NOT_APPLICABLE,
    OrderingCause.BEFORE_RECORD,
)
_CAUSE_RANK = {cause: rank for rank, cause in enumerate(_CAUSE_PRIORITY)}


def _dominant_cause(*causes: OrderingCause) -> OrderingCause:
    return min(causes, key=_CAUSE_RANK.__getitem__)


def _ordering_cause(d: LegalDate) -> OrderingCause | None:
    if is_known(d):
        return None
    return _ORDERING_CAUSE_BY_KNOWLEDGE.get(d.knowledge, OrderingCause.UNKNOWN)


def _legal_date_span(
    d: LegalDate,
) -> tuple[date | None, date | None, OrderingCause | None]:
    """[start, end_exclusive) for a known date; (None, None, cause) otherwise."""
    lower, upper = legal_date_span(d)
    if lower is None:
        return (None, None, _ordering_cause(d))
    return (lower, upper, None)


def _compare_order_spans(
    a: tuple[date | None, date | None, OrderingCause | None],
    b: tuple[date | None, date | None, OrderingCause | None],
) -> tuple[OrderRelation, OrderingCause | None]:
    a_start, a_end, a_cause = a
    b_start, b_end, b_cause = b
    if a_cause is not None or b_cause is not None:
        if a_cause is None:
            return (OrderRelation.UNORDERABLE, b_cause)
        if b_cause is None:
            return (OrderRelation.UNORDERABLE, a_cause)
        return (OrderRelation.UNORDERABLE, _dominant_cause(a_cause, b_cause))
    assert a_start is not None and a_end is not None
    assert b_start is not None and b_end is not None
    # EQUAL first: an equal DAY span also satisfies ``a_end <= b_start``.
    if a_start == b_start and a_end == b_end and (a_end - a_start) == timedelta(days=1):
        return (OrderRelation.EQUAL, None)
    if a_end <= b_start:
        return (OrderRelation.BEFORE, None)
    if b_end <= a_start:
        return (OrderRelation.AFTER, None)
    return (OrderRelation.UNORDERABLE, OrderingCause.OVERLAPPING_RANGE)


def _order_total_key(op: AmendmentOperation, span: tuple[date | None, date | None, OrderingCause | None]) -> tuple:
    start, end, cause = span
    if cause is not None or start is None or end is None:
        unknown_rank, start_ord, end_ord = 1, 0, 0
    else:
        unknown_rank, start_ord, end_ord = 0, start.toordinal(), end.toordinal()
    return (
        unknown_rank, start_ord, end_ord,
        op.legal_order, op.source_amendment_id, op.operation_id, op.operation_type.value, op.target_id,
    )


def operation_partial_order(
    operations: Sequence[AmendmentOperation],
    *,
    strategy: OrderingDateStrategy = OrderingDateStrategy.ADJUSTED,
    commencements: Sequence[CommencementEvent] = (),
    known_at: datetime | None = None,
    gate_cache: dict[tuple[str, str | None], tuple[CommencementStatus | None, LegalDate | None, datetime | None]] | None = None,
    fulfillments: Sequence[ConditionFulfillment] = (),
) -> PartialOrder:
    cache = gate_cache if gate_cache is not None else {}
    ops = tuple(sorted(operations, key=operation_sort_key))   # canonical identity order (nominal key, not a legal claim)
    dates = tuple(
        operation_ordering_date(
            op, strategy=strategy, operations=operations, commencements=commencements,
            known_at=known_at, gate_cache=cache, fulfillments=fulfillments,
        )
        for op in ops
    )
    spans = tuple((op.operation_id, *_legal_date_span(d)) for op, d in zip(ops, dates))
    span_by_id = {s[0]: (s[1], s[2], s[3]) for s in spans}
    unorderable: list[UnorderablePair] = []
    for i, a in enumerate(ops):
        for b in ops[i + 1:]:
            relation, cause = _compare_order_spans(span_by_id[a.operation_id], span_by_id[b.operation_id])
            if relation is OrderRelation.UNORDERABLE:
                assert cause is not None
                first, second = sorted((a.operation_id, b.operation_id))
                unorderable.append(UnorderablePair(first, second, cause))
    unorderable.sort(key=lambda p: (p.first_id, p.second_id))
    ordered = tuple(sorted(ops, key=lambda op: _order_total_key(op, span_by_id[op.operation_id])))
    return PartialOrder(operations=ops, spans=spans, ordered=ordered, unorderable=tuple(unorderable))


def order_operations(operations: Sequence[AmendmentOperation]) -> PartialOrder:
    """Ordering on the adjusted legal date by default (see operation_partial_order)."""
    return operation_partial_order(operations)


def sort_operations(operations: Sequence[AmendmentOperation]) -> list[AmendmentOperation]:
    """List wrapper; totalizes with TIEBREAK (see PartialOrder.total)."""
    return list(order_operations(operations).total())


def ordered_operations(operations: Sequence[AmendmentOperation]) -> list[AmendmentOperation]:
    """List wrapper; totalizes with TIEBREAK (see PartialOrder.total)."""
    return list(order_operations(operations).total())


def _corrected_text(
    effective_op: AmendmentOperation,
    prior_text: str,
    *,
    fallback_text: str,
    operation_type: AmendmentOperationType | None = None,
) -> str | None:
    """Derive corrected text for TASK_003B C2 without mutating the original op.

    Returns ``None`` when the corrected operation cannot be reconstructed
    safely from the text that preceded the targeted operation.
    """

    op_type = operation_type or effective_op.operation_type
    if op_type in (AmendmentOperationType.REPLACE_TEXT, AmendmentOperationType.RETROACTIVE_EFFECT):
        if effective_op.old_text is not None:
            if effective_op.old_text not in prior_text:
                return None
            return prior_text.replace(effective_op.old_text, effective_op.new_text or "")
        return effective_op.new_text if effective_op.new_text is not None else fallback_text
    if op_type == AmendmentOperationType.INSERT_TEXT:
        insert = effective_op.insert_text if effective_op.insert_text is not None else (effective_op.new_text or "")
        position = effective_op.payload.get("position") if effective_op.payload else None
        if position in ("prefix", "start"):
            return insert + prior_text
        return prior_text + insert
    if op_type == AmendmentOperationType.DELETE_TEXT:
        if effective_op.delete_text is None:
            return ""
        if effective_op.delete_text not in prior_text:
            return None
        return prior_text.replace(effective_op.delete_text, "")
    return fallback_text


# ---------------------------------------------------------------------------
# Evidence
# ---------------------------------------------------------------------------


def _is_nonempty_str(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------


def validate_operation(
    op: AmendmentOperation,
    known_targets: Sequence[str] = (),
    known_instruments: Sequence[str] = (),
    known_evidence: Sequence[str] = (),
    known_operations: Sequence[str] = (),
    require_known_effective_date: bool = False,
) -> tuple[ValidationIssue, ...]:
    """Validate one operation.  Returns issues; empty tuple = valid.

    Invalid targets (``target_id`` not among known provisions/instruments,
    depending on operation type), missing required payload, unknown operation
    evidence (when a known-evidence set is supplied), and unknown effective
    dates are reported; nothing is silently accepted.
    """

    issues: list[ValidationIssue] = []
    t = op.operation_type

    if not op.operation_id:
        issues.append(ValidationIssue("MISSING_OPERATION_ID", "operation_id is required", "operation_id"))
    if not op.target_id:
        issues.append(ValidationIssue("INVALID_TARGET", "target_id is required", "target_id"))
    if not op.source_amendment_id:
        issues.append(ValidationIssue("MISSING_SOURCE_AMENDMENT", "source_amendment_id is required", "source_amendment_id"))
    if not op.evidence_id and not op.evidence_ids:
        issues.append(ValidationIssue("MISSING_EVIDENCE", "operation requires evidence reference", "evidence_id"))

    known_provs = set(known_targets)
    known_instr = set(known_instruments)

    # Target-kind + existence checks.
    if op.target_id:
        if t == AmendmentOperationType.REPEAL_INSTRUMENT:
            if known_instr and op.target_id not in known_instr and op.target_id not in known_provs:
                issues.append(ValidationIssue("INVALID_TARGET", f"unknown instrument target {op.target_id!r}", "target_id"))
        elif t in _COMMENCEMENT_TYPES:
            if (known_instr or known_provs) and op.target_id not in known_instr and op.target_id not in known_provs:
                issues.append(ValidationIssue("INVALID_TARGET", f"unknown commencement target {op.target_id!r}", "target_id"))
        elif t == AmendmentOperationType.CORRECT_PREVIOUS_AMENDMENT:
            if known_operations and (op.corrects_operation_id or "") not in set(known_operations):
                issues.append(ValidationIssue("INVALID_TARGET", f"unknown correction target {op.corrects_operation_id!r}", "corrects_operation_id"))
        else:
            if (known_provs or known_instr) and op.target_id not in known_provs and op.target_id not in known_instr:
                issues.append(ValidationIssue("INVALID_TARGET", f"unknown target {op.target_id!r}", "target_id"))

    # Correction requirements.
    if t == AmendmentOperationType.CORRECT_PREVIOUS_AMENDMENT:
        if not op.corrects_operation_id:
            issues.append(ValidationIssue("MISSING_CORRECTS_OPERATION_ID", "CORRECT_PREVIOUS_AMENDMENT requires corrects_operation_id", "corrects_operation_id"))
        elif op.corrects_operation_id == op.operation_id:
            issues.append(ValidationIssue("INVALID_TARGET", "correction cannot correct itself", "corrects_operation_id"))

    # Payload requirements per type.
    if t == AmendmentOperationType.REPLACE_TEXT and op.new_text is None:
        issues.append(ValidationIssue("MISSING_NEW_TEXT", "REPLACE_TEXT requires new_text", "new_text"))
    if t == AmendmentOperationType.INSERT_TEXT and (op.insert_text is None and op.new_text is None):
        issues.append(ValidationIssue("MISSING_INSERT_TEXT", "INSERT_TEXT requires insert_text or new_text", "insert_text"))
    if t == AmendmentOperationType.RETROACTIVE_EFFECT and op.new_text is None and not op.payload:
        issues.append(ValidationIssue("MISSING_RETROACTIVE_PAYLOAD", "RETROACTIVE_EFFECT requires new_text or payload", "new_text"))
    if t == AmendmentOperationType.RENUMBER_PROVISION and not _is_nonempty_str(op.new_provision_number):
        issues.append(ValidationIssue("MISSING_NEW_PROVISION_NUMBER", "RENUMBER_PROVISION requires new_provision_number", "new_provision_number"))
    if t == AmendmentOperationType.MOVE_PROVISION and not _is_nonempty_str(op.new_container) and not _is_nonempty_str(op.new_scope):
        issues.append(ValidationIssue("MISSING_NEW_CONTAINER", "MOVE_PROVISION requires new_container or new_scope", "new_container"))
    if t == AmendmentOperationType.MODIFY_SCOPE and not _is_nonempty_str(op.new_scope):
        issues.append(ValidationIssue("MISSING_NEW_SCOPE", "MODIFY_SCOPE requires new_scope", "new_scope"))
    if t in _COMMENCEMENT_TYPES and op.new_effective_date is None and not op.payload:
        issues.append(ValidationIssue("MISSING_NEW_EFFECTIVE_DATE", f"{t.value} requires new_effective_date", "new_effective_date"))

    # Evidence resolution.
    if known_evidence:
        known = set(known_evidence)
        for eid in _op_evidence(op):
            if eid not in known:
                issues.append(ValidationIssue("UNKNOWN_EVIDENCE", f"evidence {eid!r} not found", "evidence_id"))

    # Unknown effective date.
    if require_known_effective_date and not _effective_known(op):
        issues.append(ValidationIssue("UNKNOWN_EFFECTIVE_DATE", "effective date is unknown", "effective_date"))

    return tuple(issues)


def is_valid_operation(op: AmendmentOperation, **kwargs) -> bool:
    return not validate_operation(op, **kwargs)


# ---------------------------------------------------------------------------
# Conflict detection
# ---------------------------------------------------------------------------


def _op_conflict_signature(op: AmendmentOperation) -> tuple:
    """What makes two same-slot operations incompatible."""

    return (
        op.operation_type.value,
        op.new_text,
        op.insert_text,
        op.delete_text,
        op.old_text,
        op.repeal_text,
        op.new_provision_number,
        op.new_container,
        op.new_scope,
        op.new_effective_date.value.isoformat() if (op.new_effective_date and op.new_effective_date.value) else None,
        tuple(sorted(op.payload.items())),
    )


_TEXT_SLOT_TYPES = frozenset({
    AmendmentOperationType.REPLACE_TEXT,
    AmendmentOperationType.DELETE_TEXT,
    AmendmentOperationType.RETROACTIVE_EFFECT,
})
_REPEAL_TYPES = frozenset({
    AmendmentOperationType.REPEAL_PROVISION,
    AmendmentOperationType.REPEAL_INSTRUMENT,
})
_METADATA_TYPES = frozenset({
    AmendmentOperationType.RENUMBER_PROVISION,
    AmendmentOperationType.MOVE_PROVISION,
    AmendmentOperationType.MODIFY_SCOPE,
})


def _slot_relation(a: AmendmentOperation, b: AmendmentOperation) -> SlotRelation:
    a_meta = a.operation_type in _METADATA_TYPES
    b_meta = b.operation_type in _METADATA_TYPES
    if a_meta or b_meta:
        if a_meta and b_meta:
            return (
                SlotRelation.EQUAL
                if a.operation_type is b.operation_type
                else SlotRelation.DISJOINT
            )
        meta, other = (a, b) if a_meta else (b, a)
        if other.operation_type in _REPEAL_TYPES or other.slot_address == WHOLE_TARGET:
            return SlotRelation.CONTAINS if meta is a else SlotRelation.CONTAINED
        # Metadata is a field-level operation, not a document position.  Only a
        # repeal or an explicit SlotAddress(()) (handled above) covers it; a
        # specific or unaddressed document op does not.
        return SlotRelation.DISJOINT
    a_whole = a.operation_type in _REPEAL_TYPES or a.slot_address == WHOLE_TARGET
    b_whole = b.operation_type in _REPEAL_TYPES or b.slot_address == WHOLE_TARGET
    if a_whole and b_whole:
        return SlotRelation.EQUAL
    if a_whole:
        return SlotRelation.CONTAINS
    if b_whole:
        return SlotRelation.CONTAINED
    if a.slot_address is None or b.slot_address is None:
        return SlotRelation.UNKNOWN
    return a.slot_address.relation(b.slot_address)


def _h6_group(op: AmendmentOperation) -> tuple[str, object]:
    if op.slot_address is not None:
        return ("address", op.slot_address)
    return ("text", op.old_text)


def _same_slot_conflict(a: AmendmentOperation, b: AmendmentOperation, kind: str, detail: str, *, conflict_status: ConflictStatus = ConflictStatus.CONFLICTING_SOURCES) -> Conflict:
    ids = tuple(sorted((a.operation_id, b.operation_id)))
    status = conflict_status
    description_detail = detail
    if conflict_status is ConflictStatus.CONFLICTING_SOURCES and (
        a.address_source is AddressSource.DERIVED or b.address_source is AddressSource.DERIVED
    ):
        kind = f"{kind}_PROVISIONAL"
        status = ConflictStatus.POSSIBLE_CONFLICT
        description_detail = f"{detail} (provisional: address is DERIVED)"
    return Conflict(
        conflict_id=f"{kind.lower()}:{a.target_id}:{ids[0]}:{ids[1]}",
        kind=kind,
        target_id=a.target_id,
        operation_ids=ids,
        description=f"operations {ids[0]!r} and {ids[1]!r} on target {a.target_id!r}: {description_detail}",
        conflict_status=status,
        evidence_ids=tuple(sorted(set(_op_evidence(a) + _op_evidence(b)))),
        source_amendment_ids=tuple(sorted({a.source_amendment_id, b.source_amendment_id})),
    )


def _slot_unknown_conflict(a: AmendmentOperation, b: AmendmentOperation) -> Conflict:
    if a.address_source is AddressSource.DERIVED or b.address_source is AddressSource.DERIVED:
        return _same_slot_conflict(
            a, b, "SLOT_UNKNOWN_PROVISIONAL",
            "slot address unknown and derived; not applied pending slot identity (provisional)",
            conflict_status=ConflictStatus.POSSIBLE_CONFLICT,
        )
    return _same_slot_conflict(
        a, b, "SLOT_UNKNOWN",
        "slot address unknown (unaddressed or gapped); not applied pending slot identity",
        conflict_status=ConflictStatus.POSSIBLE_CONFLICT,
    )


def detect_conflicts(
    operations: Sequence[AmendmentOperation],
    *,
    strategy: OrderingDateStrategy = OrderingDateStrategy.ADJUSTED,
    commencements: Sequence[CommencementEvent] = (),
    known_at: datetime | None = None,
    fulfillments: Sequence[ConditionFulfillment] = (),
) -> tuple[Conflict, ...]:
    """Conflicts on the modified position: same slot and the order does not decide."""
    partial = operation_partial_order(
        operations, strategy=strategy, commencements=commencements, known_at=known_at, fulfillments=fulfillments
    )
    candidates = [
        op for op in partial.operations
        if op.operation_type not in _COMMENCEMENT_TYPES
        and op.operation_type is not AmendmentOperationType.CORRECT_PREVIOUS_AMENDMENT
    ]
    conflicts: list[Conflict] = []
    for i, a in enumerate(candidates):
        for b in candidates[i + 1:]:
            if a.operation_id == b.operation_id or a.target_id != b.target_id:
                continue
            relation, cause = partial.relation(a.operation_id, b.operation_id)
            if relation is OrderRelation.UNORDERABLE and cause is OrderingCause.UNKNOWN:
                continue                      # unknown date is not a slot judgment
            if relation is OrderRelation.EQUAL and a.legal_order != b.legal_order:
                continue                      # editorial order decides
            if _op_conflict_signature(a) == _op_conflict_signature(b):
                continue                      # identical effect: nothing to decide (amendment 7)
            slot = _slot_relation(a, b)
            if slot is SlotRelation.DISJOINT:
                continue
            if slot is SlotRelation.UNKNOWN:
                if relation in (OrderRelation.UNORDERABLE, OrderRelation.EQUAL):
                    conflicts.append(_slot_unknown_conflict(a, b))
                continue                      # BEFORE/AFTER is decided; no new conflict surface
            # ---- same slot: the existing order-rule table, unchanged ----
            if relation is OrderRelation.UNORDERABLE:
                assert cause is not None
                conflicts.append(_same_slot_conflict(
                    a, b, "SAME_SLOT_UNORDERABLE",
                    f"order is undecidable ({cause.value}); neither operation is applied",
                ))
            elif relation is OrderRelation.EQUAL:
                conflicts.append(_same_slot_conflict(
                    a, b, "SAME_SLOT_AMBIGUOUS",
                    "same adjusted legal date and same legal_order with different effects",
                ))
            else:
                earlier, later = (a, b) if relation is OrderRelation.BEFORE else (b, a)
                if earlier.operation_type in _REPEAL_TYPES and later.operation_type in _TEXT_SLOT_TYPES:
                    conflicts.append(_same_slot_conflict(
                        a, b, "SAME_SLOT_INCOMPATIBLE",
                        "a repeal precedes a later amendment of the same position",
                    ))

    # H6: alternate successors to the same baseline, even when their adjusted
    # dates are ordered.  Hybrid grouping: by slot address when present,
    # otherwise by old_text exactly as before; mixed pairs never group.
    baseline_groups: dict[tuple[str, int, tuple[str, object]], list[AmendmentOperation]] = {}
    for op in partial.operations:
        if op.operation_type is not AmendmentOperationType.REPLACE_TEXT:
            continue
        if op.slot_address is None and op.old_text is None:
            continue
        baseline_groups.setdefault((op.target_id, op.legal_order, _h6_group(op)), []).append(op)
    for (target_id, legal_order, _group_key), group in sorted(
        baseline_groups.items(),
        key=lambda item: (item[0][0], item[0][1], item[0][2][0], repr(item[0][2][1])),
    ):
        for i, a in enumerate(group):
            for b in group[i + 1:]:
                relation, _cause = partial.relation(a.operation_id, b.operation_id)
                if relation not in (OrderRelation.BEFORE, OrderRelation.AFTER):
                    continue  # EQUAL/overlap is the slot rule's job; do not double-report
                if a.new_text == b.new_text:
                    continue
                ids = tuple(sorted((a.operation_id, b.operation_id)))
                provisional = (
                    a.address_source is AddressSource.DERIVED
                    or b.address_source is AddressSource.DERIVED
                )
                conflicts.append(Conflict(
                    conflict_id=f"cross-slot-baseline:{target_id}:{legal_order}:{ids[0]}:{ids[1]}",
                    kind="CONFLICTING_EFFECTIVE_DATES_PROVISIONAL" if provisional else "CONFLICTING_EFFECTIVE_DATES",
                    target_id=target_id,
                    operation_ids=ids,
                    description=(
                        f"operations {ids[0]!r} and {ids[1]!r} claim alternate replacements "
                        f"of the same baseline text on target {target_id!r} at different adjusted legal dates"
                        + (" (provisional: address is DERIVED)" if provisional else "")
                    ),
                    conflict_status=ConflictStatus.POSSIBLE_CONFLICT if provisional else ConflictStatus.CONFLICTING_SOURCES,
                    evidence_ids=tuple(sorted(set(_op_evidence(a) + _op_evidence(b)))),
                    source_amendment_ids=tuple(sorted({a.source_amendment_id, b.source_amendment_id})),
                ))
    return tuple(sorted(conflicts, key=lambda c: c.conflict_id))


def resolve_conflict_as_authorized_reviewer(
    conflict: Conflict,
    *,
    reviewer_id: str,
    reviewer_authority: str,
    reviewer_role: str,
    rationale: str,
    evidence_refs: Sequence[str],
    source_versions: Sequence[str],
    approval: Approval,
    resolved_at: datetime,
) -> tuple[Conflict, ConflictResolution]:
    """Resolve a conflict through an authorized human reviewer.

    OD-LEGAL-001..006: resolution is explicit, attributed, and gated by a
    valid ``Approval`` for the ``resolve_conflict`` action on this conflict.
    The system never resolves conflicts automatically and never lets an
    arbitrary actor self-approve: the approval actor must be the reviewer
    and must carry the recorded authority.
    """
    if conflict.conflict_status in (
        ConflictStatus.RESOLVED_BY_AUTHORIZED_REVIEWER,
        ConflictStatus.RESOLVED_BY_OWNER,
    ):
        raise ValueError(
            f"conflict {conflict.conflict_id} already has resolution status "
            f"{conflict.conflict_status.value}"
        )
    if approval.actor != reviewer_id:
        raise ApprovalRequiredError(
            "approval actor must be the reviewer resolving the conflict"
        )
    approval.require(
        action="resolve_conflict",
        target_id=conflict.conflict_id,
        require_scope=reviewer_authority,
        now=resolved_at,  # A3: expiry checked at resolution time, not wall-clock
    )
    # A5: no wildcard scope; approval scope must match reviewer authority,
    # and a non-empty approval_id is mandatory for the audit trail.
    if approval.scope == "*" or approval.scope != reviewer_authority:
        raise ApprovalRequiredError(
            "approval scope must exactly match reviewer authority (no wildcard)"
        )
    if not approval.approval_id:
        raise ApprovalRequiredError("approval_id is required")
    if not reviewer_role.strip() or not reviewer_authority.strip():
        raise ValueError("reviewer role and authority are required")
    if not rationale.strip():
        raise ValueError("resolution rationale is required")
    if not evidence_refs:
        raise ValueError("at least one evidence reference is required")
    if not source_versions:
        raise ValueError("at least one source version is required")

    resolution = ConflictResolution(
        resolution_id=f"resolution-{conflict.conflict_id}",
        conflict_id=conflict.conflict_id,
        reviewer_id=reviewer_id,
        reviewer_authority=reviewer_authority,
        reviewer_role=reviewer_role,
        resolved_at=resolved_at,
        rationale=rationale,
        evidence_refs=tuple(evidence_refs),
        source_versions=tuple(source_versions),
        previous_status=conflict.conflict_status,
        approval_id=approval.approval_id,
    )
    resolved = replace(
        conflict,
        conflict_status=ConflictStatus.RESOLVED_BY_AUTHORIZED_REVIEWER,
        resolution=resolution.resolution_id,
    )
    return resolved, resolution


# ---------------------------------------------------------------------------
# Commencement
# ---------------------------------------------------------------------------


def commencement_of(
    target_id: str,
    *,
    instrument: LegalInstrument | None = None,
    amendment: AmendmentInstrument | None = None,
    commencements: Sequence[CommencementEvent] = (),
    operations: Sequence[AmendmentOperation] = (),
    amendments: Sequence[AmendmentInstrument] = (),
    instruments: Sequence[LegalInstrument] = (),
    as_of_legal: date | None = None,
    known_at: datetime | None = None,
    fulfillments: Sequence[ConditionFulfillment] = (),
    base_versions: Sequence[ProvisionVersion | InstrumentVersion] = (),
) -> CommencementResult:
    """Determine commencement status for ``target_id``.  Missing is explicit.

    Precedence (deterministic): explicit :class:`CommencementEvent`s, then
    ``SET_EFFECTIVE_DATE``/``DELAY_COMMENCEMENT`` operations, then
    :class:`LegalInstrument`/:class:`AmendmentInstrument` fields.  Conflicting
    sources -> ``CommencementStatus.CONFLICTING``.  Nothing -> ``MISSING_COMMENCEMENT``.
    ``known_at`` is the caller's system-time cutoff: events recorded after it
    are not known yet and contribute nothing; an event with unknown recorded
    time is missing, never "known".

    ``base_versions``, when passed, feeds only the display-only
    ``base_versions_after_ceiling`` count: this target's base
    ``ProvisionVersion`` records the ceiling filtered out (explicit
    transaction stamp after ``known_at``; the replay base filter's
    predicate).  Base ``InstrumentVersion`` records are never counted
    -- an instrument version is not attributable to a single target.
    Omitting ``base_versions`` counts 0 and changes no verdict.

    ``KNOWN_WITH_UNKNOWN_COMMENCEMENT`` means a concrete date is known while at
    least one source is unknown; the date is the earliest known date and the
    status is analysis, not a safety gate.  The gate's
    ``UNKNOWN_COMMENCEMENT`` is a fail-closed verdict with no date and is never
    returned here.
    """

    # STEP13 ceiling visibility, computed once at the top and carried by
    # every result below: the caller's ``known_at`` and how many of the
    # this target's operations passed in were recorded after it (0 without a ceiling).
    _known_at_ceiling = known_at
    _operations_after_ceiling = (
        sum(
            1
            for _op in operations
            if getattr(_op, "target_id", None) == target_id and getattr(_op, "recorded_at", None) is not None
            and ensure_utc(_op.recorded_at) > known_at
        )
        if known_at is not None
        else 0
    )
    # The records the ceiling cut invisibly (PR #3 review item 4): this
    # target's commencement events, and this target's conditioned events'
    # fulfillment records, each with an explicit ``recorded_at`` after
    # ``known_at`` -- the same strict-``>`` cut the gate applies above.
    # One opinion on the cut, in .commencement: the selector and the query
    # door call the same two functions, so the doors cannot disagree.
    _commencement_events_after_ceiling = _count_commencement_events_after_ceiling(
        target_id, commencements, known_at
    )
    _condition_fulfillments_after_ceiling = _count_condition_fulfillments_after_ceiling(
        target_id, commencements, fulfillments, known_at
    )
    # Base versions cut by the ceiling (the same predicate as the replay
    # base filter at the ``known_at(ceiling)`` check): a
    # ``ProvisionVersion`` for this target whose explicit transaction
    # stamp is after ``known_at``, so ``known_at(ceiling)`` is False.
    # ``InstrumentVersion`` records are excluded -- not attributable
    # to a single target.
    _base_versions_after_ceiling = (
        sum(
            1
            for _bv in base_versions
            if isinstance(_bv, ProvisionVersion)
            and _bv.provision_id == target_id
            and not _bv.transaction.known_at(known_at)
            and ensure_utc(_bv.transaction.recorded_at) > known_at
        )
        if known_at is not None
        else 0
    )

    evidence_ids: list[str] = []
    source_amendments: list[str] = []
    event_ids: list[str] = []
    delayed = False
    retroactive = False
    conditions: list[str] = []

    known_dates: list[LegalDate] = []
    operation_known_dates: list[LegalDate] = []
    provisional_dates: list[date] = []
    missing_flag = False
    missing_causes: set[str] = set()
    conditional_flag = False
    conflicting_flag = False
    npa_flag = False

    # 1. explicit commencement events for this target
    verified_ids = verified_condition_event_ids(
        commencements, fulfillments, known_at
    )
    for ev in sorted(
        [e for e in commencements if e.target_id == target_id],
        key=lambda e: (e.event_id,),
    ):
        if (
            ev.recorded_at is not None
            and known_at is not None
            and ensure_utc(ev.recorded_at) > known_at
        ):
            continue
        condition_text = getattr(ev, "condition", None)
        condition_unresolved = bool(condition_text) and ev.event_id not in verified_ids
        if condition_text:
            conditions.append(condition_text)
        if condition_unresolved:
            conditional_flag = True
            missing_flag = True
            missing_causes.add("CONDITION_UNRESOLVED")
        if ev.recorded_at is None:
            missing_flag = True
            missing_causes.add("EVENT_UNKNOWN")
            continue
        event_ids.append(ev.event_id)
        if ev.evidence_id:
            evidence_ids.append(ev.evidence_id)
        if ev.source_amendment_id:
            source_amendments.append(ev.source_amendment_id)
        if ev.unknown_date:
            missing_flag = True
            missing_causes.add("EVENT_UNKNOWN")
            continue
        if condition_unresolved:
            # STEP12 C1: the appointed date of an unverified conditioned
            # event is display-only provenance, kept OUT of known_dates.
            # It is a single calendar date only when the event date has a
            # value at DAY precision; coarser precision (or no value)
            # contributes nothing and the CONDITION_UNRESOLVED cause
            # remains the visible signal.  Events excluded above (unknown
            # recorded time / unknown date) contribute no provisional date.
            appointed = ev.commencement_date
            if (
                appointed.value is not None
                and appointed.precision is DatePrecision.DAY
            ):
                provisional_dates.append(appointed.value)
        kind = _legal_date_kind(ev.commencement_date)
        if kind == CommencementStatus.KNOWN_COMMENCED:
            if not condition_unresolved:
                known_dates.append(ev.commencement_date)
        elif kind == CommencementStatus.NOT_APPLICABLE:
            npa_flag = True
        elif kind == CommencementStatus.CONFLICTING:
            conflicting_flag = True
        elif kind == CommencementStatus.CONDITIONAL:
            conditional_flag = True
        else:
            missing_flag = True
            missing_causes.add("EVENT_UNKNOWN")

    # 2. commencement-affecting operations
    commencement_ops = [
        o for o in operations
        if o.target_id == target_id and o.operation_type in _COMMENCEMENT_TYPES
    ]
    for op in operation_partial_order(
        commencement_ops, strategy=OrderingDateStrategy.NOMINAL
    ).total(strategy=TotalizationStrategy.TIEBREAK):
        # STEP13 site 3: mirror of the gate's operation cut
        # (commencement.py:223-225, with the same ``_operation_known_at``
        # the gate path uses).  An operation known only after ``known_at``
        # is not yet known to this analysis: it contributes no known date
        # and no missing cause, exactly as the gate skips it.  An undated
        # operation falls back to ``known_at`` itself here, so it stays
        # visible at the ceiling -- the same fallback the replay
        # application loop now uses for commencement operations (PR #3
        # review item 3), so both doors judge it alike.
        _op_known_at = _operation_known_at(op, known_at)
        if known_at is not None and _op_known_at is not None and _op_known_at > known_at:
            continue
        source_amendments.append(op.source_amendment_id)
        evidence_ids.extend(_op_evidence(op))
        if op.operation_type == AmendmentOperationType.DELAY_COMMENCEMENT:
            delayed = True
        nd = op.new_effective_date
        if nd is None:
            missing_flag = True
            missing_causes.add("OPERATION_UNKNOWN")
            continue
        kind = _legal_date_kind(nd)
        if kind == CommencementStatus.KNOWN_COMMENCED:
            operation_known_dates.append(nd)
        elif kind == CommencementStatus.CONDITIONAL:
            conditional_flag = True
        elif kind == CommencementStatus.CONFLICTING:
            conflicting_flag = True
        elif kind == CommencementStatus.NOT_APPLICABLE:
            npa_flag = True
        else:
            missing_flag = True
            missing_causes.add("OPERATION_UNKNOWN")

    # Leader's two-delay decision (mirrors ``commencement_uncertainty``
    # in temporal.py): DELAY_COMMENCEMENT/SET_EFFECTIVE_DATE operations
    # contribute only their single latest visible known date (max over
    # the operations the ceiling cut above left visible), so sequential
    # delays/sets never dispute each other; each commencement event
    # still counts separately above, and that one operation date can
    # dispute an event date.  Conflict below is over the pooled
    # distinct dates.  A valueless known-kind date (BEFORE_RECORD)
    # keeps its previous contribution when no valued date exists.
    _valued_operation_dates = [
        d for d in operation_known_dates if d.value is not None
    ]
    if _valued_operation_dates:
        known_dates.append(max(_valued_operation_dates, key=lambda d: d.value))
    elif operation_known_dates:
        known_dates.extend(operation_known_dates)

    # 3. instrument / amendment fields
    inst = instrument
    if inst is None:
        inst = next((i for i in instruments if i.instrument_id == target_id), None)
    if inst is not None:
        # Examine both fields: the first known field supplies the date (the same
        # commencement_date-first preference), and an unknown in either field
        # makes the determination incomplete.  NPA/CONFLICTING/CONDITIONAL keep
        # their previous effect only until a known date is chosen.
        known_picked = False
        for d in (inst.commencement_date, inst.effective_date):
            kind = _legal_date_kind(d)
            if kind == CommencementStatus.KNOWN_COMMENCED:
                if not known_picked:
                    known_dates.append(d)
                    known_picked = True
            elif kind == CommencementStatus.UNKNOWN_COMMENCEMENT:
                missing_flag = True
                missing_causes.add("INSTRUMENT_UNKNOWN")
            elif not known_picked:
                if kind == CommencementStatus.NOT_APPLICABLE:
                    npa_flag = True
                elif kind == CommencementStatus.CONFLICTING:
                    conflicting_flag = True
                elif kind == CommencementStatus.CONDITIONAL:
                    conditional_flag = True
    am = amendment
    if am is None:
        am = next((a for a in amendments if a.amendment_id == target_id), None)
    if am is not None:
        if am.source_id:
            source_amendments.append(am.source_id)
        evidence_ids.extend(am.evidence_ids)
        kind = _legal_date_kind(am.effective_date)
        if kind == CommencementStatus.KNOWN_COMMENCED:
            known_dates.append(am.effective_date)
        elif kind == CommencementStatus.CONFLICTING:
            conflicting_flag = True
        elif kind == CommencementStatus.CONDITIONAL:
            conditional_flag = True
        elif kind == CommencementStatus.NOT_APPLICABLE:
            npa_flag = True
        else:
            missing_flag = True
            missing_causes.add("MISSING_AMENDMENT")

    # 4. retroactive effect operations targeting this target
    for op in operations:
        if op.target_id == target_id and op.operation_type == AmendmentOperationType.RETROACTIVE_EFFECT:
            retroactive = True

    # resolve status
    evidence = tuple(sorted(set(evidence_ids)))
    sources = tuple(sorted(set(source_amendments)))
    events = tuple(sorted(set(event_ids)))
    condition = conditions[0] if conditions else None
    causes = tuple(sorted(missing_causes))
    # STEP12 C1: several unresolved conditioned events contribute one
    # display date — the earliest provisional, mirroring the known_dates
    # rule below (earliest known date wins).  Order-independent.
    provisional_date = min(provisional_dates) if provisional_dates else None

    # conflicting concrete dates among sources
    distinct_known = {d.value for d in known_dates if d.value is not None}
    if conflicting_flag or len(distinct_known) > 1:
        return CommencementResult(
            target_id=target_id,
            status=CommencementStatus.CONFLICTING,
            commencement_date=_conflicting_legal_date(),
            condition=condition,
            event_ids=events,
            evidence_ids=evidence,
            source_amendment_ids=sources,
            delayed=delayed,
            retroactive=retroactive,
            reason="conflicting commencement information",
            missing_causes=causes,
            provisional_date=provisional_date,
            known_at_ceiling=_known_at_ceiling,
            operations_after_ceiling=_operations_after_ceiling,
            commencement_events_after_ceiling=_commencement_events_after_ceiling,
            condition_fulfillments_after_ceiling=_condition_fulfillments_after_ceiling,
            base_versions_after_ceiling=_base_versions_after_ceiling,
        )

    if known_dates:
        # earliest known commencement wins deterministically
        known_dates.sort(key=lambda d: (d.value is None, d.value or date.max))
        chosen = known_dates[0]
        assert chosen.value is not None
        if missing_flag:
            # A known date beside an unknown source is not certainty: keep the
            # date visible and say the determination is incomplete.
            not_yet = as_of_legal is not None and chosen.value > as_of_legal
            return CommencementResult(
                target_id=target_id,
                status=CommencementStatus.KNOWN_WITH_UNKNOWN_COMMENCEMENT,
                commencement_date=chosen,
                condition=condition,
                event_ids=events,
                evidence_ids=evidence,
                source_amendment_ids=sources,
                delayed=delayed,
                retroactive=retroactive,
                reason=(
                    "commencement after as_of_legal; unknown commencement sources present"
                    if not_yet
                    else "known commencement date; unknown commencement sources present"
                ),
                missing_causes=causes,
                provisional_date=provisional_date,
                known_at_ceiling=_known_at_ceiling,
                operations_after_ceiling=_operations_after_ceiling,
                commencement_events_after_ceiling=_commencement_events_after_ceiling,
                condition_fulfillments_after_ceiling=_condition_fulfillments_after_ceiling,
            base_versions_after_ceiling=_base_versions_after_ceiling,
            )
        if as_of_legal is not None and chosen.value > as_of_legal:
            status = CommencementStatus.NOT_YET_COMMENCED
        else:
            status = CommencementStatus.KNOWN_COMMENCED
        return CommencementResult(
            target_id=target_id,
            status=status,
            commencement_date=chosen,
            condition=condition,
            event_ids=events,
            evidence_ids=evidence,
            source_amendment_ids=sources,
            delayed=delayed,
            retroactive=retroactive,
            reason="known commencement date" if status == CommencementStatus.KNOWN_COMMENCED else "commencement after as_of_legal",
            missing_causes=causes,
            provisional_date=provisional_date,
            known_at_ceiling=_known_at_ceiling,
            operations_after_ceiling=_operations_after_ceiling,
            commencement_events_after_ceiling=_commencement_events_after_ceiling,
            condition_fulfillments_after_ceiling=_condition_fulfillments_after_ceiling,
            base_versions_after_ceiling=_base_versions_after_ceiling,
        )

    if npa_flag:
        return CommencementResult(
            target_id=target_id,
            status=CommencementStatus.NOT_APPLICABLE,
            commencement_date=not_applicable_date(),
            condition=condition,
            event_ids=events,
            evidence_ids=evidence,
            source_amendment_ids=sources,
            delayed=delayed,
            retroactive=retroactive,
            missing_causes=causes,
            provisional_date=provisional_date,
            known_at_ceiling=_known_at_ceiling,
            operations_after_ceiling=_operations_after_ceiling,
            commencement_events_after_ceiling=_commencement_events_after_ceiling,
            condition_fulfillments_after_ceiling=_condition_fulfillments_after_ceiling,
            base_versions_after_ceiling=_base_versions_after_ceiling,
        )

    if conditional_flag:
        # STEP12 C1: no known date is claimed for a conditional result.
        # The appointed date of an unresolved conditioned event, when
        # representable, lives only in provisional_date (plain date).
        return CommencementResult(
            target_id=target_id,
            status=CommencementStatus.CONDITIONAL,
            commencement_date=None,
            condition=condition,
            event_ids=events,
            evidence_ids=evidence,
            source_amendment_ids=sources,
            delayed=delayed,
            retroactive=retroactive,
            reason="commencement conditional",
            missing_causes=causes,
            provisional_date=provisional_date,
            known_at_ceiling=_known_at_ceiling,
            operations_after_ceiling=_operations_after_ceiling,
            commencement_events_after_ceiling=_commencement_events_after_ceiling,
            condition_fulfillments_after_ceiling=_condition_fulfillments_after_ceiling,
            base_versions_after_ceiling=_base_versions_after_ceiling,
        )

    if missing_flag:
        return CommencementResult(
            target_id=target_id,
            status=CommencementStatus.MISSING_COMMENCEMENT,
            commencement_date=unknown_date(),
            condition=condition,
            event_ids=events,
            evidence_ids=evidence,
            source_amendment_ids=sources,
            delayed=delayed,
            retroactive=retroactive,
            reason="commencement date unknown",
            missing_causes=causes,
            provisional_date=provisional_date,
            known_at_ceiling=_known_at_ceiling,
            operations_after_ceiling=_operations_after_ceiling,
            commencement_events_after_ceiling=_commencement_events_after_ceiling,
            condition_fulfillments_after_ceiling=_condition_fulfillments_after_ceiling,
            base_versions_after_ceiling=_base_versions_after_ceiling,
        )

    return CommencementResult(
        target_id=target_id,
        status=CommencementStatus.MISSING_COMMENCEMENT,
        commencement_date=unknown_date(original_text="no commencement information"),
        condition=condition,
        event_ids=events,
        evidence_ids=evidence,
        source_amendment_ids=sources,
        delayed=delayed,
        retroactive=retroactive,
        reason="no commencement information found; missing commencement is not 'in force'",
        missing_causes=causes,
        provisional_date=provisional_date,
        known_at_ceiling=_known_at_ceiling,
        operations_after_ceiling=_operations_after_ceiling,
        commencement_events_after_ceiling=_commencement_events_after_ceiling,
        condition_fulfillments_after_ceiling=_condition_fulfillments_after_ceiling,
        base_versions_after_ceiling=_base_versions_after_ceiling,
    )


def _conflicting_legal_date(original_text: str | None = None) -> LegalDate:
    return LegalDate(value=None, precision=DatePrecision.UNKNOWN, knowledge=DateKnowledge.CONFLICTING, original_text=original_text)


# ---------------------------------------------------------------------------
# Repeal conversion
# ---------------------------------------------------------------------------


def _repeal_event_to_operation(
    ev: RepealEvent,
    known_instruments: set[str],
) -> AmendmentOperation:
    target_is_instrument = ev.target_id in known_instruments
    op_type = AmendmentOperationType.REPEAL_INSTRUMENT if target_is_instrument else AmendmentOperationType.REPEAL_PROVISION
    payload = {"partial": "true"} if ev.partial else {}
    if ev.affected_text_reference:
        payload["affected_text_reference"] = ev.affected_text_reference
    return AmendmentOperation(
        operation_id=ev.event_id,
        operation_type=op_type,
        target_id=ev.target_id,
        source_amendment_id=ev.source_amendment_id,
        evidence_id=ev.evidence_id or f"repeal-event:{ev.event_id}",
        effective_date=ev.repeal_date,
        original_text_reference=ev.affected_text_reference,
        resulting_text_reference=None,
        repeal_text=None,
        payload=payload,
        reversibility=Reversibility.UNKNOWN,
    )


# ---------------------------------------------------------------------------
# Provision state
# ---------------------------------------------------------------------------


@dataclass
class _ProvisionState:
    provision_id: str
    instrument_id: str
    provision_label: str
    provision_number: str | None
    provision_type: str
    container: str | None
    scope: str | None
    original_text: str
    normalized_text: str
    repealed: bool
    repeal_text: str | None
    repeal_date: LegalDate | None
    partial_repeal: bool
    source_id: str
    evidence_ids: list
    source_ids: list
    unknown_fields: list
    base_version_id: str
    current_version_id: str
    chain: list  # list[ProvisionVersion]
    applied_operation_ids: list
    conflicting_operation_ids: list
    invalid_operation_ids: list
    correction_operation_ids: list
    has_baseline: bool = True
    uncertainty_rank: int = 0
    conflicted: bool = False


def _version_from_base_proposal(
    provision: LegalProvision,
    *,
    recorded_at: datetime,
    source_id: str,
) -> ProvisionVersion:
    """Register a known provision with empty baseline text as a base version."""

    return ProvisionVersion(
        version_id=f"{provision.provision_id}@base",
        provision_id=provision.provision_id,
        original_text="",
        normalized_text="",
        legal_interval=LegalInterval(start=unknown_date(), end=not_applicable_date()),
        transaction=TransactionInterval(recorded_at=recorded_at),
        source_id=source_id,
        evidence_ids=tuple(provision.source_ids),
    )


# ---------------------------------------------------------------------------
# Replay
# ---------------------------------------------------------------------------

_UNCERTAINTY_RANK = {
    UncertaintyStatus.EXACT: 0,
    UncertaintyStatus.PARTIALLY_RECONSTRUCTED: 1,
    UncertaintyStatus.INSUFFICIENT_EVIDENCE: 2,
    UncertaintyStatus.UNKNOWN_EFFECTIVE_DATE: 3,
    UncertaintyStatus.MISSING_BASELINE_TEXT: 3,
    UncertaintyStatus.UNRESOLVED_AMENDMENT: 4,
    UncertaintyStatus.CONFLICTING_SOURCES: 5,
}


def _bump(state: _ProvisionState, status: UncertaintyStatus) -> None:
    rank = _UNCERTAINTY_RANK.get(status, 1)
    if rank > state.uncertainty_rank:
        state.uncertainty_rank = rank
        state._uncertainty = status  # type: ignore[attr-defined]


def _state_uncertainty(state: _ProvisionState) -> UncertaintyStatus:
    return getattr(state, "_uncertainty", UncertaintyStatus.EXACT)


def _close_and_append_version(
    state: _ProvisionState,
    op: AmendmentOperation,
    recorded_at: datetime,
    effective: LegalDate,
    *,
    original_text: str | None = None,
    repealed: bool | None = None,
    repeal_text: str | None = None,
    version_suffix: str = "",
    correction_of_version_id: str | None = None,
    exact_recorded_at: bool = False,
) -> ProvisionVersion:
    """Close current version (immutable copy) and append reconstructed version."""

    # close previous version on legal + transaction timelines with a copy
    rec = recorded_at
    if state.chain:
        prev = state.chain[-1]
        # Fallback replay times are clamped to the previous legal version so a
        # default epoch cannot make a version precede its baseline.  An
        # operation's explicit recorded time is stamped faithfully instead;
        # transaction-time filtering, not clamping, decides visibility.
        rec = recorded_at if exact_recorded_at else max(recorded_at, prev.transaction.recorded_at)
        # C1: appending a new *legal-period* version must NOT transaction-close
        # `prev`; preserve its transaction interval so intermediate states remain
        # reconstructable on system time. Close only the LEGAL interval end.
        closed = replace(
            prev,
            legal_interval=LegalInterval(
                start=prev.legal_interval.start,
                end=effective,
                start_inclusive=prev.legal_interval.start_inclusive,
                end_inclusive=False,
            ),
            transaction=prev.transaction,
        )
        state.chain[-1] = closed

    new_original = state.original_text if original_text is None else original_text
    if repealed is not None:
        new_repealed = repealed
    else:
        new_repealed = state.repealed
    new_repeal_text = state.repeal_text if repeal_text is None else repeal_text
    version_id = f"{state.provision_id}@{op.operation_id}{version_suffix}"
    evidence = _op_evidence(op)
    new_version = ProvisionVersion(
        version_id=version_id,
        provision_id=state.provision_id,
        original_text=new_original,
        normalized_text=normalize_text(new_original),
        legal_interval=LegalInterval(start=effective, end=not_applicable_date()),
        transaction=TransactionInterval(recorded_at=rec),
        source_id=op.source_amendment_id or state.source_id,
        evidence_ids=tuple(sorted(set(state.evidence_ids) | set(evidence))),
        content_hash=None,
        correction_of_version_id=correction_of_version_id,
        unknown_fields=tuple(state.unknown_fields),
        variant_kind=DEFAULT_VARIANT_KIND,
        repealed=new_repealed,
        repeal_text=new_repeal_text,
    )
    state.chain.append(new_version)
    state.current_version_id = version_id
    return new_version


def replay_amendments(
    base_versions: Sequence[ProvisionVersion | InstrumentVersion] = (),
    operations: Sequence[AmendmentOperation] = (),
    *,
    amendments: Sequence[AmendmentInstrument] = (),
    instruments: Sequence[LegalInstrument] = (),
    provisions: Sequence[LegalProvision] = (),
    commencements: Sequence[CommencementEvent] = (),
    fulfillments: Sequence[ConditionFulfillment] = (),
    storage: object | None = None,
    repeals: Sequence[RepealEvent] = (),
    transitional: Sequence[TransitionalProvision] = (),
    evidence: Sequence[EvidenceRecord] = (),
    as_of_legal: date | None = None,
    as_of_transaction: datetime | None = None,
    transaction_time: datetime | None = None,
    recorded_at: datetime | None = None,
    evidence_required: bool = True,
) -> ReplayResult:
    """Deterministically replay amendment operations over base versions.

    See module docstring for guarantees.  ``as_of_legal`` restricts applied
    operations to those effective on/before that date (later ones are
    ``PENDING``); unknown-dated operations are ``NOT_APPLIED_UNKNOWN_DATE``.
    One unified known-at ceiling binds the whole call: the smallest
    present value among ``as_of_transaction`` and an explicit
    ``recorded_at``/``transaction_time`` (``None`` = no ceiling).  Base
    versions are filtered by that ceiling -- not by ``as_of_transaction``
    alone -- and the gate, ordering, ``commencement_of`` and every other
    visibility check in the call take the same ceiling.  The gate still
    applies each operation's own cutoff, capped by the ceiling.
    ``recorded_at``/``transaction_time`` also set the explicit system time
    stamped on reconstructed versions (default :data:`REPLAY_EPOCH`,
    never "now").  ``storage`` supplies commencement events instead of
    ``commencements``; both at once is rejected.
    """

    _require_commencements(commencements)
    _require_commencement_sources(storage, commencements)
    _require_condition_fulfillment_sources(storage, fulfillments)

    # ---- explicit system time -------------------------------------------
    if as_of_transaction is not None:
        as_of_t = ensure_system_time(as_of_transaction, "as_of_transaction")
    else:
        as_of_t = None
    rec_sys = recorded_at if recorded_at is not None else transaction_time
    _recorded_sys_explicit = rec_sys is not None
    if rec_sys is not None:
        recorded_sys = ensure_system_time(rec_sys, "recorded_at")
    elif as_of_t is not None:
        recorded_sys = as_of_t
    else:
        recorded_sys = REPLAY_EPOCH

    # STEP13 unified ceiling: one cutoff for the whole replay call — the
    # smallest present value among ``as_of_transaction`` (``as_of_t``) and
    # an explicit ``recorded_at``/``transaction_time`` (``recorded_sys``
    # only when explicit), else ``None`` (open).  The base-version filter,
    # the pre-pass, the application gate, ordering and
    # ``commencement_of`` all take this same ceiling (STEP13 report
    # section 3.2 sites 3-4 plus PR #3 review item 2: base visibility is
    # part of the ceiling, not an exception); ``recorded_sys`` itself
    # keeps its external meaning as the stamp for reconstructed versions.
    _ceiling_candidates = [
        t for t in (as_of_t, recorded_sys if _recorded_sys_explicit else None)
        if t is not None
    ]
    ceiling = min(_ceiling_candidates) if _ceiling_candidates else None

    # ---- base versions ---------------------------------------------------
    base_provision_versions: list[ProvisionVersion] = []
    base_instrument_versions: list[InstrumentVersion] = []
    for v in base_versions:
        if isinstance(v, ProvisionVersion):
            base_provision_versions.append(v)
        elif isinstance(v, InstrumentVersion):
            base_instrument_versions.append(v)

    # system-time filtering of base versions, on the unified ceiling:
    # with no ceiling (``None``) there is no cut, exactly as before.
    if ceiling is not None:
        base_provision_versions = [v for v in base_provision_versions if v.transaction.known_at(ceiling)]
        base_instrument_versions = [v for v in base_instrument_versions if v.transaction.known_at(ceiling)]

    known_instruments: set[str] = set()
    for inst in instruments:
        known_instruments.add(inst.instrument_id)
    for iv in base_instrument_versions:
        known_instruments.add(iv.instrument_id)
    for p in provisions:
        known_instruments.add(p.instrument_id)

    amendments_by_id = {a.amendment_id: a for a in amendments}
    instruments_by_id = {i.instrument_id: i for i in instruments}
    evidence_index = {e.evidence_id: e for e in evidence}

    # ---- provision registry ---------------------------------------------
    # instrument id mapping for provision versions: provision_id -> instrument_id
    provision_instrument: dict[str, str] = {}
    for p in provisions:
        provision_instrument[p.provision_id] = p.instrument_id
    # provision versions don't carry instrument_id; infer instrument registration separately

    # choose latest base version per provision deterministically
    base_by_provision: dict[str, ProvisionVersion] = {}
    for v in sorted(base_provision_versions, key=lambda x: (x.transaction.recorded_at, x.version_id)):
        base_by_provision[v.provision_id] = v

    states: dict[str, _ProvisionState] = {}
    # seed from explicit LegalProvision registry
    for p in sorted(provisions, key=lambda x: x.provision_id):
        if p.instrument_id:
            known_instruments.add(p.instrument_id)

    for pid, v in sorted(base_by_provision.items()):
        instrument_id = provision_instrument.get(pid, _instrument_of(pid, instruments, provisions))
        st = _ProvisionState(
            provision_id=pid,
            instrument_id=instrument_id,
            provision_label=_label_of(pid, provisions),
            provision_number=_number_of(pid, provisions),
            provision_type=_type_of(pid, provisions),
            container=_container_of(pid, provisions),
            scope=_scope_of(pid, provisions),
            original_text=v.original_text,
            normalized_text=v.normalized_text if v.normalized_text is not None else normalize_text(v.original_text),
            repealed=v.repealed,
            repeal_text=v.repeal_text,
            repeal_date=None,
            partial_repeal=False,
            source_id=v.source_id,
            evidence_ids=list(v.evidence_ids),
            source_ids=[v.source_id] if v.source_id else [],
            unknown_fields=list(v.unknown_fields),
            base_version_id=v.version_id,
            current_version_id=v.version_id,
            chain=[v],
            applied_operation_ids=[],
            conflicting_operation_ids=[],
            invalid_operation_ids=[],
            correction_operation_ids=[],
        )
        states[pid] = st
        if instrument_id:
            known_instruments.add(instrument_id)

    # register provisions with no version (known targets but no baseline text)
    for p in provisions:
        if p.provision_id not in states:
            # PR #3 review item 4: the synthesized baseline is stamped at the
            # call's system time, clamped to the unified ceiling.  Unclamped it
            # put a version stamped after the ceiling into the result whenever
            # recorded_at was later than as_of_transaction -- the one state that
            # broke the rule the invariant test declares.
            base = _version_from_base_proposal(
                p,
                recorded_at=recorded_sys if ceiling is None else min(recorded_sys, ceiling),
                source_id="",
            )
            st = _ProvisionState(
                provision_id=p.provision_id,
                instrument_id=p.instrument_id,
                provision_label=p.provision_label,
                provision_number=p.provision_number,
                provision_type=p.provision_type,
                container=p.container,
                scope=p.scope,
                original_text="",
                normalized_text="",
                repealed=False,
                repeal_text=None,
                repeal_date=None,
                partial_repeal=False,
                source_id="",
                evidence_ids=list(p.source_ids),
                source_ids=list(p.source_ids),
                unknown_fields=[],
                base_version_id=base.version_id,
                current_version_id=base.version_id,
                chain=[base],
                applied_operation_ids=[],
                conflicting_operation_ids=[],
                invalid_operation_ids=[],
                correction_operation_ids=[],
                has_baseline=False,
            )
            _bump(st, UncertaintyStatus.MISSING_BASELINE_TEXT)
            states[p.provision_id] = st

    # ---- corrections -----------------------------------------------------
    # repeal events converted into repeal operations
    all_input_ops = list(operations)
    known_instruments_for_repeal = set(known_instruments)
    for ev in sorted(repeals, key=lambda e: e.event_id):
        all_input_ops.append(_repeal_event_to_operation(ev, known_instruments_for_repeal))

    # TASK_003B C2: corrections are validated/resolved for metadata, conflicts
    # and invalid targets, but they no longer rewrite the original operations
    # before legal replay.  The legal chain is built from the original
    # non-correction operations; valid corrections are appended afterwards as
    # overlay versions linked with ``correction_of_version_id``.  This preserves
    # the pre-correction system belief at earlier transaction times.
    unique_input_ops: list[AmendmentOperation] = []
    _seen_input_ids: set[str] = set()
    for _op in sorted(all_input_ops, key=_operation_dedup_key):
        if _op.operation_id in _seen_input_ids:
            continue
        _seen_input_ids.add(_op.operation_id)
        unique_input_ops.append(_op)
    original_ops_by_id = {op.operation_id: op for op in unique_input_ops}

    correction_resolution = apply_corrections(all_input_ops)
    effective_ops = [
        original_ops_by_id.get(op.operation_id, op)
        for op in correction_resolution.effective_operations
        if op.operation_id in original_ops_by_id
    ]

    # map corrected op ids -> correction ids (for provenance).  Corrections
    # recorded after an explicit transaction-time cutoff are not treated as
    # known at that cutoff.
    corrections_by_target: dict[str, list[str]] = {}
    for c in correction_resolution.corrections:
        _corr_op = original_ops_by_id.get(c.correction_operation_id)
        if _corr_op is not None and ceiling is not None:
            _corr_known_at = _operation_known_at(
                _corr_op, recorded_sys if _recorded_sys_explicit else None
            )
            if _corr_known_at is None or _corr_known_at > ceiling:
                continue
        corrections_by_target.setdefault(c.corrects_operation_id, []).append(c.correction_operation_id)
    for k in corrections_by_target:
        corrections_by_target[k].sort()

    # track which corrections are invalid (recorded; don't silently drop)
    invalid_corrections = list(correction_resolution.invalid)
    conflicts: list[Conflict] = list(correction_resolution.conflicts)

    # known targets for validation
    known_provision_ids = set(states.keys())
    known_operation_ids = {op.operation_id for op in all_input_ops}

    # ---- commencement-derived state -------------------------------------
    commem_events = list(commencement_events_for(storage)) if storage is not None else list(commencements)
    condition_records = condition_fulfillments_for(storage) if storage is not None else tuple(fulfillments)
    commencement_results: list[CommencementResult] = []

    def record_commencement(target_id: str, amendment_id: str | None = None) -> CommencementResult:
        inst = instruments_by_id.get(target_id)
        am = amendments_by_id.get(target_id) or (amendments_by_id.get(amendment_id) if amendment_id else None)
        res = commencement_of(
            target_id,
            instrument=inst,
            amendment=am,
            commencements=commem_events,
            operations=effective_ops,
            amendments=amendments,
            instruments=instruments,
            as_of_legal=as_of_legal,
            known_at=ceiling,
            fulfillments=condition_records,
            base_versions=base_versions,
        )
        commencement_results.append(res)
        return res

    # ---- conflict detection (pre-pass on ordered effective ops) ---------
    conflicts.extend(
        detect_conflicts(
            effective_ops,
            strategy=OrderingDateStrategy.ADJUSTED,
            commencements=commem_events,
            known_at=ceiling,
            fulfillments=condition_records,
        )
    )
    conflicted_op_ids: set[str] = set()
    decided_op_ids: set[str] = set()
    possible_op_ids: set[str] = set()
    for c in conflicts:
        conflicted_op_ids.update(c.operation_ids)
        if c.conflict_status is ConflictStatus.POSSIBLE_CONFLICT:
            possible_op_ids.update(c.operation_ids)
        else:
            decided_op_ids.update(c.operation_ids)

    # ---- applications ----------------------------------------------------
    applications: list[OperationApplication] = []
    renumbered: dict[str, str] = {}
    moved: dict[str, str] = {}
    scope_changes: dict[str, str] = {}
    instruments_repealed: set[str] = set()
    evidence_ids_seen: set[str] = set()
    missing_evidence: set[str] = set()

    # H1/H2: order by the legal date at which text actually takes effect.
    # Delayed commencement moves text operations to their commencement date;
    # retroactive operations order by their retroactive legal date, not by
    # the later date on which they were enacted/recorded.
    _commencement_gate_cache: dict[tuple[str, str | None], tuple[CommencementStatus | None, LegalDate | None, datetime | None]] = {}

    def _gate_for(op: AmendmentOperation):
        # STEP13: the per-operation cutoff capped by this call's single
        # ceiling.  An operation without ``recorded_at`` falls back to the
        # ceiling itself; the cache key is the effective (capped) value,
        # the same key ``operation_ordering_date`` computes.
        _op_known_at = _operation_known_at(op, ceiling)
        known_at = (
            min(_op_known_at, ceiling)
            if _op_known_at is not None and ceiling is not None
            else _op_known_at
        )
        cache_key = (op.target_id, known_at.isoformat() if known_at is not None else None)
        if cache_key not in _commencement_gate_cache:
            _commencement_gate_cache[cache_key] = _commencement_gate(
                op.target_id, effective_ops, commem_events, known_at=known_at, fulfillments=condition_records
            )
        return _commencement_gate_cache[cache_key]

    def _adjusted_legal_date(op: AmendmentOperation) -> LegalDate:
        return operation_ordering_date(
            op,
            strategy=OrderingDateStrategy.ADJUSTED,
            operations=effective_ops,
            commencements=commem_events,
            known_at=ceiling,
            gate_cache=_commencement_gate_cache,
            fulfillments=condition_records,
        )

    ordered = operation_partial_order(
        effective_ops,
        strategy=OrderingDateStrategy.ADJUSTED,
        commencements=commem_events,
        known_at=ceiling,
        gate_cache=_commencement_gate_cache,
        fulfillments=condition_records,
    ).total(strategy=TotalizationStrategy.TIEBREAK)
    _commencement_recorded_targets: set[str] = set()

    def note_evidence(op: AmendmentOperation) -> tuple[tuple[str, ...], bool]:
        ids = _op_evidence(op)
        for eid in ids:
            evidence_ids_seen.add(eid)
            if evidence_index and eid not in evidence_index:
                missing_evidence.add(eid)
        verified = bool(ids) and (not evidence_index or all(e in evidence_index for e in ids))
        return ids, verified

    for op in ordered:
        op_type = op.operation_type
        target = op.target_id
        eff = effective_order_date(op)
        apply_eff = _adjusted_legal_date(op)
        # PR #3 review item 3: commencement operations share the
        # ``commencement_of``/``_gate_for`` fallback -- an undated
        # DELAY/SET falls back to this call's ``ceiling``, so it is known
        # at the ceiling here exactly as there, instead of PENDING here
        # (fallback ``None``) while KNOWN_COMMENCED there.  Every other
        # operation keeps the legacy fallback (an explicit replay
        # ``recorded_at`` only), so an undated text operation is still
        # PENDING at a ceiling.  With no ceiling at all ``ceiling`` is
        # ``None``: the fallback stays ``None`` and the PENDING check
        # below cannot fire, exactly as before.
        op_known_at = _operation_known_at(
            op,
            ceiling
            if op_type in _COMMENCEMENT_TYPES
            else (recorded_sys if _recorded_sys_explicit else None),
        )
        op_recorded_at = op_known_at if op_known_at is not None else recorded_sys
        ev_ids, ev_verified = note_evidence(op)

        issues = list(
            validate_operation(
                op,
                known_targets=sorted(known_provision_ids | known_instruments),
                known_instruments=sorted(known_instruments),
                known_evidence=sorted(evidence_index) if evidence_index else (),
                known_operations=sorted(known_operation_ids),
            )
        )

        applied_correction_ids = tuple(sorted(corrections_by_target.get(op.operation_id, [])))

        # default commencement for source amendment
        comm_status: CommencementStatus | None = None

        def base_app(status: ExecutionStatus, validation: ValidationStatus, conflict: ConflictStatus, reason: str, **kw) -> OperationApplication:
            return OperationApplication(
                operation_id=op.operation_id,
                operation_type=op_type,
                target_id=target,
                source_amendment_id=op.source_amendment_id,
                status=status,
                validation_status=validation,
                conflict_status=conflict,
                effective_date=eff,
                legal_order=op.legal_order,
                evidence_ids=ev_ids,
                evidence_verified=ev_verified,
                reason=reason,
                issues=tuple(issues),
                corrects_operation_id=op.corrects_operation_id,
                commencement_status=comm_status,
                original_text_reference=op.original_text_reference,
                resulting_text_reference=op.resulting_text_reference,
                old_text=op.old_text,
                new_text=op.new_text,
                **_merge_kw(
                    kw,
                    applied_correction_ids=applied_correction_ids,
                    unknown_effective=not _effective_known(op),
                ),
            )

        # ---- unknown / invalid effective date -> NOT_APPLIED_UNKNOWN_DATE
        if not _effective_known(op):
            applications.append(
                base_app(
                    ExecutionStatus.NOT_APPLIED_UNKNOWN_DATE,
                    ValidationStatus.UNKNOWN,
                    ConflictStatus.NONE,
                    "effective date unknown/conflicting/conditional; operation not applied; no commencement assumed",
                    unknown_effective=True,
                )
            )
            _mark_target(states, target, known_instruments, instruments_repealed, None, UncertaintyStatus.UNKNOWN_EFFECTIVE_DATE, op.operation_id, invalid=False, conflicted=False)
            continue

        # ---- not yet recorded at the replay ceiling -> PENDING
        if ceiling is not None and (op_known_at is None or op_known_at > ceiling):
            applications.append(
                base_app(
                    ExecutionStatus.PENDING,
                    ValidationStatus.VALID,
                    ConflictStatus.NONE,
                    "recorded time unknown or after the replay ceiling; operation not yet known to the system",
                )
            )
            _mark_target(states, target, known_instruments, instruments_repealed, None, UncertaintyStatus.UNKNOWN_EFFECTIVE_DATE, op.operation_id, invalid=False, conflicted=False)
            continue

        # ---- H9: honour input status; never re-apply a non-pending operation
        if (
            op.execution_status != ExecutionStatus.PENDING
            or op.validation_status == ValidationStatus.INVALID
            or op.conflict_status in {ConflictStatus.CONFLICTING_SOURCES, ConflictStatus.UNRESOLVED}
        ):
            if op.execution_status == ExecutionStatus.APPLIED:
                _input_status = ExecutionStatus.PENDING
                _input_validation = ValidationStatus.VALID if op.validation_status == ValidationStatus.VALID else ValidationStatus.UNKNOWN
                _input_reason = "operation already marked APPLIED on input; not re-applied"
            elif op.execution_status == ExecutionStatus.CONFLICT or op.conflict_status == ConflictStatus.CONFLICTING_SOURCES:
                _input_status = ExecutionStatus.CONFLICT
                _input_validation = ValidationStatus.NEEDS_OWNER_REVIEW
                _input_reason = "operation input is conflicted; not applied"
            elif op.execution_status == ExecutionStatus.INVALID or op.validation_status == ValidationStatus.INVALID:
                _input_status = ExecutionStatus.INVALID
                _input_validation = ValidationStatus.INVALID
                _input_reason = "operation input is invalid; not applied"
            else:
                _input_status = op.execution_status
                _input_validation = ValidationStatus.UNKNOWN
                _input_reason = f"operation input status {op.execution_status.value} is not pending; not applied"
            applications.append(base_app(_input_status, _input_validation, op.conflict_status, _input_reason))
            _mark_target(
                states, target, known_instruments, instruments_repealed, None,
                UncertaintyStatus.CONFLICTING_SOURCES if _input_status == ExecutionStatus.CONFLICT else UncertaintyStatus.UNRESOLVED_AMENDMENT,
                op.operation_id,
                invalid=_input_status == ExecutionStatus.INVALID,
                conflicted=_input_status == ExecutionStatus.CONFLICT,
                known_provision_ids=known_provision_ids,
                conflicting=_input_status == ExecutionStatus.CONFLICT,
            )
            continue

        # ---- H1: conditional/conflicting/unknown commencement gate fails closed
        # A verdict that carries a date still places text: ``KNOWN_COMMENCED``
        # for a settled commencement, and ``CONFLICTING`` for a disputed one,
        # where the returned date is the latest safe date text may be applied
        # from until an authorized reviewer resolves the dispute.  Refusing a
        # disputed commencement here would leave the base text in force with
        # no date at which the amendment ever lands -- a worse error than a
        # date the sources contest.  The dispute is carried instead of the
        # application being dropped: this target's commencement entry records
        # ``CONFLICTING`` (``record_commencement`` below, through
        # ``commencement_of``) and every provision of the target inherits
        # ``UNRESOLVED_AMENDMENT`` from it below, so nothing here reads EXACT.
        # A verdict with no date (a source-level conflicting/conditional/
        # unknown date) has nothing to place and still fails closed.
        _gate_status, _gate_date, _gate_recorded_at = _gate_for(op)
        _gate_places_text = (
            _gate_status in GATE_DATE_STATUSES
            and _gate_date is not None
            and is_known(_gate_date)
            and _gate_date.value is not None
        )
        if op_type not in _COMMENCEMENT_TYPES and op_type != AmendmentOperationType.CORRECT_PREVIOUS_AMENDMENT and _gate_status is not None and not _gate_places_text:
            applications.append(
                base_app(
                    ExecutionStatus.UNRESOLVED,
                    ValidationStatus.UNKNOWN,
                    ConflictStatus.CONFLICTING_SOURCES if _gate_status == CommencementStatus.CONFLICTING else ConflictStatus.NONE,
                    "commencement is conditional/conflicting/unknown; text operation not applied",
                )
            )
            _mark_target(states, target, known_instruments, instruments_repealed, None, UncertaintyStatus.UNRESOLVED_AMENDMENT, op.operation_id, invalid=False, conflicted=False, known_provision_ids=known_provision_ids)
            continue

        # ---- not yet effective at as_of_legal -> PENDING
        assert apply_eff.value is not None
        if as_of_legal is not None and apply_eff.value > as_of_legal:
            applications.append(
                base_app(
                    ExecutionStatus.PENDING,
                    ValidationStatus.VALID,
                    ConflictStatus.NONE,
                    f"effective {apply_eff.value.isoformat()} after as_of_legal {as_of_legal.isoformat()}; not yet applied",
                )
            )
            continue

        # ---- commencement of source amendment ---------------------------
        source_amendment = amendments_by_id.get(op.source_amendment_id)
        if source_amendment is not None:
            comm = record_commencement(op.source_amendment_id, op.source_amendment_id)
            comm_status = comm.status
            # missing commencement on amendment is surfaced; op-level effective
            # still governs application, but we never claim commencement is known.
        else:
            comm_status = None
        if _gate_status is not None and target not in _commencement_recorded_targets:
            _commencement_recorded_targets.add(target)
            _target_comm = record_commencement(target, op.source_amendment_id)
            if comm_status is None:
                comm_status = _target_comm.status

        # ---- insufficient evidence flag (never silently verified) -------
        if not ev_verified and evidence_index:
            _mark_target(
                states,
                target,
                known_instruments,
                instruments_repealed,
                None,
                UncertaintyStatus.INSUFFICIENT_EVIDENCE,
                op.operation_id,
                invalid=False,
                conflicted=False,
                known_provision_ids=known_provision_ids,
            )

        # ---- invalid target / payload -> INVALID -------------------------
        invalid_target_issues = [i for i in issues if i.code in {"INVALID_TARGET", "MISSING_NEW_TEXT", "MISSING_INSERT_TEXT", "MISSING_NEW_PROVISION_NUMBER", "MISSING_NEW_CONTAINER", "MISSING_NEW_SCOPE", "MISSING_CORRECTS_OPERATION_ID", "MISSING_OPERATION_ID", "MISSING_EVIDENCE"}]
        target_exists = _target_exists(op, known_provision_ids, known_instruments)
        if not target_exists and not any(i.code == "INVALID_TARGET" and i.field_name == "target_id" for i in invalid_target_issues):
            invalid_target_issues.append(ValidationIssue("INVALID_TARGET", f"unknown target {target!r}", "target_id"))
            issues.append(invalid_target_issues[-1])

        if invalid_target_issues or not target_exists:
            reasons = "; ".join(i.message for i in invalid_target_issues) or f"unknown target {target!r}"
            applications.append(
                base_app(
                    ExecutionStatus.INVALID,
                    ValidationStatus.INVALID,
                    ConflictStatus.NONE,
                    f"invalid operation: {reasons}",
                )
            )
            _mark_target(states, target, known_instruments, instruments_repealed, None, UncertaintyStatus.INSUFFICIENT_EVIDENCE, op.operation_id, invalid=True, conflicted=False, known_provision_ids=known_provision_ids)
            continue

        # ---- conflict -> CONFLICT, not applied ---------------------------
        if op.operation_id in conflicted_op_ids:
            if op.operation_id in possible_op_ids and op.operation_id not in decided_op_ids:
                applications.append(
                    base_app(
                        ExecutionStatus.UNRESOLVED,
                        ValidationStatus.NEEDS_OWNER_REVIEW,
                        ConflictStatus.POSSIBLE_CONFLICT,
                        "slot unknown or derived; operation held unresolved and not applied",
                    )
                )
                _mark_target(
                    states, target, known_instruments, instruments_repealed, None,
                    UncertaintyStatus.UNRESOLVED_AMENDMENT, op.operation_id,
                    invalid=False, conflicted=False,
                    known_provision_ids=known_provision_ids,
                )
            else:
                applications.append(
                    base_app(
                        ExecutionStatus.CONFLICT,
                        ValidationStatus.NEEDS_OWNER_REVIEW,
                        ConflictStatus.CONFLICTING_SOURCES,
                        "operation conflicts with another operation at same target/slot; not applied",
                    )
                )
                _mark_target(
                    states, target, known_instruments, instruments_repealed, None,
                    UncertaintyStatus.CONFLICTING_SOURCES, op.operation_id,
                    invalid=False, conflicted=True,
                    known_provision_ids=known_provision_ids, conflicting=True,
                )
            continue

        # ---- insufficient evidence --------------------------------------
        if evidence_required and not ev_ids:
            applications.append(
                base_app(
                    ExecutionStatus.UNRESOLVED,
                    ValidationStatus.UNKNOWN,
                    ConflictStatus.NONE,
                    "no evidence reference; insufficient evidence",
                )
            )
            _mark_target(states, target, known_instruments, instruments_repealed, None, UncertaintyStatus.INSUFFICIENT_EVIDENCE, op.operation_id, invalid=False, conflicted=False, known_provision_ids=known_provision_ids)
            continue

        # ---- apply -------------------------------------------------------
        applied = _apply_operation(
            op,
            states,
            known_instruments,
            instruments_repealed,
            op_recorded_at,
            apply_eff,
            renumbered,
            moved,
            scope_changes,
            known_provision_ids,
            base_app,
            corrections_by_target,
            conflicts,
            exact_recorded_at=getattr(op, "recorded_at", None) is not None,
        )
        applications.extend(applied)

    # ---- H1: late-recorded commencement gates as overlays ----------------
    _predecessor_overlay_ids: set[str] = set()
    _delay_ops = sorted(
        [
            op for op in effective_ops
            if op.operation_type in _COMMENCEMENT_TYPES
            and op.new_effective_date is not None
            and is_known(op.new_effective_date)
            and op.execution_status == ExecutionStatus.PENDING
            and op.validation_status != ValidationStatus.INVALID
            and op.conflict_status not in {ConflictStatus.CONFLICTING_SOURCES, ConflictStatus.UNRESOLVED}
        ],
        key=lambda o: (_operation_recorded_at(o, recorded_sys), operation_sort_key(o), o.operation_id),
    )
    for _delay_op in _delay_ops:
        _delay_nd = _delay_op.new_effective_date
        assert _delay_nd is not None and _delay_nd.value is not None
        # Same unified fallback as the main loop and ``commencement_of``:
        # an undated commencement operation is known at the ceiling.
        _delay_known_at = _operation_known_at(_delay_op, ceiling)
        if ceiling is not None and (_delay_known_at is None or _delay_known_at > ceiling):
            continue
        _delay_recorded = _delay_known_at if _delay_known_at is not None else recorded_sys
        if _delay_op.target_id in states:
            _delay_states = [states[_delay_op.target_id]]
        else:
            _delay_states = [
                states[_pid] for _pid in sorted(states)
                if states[_pid].instrument_id == _delay_op.target_id
            ]
        for _st in _delay_states:
            _originals = [v for v in _st.chain if v.correction_of_version_id is None]
            _candidates = [
                v for v in _originals
                if is_known(v.legal_interval.start)
                and v.legal_interval.start.value is not None
                and v.legal_interval.start.value < _delay_nd.value
                and not (
                    is_known(v.legal_interval.end)
                    and v.legal_interval.end.value is not None
                    and v.legal_interval.end.value <= _delay_nd.value
                )
            ]
            if not _candidates:
                continue
            _candidate = max(
                _candidates,
                key=lambda v: (
                    v.legal_interval.start.value or date.min,
                    v.transaction.recorded_at,
                    v.version_id,
                ),
            )
            _candidate_idx = _originals.index(_candidate)
            if _candidate_idx == 0:
                continue
            _pred = _originals[_candidate_idx - 1]
            # Multi-op late delay: the predecessor segment must extend from
            # before the first version affected by the delay, not merely from
            # the immediate predecessor of the latest candidate.  Segment
            # supersession in temporal.apply_version_corrections then hides
            # intermediate originals inside the extended predecessor segment.
            _delay_eff = _delay_op.effective_date
            if is_known(_delay_eff) and _delay_eff.value is not None:
                _affected = [
                    v for v in _originals
                    if is_known(v.legal_interval.start)
                    and v.legal_interval.start.value is not None
                    and v.legal_interval.start.value >= _delay_eff.value
                    and v.legal_interval.start.value < _delay_nd.value
                ]
                if _affected:
                    _first_affected = min(
                        _affected,
                        key=lambda v: (v.legal_interval.start.value or date.min, v.version_id),
                    )
                    _first_idx = _originals.index(_first_affected)
                    if _first_idx == 0:
                        continue
                    _pred = _originals[_first_idx - 1]
            if not (
                is_known(_pred.legal_interval.start)
                and _pred.legal_interval.start.value is not None
                and _delay_nd.value > _pred.legal_interval.start.value
            ):
                continue
            _overlay_recorded = max(_delay_recorded, _candidate.transaction.recorded_at)
            # STEP13 fifth visibility check: the overlay stamp takes the
            # same unified ceiling as the other four checks, not as_of_t.
            #
            # PR #3 review item 3: this cut is unreachable defence, kept
            # fail-closed rather than deleted.  Every component of
            # ``_overlay_recorded`` is at or under the ceiling before this
            # line: ``_delay_recorded`` is the DELAY's own ``recorded_at``
            # (cut above in this loop when it is after the ceiling) or the
            # ceiling itself when it has none; ``_candidate`` is a version in
            # this target's chain, so either an operation-produced version
            # (stamped at its own recorded_at, already cut, or clamped to its
            # predecessor and therefore inductively under the ceiling) or a
            # base version, which is filtered on the ceiling before replay
            # starts.  No reachable input reaches it, so no test can drive
            # it; it stays as the last guard if that chain of reasons is
            # ever broken.  Pinned in tests/test_step13_cutoff_parity.py,
            # Step13CutoffRuleBuiltDirectly.
            if ceiling is not None and _overlay_recorded > ceiling:
                continue
            _delay_evidence = _op_evidence(_delay_op)
            _pred_overlay = replace(
                _pred,
                version_id=f"{_pred.provision_id}@{_delay_op.operation_id}-predecessor",
                legal_interval=LegalInterval(
                    start=_pred.legal_interval.start,
                    end=_delay_nd,
                    start_inclusive=_pred.legal_interval.start_inclusive,
                    end_inclusive=False,
                ),
                transaction=TransactionInterval(recorded_at=_overlay_recorded),
                source_id=_delay_op.source_amendment_id or _pred.source_id,
                evidence_ids=tuple(sorted(set(_pred.evidence_ids) | set(_delay_evidence))),
                correction_of_version_id=_pred.version_id,
            )
            _target_overlay = replace(
                _candidate,
                version_id=f"{_candidate.provision_id}@{_delay_op.operation_id}",
                legal_interval=LegalInterval(
                    start=_delay_nd,
                    end=_candidate.legal_interval.end,
                    start_inclusive=_candidate.legal_interval.start_inclusive,
                    end_inclusive=_candidate.legal_interval.end_inclusive,
                ),
                transaction=TransactionInterval(recorded_at=_overlay_recorded),
                source_id=_delay_op.source_amendment_id or _candidate.source_id,
                evidence_ids=tuple(sorted(set(_candidate.evidence_ids) | set(_delay_evidence))),
                correction_of_version_id=_candidate.version_id,
            )
            if not any(v.version_id == _pred_overlay.version_id for v in _st.chain):
                _st.chain.append(_pred_overlay)
                _predecessor_overlay_ids.add(_pred_overlay.version_id)
            if not any(v.version_id == _target_overlay.version_id for v in _st.chain):
                _st.chain.append(_target_overlay)
                if _st.current_version_id == _candidate.version_id:
                    _st.current_version_id = _target_overlay.version_id
                for _app_idx, _existing_app in enumerate(applications):
                    if _existing_app.operation_id == _delay_op.operation_id and _existing_app.status == ExecutionStatus.APPLIED:
                        applications[_app_idx] = replace(_existing_app, resulting_version_id=_target_overlay.version_id)
                        break

    # ---- TASK_003B C2: append-only correction overlays -------------------
    # Valid corrections do not rewrite the original operation or its resulting
    # version.  Each known correction appends an overlay version for the exact
    # legal interval of the version it corrects, linked by
    # ``correction_of_version_id`` and stamped with the correction operation's
    # own recorded time.  Queries at earlier transaction times therefore retain
    # the pre-correction belief; queries at/after the correction see the overlay.
    _invalid_correction_ids = {c.correction_operation_id for c in invalid_corrections}
    _cycle_correction_ids: set[str] = set()
    for _conflict in conflicts:
        if _conflict.kind == "CORRECTION_CYCLE":
            _cycle_correction_ids.update(_conflict.operation_ids)
    _duplicate_correction_ids: set[str] = set()
    for _conflict in conflicts:
        if _conflict.kind == "DUPLICATE_OPERATION_ID":
            _duplicate_correction_ids.update(_conflict.operation_ids)
    _correction_overlay_by_id: dict[str, ProvisionVersion] = {}
    # _predecessor_overlay_ids was initialized before H1 delay overlays (above).
    _correction_context: dict[str, tuple[AmendmentOperation, str, AmendmentOperation]] = {}
    _correction_outcome_by_id: dict[str, ExecutionStatus] = {}
    # Process corrections topologically by their corrects_operation_id links so
    # equal-timestamp chains do not depend on alphabetical operation ids.  The
    # recorded-time causality check below still rejects a correction that was
    # recorded before the version it tries to correct.
    _pending_corrections = [
        op for op in unique_input_ops
        if op.operation_type == AmendmentOperationType.CORRECT_PREVIOUS_AMENDMENT
    ]
    _correction_ops: list[AmendmentOperation] = []
    while _pending_corrections:
        _pending_ids = {c.operation_id for c in _pending_corrections}
        _ready = [c for c in _pending_corrections if c.corrects_operation_id not in _pending_ids]
        _pool = _ready or _pending_corrections
        _chosen = min(
            _pool,
            key=lambda c: (
                _operation_recorded_at(c, recorded_sys),
                operation_sort_key(c),
                c.corrects_operation_id or "",
                c.operation_id,
            ),
        )
        _correction_ops.append(_chosen)
        _pending_corrections.remove(_chosen)
    for corr in _correction_ops:
        corr_known_at = _operation_known_at(corr, recorded_sys if _recorded_sys_explicit else None)
        corr_recorded_at = corr_known_at if corr_known_at is not None else recorded_sys
        corr_ev_ids, corr_ev_verified = note_evidence(corr)

        def _corr_application(status, validation, conflict_status, reason, *, resulting_version_id=None, prior_version_id=None):
            return OperationApplication(
                operation_id=corr.operation_id,
                operation_type=corr.operation_type,
                target_id=corr.target_id,
                source_amendment_id=corr.source_amendment_id,
                status=status,
                validation_status=validation,
                conflict_status=conflict_status,
                effective_date=corr.effective_date,
                legal_order=corr.legal_order,
                evidence_ids=corr_ev_ids,
                evidence_verified=corr_ev_verified,
                reason=reason,
                resulting_version_id=resulting_version_id,
                prior_version_id=prior_version_id,
                corrects_operation_id=corr.corrects_operation_id,
                original_text_reference=corr.original_text_reference,
                resulting_text_reference=corr.resulting_text_reference,
                old_text=corr.old_text,
                new_text=corr.new_text,
            )

        if corr.operation_id in _invalid_correction_ids:
            continue

        if corr.operation_id in _cycle_correction_ids:
            _correction_outcome_by_id[corr.operation_id] = ExecutionStatus.CONFLICT
            applications.append(
                _corr_application(
                    ExecutionStatus.CONFLICT,
                    ValidationStatus.NEEDS_OWNER_REVIEW,
                    ConflictStatus.UNRESOLVED,
                    "correction is part of a correction cycle; correction not applied",
                )
            )
            _cycle_target_op = original_ops_by_id.get(corr.corrects_operation_id or "")
            if _cycle_target_op is not None and _cycle_target_op.target_id in states:
                _bump(states[_cycle_target_op.target_id], UncertaintyStatus.CONFLICTING_SOURCES)
            continue

        if corr.operation_id in _duplicate_correction_ids:
            _correction_outcome_by_id[corr.operation_id] = ExecutionStatus.CONFLICT
            applications.append(
                _corr_application(
                    ExecutionStatus.CONFLICT,
                    ValidationStatus.NEEDS_OWNER_REVIEW,
                    ConflictStatus.CONFLICTING_SOURCES,
                    "duplicate correction operation_id; correction not applied",
                )
            )
            continue

        if ceiling is not None and (corr_known_at is None or corr_known_at > ceiling):
            _correction_outcome_by_id[corr.operation_id] = ExecutionStatus.PENDING
            applications.append(
                _corr_application(
                    ExecutionStatus.PENDING,
                    ValidationStatus.VALID,
                    ConflictStatus.NONE,
                    "correction recorded time unknown or after the replay ceiling; not yet known to the system",
                )
            )
            continue

        _target_id = corr.corrects_operation_id
        if not _target_id:
            continue

        _merged_effective_date: LegalDate | None = None
        if _target_id in _correction_overlay_by_id:
            _target_version = _correction_overlay_by_id[_target_id]
            _base_op, _prior_text, _prev_corr_op = _correction_context[_target_id]
            _merged_corr, _changed, _before, _after = _merge_correction(_prev_corr_op, corr)
            _effective_text_op = _merged_corr
            _effective_type = _base_op.operation_type
            _merged_effective_date = _merged_corr.effective_date
            _next_context_op = _merged_corr
        else:
            _base_op = original_ops_by_id.get(_target_id)
            if _base_op is None or _base_op.operation_type == AmendmentOperationType.CORRECT_PREVIOUS_AMENDMENT:
                applications.append(
                    _corr_application(
                        ExecutionStatus.UNRESOLVED,
                        ValidationStatus.UNKNOWN,
                        ConflictStatus.NONE,
                        "correction target operation/version not available; correction not applied",
                    )
                )
                continue
            _target_version = None
            _target_state = None
            _target_idx = None
            _candidate_states = (
                [states[_base_op.target_id]]
                if _base_op.target_id in states
                else [states[pid] for pid in sorted(states)]
            )
            for _st in _candidate_states:
                for _idx, _v in enumerate(_st.chain):
                    if _v.version_id == f"{_st.provision_id}@{_base_op.operation_id}":
                        _target_version = _v
                        _target_state = _st
                        _target_idx = _idx
                        break
                if _target_version is not None:
                    break
            if _target_version is None or _target_state is None or _target_idx is None:
                applications.append(
                    _corr_application(
                        ExecutionStatus.UNRESOLVED,
                        ValidationStatus.UNKNOWN,
                        ConflictStatus.NONE,
                        "correction target version not produced by original replay; correction not applied",
                    )
                )
                continue
            _prior_text = (
                _target_state.chain[_target_idx - 1].original_text
                if _target_idx > 0
                else _target_version.original_text
            )
            _merged_base, _changed, _before, _after = _merge_correction(_base_op, corr)
            _effective_text_op = _merged_base
            _effective_type = _merged_base.operation_type
            _merged_effective_date = _merged_base.effective_date
            _next_context_op = corr

        if corr_known_at is not None and corr_known_at < _target_version.transaction.recorded_at:
            _correction_outcome_by_id[corr.operation_id] = ExecutionStatus.UNRESOLVED
            applications.append(
                _corr_application(
                    ExecutionStatus.UNRESOLVED,
                    ValidationStatus.UNKNOWN,
                    ConflictStatus.CONFLICTING_SOURCES,
                    "correction recorded before its target version was known; correction not applied",
                    prior_version_id=_target_version.version_id,
                )
            )
            _causal_state = states.get(_target_version.provision_id)
            if _causal_state is not None:
                if corr.operation_id in _causal_state.correction_operation_ids:
                    _causal_state.correction_operation_ids.remove(corr.operation_id)
                _bump(_causal_state, UncertaintyStatus.UNRESOLVED_AMENDMENT)
            continue
        if corr_known_at is None:
            corr_recorded_at = max(recorded_sys, _target_version.transaction.recorded_at)

        _unsupported_fields = {str(f).split(".")[0] for f in _changed}
        _payload_change_keys = {
            str(f).split(".", 1)[1] for f in _changed if str(f).startswith("payload.")
        }
        _supported_payload_keys = {"position", "partial", "affected_text_reference"}
        _supported_correction_types = {
            AmendmentOperationType.REPLACE_TEXT,
            AmendmentOperationType.INSERT_TEXT,
            AmendmentOperationType.DELETE_TEXT,
            AmendmentOperationType.RETROACTIVE_EFFECT,
            AmendmentOperationType.REPEAL_PROVISION,
        }
        if (
            _unsupported_fields & {"new_provision_number", "new_container", "new_scope", "target_id"}
            or (_payload_change_keys and not _payload_change_keys.issubset(_supported_payload_keys))
            or _effective_type not in _supported_correction_types
            or _effective_text_op.target_id != _base_op.target_id
        ):
            _correction_outcome_by_id[corr.operation_id] = ExecutionStatus.UNRESOLVED
            applications.append(
                _corr_application(
                    ExecutionStatus.UNRESOLVED,
                    ValidationStatus.UNKNOWN,
                    ConflictStatus.NONE,
                    "correction changes fields this replay cannot represent append-only; correction not applied",
                    prior_version_id=_target_version.version_id,
                )
            )
            _unsupported_state = states.get(_target_version.provision_id)
            if _unsupported_state is not None:
                if corr.operation_id in _unsupported_state.correction_operation_ids:
                    _unsupported_state.correction_operation_ids.remove(corr.operation_id)
                _bump(_unsupported_state, UncertaintyStatus.UNRESOLVED_AMENDMENT)
            continue

        _corrected_value = _corrected_text(
            _effective_text_op,
            _prior_text,
            fallback_text=_target_version.original_text,
            operation_type=_effective_type,
        )
        if _corrected_value is None:
            applications.append(
                _corr_application(
                    ExecutionStatus.UNRESOLVED,
                    ValidationStatus.UNKNOWN,
                    ConflictStatus.CONFLICTING_SOURCES,
                    "corrected text cannot be reconstructed safely from the pre-target text; correction not applied",
                    prior_version_id=_target_version.version_id,
                )
            )
            continue

        _overlay_state = states[_target_version.provision_id]
        _chain_by_id = {v.version_id: v for v in _overlay_state.chain}
        _root_version = _target_version
        _seen_root_ids: set[str] = set()
        while (
            _root_version.correction_of_version_id is not None
            and _root_version.correction_of_version_id in _chain_by_id
            and _root_version.version_id not in _seen_root_ids
        ):
            _seen_root_ids.add(_root_version.version_id)
            _root_version = _chain_by_id[_root_version.correction_of_version_id]
        _original_versions = [v for v in _overlay_state.chain if v.correction_of_version_id is None]
        _root_idx = next(
            (i for i, v in enumerate(_original_versions) if v.version_id == _root_version.version_id),
            None,
        )
        _predecessor_version = (
            _original_versions[_root_idx - 1]
            if _root_idx is not None and _root_idx > 0
            else None
        )
        _has_downstream_original = bool(
            _root_idx is not None and _root_idx + 1 < len(_original_versions)
        )
        _latest_predecessor_version = _predecessor_version
        if _predecessor_version is not None:
            def _version_root(version):
                seen_ids: set[str] = set()
                cur = version
                while (
                    cur.correction_of_version_id is not None
                    and cur.correction_of_version_id in _chain_by_id
                    and cur.version_id not in seen_ids
                ):
                    seen_ids.add(cur.version_id)
                    cur = _chain_by_id[cur.correction_of_version_id]
                return cur

            def _version_depth(version) -> int:
                depth = 0
                seen_ids: set[str] = set()
                cur = version
                while (
                    cur.correction_of_version_id is not None
                    and cur.correction_of_version_id in _chain_by_id
                    and cur.version_id not in seen_ids
                ):
                    seen_ids.add(cur.version_id)
                    depth += 1
                    cur = _chain_by_id[cur.correction_of_version_id]
                return depth

            _predecessor_candidates = [
                v for v in _overlay_state.chain
                if _version_root(v).version_id == _predecessor_version.version_id
                and v.transaction.recorded_at <= corr_recorded_at
            ]
            if _predecessor_candidates:
                _latest_predecessor_version = max(
                    _predecessor_candidates,
                    key=lambda v: (v.transaction.recorded_at, _version_depth(v), v.version_id),
                )

        _overlay_interval = _target_version.legal_interval
        if (
            _merged_effective_date is not None
            and _merged_effective_date != _base_op.effective_date
            and is_known(_merged_effective_date)
        ):
            try:
                _overlay_interval = LegalInterval(
                    start=_merged_effective_date,
                    end=_target_version.legal_interval.end,
                    start_inclusive=_target_version.legal_interval.start_inclusive,
                    end_inclusive=_target_version.legal_interval.end_inclusive,
                )
            except ValueError:
                applications.append(
                    _corr_application(
                        ExecutionStatus.UNRESOLVED,
                        ValidationStatus.UNKNOWN,
                        ConflictStatus.CONFLICTING_SOURCES,
                        "corrected legal interval is inverted; correction not applied",
                        prior_version_id=_target_version.version_id,
                    )
                )
                continue
            if _overlay_interval != _target_version.legal_interval:
                _new_start = _merged_effective_date
                _target_end = _target_version.legal_interval.end
                _invalid_corrected_interval = False
                if (
                    _new_start is not None
                    and is_known(_new_start)
                    and _new_start.value is not None
                    and is_known(_target_end)
                    and _target_end.value is not None
                    and _new_start.value >= _target_end.value
                ):
                    _invalid_corrected_interval = True
                if (
                    _predecessor_version is not None
                    and _new_start is not None
                    and is_known(_new_start)
                    and _new_start.value is not None
                    and is_known(_latest_predecessor_version.legal_interval.start)
                    and _latest_predecessor_version.legal_interval.start.value is not None
                    and _new_start.value < _latest_predecessor_version.legal_interval.start.value
                ):
                    _invalid_corrected_interval = True
                if _new_start is not None and _predecessor_version is None and is_known(_new_start) and _new_start.value is not None and is_known(_target_version.legal_interval.start) and _target_version.legal_interval.start.value is not None and _new_start.value > _target_version.legal_interval.start.value:
                    _invalid_corrected_interval = True
                if _invalid_corrected_interval:
                    applications.append(
                        _corr_application(
                            ExecutionStatus.UNRESOLVED,
                            ValidationStatus.UNKNOWN,
                            ConflictStatus.CONFLICTING_SOURCES,
                            "corrected legal interval would leave a gap or overlap its predecessor; correction not applied",
                            prior_version_id=_target_version.version_id,
                        )
                    )
                    continue

        _overlay_repealed = _target_version.repealed
        _overlay_repeal_text = _target_version.repeal_text
        if _effective_type == AmendmentOperationType.REPEAL_PROVISION and not _is_partial(_effective_text_op):
            _overlay_repealed = True
            _overlay_repeal_text = _effective_text_op.repeal_text
        elif _effective_type != AmendmentOperationType.REPEAL_PROVISION:
            _overlay_repealed = False
            _overlay_repeal_text = None

        if (
            _corrected_value == _target_version.original_text
            and _overlay_interval == _target_version.legal_interval
            and _overlay_repealed == _target_version.repealed
            and _overlay_repeal_text == _target_version.repeal_text
        ):
            _correction_overlay_by_id[corr.operation_id] = _target_version
            _correction_context[corr.operation_id] = (_base_op, _prior_text, _next_context_op)
            if corr.operation_id not in _overlay_state.correction_operation_ids:
                _overlay_state.correction_operation_ids.append(corr.operation_id)
            if evidence_index and not corr_ev_verified:
                _bump(_overlay_state, UncertaintyStatus.INSUFFICIENT_EVIDENCE)
            applications.append(
                _corr_application(
                    ExecutionStatus.APPLIED,
                    ValidationStatus.VALID if corr_ev_verified else ValidationStatus.UNKNOWN,
                    ConflictStatus.NONE,
                    "correction recorded; no resulting legal/text change; original version retained",
                    resulting_version_id=_target_version.version_id,
                    prior_version_id=_target_version.version_id,
                )
            )
            continue

        if _overlay_interval != _target_version.legal_interval and _predecessor_version is not None and _merged_effective_date is not None:
            _predecessor_overlay = replace(
                _latest_predecessor_version,
                version_id=f"{_latest_predecessor_version.provision_id}@{corr.operation_id}-predecessor",
                legal_interval=LegalInterval(
                    start=_latest_predecessor_version.legal_interval.start,
                    end=_merged_effective_date,
                    start_inclusive=_latest_predecessor_version.legal_interval.start_inclusive,
                    end_inclusive=False,
                ),
                transaction=TransactionInterval(recorded_at=corr_recorded_at),
                source_id=corr.source_amendment_id or _latest_predecessor_version.source_id,
                evidence_ids=tuple(sorted(set(_latest_predecessor_version.evidence_ids) | set(corr_ev_ids))),
                correction_of_version_id=_latest_predecessor_version.version_id,
            )
            if not any(v.version_id == _predecessor_overlay.version_id for v in _overlay_state.chain):
                _overlay_state.chain.append(_predecessor_overlay)
                _predecessor_overlay_ids.add(_predecessor_overlay.version_id)

        _overlay = replace(
            _target_version,
            version_id=f"{_target_version.provision_id}@{corr.operation_id}",
            original_text=_corrected_value,
            normalized_text=normalize_text(_corrected_value),
            legal_interval=_overlay_interval,
            transaction=TransactionInterval(recorded_at=corr_recorded_at),
            source_id=corr.source_amendment_id or _target_version.source_id,
            evidence_ids=tuple(sorted(set(_target_version.evidence_ids) | set(corr_ev_ids))),
            correction_of_version_id=_target_version.version_id,
            repealed=_overlay_repealed,
            repeal_text=_overlay_repeal_text,
        )
        _state = _overlay_state
        if any(v.version_id == _overlay.version_id for v in _state.chain):
            continue
        _state.chain.append(_overlay)
        _correction_overlay_by_id[corr.operation_id] = _overlay
        _correction_context[corr.operation_id] = (_base_op, _prior_text, _next_context_op)
        # If this correction changes the root of an earlier predecessor overlay
        # (created by an effective-date correction), refresh that predecessor
        # segment at this correction's recorded time.  The refreshed overlay is
        # chained from the stale predecessor overlay, so queries before this
        # correction still see the older belief and queries at/after it see the
        # corrected predecessor text over the extended segment.
        _chain_for_refresh = {v.version_id: v for v in _state.chain}

        def _refresh_root_id(version) -> str:
            _seen_refresh: set[str] = set()
            _cur = version
            while (
                _cur.correction_of_version_id is not None
                and _cur.correction_of_version_id in _chain_for_refresh
                and _cur.version_id not in _seen_refresh
            ):
                _seen_refresh.add(_cur.version_id)
                _cur = _chain_for_refresh[_cur.correction_of_version_id]
            return _cur.version_id

        def _refresh_chain_contains(version, sought_id: str) -> bool:
            _seen_refresh: set[str] = set()
            _cur = version
            while (
                _cur is not None
                and _cur.correction_of_version_id is not None
                and _cur.version_id not in _seen_refresh
            ):
                if _cur.correction_of_version_id == sought_id:
                    return True
                _seen_refresh.add(_cur.version_id)
                _cur = _chain_for_refresh.get(_cur.correction_of_version_id)
            return False

        _new_overlay_root_id = _refresh_root_id(_overlay)
        for _pred_id in sorted(_predecessor_overlay_ids):
            _pred = _chain_for_refresh.get(_pred_id)
            if _pred is None or _pred.provision_id != _overlay.provision_id:
                continue
            if _pred.transaction.recorded_at > corr_recorded_at:
                continue
            if _refresh_root_id(_pred) != _new_overlay_root_id:
                continue
            _pred_superseded = False
            for _other_id in _predecessor_overlay_ids:
                if _other_id == _pred_id:
                    continue
                _other = _chain_for_refresh.get(_other_id)
                if (
                    _other is not None
                    and _other.transaction.recorded_at <= corr_recorded_at
                    and _refresh_chain_contains(_other, _pred.version_id)
                ):
                    _pred_superseded = True
                    break
            if _pred_superseded:
                continue
            _refreshed_predecessor = replace(
                _pred,
                version_id=f"{_pred.provision_id}@{corr.operation_id}-predecessor-refresh",
                original_text=_overlay.original_text,
                normalized_text=_overlay.normalized_text,
                transaction=TransactionInterval(recorded_at=corr_recorded_at),
                source_id=_overlay.source_id or _pred.source_id,
                evidence_ids=tuple(sorted(set(_pred.evidence_ids) | set(_overlay.evidence_ids))),
                correction_of_version_id=_pred.version_id,
            )
            if not any(v.version_id == _refreshed_predecessor.version_id for v in _state.chain):
                _state.chain.append(_refreshed_predecessor)
                _predecessor_overlay_ids.add(_refreshed_predecessor.version_id)
        if corr.operation_id not in _state.correction_operation_ids:
            _state.correction_operation_ids.append(corr.operation_id)
        if evidence_index and not corr_ev_verified:
            _bump(_state, UncertaintyStatus.INSUFFICIENT_EVIDENCE)
        if _has_downstream_original:
            _bump(_state, UncertaintyStatus.UNRESOLVED_AMENDMENT)
        if any(
            _conflict.kind == "CONTRADICTORY_CORRECTIONS" and corr.operation_id in _conflict.operation_ids
            for _conflict in conflicts
        ):
            _bump(_state, UncertaintyStatus.CONFLICTING_SOURCES)
        _current_after_append = {v.version_id: v for v in _state.chain}

        def _root_id_for(version_id: str) -> str:
            _seen: set[str] = set()
            _cur = _current_after_append.get(version_id)
            while (
                _cur is not None
                and _cur.correction_of_version_id is not None
                and _cur.correction_of_version_id in _current_after_append
                and _cur.version_id not in _seen
            ):
                _seen.add(_cur.version_id)
                _cur = _current_after_append[_cur.correction_of_version_id]
            return _cur.version_id if _cur is not None else version_id

        if _root_id_for(_state.current_version_id) == _root_id_for(_target_version.version_id):
            _state.original_text = _corrected_value
            _state.normalized_text = normalize_text(_corrected_value)
            _state.current_version_id = _overlay.version_id
            _state.repealed = _overlay_repealed
            _state.repeal_text = _overlay_repeal_text
        applications.append(
            _corr_application(
                ExecutionStatus.APPLIED,
                ValidationStatus.VALID if corr_ev_verified else ValidationStatus.UNKNOWN,
                ConflictStatus.NONE,
                "append-only correction overlay applied; original version preserved",
                resulting_version_id=_overlay.version_id,
                prior_version_id=_target_version.version_id,
            )
        )

    # ---- repeal events bookkeeping --------------------------------------
    # (converted repeal ops already replayed; expose raw events)
    repeal_events_sorted = tuple(sorted(repeals, key=lambda e: e.event_id))

    # ---- invalid corrections as applications ----------------------------
    for inv in sorted(invalid_corrections, key=lambda c: c.correction_operation_id):
        applications.append(
            OperationApplication(
                operation_id=inv.correction_operation_id,
                operation_type=AmendmentOperationType.CORRECT_PREVIOUS_AMENDMENT,
                target_id=inv.corrects_operation_id,
                source_amendment_id=inv.source_amendment_id,
                status=ExecutionStatus.INVALID,
                validation_status=ValidationStatus.INVALID,
                conflict_status=ConflictStatus.NONE,
                effective_date=inv.effective_date,
                legal_order=0,
                evidence_ids=tuple(sorted(set(inv.evidence_ids))),
                evidence_verified=False,
                reason=inv.note or "invalid correction target",
                corrects_operation_id=inv.corrects_operation_id or None,
                unknown_effective=not is_known(inv.effective_date),
            )
        )

    # ---- outputs ---------------------------------------------------------
    applied_list = sorted([a for a in applications if a.status == ExecutionStatus.APPLIED], key=_app_key)
    invalid_list = sorted([a for a in applications if a.status == ExecutionStatus.INVALID], key=_app_key)
    unresolved_list = sorted(
        [a for a in applications if a.status in {ExecutionStatus.UNRESOLVED, ExecutionStatus.NOT_APPLIED_UNKNOWN_DATE}],
        key=_app_key,
    )
    pending_list = sorted([a for a in applications if a.status == ExecutionStatus.PENDING], key=_app_key)
    conflicting_list = sorted([a for a in applications if a.status == ExecutionStatus.CONFLICT], key=_app_key)
    applications_sorted = sorted(applications, key=_app_key)

    replayed_provisions: list[ReplayedProvision] = []
    all_versions: list[ProvisionVersion] = []
    # PR #3 delegated ruling: a provision whose commencement item in this
    # result is CONFLICTING inherits that conflict -- its uncertainty may
    # not read EXACT while its own commencement entry disputes the date
    # (e.g. an event and a SET_EFFECTIVE_DATE known at the ceiling with
    # different dates: the gate applies the text from the latest date and
    # reports CONFLICTING, and commencement_of reports CONFLICTING).  This
    # inheritance is what carries the dispute for a text operation the gate
    # let through on its latest safe date; a disputed commencement the gate
    # cannot date is still refused outright at the H1 branch above.
    # UNRESOLVED_AMENDMENT is
    # the replay convention for a conflicting commencement (the gate path
    # at the H1 fail-closed branch bumps the same value); rank-max keeps
    # any stronger existing uncertainty.  Applied here, where the
    # per-provision uncertainty materializes, so the aggregate below
    # inherits it with no further change.
    _conflicting_commencement_targets = {
        c.target_id
        for c in commencement_results
        if c.status is CommencementStatus.CONFLICTING
    }
    for pid in sorted(states.keys()):
        st = states[pid]
        chain = tuple(st.chain)
        all_versions.extend(chain)
        uncertainty = _state_uncertainty(st)
        if (
            pid in _conflicting_commencement_targets
            and _UNCERTAINTY_RANK.get(uncertainty, 0)
            < _UNCERTAINTY_RANK[UncertaintyStatus.UNRESOLVED_AMENDMENT]
        ):
            uncertainty = UncertaintyStatus.UNRESOLVED_AMENDMENT
        if st.conflicted:
            uncertainty = UncertaintyStatus.CONFLICTING_SOURCES
        replayed_provisions.append(
            ReplayedProvision(
                provision_id=st.provision_id,
                instrument_id=st.instrument_id,
                provision_label=st.provision_label,
                provision_number=st.provision_number,
                provision_type=st.provision_type,
                container=st.container,
                scope=st.scope,
                original_text=st.original_text,
                normalized_text=normalize_text(st.original_text),
                repealed=st.repealed,
                repeal_text=st.repeal_text,
                repeal_date=st.repeal_date,
                partial_repeal=st.partial_repeal,
                version_id=st.current_version_id,
                base_version_id=st.base_version_id,
                applied_operation_ids=tuple(sorted(st.applied_operation_ids)),
                conflicting_operation_ids=tuple(sorted(st.conflicting_operation_ids)),
                invalid_operation_ids=tuple(sorted(st.invalid_operation_ids)),
                correction_operation_ids=tuple(sorted(st.correction_operation_ids)),
                evidence_ids=tuple(sorted(set(st.evidence_ids))),
                source_ids=tuple(sorted(set(st.source_ids))),
                uncertainty=uncertainty,
                version_chain=chain,
            )
        )

    _all_versions_by_id = {v.version_id: v for v in all_versions}

    def _correction_depth(version: ProvisionVersion) -> int:
        depth = 0
        seen: set[str] = set()
        cur = version
        while (
            cur.correction_of_version_id is not None
            and cur.correction_of_version_id in _all_versions_by_id
            and cur.version_id not in seen
        ):
            seen.add(cur.version_id)
            depth += 1
            cur = _all_versions_by_id[cur.correction_of_version_id]
        return depth

    all_versions.sort(
        key=lambda v: (
            v.provision_id,
            v.transaction.recorded_at,
            _correction_depth(v),
            v.version_id,
        )
    )

    # evidence output: resolved registry entries used + everything provided, sorted
    evidence_out = tuple(sorted(evidence, key=lambda e: e.evidence_id))

    # commencement output deterministic
    commencement_sorted = tuple(
        sorted({(c.target_id, c.status.value, c.commencement_date, c.provisional_date, c.condition, c.event_ids, c.evidence_ids, c.source_amendment_ids, c.delayed, c.retroactive, c.reason, c.missing_causes): c for c in commencement_results}.values(), key=lambda c: c.target_id)
    )

    _application_status_by_id: dict[str, ExecutionStatus] = {}
    for _app in applications:
        _application_status_by_id.setdefault(_app.operation_id, _app.status)
    corrections_sorted = tuple(
        replace(
            c,
            status=_correction_outcome_by_id.get(
                c.correction_operation_id,
                _application_status_by_id.get(c.correction_operation_id, c.status),
            ),
        )
        for c in correction_resolution.corrections
    )
    invalid_corrections_sorted = correction_resolution.invalid
    conflicts_sorted = tuple(sorted({c.conflict_id: c for c in conflicts}.values(), key=lambda c: c.conflict_id))

    # combine corrections in output (applied + invalid)
    all_corrections = tuple(sorted(list(corrections_sorted) + list(invalid_corrections_sorted), key=lambda c: c.correction_operation_id))

    # aggregate uncertainty
    agg = UncertaintyStatus.EXACT
    for p in replayed_provisions:
        if _UNCERTAINTY_RANK.get(p.uncertainty, 0) > _UNCERTAINTY_RANK.get(agg, 0):
            agg = p.uncertainty
    decided_conflicts = tuple(
        c for c in conflicts_sorted
        if c.conflict_status is not ConflictStatus.POSSIBLE_CONFLICT
    )
    possible_conflicts = tuple(
        c for c in conflicts_sorted
        if c.conflict_status is ConflictStatus.POSSIBLE_CONFLICT
    )
    if decided_conflicts and agg != UncertaintyStatus.CONFLICTING_SOURCES:
        agg = UncertaintyStatus.CONFLICTING_SOURCES
    if possible_conflicts and agg == UncertaintyStatus.EXACT:
        agg = UncertaintyStatus.UNRESOLVED_AMENDMENT
    if (unresolved_list or invalid_list) and agg == UncertaintyStatus.EXACT:
        agg = UncertaintyStatus.UNRESOLVED_AMENDMENT

    # referenced evidence ids + provided evidence ids
    referenced_evidence = sorted(evidence_ids_seen | {e for p in replayed_provisions for e in p.evidence_ids})

    return ReplayResult(
        provisions=tuple(replayed_provisions),
        versions=tuple(all_versions),
        applications=tuple(applications_sorted),
        applied=tuple(applied_list),
        invalid=tuple(invalid_list),
        unresolved=tuple(unresolved_list),
        pending=tuple(pending_list),
        conflicting=tuple(conflicting_list),
        conflicts=conflicts_sorted,
        corrections=all_corrections,
        commencement=commencement_sorted,
        repeals=repeal_events_sorted,
        transitional=tuple(sorted(transitional, key=lambda t: t.transitional_id)),
        evidence=evidence_out,
        evidence_ids=tuple(referenced_evidence),
        missing_evidence=tuple(sorted(missing_evidence)),
        renumbered=dict(sorted(renumbered.items())),
        moved=dict(sorted(moved.items())),
        scope_changes=dict(sorted(scope_changes.items())),
        instruments_repealed=tuple(sorted(instruments_repealed)),
        uncertainty=agg,
        as_of_legal=as_of_legal,
        as_of_transaction=as_of_t,
        recorded_at=recorded_sys,
    )


def _merge_kw(kw: dict, **defaults) -> dict:
    merged = dict(defaults)
    merged.update(kw)
    return merged


def _app_key(a: OperationApplication) -> tuple:
    return (a.operation_id, a.operation_type.value, a.target_id, a.source_amendment_id, a.status.value)


def _instrument_of(pid: str, instruments: Sequence[LegalInstrument], provisions: Sequence[LegalProvision]) -> str:
    for p in provisions:
        if p.provision_id == pid:
            return p.instrument_id
    return ""


def _label_of(pid: str, provisions: Sequence[LegalProvision]) -> str:
    for p in provisions:
        if p.provision_id == pid:
            return p.provision_label
    return pid


def _number_of(pid: str, provisions: Sequence[LegalProvision]) -> str | None:
    for p in provisions:
        if p.provision_id == pid:
            return p.provision_number
    return None


def _type_of(pid: str, provisions: Sequence[LegalProvision]) -> str:
    for p in provisions:
        if p.provision_id == pid:
            return p.provision_type
    return "SECTION"


def _container_of(pid: str, provisions: Sequence[LegalProvision]) -> str | None:
    for p in provisions:
        if p.provision_id == pid:
            return p.container
    return None


def _scope_of(pid: str, provisions: Sequence[LegalProvision]) -> str | None:
    for p in provisions:
        if p.provision_id == pid:
            return p.scope
    return None


def _target_exists(op: AmendmentOperation, known_provisions: set[str], known_instruments: set[str]) -> bool:
    if not op.target_id:
        return False
    t = op.operation_type
    if t == AmendmentOperationType.REPEAL_INSTRUMENT:
        return op.target_id in known_instruments or op.target_id in known_provisions
    if t in _COMMENCEMENT_TYPES:
        return op.target_id in known_instruments or op.target_id in known_provisions or op.target_id in known_instruments
    return op.target_id in known_provisions or op.target_id in known_instruments


def _mark_target(
    states: dict[str, _ProvisionState],
    target: str,
    known_instruments: set[str],
    instruments_repealed: set[str],
    version_id,
    uncertainty: UncertaintyStatus,
    op_id: str,
    invalid: bool,
    conflicted: bool,
    known_provision_ids: set[str] | None = None,
    conflicting: bool = False,
) -> None:
    st = states.get(target)
    if st is None:
        return
    if invalid:
        st.invalid_operation_ids.append(op_id)
    if conflicting:
        st.conflicting_operation_ids.append(op_id)
        st.conflicted = True
    _bump(st, uncertainty)


def _apply_operation(
    op: AmendmentOperation,
    states: dict[str, _ProvisionState],
    known_instruments: set[str],
    instruments_repealed: set[str],
    recorded_sys: datetime,
    eff: LegalDate,
    renumbered: dict[str, str],
    moved: dict[str, str],
    scope_changes: dict[str, str],
    known_provision_ids: set[str],
    base_app,
    corrections_by_target: dict[str, list[str]],
    conflicts_sink: list | None = None,
    exact_recorded_at: bool = False,
) -> list[OperationApplication]:
    """Apply a validated, non-conflicting operation.  Returns applications."""

    def _close(*args, **kwargs):
        kwargs.setdefault("exact_recorded_at", exact_recorded_at)
        return _close_and_append_version(*args, **kwargs)

    op_type = op.operation_type
    target = op.target_id
    applied_correction_ids = tuple(sorted(corrections_by_target.get(op.operation_id, [])))

    # ---- instrument-wide repeal -----------------------------------------
    if op_type == AmendmentOperationType.REPEAL_INSTRUMENT:
        if is_known(eff) and eff.value is not None:
            for _pid, _st in sorted(states.items()):
                if (_st.instrument_id == target or _pid == target) and _st.chain:
                    _prev_start = _st.chain[-1].legal_interval.start
                    if is_known(_prev_start) and _prev_start.value is not None and eff.value < _prev_start.value:
                        _bump(_st, UncertaintyStatus.UNRESOLVED_AMENDMENT)
                        return [base_app(ExecutionStatus.UNRESOLVED, ValidationStatus.UNKNOWN, ConflictStatus.CONFLICTING_SOURCES, "effective date precedes a current legal version start; inverted interval rejected", applied_correction_ids=applied_correction_ids)]
        # A12: partial repeal does not mark the instrument itself repealed.
        if not _is_partial(op):
            instruments_repealed.add(target)
        repealed_ids: list[str] = []
        for pid, st in sorted(states.items()):
            if st.instrument_id == target or pid == target:
                partial = _is_partial(op)
                if not partial:
                    new_version = _close(st, op, recorded_sys, eff, repealed=True, repeal_text=op.repeal_text)
                    st.repealed = True
                    st.repeal_text = op.repeal_text
                    st.repeal_date = eff
                    st.applied_operation_ids.append(op.operation_id)
                    repealed_ids.append(pid)
                else:
                    st.partial_repeal = True
                    _bump(st, UncertaintyStatus.PARTIALLY_RECONSTRUCTED)
                    affected = op.repeal_text or (op.payload.get("affected_text_reference") if op.payload else None)
                    if affected is not None and affected in st.original_text:
                        new_text = st.original_text.replace(affected, "")
                        _close(st, op, recorded_sys, eff, original_text=new_text, repeal_text=affected)
                        st.original_text = new_text
                        st.normalized_text = normalize_text(new_text)
                        st.applied_operation_ids.append(op.operation_id)
                        repealed_ids.append(pid)
                    else:
                        _bump(st, UncertaintyStatus.UNRESOLVED_AMENDMENT)
        # instrument with no provisions still repealed at instrument level
        if _is_partial(op):
            if repealed_ids:
                app = base_app(
                    ExecutionStatus.APPLIED,
                    ValidationStatus.VALID,
                    ConflictStatus.NONE,
                    f"partial instrument repeal applied; affected provisions: {sorted(repealed_ids)}",
                    applied_correction_ids=applied_correction_ids,
                )
            else:
                app = base_app(
                    ExecutionStatus.UNRESOLVED,
                    ValidationStatus.UNKNOWN,
                    ConflictStatus.CONFLICTING_SOURCES,
                    "partial instrument repeal affected text not found in any matching provision",
                    applied_correction_ids=applied_correction_ids,
                )
        else:
            app = base_app(
                ExecutionStatus.APPLIED,
                ValidationStatus.VALID,
                ConflictStatus.NONE,
                f"instrument {target!r} repealed; provisions repealed: {sorted(repealed_ids)}",
                applied_correction_ids=applied_correction_ids,
            )
        return [app]

    st = states.get(target)
    if st is None:
        # Only REPEAL_INSTRUMENT (handled above) has an instrument-level effect
        # in this function.  A provision operation targeted at an instrument
        # performs no declared provision effect here; never report APPLIED.
        return [base_app(ExecutionStatus.UNRESOLVED, ValidationStatus.UNKNOWN, ConflictStatus.NONE, "operation targets an instrument, not a provision; no provision effect applied", applied_correction_ids=applied_correction_ids)]

    # missing baseline text is never fabricated
    if not st.has_baseline and op_type in _TEXT_MUTATING:
        st.applied_operation_ids  # no-op
        _bump(st, UncertaintyStatus.MISSING_BASELINE_TEXT)
        return [
            base_app(
                ExecutionStatus.UNRESOLVED,
                ValidationStatus.UNKNOWN,
                ConflictStatus.NONE,
                "no baseline text for target; missing baseline is not fabricated",
                applied_correction_ids=applied_correction_ids,
            )
        ]

    # H3: never let LegalInterval construction escape as an uncontrolled crash.
    # An operation effective before the current legal version starts would
    # invert that version's interval; fail closed as UNRESOLVED instead.
    if st.chain and is_known(eff) and eff.value is not None:
        _prev_start = st.chain[-1].legal_interval.start
        if is_known(_prev_start) and _prev_start.value is not None and eff.value < _prev_start.value:
            _bump(st, UncertaintyStatus.UNRESOLVED_AMENDMENT)
            return [
                base_app(
                    ExecutionStatus.UNRESOLVED,
                    ValidationStatus.UNKNOWN,
                    ConflictStatus.CONFLICTING_SOURCES,
                    "effective date precedes current legal version start; inverted interval rejected",
                    applied_correction_ids=applied_correction_ids,
                )
            ]

    st.applied_operation_ids.append(op.operation_id)
    for cid in applied_correction_ids:
        st.correction_operation_ids.append(cid)

    # ---- provision-level operations -------------------------------------
    if op_type == AmendmentOperationType.REPLACE_TEXT:
        old = st.original_text
        if op.old_text is not None:
            if op.old_text not in old:
                # conflict: expected old text not present
                st.conflicting_operation_ids.append(op.operation_id)
                st.conflicted = True
                _bump(st, UncertaintyStatus.CONFLICTING_SOURCES)
                # remove the applied marker we added
                st.applied_operation_ids.pop()
                if conflicts_sink is not None:
                    conflicts_sink.append(
                        Conflict(
                            conflict_id=f"old-text-mismatch:{target}:{op.operation_id}",
                            kind="OLD_TEXT_MISMATCH",
                            target_id=target,
                            operation_ids=(op.operation_id,),
                            description="old_text not found in current provision text; operation not applied",
                            conflict_status=ConflictStatus.CONFLICTING_SOURCES,
                            evidence_ids=_op_evidence(op),
                            source_amendment_ids=(op.source_amendment_id,),
                        )
                    )
                return [
                    base_app(
                        ExecutionStatus.CONFLICT,
                        ValidationStatus.NEEDS_OWNER_REVIEW,
                        ConflictStatus.CONFLICTING_SOURCES,
                        f"old_text not found in current provision text; not applied",
                        applied_correction_ids=applied_correction_ids,
                    )
                ]
            new_text = old.replace(op.old_text, op.new_text or "")
        else:
            new_text = op.new_text or ""
        new_version = _close(st, op, recorded_sys, eff, original_text=new_text)
        st.original_text = new_text
        st.normalized_text = normalize_text(new_text)
        app = base_app(ExecutionStatus.APPLIED, ValidationStatus.VALID, ConflictStatus.NONE, "replace text applied", resulting_version_id=new_version.version_id, prior_version_id=new_version.version_id, applied_correction_ids=applied_correction_ids)
        app = replace(app, resulting_version_id=new_version.version_id, prior_version_id=_prior_id(st, new_version))
        return [app]

    if op_type == AmendmentOperationType.INSERT_TEXT:
        insert = op.insert_text if op.insert_text is not None else (op.new_text or "")
        old = st.original_text
        position = op.payload.get("position") if op.payload else None
        if position == "prefix":
            new_text = insert + old
        elif position == "start":
            new_text = insert + old
        elif position == "suffix" or position is None:
            new_text = old + insert
        elif position == "end":
            new_text = old + insert
        else:
            new_text = old + insert
        new_version = _close(st, op, recorded_sys, eff, original_text=new_text)
        st.original_text = new_text
        st.normalized_text = normalize_text(new_text)
        app = base_app(ExecutionStatus.APPLIED, ValidationStatus.VALID, ConflictStatus.NONE, "insert text applied", resulting_version_id=new_version.version_id, applied_correction_ids=applied_correction_ids)
        return [app]

    if op_type == AmendmentOperationType.DELETE_TEXT:
        old = st.original_text
        if op.delete_text is not None:
            if op.delete_text not in old:
                st.conflicting_operation_ids.append(op.operation_id)
                st.conflicted = True
                _bump(st, UncertaintyStatus.CONFLICTING_SOURCES)
                st.applied_operation_ids.pop()
                if conflicts_sink is not None:
                    conflicts_sink.append(
                        Conflict(
                            conflict_id=f"delete-text-mismatch:{target}:{op.operation_id}",
                            kind="DELETE_TEXT_MISMATCH",
                            target_id=target,
                            operation_ids=(op.operation_id,),
                            description="delete_text not found in current provision text; operation not applied",
                            conflict_status=ConflictStatus.CONFLICTING_SOURCES,
                            evidence_ids=_op_evidence(op),
                            source_amendment_ids=(op.source_amendment_id,),
                        )
                    )
                return [base_app(ExecutionStatus.CONFLICT, ValidationStatus.NEEDS_OWNER_REVIEW, ConflictStatus.CONFLICTING_SOURCES, "delete_text not found; not applied", applied_correction_ids=applied_correction_ids)]
            new_text = old.replace(op.delete_text, "")
        else:
            new_text = ""  # delete whole text content (not a provision repeal)
        new_version = _close(st, op, recorded_sys, eff, original_text=new_text)
        st.original_text = new_text
        st.normalized_text = normalize_text(new_text)
        return [base_app(ExecutionStatus.APPLIED, ValidationStatus.VALID, ConflictStatus.NONE, "delete text applied", resulting_version_id=new_version.version_id, applied_correction_ids=applied_correction_ids)]

    if op_type == AmendmentOperationType.RETROACTIVE_EFFECT:
        # ordering already used retroactive date; apply payload (text) if any
        if op.new_text is not None:
            old = st.original_text
            if op.old_text is not None:
                if op.old_text not in old:
                    st.conflicting_operation_ids.append(op.operation_id)
                    st.conflicted = True
                    _bump(st, UncertaintyStatus.CONFLICTING_SOURCES)
                    st.applied_operation_ids.pop()
                    if conflicts_sink is not None:
                        conflicts_sink.append(
                            Conflict(
                                conflict_id=f"retroactive-old-text-mismatch:{target}:{op.operation_id}",
                                kind="OLD_TEXT_MISMATCH",
                                target_id=target,
                                operation_ids=(op.operation_id,),
                                description="retroactive old_text not found; operation not applied",
                                conflict_status=ConflictStatus.CONFLICTING_SOURCES,
                                evidence_ids=_op_evidence(op),
                                source_amendment_ids=(op.source_amendment_id,),
                            )
                        )
                    return [base_app(ExecutionStatus.CONFLICT, ValidationStatus.NEEDS_OWNER_REVIEW, ConflictStatus.CONFLICTING_SOURCES, "retroactive old_text not found; not applied", applied_correction_ids=applied_correction_ids)]
                new_text = old.replace(op.old_text, op.new_text)
            else:
                new_text = op.new_text
        else:
            new_text = st.original_text
        effective_retro = op.new_effective_date if (op.new_effective_date and is_known(op.new_effective_date)) else eff
        try:
            new_version = _close(st, op, recorded_sys, effective_retro, original_text=new_text)
        except ValueError:
            # R1: retroactive reconstruction would create an inverted interval;
            # fail closed as UNRESOLVED, never crash replay / silently invert.
            if st.applied_operation_ids and st.applied_operation_ids[-1] == op.operation_id:
                st.applied_operation_ids.pop()
            _bump(st, UncertaintyStatus.PARTIALLY_RECONSTRUCTED)
            _bump(st, UncertaintyStatus.UNRESOLVED_AMENDMENT)
            return [base_app(ExecutionStatus.UNRESOLVED, ValidationStatus.UNKNOWN, ConflictStatus.CONFLICTING_SOURCES, "retroactive ordering would create inverted interval; not applied", applied_correction_ids=applied_correction_ids)]
        st.original_text = new_text
        st.normalized_text = normalize_text(new_text)
        _bump(st, UncertaintyStatus.PARTIALLY_RECONSTRUCTED)
        return [base_app(ExecutionStatus.APPLIED, ValidationStatus.VALID, ConflictStatus.NONE, "retroactive effect applied; ordering uses retroactive date", resulting_version_id=new_version.version_id, applied_correction_ids=applied_correction_ids)]

    if op_type == AmendmentOperationType.REPEAL_PROVISION:
        partial = _is_partial(op)
        if partial:
            affected = op.repeal_text or (op.payload.get("affected_text_reference") if op.payload else None)
            st.partial_repeal = True
            _bump(st, UncertaintyStatus.PARTIALLY_RECONSTRUCTED)
            if affected is not None and affected in st.original_text:
                new_text = st.original_text.replace(affected, "")
                new_version = _close(st, op, recorded_sys, eff, original_text=new_text, repeal_text=affected)
                st.original_text = new_text
                st.normalized_text = normalize_text(new_text)
                return [base_app(ExecutionStatus.APPLIED, ValidationStatus.VALID, ConflictStatus.NONE, "partial repeal applied; affected text removed and remainder preserved", resulting_version_id=new_version.version_id, applied_correction_ids=applied_correction_ids)]
            # Affected text missing/unidentifiable: never fabricate a remainder.
            if st.applied_operation_ids and st.applied_operation_ids[-1] == op.operation_id:
                st.applied_operation_ids.pop()
            _bump(st, UncertaintyStatus.UNRESOLVED_AMENDMENT)
            return [base_app(ExecutionStatus.UNRESOLVED, ValidationStatus.UNKNOWN, ConflictStatus.CONFLICTING_SOURCES, "partial repeal affected text not found; resulting text not reconstructable", applied_correction_ids=applied_correction_ids)]
        new_version = _close(st, op, recorded_sys, eff, repealed=True, repeal_text=op.repeal_text)
        st.repealed = True
        st.repeal_text = op.repeal_text
        st.repeal_date = eff
        return [base_app(ExecutionStatus.APPLIED, ValidationStatus.VALID, ConflictStatus.NONE, "provision repealed", resulting_version_id=new_version.version_id, applied_correction_ids=applied_correction_ids)]

    if op_type == AmendmentOperationType.RENUMBER_PROVISION:
        if not _is_nonempty_str(op.new_provision_number):
            if st.applied_operation_ids and st.applied_operation_ids[-1] == op.operation_id:
                st.applied_operation_ids.pop()
            _bump(st, UncertaintyStatus.UNRESOLVED_AMENDMENT)
            return [base_app(ExecutionStatus.UNRESOLVED, ValidationStatus.UNKNOWN, ConflictStatus.NONE, "renumber requires new_provision_number", applied_correction_ids=applied_correction_ids)]
        old_number = st.provision_number
        st.provision_number = op.new_provision_number
        if op.new_provision_number:
            renumbered[target] = op.new_provision_number
        new_version = _close(st, op, recorded_sys, eff)
        return [base_app(ExecutionStatus.APPLIED, ValidationStatus.VALID, ConflictStatus.NONE, f"renumbered {old_number!r} -> {op.new_provision_number!r}; stable provision_id unchanged", resulting_version_id=new_version.version_id, applied_correction_ids=applied_correction_ids)]

    if op_type == AmendmentOperationType.MOVE_PROVISION:
        if not _is_nonempty_str(op.new_container) and not _is_nonempty_str(op.new_scope):
            if st.applied_operation_ids and st.applied_operation_ids[-1] == op.operation_id:
                st.applied_operation_ids.pop()
            _bump(st, UncertaintyStatus.UNRESOLVED_AMENDMENT)
            return [base_app(ExecutionStatus.UNRESOLVED, ValidationStatus.UNKNOWN, ConflictStatus.NONE, "move requires new_container or new_scope", applied_correction_ids=applied_correction_ids)]
        if _is_nonempty_str(op.new_container):
            st.container = op.new_container
            moved[target] = op.new_container
        if _is_nonempty_str(op.new_scope):
            st.scope = op.new_scope
        new_version = _close(st, op, recorded_sys, eff)
        return [base_app(ExecutionStatus.APPLIED, ValidationStatus.VALID, ConflictStatus.NONE, f"moved to container {st.container!r}; stable provision_id unchanged", resulting_version_id=new_version.version_id, applied_correction_ids=applied_correction_ids)]

    if op_type == AmendmentOperationType.MODIFY_SCOPE:
        if not _is_nonempty_str(op.new_scope):
            if st.applied_operation_ids and st.applied_operation_ids[-1] == op.operation_id:
                st.applied_operation_ids.pop()
            _bump(st, UncertaintyStatus.UNRESOLVED_AMENDMENT)
            return [base_app(ExecutionStatus.UNRESOLVED, ValidationStatus.UNKNOWN, ConflictStatus.NONE, "modify scope requires new_scope", applied_correction_ids=applied_correction_ids)]
        st.scope = op.new_scope
        scope_changes[target] = op.new_scope or ""
        new_version = _close(st, op, recorded_sys, eff)
        return [base_app(ExecutionStatus.APPLIED, ValidationStatus.VALID, ConflictStatus.NONE, f"scope modified to {op.new_scope!r}", resulting_version_id=new_version.version_id, applied_correction_ids=applied_correction_ids)]

    if op_type in _COMMENCEMENT_TYPES:
        # Commencement-only: no text change.  The version boundary is the
        # commencement date itself; an unknown/conflicting/conditional date
        # fails closed instead of silently commencing at `eff`.
        nd = op.new_effective_date
        if nd is None or not is_known(nd):
            if st.applied_operation_ids and st.applied_operation_ids[-1] == op.operation_id:
                st.applied_operation_ids.pop()
            _bump(st, UncertaintyStatus.UNRESOLVED_AMENDMENT)
            return [base_app(ExecutionStatus.UNRESOLVED, ValidationStatus.UNKNOWN, ConflictStatus.CONFLICTING_SOURCES if nd is not None and nd.knowledge == DateKnowledge.CONFLICTING else ConflictStatus.NONE, "commencement date unknown/conflicting/conditional; commencement not applied", applied_correction_ids=applied_correction_ids)]
        kind = "delay commencement" if op_type == AmendmentOperationType.DELAY_COMMENCEMENT else "set effective date"
        # Commencement operations gate legal effect; they do not themselves
        # create a text version.  Late-recorded gates are materialised as
        # overlays after the main legal replay in replay_amendments.
        return [base_app(ExecutionStatus.APPLIED, ValidationStatus.VALID, ConflictStatus.NONE, kind, resulting_version_id=None, applied_correction_ids=applied_correction_ids)]

    if op_type == AmendmentOperationType.CORRECT_PREVIOUS_AMENDMENT:
        # A standalone correction has no targeted resulting version in this
        # state and creates no overlay here.  It must be replayed through
        # replay_amendments (which appends correction overlays); never APPLIED.
        st.applied_operation_ids.pop()
        _bump(st, UncertaintyStatus.UNRESOLVED_AMENDMENT)
        return [base_app(ExecutionStatus.UNRESOLVED, ValidationStatus.UNKNOWN, ConflictStatus.NONE, "standalone correction cannot be applied without the targeted operation replay; use replay_amendments", applied_correction_ids=applied_correction_ids)]

    # unknown operation type -> unresolved, never silently applied
    st.applied_operation_ids.pop()
    return [base_app(ExecutionStatus.UNRESOLVED, ValidationStatus.UNKNOWN, ConflictStatus.NONE, f"unknown operation type {op_type!r}", applied_correction_ids=applied_correction_ids)]


def _prior_id(st: _ProvisionState, new_version: ProvisionVersion) -> str | None:
    chain = st.chain
    if len(chain) >= 2:
        return chain[-2].version_id
    return None


def _is_partial(op: AmendmentOperation) -> bool:
    if op.payload:
        v = op.payload.get("partial", "")
        if str(v).lower() in {"true", "1", "yes"}:
            return True
    # affected text reference implies partial repeal
    if op.operation_type == AmendmentOperationType.REPEAL_PROVISION and op.payload and op.payload.get("affected_text_reference"):
        return True
    return False


# ---------------------------------------------------------------------------
# Standalone single-operation application (public)
# ---------------------------------------------------------------------------


def apply_operation(
    op: AmendmentOperation,
    provision: ProvisionVersion,
    *,
    recorded_at: datetime | None = None,
    known_targets: Sequence[str] = (),
    known_instruments: Sequence[str] = (),
    known_evidence: Sequence[str] = (),
    instrument_id: str = "",
) -> AppliedOperation:
    """Apply a single operation to a single provision version (deterministic).

    Returns the outcome + reconstructed version.  Invalid targets, unknown
    effective dates, conflicts and missing evidence are reported, never
    silently applied.  For full deterministic multi-operation replay use
    :func:`replay_amendments`.
    """

    if recorded_at is not None:
        recorded_sys = ensure_system_time(recorded_at, "recorded_at")
        _exact_recorded_at = True
    elif getattr(op, "recorded_at", None) is not None:
        recorded_sys = ensure_system_time(op.recorded_at, "operation.recorded_at")
        _exact_recorded_at = True
    else:
        recorded_sys = REPLAY_EPOCH
        _exact_recorded_at = False
    pid = provision.provision_id
    st = _ProvisionState(
        provision_id=pid,
        instrument_id=instrument_id,
        provision_label=pid,
        provision_number=None,
        provision_type="SECTION",
        container=None,
        scope=None,
        original_text=provision.original_text,
        normalized_text=provision.normalized_text or normalize_text(provision.original_text),
        repealed=provision.repealed,
        repeal_text=provision.repeal_text,
        repeal_date=None,
        partial_repeal=False,
        source_id=provision.source_id,
        evidence_ids=list(provision.evidence_ids),
        source_ids=[provision.source_id] if provision.source_id else [],
        unknown_fields=list(provision.unknown_fields),
        base_version_id=provision.version_id,
        current_version_id=provision.version_id,
        chain=[provision],
        applied_operation_ids=[],
        conflicting_operation_ids=[],
        invalid_operation_ids=[],
        correction_operation_ids=[],
    )

    ev_ids = _op_evidence(op)
    issues = list(validate_operation(op, known_targets=list(known_targets) or [pid], known_instruments=list(known_instruments), known_evidence=list(known_evidence)))

    def base_app(status, validation, conflict, reason, **kw):
        return OperationApplication(
            operation_id=op.operation_id,
            operation_type=op.operation_type,
            target_id=op.target_id,
            source_amendment_id=op.source_amendment_id,
            status=status,
            validation_status=validation,
            conflict_status=conflict,
            effective_date=op.effective_date,
            legal_order=op.legal_order,
            evidence_ids=ev_ids,
            evidence_verified=bool(ev_ids),
            reason=reason,
            issues=tuple(issues),
            corrects_operation_id=op.corrects_operation_id,
            original_text_reference=op.original_text_reference,
            resulting_text_reference=op.resulting_text_reference,
            old_text=op.old_text,
            new_text=op.new_text,
            **_merge_kw(kw, unknown_effective=not _effective_known(op)),
        )

    known_provision_ids = set(known_targets) | {pid}
    known_instruments_set = set(known_instruments) | ({instrument_id} if instrument_id else set())

    # H9: honour an input non-pending/invalid/conflicted status standalone too.
    if (
        op.execution_status != ExecutionStatus.PENDING
        or op.validation_status == ValidationStatus.INVALID
        or op.conflict_status in {ConflictStatus.CONFLICTING_SOURCES, ConflictStatus.UNRESOLVED}
    ):
        if op.execution_status == ExecutionStatus.APPLIED:
            _status, _validation = ExecutionStatus.PENDING, ValidationStatus.VALID if op.validation_status == ValidationStatus.VALID else ValidationStatus.UNKNOWN
            _reason = "operation already marked APPLIED on input; not re-applied"
        elif op.execution_status == ExecutionStatus.CONFLICT or op.conflict_status == ConflictStatus.CONFLICTING_SOURCES:
            _status, _validation = ExecutionStatus.CONFLICT, ValidationStatus.NEEDS_OWNER_REVIEW
            _reason = "operation input is conflicted; not applied"
        elif op.execution_status == ExecutionStatus.INVALID or op.validation_status == ValidationStatus.INVALID:
            _status, _validation = ExecutionStatus.INVALID, ValidationStatus.INVALID
            _reason = "operation input is invalid; not applied"
        else:
            _status, _validation = op.execution_status, ValidationStatus.UNKNOWN
            _reason = f"operation input status {op.execution_status.value} is not pending; not applied"
        return AppliedOperation(application=base_app(_status, _validation, op.conflict_status, _reason), resulting_version=None)

    # invalid target
    if op.target_id != pid and op.operation_type not in _COMMENCEMENT_TYPES and op.target_id not in known_provision_ids and op.target_id not in known_instruments_set:
        app = base_app(ExecutionStatus.INVALID, ValidationStatus.INVALID, ConflictStatus.NONE, f"unknown target {op.target_id!r}")
        return AppliedOperation(application=app, resulting_version=None)

    if not _effective_known(op):
        app = base_app(ExecutionStatus.NOT_APPLIED_UNKNOWN_DATE, ValidationStatus.UNKNOWN, ConflictStatus.NONE, "effective date unknown; not applied", unknown_effective=True)
        return AppliedOperation(application=app, resulting_version=None)

    eff = effective_order_date(op)
    results = _apply_operation(
        op,
        {pid: st},
        known_instruments_set,
        set(),
        recorded_sys,
        eff,
        {},
        {},
        {},
        known_provision_ids,
        base_app,
        {},
        None,
        exact_recorded_at=_exact_recorded_at,
    )
    app = results[0] if results else base_app(ExecutionStatus.UNRESOLVED, ValidationStatus.UNKNOWN, ConflictStatus.NONE, "no application")
    resulting = st.chain[-1] if len(st.chain) > 1 else None
    return AppliedOperation(application=app, resulting_version=resulting if isinstance(resulting, ProvisionVersion) else None)


def apply_operations(
    operations: Sequence[AmendmentOperation],
    base_versions: Sequence[ProvisionVersion],
    **kwargs,
) -> ReplayResult:
    return replay_amendments(base_versions, operations, **kwargs)


def apply_amendment(amendment: AmendmentInstrument, operations: Sequence[AmendmentOperation], base_versions: Sequence[ProvisionVersion], **kwargs) -> ReplayResult:
    return replay_amendments(base_versions, operations, amendments=[amendment], **kwargs)


def apply_amendments(base_versions, operations, **kwargs) -> ReplayResult:
    return replay_amendments(base_versions, operations, **kwargs)


def replay(base_versions, operations, **kwargs) -> ReplayResult:
    return replay_amendments(base_versions, operations, **kwargs)


def replay_operations(base_versions, operations, **kwargs) -> ReplayResult:
    return replay_amendments(base_versions, operations, **kwargs)
