"""Bitemporal core for the temporal legal engine.

This module builds on the public value objects in :mod:`temporal_engine.domain`
and makes time *explicit*:

* **Legal valid time** vs **system transaction time** are separate axes
  (:class:`TemporalAxis.LEGAL_VALID_TIME` /
  :class:`TemporalAxis.SYSTEM_TRANSACTION_TIME`).  A version can be in legal
  force on a date while not yet recorded in the system, and a correction can
  be recorded later without changing what was recorded earlier.
* **Unknown dates are explicit.**  :class:`LegalDate` already distinguishes
  ``KNOWN`` / ``UNKNOWN`` / ``NOT_APPLICABLE`` / ``BEFORE_RECORD`` /
  ``CONFLICTING`` / ``CONDITIONAL``.  Unknown values are never silently
  treated as ``None``, "not in force", "in force", or sortable.  Ordering
  helpers return ``None`` when order cannot be decided, and
  :func:`require_known` raises :class:`UnknownDateError`.
* **System time is explicit and deterministic.**  Nothing here calls
  ``utc_now()``; callers pass timezone-aware UTC ``datetime`` values.  Naive
  datetimes are rejected.  A missing ``transaction_time`` means "do not
  filter on system time", not "use the current wall clock".
* **Corrections and conflicts are surfaced.**  Version selection is
  correction-aware and reports :class:`ConflictStatus` plus
  :class:`UncertaintyStatus`; it never silently picks a winner without
  flagging it.

No external dependencies.  No legal authority is asserted; no real
jurisdiction data is embedded.
"""
from __future__ import annotations

import dataclasses
import unicodedata
from dataclasses import dataclass, field, replace
from datetime import date, datetime, timezone
from difflib import unified_diff
from typing import Iterable, Mapping, Sequence

from .domain import (
    AmendmentOperation,
    AmendmentOperationType,
    BitemporalInterval,
    CommencementEvent,
    ConditionFulfillment,
    ConflictStatus,
    DateKnowledge,
    DatePrecision,
    EvidenceRecord,
    EvidenceVerificationStatus,
    ExecutionStatus,
    HumanReviewStatus,
    InstrumentVersion,
    Jurisdiction,
    LegalAssertion,
    LegalDate,
    LegalInstrument,
    LegalInterval,
    LegalProvision,
    ProvisionVersion,
    SourceDocument,
    SourceType,
    TemporalAxis,
    TransactionInterval,
    UncertaintyStatus,
    ValidationStatus,
    ensure_utc,
    utc_now,
)
from .commencement import (
    COMMENCEMENT_TYPES,
    CommencementStatus,
    commencement_events_after_ceiling,
    commencement_gate,
    condition_fulfillments_after_ceiling,
)

__all__ = [
    # re-exported public domain primitives
    "BitemporalInterval",
    "ConflictStatus",
    "DateKnowledge",
    "DatePrecision",
    "EvidenceRecord",
    "EvidenceVerificationStatus",
    "HumanReviewStatus",
    "InstrumentVersion",
    "Jurisdiction",
    "LegalAssertion",
    "LegalDate",
    "LegalInstrument",
    "LegalInterval",
    "LegalProvision",
    "ProvisionVersion",
    "SourceDocument",
    "SourceType",
    "TemporalAxis",
    "TransactionInterval",
    "UncertaintyStatus",
    "ensure_utc",
    "utc_now",
    # constants
    "MIN_TRANSACTION_TIME",
    "REPLAY_EPOCH",
    "MAX_TRANSACTION_TIME",
    "UNKNOWN_DATE",
    "NOT_APPLICABLE_DATE",
    "UNKNOWN_LEGAL_START",
    # exceptions
    "TemporalError",
    "UnknownDateError",
    "UnknownSystemTimeError",
    "NaiveDatetimeError",
    # explicit time constructors
    "known_date",
    "unknown_date",
    "not_applicable_date",
    "before_record_date",
    "conflicting_date",
    "conditional_date",
    "transaction_interval",
    "ensure_system_time",
    "now_explicit",
    # unknown-date predicates
    "is_known",
    "is_unknown",
    "is_not_applicable",
    "is_before_record",
    "is_conflicting",
    "is_conditional",
    "known_value",
    "require_known",
    "precision_of",
    "knowledge_of",
    # ordering
    "compare_legal_dates",
    "compare_dates",
    "effective_order_date",
    "is_before",
    "is_on_or_before",
    "is_after",
    "is_on_or_after",
    "operation_sort_key",
    "sort_known",
    "sort_known_first",
    # intervals
    "legal_interval",
    "legal_contains",
    "in_force",
    "is_in_force",
    "interval_contains",
    "known_at",
    "transaction_known_at",
    "bitemporal_contains",
    "effective_period",
    "get_effective_period",
    # version selection
    "TemporalQuery",
    "VersionSelection",
    "VersionComparison",
    "version_at",
    "at_legal_time",
    "at_system_time",
    "version_at_legal_time",
    "version_at_transaction_time",
    "provision_at",
    "instrument_at",
    "history",
    "provision_history",
    "instrument_history",
    "compare_versions",
    "correction_chain",
    "apply_version_corrections",
    # evidence
    "source_evidence",
    "get_source_evidence",
    "evidence_for",
    # text
    "normalize_text",
]

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

#: Explicit "no system time at all" lower bound (timezone-aware UTC).
MIN_TRANSACTION_TIME: datetime = datetime(1, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
#: Deterministic system time used for reconstructed versions when no explicit
#: ``recorded_at`` is supplied.  Never "now".
REPLAY_EPOCH: datetime = MIN_TRANSACTION_TIME
#: Explicit upper bound for system time (timezone-aware UTC).
MAX_TRANSACTION_TIME: datetime = datetime(9999, 12, 31, 23, 59, 59, 999999, tzinfo=timezone.utc)
#: Explicit unknown legal date.
UNKNOWN_DATE: LegalDate = LegalDate.unknown()
#: Explicit not-applicable legal date.
NOT_APPLICABLE_DATE: LegalDate = LegalDate.not_applicable()
#: Alias for an unknown legal interval start.
UNKNOWN_LEGAL_START: LegalDate = LegalDate.unknown()

_WHITESPACE = " \t\n\r\f\v"


# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------


class TemporalError(Exception):
    """Base class for temporal engine errors."""


class UnknownDateError(TemporalError, ValueError):
    """Raised when a known legal date is required but the date is unknown."""


class UnknownSystemTimeError(TemporalError, ValueError):
    """Raised when explicit system time is required but not provided."""


class NaiveDatetimeError(TemporalError, ValueError):
    """Raised when a datetime is not timezone-aware."""


# ---------------------------------------------------------------------------
# Explicit legal-time constructors
# ---------------------------------------------------------------------------


def known_date(
    value: date,
    precision: DatePrecision = DatePrecision.DAY,
    original_text: str | None = None,
) -> LegalDate:
    """Construct a known :class:`LegalDate`."""

    if isinstance(value, datetime):
        raise TypeError("known_date expects a datetime.date, not a datetime.datetime")
    return LegalDate.known(value=value, precision=precision, original_text=original_text)


def unknown_date(original_text: str | None = None, uncertainty: str | None = None) -> LegalDate:
    """Construct an explicitly *unknown* legal date (never ``None``)."""

    return LegalDate.unknown(original_text=original_text, uncertainty=uncertainty)


def not_applicable_date() -> LegalDate:
    """Construct an explicitly not-applicable legal date."""

    return LegalDate.not_applicable()


def before_record_date(original_text: str | None = None) -> LegalDate:
    """Construct a legal date known only to be before the start of the record."""

    return LegalDate(
        value=None,
        precision=DatePrecision.UNKNOWN,
        knowledge=DateKnowledge.BEFORE_RECORD,
        original_text=original_text,
    )


def conflicting_date(
    value: date | None = None,
    original_text: str | None = None,
    uncertainty: str | None = None,
    precision: DatePrecision = DatePrecision.DAY,
) -> LegalDate:
    """Construct a legal date whose value is conflicting between sources."""

    if value is None:
        precision = DatePrecision.UNKNOWN
    return LegalDate(
        value=value,
        precision=precision,
        knowledge=DateKnowledge.CONFLICTING,
        uncertainty=uncertainty,
        original_text=original_text,
    )


def conditional_date(
    value: date | None = None,
    original_text: str | None = None,
    uncertainty: str | None = None,
    condition: str | None = None,
    precision: DatePrecision = DatePrecision.DAY,
) -> LegalDate:
    """Construct a legal date that is conditional (not yet determined)."""

    if value is None:
        precision = DatePrecision.UNKNOWN
    note = uncertainty or condition
    return LegalDate(
        value=value,
        precision=precision,
        knowledge=DateKnowledge.CONDITIONAL,
        uncertainty=note,
        original_text=original_text,
    )


# ---------------------------------------------------------------------------
# Explicit system-time constructors
# ---------------------------------------------------------------------------


def ensure_system_time(value: datetime, name: str = "transaction_time") -> datetime:
    """Return ``value`` as timezone-aware UTC or raise.

    Explicit system time is required; naive datetimes are never assumed to be
    UTC.  ``None`` raises :class:`UnknownSystemTimeError`.
    """

    if value is None:  # type: ignore[comparison-overlap]
        raise UnknownSystemTimeError(f"{name} is required; system time must be explicit")
    if not isinstance(value, datetime):
        raise TypeError(f"{name} must be a datetime.datetime, got {type(value).__name__}")
    try:
        return ensure_utc(value)
    except ValueError as exc:
        raise NaiveDatetimeError(f"{name} must be timezone-aware: {exc}") from exc


def transaction_interval(
    recorded_at: datetime,
    superseded_at: datetime | None = None,
) -> TransactionInterval:
    """Construct a :class:`TransactionInterval` with explicit UTC system time."""

    rec = ensure_system_time(recorded_at, "recorded_at")
    sup = None if superseded_at is None else ensure_system_time(superseded_at, "superseded_at")
    return TransactionInterval(recorded_at=rec, superseded_at=sup)


def now_explicit() -> datetime:
    """Explicit current system time (UTC).

    Provided for callers that *choose* to record "now"; replay/selection
    functions never call this implicitly.  Recording wall-clock time does not
    affect legal valid time.
    """

    return utc_now()


# ---------------------------------------------------------------------------
# Unknown-date predicates
# ---------------------------------------------------------------------------


def knowledge_of(value: LegalDate) -> DateKnowledge:
    return value.knowledge


def precision_of(value: LegalDate) -> DatePrecision:
    return value.precision


def is_known(value: LegalDate) -> bool:
    """True only for a concrete, fully known day/month/year-precision date."""

    return (
        value.knowledge == DateKnowledge.KNOWN
        and value.value is not None
        and value.precision != DatePrecision.UNKNOWN
    )


def is_unknown(value: LegalDate) -> bool:
    """True only for explicitly UNKNOWN; conflicting/conditional/not-applicable are distinct."""

    return value.knowledge == DateKnowledge.UNKNOWN


def is_not_applicable(value: LegalDate) -> bool:
    return value.knowledge == DateKnowledge.NOT_APPLICABLE


def is_before_record(value: LegalDate) -> bool:
    return value.knowledge == DateKnowledge.BEFORE_RECORD


def is_conflicting(value: LegalDate) -> bool:
    return value.knowledge == DateKnowledge.CONFLICTING


def is_conditional(value: LegalDate) -> bool:
    return value.knowledge == DateKnowledge.CONDITIONAL


def known_value(value: LegalDate) -> date | None:
    """The concrete date if known, else ``None`` (never a fake default)."""

    return value.value if is_known(value) else None


def require_known(value: LegalDate, name: str = "date") -> date:
    """Return the concrete date or raise :class:`UnknownDateError`."""

    if is_known(value):
        assert value.value is not None
        return value.value
    raise UnknownDateError(
        f"{name} is not known (knowledge={value.knowledge.value}, "
        f"precision={value.precision.value}, original_text={value.original_text!r})"
    )


# ---------------------------------------------------------------------------
# Ordering with unknowns
# ---------------------------------------------------------------------------


def _ordering_key(value: LegalDate) -> tuple[int, int] | None:
    """Total order key or ``None`` when order cannot be decided."""

    if value.knowledge == DateKnowledge.BEFORE_RECORD:
        return (0, 0)  # sorts before every concrete date
    if is_known(value):
        assert value.value is not None
        # precision-coarse dates still sort by their concrete anchor; unknown
        # precision without a value cannot occur for KNOWN per domain rules.
        return (1, value.value.toordinal())
    # UNKNOWN / NOT_APPLICABLE / CONFLICTING / CONDITIONAL cannot be ordered.
    return None


def _legal_date_range(value: LegalDate) -> tuple[date, date] | None:
    if not is_known(value) or value.value is None:
        return None
    if value.precision == DatePrecision.YEAR:
        return (date(value.value.year, 1, 1), date(value.value.year + 1, 1, 1))
    if value.precision == DatePrecision.MONTH:
        low = date(value.value.year, value.value.month, 1)
        high = (
            date(value.value.year + 1, 1, 1)
            if value.value.month == 12
            else date(value.value.year, value.value.month + 1, 1)
        )
        return (low, high)
    return None


def compare_legal_dates(a: LegalDate, b: LegalDate) -> int | None:
    """Compare two legal dates.

    Returns ``-1``/``0``/``1``, or ``None`` when ordering cannot be decided
    because either date is unknown / not applicable / conflicting /
    conditional.  Unknown is never silently treated as earliest or latest.
    Coarse month/year dates compare only when their possible ranges are
    disjoint; overlapping coarse ranges are indeterminate.
    """

    if is_known(a) and is_known(b) and (
        a.precision != DatePrecision.DAY or b.precision != DatePrecision.DAY
    ):
        def _range(v: LegalDate) -> tuple[date, date]:
            possible = _legal_date_range(v)
            if possible is not None:
                return possible
            assert v.value is not None
            return (v.value, date.fromordinal(v.value.toordinal() + 1))

        range_a, range_b = _range(a), _range(b)
        if range_a[1] <= range_b[0]:
            return -1
        if range_b[1] <= range_a[0]:
            return 1
        return None

    ka = _ordering_key(a)
    kb = _ordering_key(b)
    if ka is None or kb is None:
        return None
    if ka < kb:
        return -1
    if ka > kb:
        return 1
    return 0


def compare_dates(a: LegalDate, b: LegalDate) -> int | None:
    """Alias of :func:`compare_legal_dates`."""

    return compare_legal_dates(a, b)


def _ternary_op(a: LegalDate, b: LegalDate, op) -> bool | None:
    cmp = compare_legal_dates(a, b)
    if cmp is None:
        return None
    return op(cmp)


def is_before(a: LegalDate, b: LegalDate) -> bool | None:
    return _ternary_op(a, b, lambda c: c < 0)


def is_on_or_before(a: LegalDate, b: LegalDate) -> bool | None:
    return _ternary_op(a, b, lambda c: c <= 0)


def is_after(a: LegalDate, b: LegalDate) -> bool | None:
    return _ternary_op(a, b, lambda c: c > 0)


def is_on_or_after(a: LegalDate, b: LegalDate) -> bool | None:
    return _ternary_op(a, b, lambda c: c >= 0)


def sort_known(values: Iterable[LegalDate]) -> list[LegalDate]:
    """Sort known dates ascending; unknowns are *not* silently placed."""

    known = [v for v in values if _ordering_key(v) is not None]
    return sorted(known, key=lambda v: _ordering_key(v) or (0, 0))


def sort_known_first(values: Iterable[LegalDate]) -> list[LegalDate]:
    """Sort known dates ascending first, then unknowns, deterministically."""

    seq = list(values)
    known = sorted((v for v in seq if _ordering_key(v) is not None), key=lambda v: _ordering_key(v) or (0, 0))
    unknown = sorted(
        (v for v in seq if _ordering_key(v) is None),
        key=lambda v: (v.knowledge.value, v.precision.value, v.original_text or "", v.uncertainty or ""),
    )
    return known + unknown


# ---------------------------------------------------------------------------
# Intervals
# ---------------------------------------------------------------------------


def legal_interval(
    start: LegalDate,
    end: LegalDate | None = None,
    start_inclusive: bool = True,
    end_inclusive: bool = False,
) -> LegalInterval:
    return LegalInterval(
        start=start,
        end=end if end is not None else not_applicable_date(),
        start_inclusive=start_inclusive,
        end_inclusive=end_inclusive,
    )


def legal_contains(interval: LegalInterval, as_of: date) -> bool | None:
    """``True``/``False``, or ``None`` if it cannot be decided (unknowns)."""

    return interval.contains(as_of)


def interval_contains(interval: LegalInterval, as_of: date) -> bool | None:
    return interval.contains(as_of)


def in_force(interval: LegalInterval, as_of: date) -> bool | None:
    return interval.contains(as_of)


def is_in_force(interval: LegalInterval, as_of: date) -> bool | None:
    return interval.contains(as_of)


def known_at(interval: TransactionInterval, transaction_time: datetime) -> bool:
    """Whether the record is visible at explicit system time ``transaction_time``."""

    return interval.known_at(ensure_system_time(transaction_time))


def transaction_known_at(interval: TransactionInterval, transaction_time: datetime) -> bool:
    return known_at(interval, transaction_time)


def bitemporal_contains(
    interval: BitemporalInterval,
    legal_date: date,
    transaction_time: datetime,
) -> bool | None:
    return interval.contains(legal_date, ensure_system_time(transaction_time))


# ---------------------------------------------------------------------------
# Version selection (bitemporal)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class TemporalQuery:
    """Explicit bitemporal query point.

    ``legal_date=None`` means the legal date is *unknown* (not "now", not
    "ignore"); results then carry ``UncertaintyStatus.UNKNOWN_EFFECTIVE_DATE``.
    ``transaction_time=None`` means no system-time filtering; it never means
    "current wall clock".
    """

    legal_date: date | LegalDate | None = None
    transaction_time: datetime | None = None
    axis: TemporalAxis = TemporalAxis.LEGAL_VALID_TIME

    def __post_init__(self) -> None:
        if self.transaction_time is not None:
            ensure_system_time(self.transaction_time, "transaction_time")

    def legal_date_known(self) -> date | None:
        ld = self.legal_date
        if ld is None:
            return None
        if isinstance(ld, LegalDate):
            return known_value(ld)
        return ld


@dataclass(frozen=True)
class VersionSelection:
    """Result of selecting a version at a bitemporal point.  Never hides doubt."""

    version: ProvisionVersion | InstrumentVersion | None
    uncertainty: UncertaintyStatus
    conflict_status: ConflictStatus
    legal_date: date | None
    transaction_time: datetime | None
    axis: TemporalAxis
    candidates: tuple[ProvisionVersion | InstrumentVersion, ...] = ()
    unknown_candidates: tuple[ProvisionVersion | InstrumentVersion, ...] = ()
    corrected_excluded: tuple[str, ...] = ()
    evidence_ids: tuple[str, ...] = ()
    source_id: str | None = None
    reason: str = ""
    # STEP13 (expert option (b), increment 1): display only, never a verdict
    # input. The selector's gate cutoff for this call is the normalized
    # transaction_time actually used (``t``), or None when open; the count
    # is how many supplied operations were recorded strictly after it, so a
    # replay/selector cutoff difference is visible in the output itself.
    known_at_ceiling: datetime | None = None
    operations_after_ceiling: int = 0
    # PR #3 review item 1: the same ceiling, the same strict cut, at the two
    # event doors -- how many of this target's commencement events, and how
    # many fulfillment records of this target's conditioned events, were
    # recorded after it.  Display only, never a verdict input, exactly like
    # ``operations_after_ceiling``: the door shows what the ceiling cut so a
    # caller can see the gap instead of reading a bare EXACT.  0 without a
    # ceiling, and 0 when the selection has no target to scope to.
    commencement_events_after_ceiling: int = 0
    condition_fulfillments_after_ceiling: int = 0

    @property
    def is_exact(self) -> bool:
        return self.version is not None and self.uncertainty == UncertaintyStatus.EXACT

    @property
    def is_unknown(self) -> bool:
        return self.version is None or self.uncertainty != UncertaintyStatus.EXACT


@dataclass(frozen=True)
class VersionComparison:
    """Deterministic diff between two versions."""

    a_version_id: str
    b_version_id: str
    text_changed: bool
    normalized_changed: bool
    legal_interval_changed: bool
    transaction_changed: bool
    repealed_changed: bool
    correction_changed: bool
    evidence_changed: bool
    unknown_fields_changed: bool
    diff: tuple[str, ...] = ()


def _version_id(v: ProvisionVersion | InstrumentVersion) -> str:
    return v.version_id


def _version_target_id(v: ProvisionVersion | InstrumentVersion) -> str:
    if isinstance(v, ProvisionVersion):
        return v.provision_id
    return v.instrument_id


def _require_operations(operations: object) -> None:
    """Reject ``None``: it is not a synonym for "no operation context"."""
    if operations is None:
        raise ValueError(
            "operations must be a Sequence[AmendmentOperation]; got None. "
            "Pass operations=() to assert that the caller has no operation context."
        )


def _require_commencements(commencements: object) -> None:
    """Reject ``None``: it is not a synonym for "no commencement events"."""
    if commencements is None:
        raise ValueError(
            "commencements must be a Sequence[CommencementEvent]; got None. "
            "Pass commencements=() to assert that the caller has no commencement-event context."
        )


def _require_commencement_sources(storage: object, commencements: object) -> None:
    """Reject two commencement authorities at once.

    ``storage`` and an explicit non-empty ``commencements`` sequence are
    alternative sources of commencement events.  Merging them would invent a
    knowledge set no caller held; letting one silently win would ignore the
    other.  A deliberate overlay is a named future mode, not default behaviour.
    """
    if storage is not None and commencements:
        raise ValueError(
            "storage and commencements are two commencement authorities; pass exactly one. "
            f"Got storage={type(storage).__name__!r} and {len(commencements)} explicit commencement event(s)."
        )


def _require_condition_fulfillment_sources(storage: object, fulfillments: object) -> None:
    """Reject two condition-fulfillment authorities at once, and ``None``.

    ``storage`` and an explicit non-empty ``fulfillments`` sequence are
    alternative sources of condition records.  Merging them would invent a
    knowledge set no caller held; letting one silently win would ignore the
    other.  ``None`` is rejected like ``commencements=None``: omission is
    already the assertion ``()``.
    """
    if fulfillments is None:
        raise ValueError(
            "fulfillments must be a Sequence[ConditionFulfillment]; got None. "
            "Pass fulfillments=() for no condition fulfillment context."
        )
    if storage is not None and fulfillments:
        raise ValueError(
            "storage and fulfillments are two condition-fulfillment authorities; pass exactly one. "
            f"Got storage={type(storage).__name__!r} and {len(fulfillments)} explicit condition fulfillment(s)."
        )


def _legacy_operation_precedes(
    operations: Sequence[AmendmentOperation],
    target_id: str,
    legal_date: date | None,
) -> bool:
    """True iff an operation with *unknown recorded time* may legally precede.

    ``operations`` must not be ``None``; the boundary validates it
    (``_require_operations``).
    Unknown system time is the only gap this predicate closes: replay can place
    a known ``recorded_at`` on the transaction timeline, but cannot place
    ``None``.  A known effective date on/before the queried legal date is
    therefore enough to refuse an EXACT reconstruction claim.

    Why the rule stays rather than being removed as over-conservative: replay
    refuses to place an operation whose recorded time is unknown, so the two
    doors disagree about the same case unless the selector refuses ``EXACT``
    too.  Removing this rule alone would let the selector say ``EXACT`` on a
    version whose commencement replay will not settle, and two components
    disagreeing about certainty is the failure this engine exists to prevent.
    The conservative answer wins, because the direction of the error matters:
    a caller told "partially reconstructed" can go and check, and a caller told
    ``EXACT`` will not.
    """
    if legal_date is None:
        return False
    return any(
        op.target_id == target_id
        and getattr(op, "recorded_at", None) is None
        and is_known(op.effective_date)
        and op.effective_date.value is not None
        and op.effective_date.value <= legal_date
        for op in operations
    )


# temporal.py — the selector-side decision channel
_BAD_COMMENCEMENT = frozenset({
    CommencementStatus.CONDITIONAL,
    CommencementStatus.CONFLICTING,
    CommencementStatus.UNKNOWN_COMMENCEMENT,
})

def _correction_gate_relevant(
    target_id: str,
    operations: Sequence[AmendmentOperation],
    known_at: datetime | None,
) -> bool:
    """True when a known correction can change the gate's raw verdict for target_id.

    Conservative: any match refuses EXACT; it never proves EXACT.  Callers must
    consult this only while uncertainty is still EXACT (both current call sites do).

    Why it stays, and stays one-sided: a recorded correction can move
    commencement, and the selector can see the correction while replay's gate
    cannot.  So the selector refuses ``EXACT`` on the possibility alone, and it
    is right to: the rule never grants certainty it has not got, and the
    alternative - answering ``EXACT`` while a recorded correction might move the
    date - is a certainty claim the evidence does not support.  Pinned by D15;
    do not narrow it to "corrections that certainly move commencement", because
    deciding that is the very thing this predicate refuses to guess at.
    """
    by_id = {op.operation_id: op for op in operations}
    for c in operations:
        if c.operation_type is not AmendmentOperationType.CORRECT_PREVIOUS_AMENDMENT:
            continue
        if not c.corrects_operation_id:
            continue
        if known_at is not None and c.recorded_at is not None:
            if ensure_system_time(c.recorded_at) > known_at:
                continue
        # recorded_at is None: selector fallback = known at the cutoff (conservative).
        t = by_id.get(c.corrects_operation_id)
        if t is None:
            continue  # target not supplied: same blindness as the gate
        p = c.payload or {}
        field = p.get("field") or p.get("corrected_field")
        merged_target = p.get("target_id") or t.target_id
        if field == "target_id":
            value = p.get("value", p.get("corrected_value"))
            if value is not None:
                merged_target = value
        if target_id != t.target_id and target_id != merged_target:
            continue
        if (
            t.operation_type in COMMENCEMENT_TYPES
            or p.get("operation_type") in COMMENCEMENT_TYPES
            or field in {"new_effective_date", "effective_date", "operation_type"}
            or c.new_effective_date is not None
        ):
            return True
    return False

def commencement_uncertainty(
    target_id: str,
    operations: Sequence[AmendmentOperation],
    commencements: Sequence[CommencementEvent] = (),
    *,
    known_at: datetime | None = None,
    fulfillments: Sequence[ConditionFulfillment] = (),
) -> tuple[UncertaintyStatus, ConflictStatus] | None:
    """R-bad: refuse EXACT when the commencement gate replay honours is bad.

    Returns (UNRESOLVED_AMENDMENT, CONFLICTING_SOURCES) for a CONFLICTING gate,
    (UNRESOLVED_AMENDMENT, NONE) for CONDITIONAL/UNKNOWN_COMMENCEMENT, else None.
    ``known_at`` is the query's transaction_time (None = no system-time filter).
    Commencement events with unknown recorded time, or recorded after
    ``known_at``, refuse EXACT; the events never grant it.  A conditioned
    event refuses EXACT unless a supplied ``fulfillments`` record proves it
    fulfilled by ``known_at``.  Distinct known commencement dates pooled
    across every visible source refuse EXACT as conflicting sources --
    each event counts separately, while SET/DELAY operations contribute
    only their single latest visible known date, which can itself dispute
    an event date.  The gate now reports that dispute itself
    (``CONFLICTING`` with the latest safe date), so the first check below
    already refuses EXACT; the pool at the end is kept as a second,
    independent layer, not as the only one.
    """
    status, _date, _recorded = commencement_gate(
        target_id, operations, commencements, known_at=known_at, fulfillments=fulfillments
    )
    if status is CommencementStatus.CONFLICTING:
        return UncertaintyStatus.UNRESOLVED_AMENDMENT, ConflictStatus.CONFLICTING_SOURCES
    if status is not None and status in _BAD_COMMENCEMENT:
        return UncertaintyStatus.UNRESOLVED_AMENDMENT, ConflictStatus.NONE
    if _correction_gate_relevant(target_id, operations, known_at):
        return UncertaintyStatus.UNRESOLVED_AMENDMENT, ConflictStatus.NONE
    # PR #3 review: two independent commencement events known at the
    # cutoff with different known dates conflict exactly as in
    # ``commencement_of`` (distinct known dates > 1): the query door must
    # not claim EXACT on a date the sources dispute.  The gate reports
    # that dispute itself now, so a pooled conflict is normally caught by
    # the CONFLICTING check above; this pool stays as the second layer so
    # the door still refuses EXACT on a disputed date if the gate's
    # verdict ever narrows again.  Events the gate already rejected never
    # reach this check (bad status returned above), so conditioned/unknown
    # events contribute nothing here either; final check, after the
    # correction gate, so every prior refusal keeps its existing
    # precedence.
    # PR #3 delegated ruling (2026), narrowed by the leader's two-delay
    # decision: the pool is every known commencement source visible at
    # the ceiling, not events alone -- but the sources are collected by
    # kind.  Each commencement event is an independent source (two
    # events with different known dates conflict).  DELAY_COMMENCEMENT /
    # SET_EFFECTIVE_DATE operations instead follow the gate's documented
    # latest-is-safe rule (commencement.py): only the single latest
    # visible known ``new_effective_date`` among them counts, so
    # sequential delays/sets never dispute each other -- while that one
    # operation date can still dispute an event date.  Operations are
    # filtered by the gate's own visibility rules (commencement type,
    # pending, not invalid, not conflicted, strict ceiling cut on a
    # known ``recorded_at``; an undated operation stays visible, as in
    # the gate), so a source the gate ignores contributes nothing.
    # Conflict only when the pooled distinct dates then exceed 1.
    _known_commencement_dates = {
        ev.commencement_date.value
        for ev in commencements
        if ev.target_id == target_id
        and ev.recorded_at is not None
        and not ev.unknown_date
        and ev.commencement_date.knowledge is DateKnowledge.KNOWN
        and ev.commencement_date.value is not None
        and (known_at is None or ensure_utc(ev.recorded_at) <= known_at)
    }
    _known_operation_dates = [
        op.new_effective_date.value
        for op in operations
        if op.target_id == target_id
        and op.operation_type in COMMENCEMENT_TYPES
        and op.execution_status == ExecutionStatus.PENDING
        and op.validation_status != ValidationStatus.INVALID
        and op.conflict_status not in {ConflictStatus.CONFLICTING_SOURCES, ConflictStatus.UNRESOLVED}
        and op.new_effective_date is not None
        and op.new_effective_date.knowledge is DateKnowledge.KNOWN
        and op.new_effective_date.value is not None
        and not (
            known_at is not None
            and op.recorded_at is not None
            and ensure_utc(op.recorded_at) > known_at
        )
    ]
    if _known_operation_dates:
        _known_commencement_dates.add(max(_known_operation_dates))
    if len(_known_commencement_dates) > 1:
        return UncertaintyStatus.UNRESOLVED_AMENDMENT, ConflictStatus.CONFLICTING_SOURCES
    return None


def _version_transaction_key(v: ProvisionVersion | InstrumentVersion) -> tuple[datetime, str]:
    return (v.transaction.recorded_at, v.version_id)


def _known_at_or_open(v: ProvisionVersion | InstrumentVersion, transaction_time: datetime | None) -> bool:
    if transaction_time is None:
        return True
    return v.transaction.known_at(ensure_system_time(transaction_time))


def correction_chain(
    version_id: str,
    versions: Sequence[ProvisionVersion | InstrumentVersion],
) -> tuple[str, ...]:
    """Follow ``correction_of_version_id`` links, deterministically; cycles stop."""

    by_id = {v.version_id: v for v in versions}
    chain: list[str] = []
    seen: set[str] = set()
    cur: str | None = version_id
    while cur is not None and cur not in seen:
        seen.add(cur)
        chain.append(cur)
        v = by_id.get(cur)
        cur = getattr(v, "correction_of_version_id", None) if v is not None else None
    return tuple(chain)


def apply_version_corrections(
    versions: Sequence[ProvisionVersion | InstrumentVersion],
    transaction_time: datetime | None = None,
) -> tuple[tuple[ProvisionVersion | InstrumentVersion, ...], tuple[str, ...]]:
    """Exclude versions superseded by a *known* correction at ``transaction_time``.

    Returns ``(visible_versions, corrected_excluded_ids)``.  A correction
    version corrects another version; the corrected original is hidden once
    the correction is recorded (and known at ``transaction_time``).  Original
    versions are never mutated.
    """

    t = None if transaction_time is None else ensure_system_time(transaction_time)
    by_id = {v.version_id: v for v in versions}
    corrected: dict[str, str] = {}
    causally_invalid: set[str] = set()
    for v in versions:
        target = getattr(v, "correction_of_version_id", None)
        if target is None:
            continue
        target_version = by_id.get(target)
        if target_version is not None and v.transaction.recorded_at < target_version.transaction.recorded_at:
            causally_invalid.add(v.version_id)
            continue
        if not _known_at_or_open(v, t):
            continue
        corrected[target] = v.version_id

    def _correction_root(version) -> str:
        seen: set[str] = set()
        cur = version
        while (
            cur.correction_of_version_id is not None
            and cur.correction_of_version_id in by_id
            and cur.version_id not in seen
        ):
            seen.add(cur.version_id)
            cur = by_id[cur.correction_of_version_id]
        return cur.version_id

    def _interval_contains(outer, inner) -> bool:
        if outer.legal_interval.start != inner.legal_interval.start:
            return False
        outer_end = outer.legal_interval.end
        inner_end = inner.legal_interval.end
        if outer_end.knowledge == DateKnowledge.NOT_APPLICABLE:
            return True
        if inner_end.knowledge == DateKnowledge.NOT_APPLICABLE:
            return False
        return bool(
            outer_end.value is not None
            and inner_end.value is not None
            and outer_end.value >= inner_end.value
        )

    # A predecessor overlay refreshed/derived at or after a direct correction
    # for the same root covers that direct correction's segment.  Exclude the
    # covered direct overlay so only the predecessor segment remains visible;
    # parallel direct corrections (neither is a predecessor overlay) still both
    # remain visible and are reported as conflicting by version_at.
    superseded_by_predecessor: set[str] = set()
    for predecessor in versions:
        if predecessor.version_id in causally_invalid:
            continue
        if "-predecessor" not in predecessor.version_id:
            continue
        if getattr(predecessor, "correction_of_version_id", None) is None:
            continue
        if not _known_at_or_open(predecessor, t):
            continue
        for candidate in versions:
            if candidate.version_id == predecessor.version_id:
                continue
            if candidate.version_id in causally_invalid:
                continue
            if getattr(candidate, "correction_of_version_id", None) is None:
                continue
            if not _known_at_or_open(candidate, t):
                continue
            if candidate.transaction.recorded_at > predecessor.transaction.recorded_at:
                continue
            if _correction_root(candidate) != _correction_root(predecessor):
                continue
            if _interval_contains(predecessor, candidate):
                superseded_by_predecessor.add(candidate.version_id)

    # Segment supersession: a known predecessor overlay representing a legal
    # segment supersedes any earlier-recorded version wholly inside that
    # segment (e.g. intermediate originals before a late commencement delay).
    def _start_ordinal(v) -> int | None:
        ld = v.legal_interval.start
        if ld.knowledge in (DateKnowledge.BEFORE_RECORD, DateKnowledge.NOT_APPLICABLE):
            return date.min.toordinal()
        return ld.value.toordinal() if is_known(ld) and ld.value is not None else None

    def _end_ordinal_exclusive(v) -> int | None:
        ld = v.legal_interval.end
        if ld.knowledge == DateKnowledge.NOT_APPLICABLE:
            return date.max.toordinal() + 1
        if is_known(ld) and ld.value is not None:
            return ld.value.toordinal() + (1 if v.legal_interval.end_inclusive else 0)
        return None

    for predecessor in versions:
        if predecessor.version_id in causally_invalid:
            continue
        if "-predecessor" not in predecessor.version_id:
            continue
        if getattr(predecessor, "correction_of_version_id", None) is None:
            continue
        if not _known_at_or_open(predecessor, t):
            continue
        _p_start = _start_ordinal(predecessor)
        _p_end = _end_ordinal_exclusive(predecessor)
        if _p_start is None or _p_end is None:
            continue
        for candidate in versions:
            if candidate.version_id == predecessor.version_id:
                continue
            if candidate.version_id in causally_invalid:
                continue
            if candidate.transaction.recorded_at > predecessor.transaction.recorded_at:
                continue
            _c_start = _start_ordinal(candidate)
            _c_end = _end_ordinal_exclusive(candidate)
            if _c_start is None or _c_end is None:
                continue
            if _c_start >= _p_start and _c_end <= _p_end:
                superseded_by_predecessor.add(candidate.version_id)

    visible = [
        v for v in versions
        if v.version_id not in corrected
        and v.version_id not in causally_invalid
        and v.version_id not in superseded_by_predecessor
    ]
    visible.sort(key=_version_transaction_key)
    return tuple(visible), tuple(sorted(corrected))


def _matches_legal(v: ProvisionVersion | InstrumentVersion, as_of: date) -> bool | None:
    return v.legal_interval.contains(as_of)


def _has_conflicting_boundary(v: ProvisionVersion | InstrumentVersion) -> bool:
    return (
        v.legal_interval.start.knowledge == DateKnowledge.CONFLICTING
        or v.legal_interval.end.knowledge == DateKnowledge.CONFLICTING
    )


def _legal_intervals_overlap(
    a: ProvisionVersion | InstrumentVersion,
    b: ProvisionVersion | InstrumentVersion,
) -> bool:
    def _start_ord(v) -> int | None:
        ld = v.legal_interval.start
        if ld.knowledge in (DateKnowledge.BEFORE_RECORD, DateKnowledge.NOT_APPLICABLE):
            return date.min.toordinal()
        if is_known(ld) and ld.value is not None:
            return ld.value.toordinal()
        return None

    def _end_ord_exclusive(v) -> int | None:
        ld = v.legal_interval.end
        if ld.knowledge == DateKnowledge.NOT_APPLICABLE:
            return date.max.toordinal() + 1
        if is_known(ld) and ld.value is not None:
            return ld.value.toordinal() + (1 if v.legal_interval.end_inclusive else 0)
        return None

    a_start, b_start = _start_ord(a), _start_ord(b)
    a_end, b_end = _end_ord_exclusive(a), _end_ord_exclusive(b)
    if None in {a_start, b_start, a_end, b_end}:
        return True
    assert a_start is not None and b_start is not None and a_end is not None and b_end is not None
    return a_start < b_end and b_start < a_end


def version_at(
    versions: Sequence[ProvisionVersion | InstrumentVersion],
    legal_date: date | LegalDate | None = None,
    transaction_time: datetime | None = None,
    *,
    axis: TemporalAxis = TemporalAxis.LEGAL_VALID_TIME,
    query: TemporalQuery | None = None,
    identifier: str | None = None,
    known_evidence_ids: Iterable[str] | None = None,
    operations: Sequence[AmendmentOperation] = (),
    commencements: Sequence[CommencementEvent] = (),
    fulfillments: Sequence[ConditionFulfillment] = (),
) -> VersionSelection:
    """Select a version at explicit legal time AND system time.

    * ``legal_date`` accepts a ``datetime.date`` or :class:`LegalDate`.  An
      unknown legal date (``None`` / ``LegalDate.unknown()``) yields
      ``UncertaintyStatus.UNKNOWN_EFFECTIVE_DATE`` with no version; unknown is
      never treated as in-force.
    * ``transaction_time`` filters on system time; ``None`` = no filtering
      (never wall-clock "now").
    * ``axis=TemporalAxis.SYSTEM_TRANSACTION_TIME`` requires explicit
      ``transaction_time``; legal filtering is then applied only if
      ``legal_date`` is known.  On the legal axis, legal filtering always
      applies when the date is known.
    * Conflicting known versions (overlapping in-force versions with
      different text) are flagged ``ConflictStatus.CONFLICTING_SOURCES`` +
      ``UncertaintyStatus.CONFLICTING_SOURCES``; a deterministic winner is
      still returned but never silently.
    * ``identifier`` optionally restricts to one provision/instrument id.
    * ``operations`` are amendment operations known to the caller for the
      same records. They are used only to refuse an EXACT claim when an
      operation with unknown recorded time may legally precede the selected
      version. Omitting them asserts that the caller has no operation
      context; the selector cannot then detect that gap. Unlike
      ``known_evidence_ids``, ``None`` is rejected: omission is already an
      assertion (``()``), and ``None`` would assert on the caller's behalf.
      ``operations`` should be the *effective* (post-correction) set; a
      commencement op on the same target whose gate is conditional/
      conflicting/unknown at ``transaction_time`` refuses EXACT
      (``UNRESOLVED_AMENDMENT``); ``t`` is already normalized, ``None`` = no filter.
    * ``commencements`` are commencement events known to the caller for the
      same records, judged by the same gate: an event with unknown recorded
      time, or recorded after ``transaction_time``, refuses EXACT;
      ``None`` is rejected (pass ``commencements=()`` for no event context).
    * ``fulfillments`` are condition-fulfillment records known to the caller,
      judged by the same gate: only a record proving a conditioned event
      fulfilled by ``transaction_time`` lets that event grant EXACT; the
      free-text condition alone never does.
    """

    if query is not None:
        legal_date = query.legal_date
        transaction_time = query.transaction_time
        axis = query.axis
    _require_operations(operations)
    _require_commencements(commencements)

    seq: list[ProvisionVersion | InstrumentVersion] = list(versions)
    if identifier is not None:
        seq = [v for v in seq if _version_target_id(v) == identifier]

    # Resolve explicit system time.
    if transaction_time is not None:
        t = ensure_system_time(transaction_time)
    else:
        t = None
    if axis == TemporalAxis.SYSTEM_TRANSACTION_TIME and t is None:
        raise UnknownSystemTimeError(
            "axis=SYSTEM_TRANSACTION_TIME requires explicit transaction_time"
        )

    # STEP13 increment 1: computed once, shared by every return below.
    _known_at_ceiling = t
    _operations_after_ceiling = (
        sum(
            1
            for _op in operations
            if _op.recorded_at is not None and ensure_utc(_op.recorded_at) > t
        )
        if t is not None
        else 0
    )
    # The event half of the same cut, scoped to the identifier under
    # selection (``None`` has no target, so there is nothing to scope to).
    _commencement_events_after_ceiling = (
        commencement_events_after_ceiling(identifier, commencements, t)
        if identifier is not None
        else 0
    )
    _condition_fulfillments_after_ceiling = (
        condition_fulfillments_after_ceiling(identifier, commencements, fulfillments, t)
        if identifier is not None
        else 0
    )

    # Resolve explicit legal time.
    legal_unknown = False
    as_of: date | None = None
    if legal_date is None:
        legal_unknown = True
    elif isinstance(legal_date, LegalDate):
        if is_known(legal_date):
            as_of = legal_date.value
        else:
            legal_unknown = True
    else:
        as_of = legal_date

    # Correction-aware filtering on system time.
    _pre_correction_by_id = {v.version_id: v for v in seq}
    seq, corrected_excluded = apply_version_corrections(seq, t)

    # System-time filtering.
    known_seq = [v for v in seq if _known_at_or_open(v, t)]

    evidence_ids: tuple[str, ...] = tuple(sorted({e for v in known_seq for e in v.evidence_ids}))

    if legal_unknown and axis == TemporalAxis.LEGAL_VALID_TIME:
        return VersionSelection(
            version=None,
            uncertainty=UncertaintyStatus.UNKNOWN_EFFECTIVE_DATE,
            conflict_status=ConflictStatus.NONE,
            legal_date=None,
            transaction_time=t,
            axis=axis,
            candidates=tuple(sorted(known_seq, key=_version_transaction_key)),
            unknown_candidates=(),
            corrected_excluded=corrected_excluded,
            evidence_ids=evidence_ids,
            source_id=None,
            reason="legal date is unknown; cannot decide which version is in force",
            known_at_ceiling=_known_at_ceiling,
            operations_after_ceiling=_operations_after_ceiling,
            commencement_events_after_ceiling=_commencement_events_after_ceiling,
            condition_fulfillments_after_ceiling=_condition_fulfillments_after_ceiling,
        )

    unknown_candidates: list[ProvisionVersion | InstrumentVersion] = []
    matches: list[ProvisionVersion | InstrumentVersion] = []

    if axis == TemporalAxis.SYSTEM_TRANSACTION_TIME:
        # System-time selection: latest recorded version per target at t.
        # Legal validity is applied additionally only when a legal date is known.
        pool = sorted(known_seq, key=_version_transaction_key)
        if as_of is not None:
            pool = [v for v in pool if _matches_legal(v, as_of) is not False]
        matches = pool
    else:
        # Legal-valid-time selection (+ system filtering already applied).
        for v in known_seq:
            verdict = _matches_legal(v, as_of) if as_of is not None else None
            if verdict is True:
                matches.append(v)
            elif verdict is None:
                unknown_candidates.append(v)
            # verdict False -> not in force
        matches.sort(key=_version_transaction_key)
        unknown_candidates.sort(key=_version_transaction_key)

    if not matches:
        _conflict_status = ConflictStatus.NONE
        if axis == TemporalAxis.SYSTEM_TRANSACTION_TIME:
            uncertainty = UncertaintyStatus.UNKNOWN_EFFECTIVE_DATE
            reason = "no version recorded at explicit system time"
        elif unknown_candidates and any(_has_conflicting_boundary(v) for v in unknown_candidates):
            uncertainty = UncertaintyStatus.CONFLICTING_SOURCES
            _conflict_status = ConflictStatus.CONFLICTING_SOURCES
            reason = "legal boundary is conflicting; no version can be selected safely"
        elif unknown_candidates:
            uncertainty = UncertaintyStatus.UNKNOWN_EFFECTIVE_DATE
            reason = "no definite in-force version; some versions have unknown legal dates"
        elif not seq:
            uncertainty = UncertaintyStatus.MISSING_BASELINE_TEXT
            reason = "no versions available"
        else:
            uncertainty = UncertaintyStatus.UNKNOWN_EFFECTIVE_DATE
            reason = "no version in force at requested time"
        return VersionSelection(
            version=None,
            uncertainty=uncertainty,
            conflict_status=_conflict_status,
            legal_date=as_of,
            transaction_time=t,
            axis=axis,
            candidates=(),
            unknown_candidates=tuple(unknown_candidates),
            corrected_excluded=corrected_excluded,
            evidence_ids=evidence_ids,
            source_id=None,
            reason=reason,
            known_at_ceiling=_known_at_ceiling,
            operations_after_ceiling=_operations_after_ceiling,
            commencement_events_after_ceiling=_commencement_events_after_ceiling,
            condition_fulfillments_after_ceiling=_condition_fulfillments_after_ceiling,
        )

    if axis == TemporalAxis.SYSTEM_TRANSACTION_TIME:
        # Collapse to the latest-recorded version(s) per target.  Keeping ties
        # lets conflict detection below decide; a pure recorded chain for one
        # target has a single latest version and is not a legal conflict.
        per_target: dict[str, list[ProvisionVersion | InstrumentVersion]] = {}
        for v in matches:
            per_target.setdefault(_version_target_id(v), []).append(v)
        candidates_out: list[ProvisionVersion | InstrumentVersion] = []
        for _key in sorted(per_target):
            _target_versions = per_target[_key]
            _max_recorded = max(v.transaction.recorded_at for v in _target_versions)
            _recorded_tied = [
                v for v in _target_versions if v.transaction.recorded_at == _max_recorded
            ]
            candidates_out.extend(_recorded_tied)
        candidates_out = sorted(candidates_out, key=_version_transaction_key)

        def _system_winner_key(v) -> tuple[datetime, int, str]:
            start_ord = (
                v.legal_interval.start.value.toordinal()
                if is_known(v.legal_interval.start) and v.legal_interval.start.value is not None
                else -1
            )
            return (v.transaction.recorded_at, start_ord, v.version_id)

        winner = max(candidates_out, key=_system_winner_key)
    else:
        per_target = {}
        for v in matches:
            per_target.setdefault(_version_target_id(v), []).append(v)
        candidates_out = list(matches)
        _max_recorded_legal = max(v.transaction.recorded_at for v in matches)
        _top_recorded = [
            v for v in matches if v.transaction.recorded_at == _max_recorded_legal
        ]
        _known_starts_legal = [
            v.legal_interval.start.value
            for v in _top_recorded
            if is_known(v.legal_interval.start) and v.legal_interval.start.value is not None
        ]
        if _known_starts_legal:
            _max_start_legal = max(_known_starts_legal)
            _top_recorded = [
                v for v in _top_recorded
                if v.legal_interval.start.value == _max_start_legal
            ]
        winner = sorted(_top_recorded, key=_version_transaction_key)[-1]

    # Conflict detection *within a single target*, never across provisions.
    conflict_status = ConflictStatus.NONE
    uncertainty = UncertaintyStatus.EXACT
    winner_target = _version_target_id(winner)
    if axis == TemporalAxis.SYSTEM_TRANSACTION_TIME:
        same_target = [v for v in candidates_out if _version_target_id(v) == winner_target]
    else:
        same_target = [v for v in per_target.get(winner_target, [])]
    if len(same_target) > 1:
        texts = {_normalized_of(v) for v in same_target}
        intervals = {
            (
                v.legal_interval.start,
                v.legal_interval.end,
                v.legal_interval.start_inclusive,
                v.legal_interval.end_inclusive,
            )
            for v in same_target
        }
        # Overlapping in-force versions with different text/intervals conflict.
        # A pure system-time supersession chain on one interval does not.
        if axis == TemporalAxis.SYSTEM_TRANSACTION_TIME:
            _system_conflict = any(
                _normalized_of(a) != _normalized_of(b) and _legal_intervals_overlap(a, b)
                for _i, a in enumerate(same_target)
                for b in same_target[_i + 1:]
            )
            if _system_conflict:
                conflict_status = ConflictStatus.CONFLICTING_SOURCES
                uncertainty = UncertaintyStatus.CONFLICTING_SOURCES
        elif len(texts) > 1 or len(intervals) > 1:
            conflict_status = ConflictStatus.CONFLICTING_SOURCES
            uncertainty = UncertaintyStatus.CONFLICTING_SOURCES
    if uncertainty == UncertaintyStatus.EXACT and any(
        _has_conflicting_boundary(v) for v in unknown_candidates
    ):
        conflict_status = ConflictStatus.CONFLICTING_SOURCES
        uncertainty = UncertaintyStatus.CONFLICTING_SOURCES
    # TASK_003B C2/F8: a downstream version derived from a predecessor that a
    # known correction supersedes is not fully reconstructable from the
    # corrected predecessor, even though the downstream version itself is the
    # latest legal candidate.
    if uncertainty == UncertaintyStatus.EXACT and corrected_excluded:
        _same_target_versions = [
            v for v in _pre_correction_by_id.values()
            if _version_target_id(v) == _version_target_id(winner)
        ]
        _current_start = winner.legal_interval.start
        _seen_starts: set[LegalDate] = set()
        while _current_start not in _seen_starts:
            _seen_starts.add(_current_start)
            _predecessors = [
                v for v in _same_target_versions
                if v.legal_interval.end == _current_start
            ]
            if not _predecessors:
                break
            if any(v.version_id in corrected_excluded for v in _predecessors):
                uncertainty = UncertaintyStatus.PARTIALLY_RECONSTRUCTED
                break
            _current_start = sorted(_predecessors, key=lambda v: v.version_id)[0].legal_interval.start
    if uncertainty == UncertaintyStatus.EXACT and unknown_candidates:
        uncertainty = UncertaintyStatus.PARTIALLY_RECONSTRUCTED

    # H5: never let version_id string order silently choose between different
    # texts recorded at the same system time.  The conflict remains visible in
    # candidates, but no winner is asserted.
    if conflict_status == ConflictStatus.CONFLICTING_SOURCES and same_target:
        _max_recorded_at = max(v.transaction.recorded_at for v in same_target)
        _recorded_tied = [
            v for v in same_target if v.transaction.recorded_at == _max_recorded_at
        ]
        _known_starts_for_tie = [
            v.legal_interval.start.value
            for v in _recorded_tied
            if is_known(v.legal_interval.start) and v.legal_interval.start.value is not None
        ]
        if _known_starts_for_tie:
            _max_start_for_tie = max(_known_starts_for_tie)
            _recorded_tied = [
                v for v in _recorded_tied
                if v.legal_interval.start.value == _max_start_for_tie
            ]
        _tied_texts = {_normalized_of(v) for v in _recorded_tied}
        if len(_tied_texts) > 1:
            winner = None  # type: ignore[assignment]
        elif _recorded_tied:
            winner = sorted(_recorded_tied, key=_version_transaction_key)[-1]

    if (
        winner is not None
        and uncertainty == UncertaintyStatus.EXACT
        and known_evidence_ids is not None
    ):
        _known_evidence = set(known_evidence_ids)
        if any(eid not in _known_evidence for eid in winner.evidence_ids):
            uncertainty = UncertaintyStatus.INSUFFICIENT_EVIDENCE

    if (
        winner is not None
        and uncertainty == UncertaintyStatus.EXACT
        and _legacy_operation_precedes(operations, _version_target_id(winner), as_of)
    ):
        # A legacy operation (recorded_at is None) may precede this version
        # legally; an EXACT claim would hide that. Same predicate as the query engine.
        uncertainty = UncertaintyStatus.PARTIALLY_RECONSTRUCTED

    if winner is not None and uncertainty == UncertaintyStatus.EXACT:
        _gate_uncertainty = commencement_uncertainty(
            _version_target_id(winner), operations, commencements, known_at=t, fulfillments=fulfillments
        )
        if _gate_uncertainty is not None:
            uncertainty, _gate_conflict = _gate_uncertainty
            if _gate_conflict is not ConflictStatus.NONE:
                conflict_status = _gate_conflict

    return VersionSelection(
        version=winner,
        uncertainty=uncertainty,
        conflict_status=conflict_status,
        legal_date=as_of,
        transaction_time=t,
        axis=axis,
        candidates=tuple(candidates_out),
        unknown_candidates=tuple(unknown_candidates),
        corrected_excluded=corrected_excluded,
        evidence_ids=tuple(sorted({e for v in candidates_out for e in v.evidence_ids})),
        source_id=winner.source_id if winner is not None else None,
        reason="ok" if uncertainty == UncertaintyStatus.EXACT else uncertainty.value,
        known_at_ceiling=_known_at_ceiling,
        operations_after_ceiling=_operations_after_ceiling,
        commencement_events_after_ceiling=_commencement_events_after_ceiling,
        condition_fulfillments_after_ceiling=_condition_fulfillments_after_ceiling,
    )


def _normalized_of(v: ProvisionVersion | InstrumentVersion) -> str:
    norm = v.normalized_text
    if norm is not None:
        return norm
    return normalize_text(v.original_text)


def at_legal_time(
    versions: Sequence[ProvisionVersion | InstrumentVersion],
    legal_date: date | LegalDate | None,
    transaction_time: datetime | None = None,
    **kwargs,
) -> VersionSelection:
    """Alias of :func:`version_at` on ``TemporalAxis.LEGAL_VALID_TIME``."""

    return version_at(
        versions,
        legal_date=legal_date,
        transaction_time=transaction_time,
        axis=TemporalAxis.LEGAL_VALID_TIME,
        **kwargs,
    )


def at_system_time(
    versions: Sequence[ProvisionVersion | InstrumentVersion],
    transaction_time: datetime,
    legal_date: date | LegalDate | None = None,
    **kwargs,
) -> VersionSelection:
    """Alias of :func:`version_at` on ``TemporalAxis.SYSTEM_TRANSACTION_TIME``."""

    return version_at(
        versions,
        legal_date=legal_date,
        transaction_time=transaction_time,
        axis=TemporalAxis.SYSTEM_TRANSACTION_TIME,
        **kwargs,
    )


def version_at_legal_time(
    versions: Sequence[ProvisionVersion | InstrumentVersion],
    legal_date: date | LegalDate | None,
    transaction_time: datetime | None = None,
    **kwargs,
) -> VersionSelection:
    return at_legal_time(versions, legal_date, transaction_time, **kwargs)


def version_at_transaction_time(
    versions: Sequence[ProvisionVersion | InstrumentVersion],
    transaction_time: datetime,
    legal_date: date | LegalDate | None = None,
    **kwargs,
) -> VersionSelection:
    return at_system_time(versions, transaction_time, legal_date, **kwargs)


def provision_at(
    versions: Sequence[ProvisionVersion],
    provision_id: str,
    legal_date: date | LegalDate | None,
    transaction_time: datetime | None = None,
    **kwargs,
) -> VersionSelection:
    return version_at(
        versions,
        legal_date=legal_date,
        transaction_time=transaction_time,
        identifier=provision_id,
        **kwargs,
    )


def instrument_at(
    versions: Sequence[InstrumentVersion],
    instrument_id: str,
    legal_date: date | LegalDate | None,
    transaction_time: datetime | None = None,
    **kwargs,
) -> VersionSelection:
    return version_at(
        versions,
        legal_date=legal_date,
        transaction_time=transaction_time,
        identifier=instrument_id,
        **kwargs,
    )


# ---------------------------------------------------------------------------
# History
# ---------------------------------------------------------------------------


def history(
    versions: Sequence[ProvisionVersion | InstrumentVersion],
    identifier: str,
    transaction_time: datetime | None = None,
) -> tuple[ProvisionVersion | InstrumentVersion, ...]:
    """All versions for one provision/instrument, in system-time order."""

    t = None if transaction_time is None else ensure_system_time(transaction_time)
    seq = [v for v in versions if _version_target_id(v) == identifier]
    seq = [v for v in seq if _known_at_or_open(v, t)]
    seq.sort(key=_version_transaction_key)
    return tuple(seq)


def provision_history(
    versions: Sequence[ProvisionVersion],
    provision_id: str,
    transaction_time: datetime | None = None,
) -> tuple[ProvisionVersion, ...]:
    return tuple(v for v in history(versions, provision_id, transaction_time) if isinstance(v, ProvisionVersion))


def instrument_history(
    versions: Sequence[InstrumentVersion],
    instrument_id: str,
    transaction_time: datetime | None = None,
) -> tuple[InstrumentVersion, ...]:
    return tuple(v for v in history(versions, instrument_id, transaction_time) if isinstance(v, InstrumentVersion))


# ---------------------------------------------------------------------------
# Version comparison
# ---------------------------------------------------------------------------


def compare_versions(
    a: ProvisionVersion | InstrumentVersion,
    b: ProvisionVersion | InstrumentVersion,
) -> VersionComparison:
    """Deterministic comparison of two versions."""

    norm_a = _normalized_of(a)
    norm_b = _normalized_of(b)
    repealed_a = bool(getattr(a, "repealed", False))
    repealed_b = bool(getattr(b, "repealed", False))
    diff = tuple(
        unified_diff(
            a.original_text.splitlines(keepends=True),
            b.original_text.splitlines(keepends=True),
            fromfile=a.version_id,
            tofile=b.version_id,
            lineterm="",
        )
    )
    return VersionComparison(
        a_version_id=a.version_id,
        b_version_id=b.version_id,
        text_changed=a.original_text != b.original_text,
        normalized_changed=norm_a != norm_b,
        legal_interval_changed=a.legal_interval != b.legal_interval,
        transaction_changed=a.transaction != b.transaction,
        repealed_changed=repealed_a != repealed_b,
        correction_changed=getattr(a, "correction_of_version_id", None) != getattr(b, "correction_of_version_id", None),
        evidence_changed=tuple(a.evidence_ids) != tuple(b.evidence_ids),
        unknown_fields_changed=tuple(a.unknown_fields) != tuple(b.unknown_fields),
        diff=diff,
    )


# ---------------------------------------------------------------------------
# Effective period
# ---------------------------------------------------------------------------


def effective_period(
    versions: Sequence[ProvisionVersion | InstrumentVersion],
    identifier: str | None = None,
    transaction_time: datetime | None = None,
) -> LegalInterval | None:
    """Overall legal validity span across versions; unknowns are preserved.

    Returns ``None`` when nothing is known.  Start is earliest known start
    (``BEFORE_RECORD``/not-applicable starts are indefinite); end is latest
    known end or not-applicable.  Any unknown start/end keeps its explicit
    unknown status rather than being guessed.
    """

    t = None if transaction_time is None else ensure_system_time(transaction_time)
    seq = list(versions)
    if identifier is not None:
        seq = [v for v in seq if _version_target_id(v) == identifier]
    seq = [v for v in seq if _known_at_or_open(v, t)]
    if not seq:
        return None

    starts = [v.legal_interval.start for v in seq]
    ends = [v.legal_interval.end for v in seq]

    # earliest start
    start_keyed = sort_known(starts)
    if any(is_before_record(s) for s in starts):
        start: LegalDate = before_record_date()
    elif start_keyed:
        start = start_keyed[0]
    elif any(is_not_applicable(s) for s in starts):
        start = not_applicable_date()
    else:
        start = unknown_date()

    # latest end
    if any(is_not_applicable(e) for e in ends):
        end: LegalDate = not_applicable_date()
    else:
        end_keyed = sort_known(ends)
        if end_keyed:
            end = end_keyed[-1]
        elif any(is_unknown(e) for e in ends):
            end = unknown_date()
        else:
            end = not_applicable_date()

    return LegalInterval(start=start, end=end)


def get_effective_period(*args, **kwargs) -> LegalInterval | None:
    return effective_period(*args, **kwargs)


# ---------------------------------------------------------------------------
# Evidence
# ---------------------------------------------------------------------------


def source_evidence(
    version: ProvisionVersion | InstrumentVersion,
    evidence: Sequence[EvidenceRecord] = (),
) -> tuple[EvidenceRecord, ...]:
    """Resolve a version's ``evidence_ids`` against an evidence registry."""

    by_id = {e.evidence_id: e for e in evidence}
    return tuple(sorted((by_id[eid] for eid in version.evidence_ids if eid in by_id), key=lambda e: e.evidence_id))


def get_source_evidence(*args, **kwargs) -> tuple[EvidenceRecord, ...]:
    return source_evidence(*args, **kwargs)


def evidence_for(
    version: ProvisionVersion | InstrumentVersion,
    evidence: Sequence[EvidenceRecord] = (),
) -> tuple[EvidenceRecord, ...]:
    return source_evidence(version, evidence)


# ---------------------------------------------------------------------------
# Text normalization (deterministic; stdlib only)
# ---------------------------------------------------------------------------


def normalize_text(text: str | None) -> str:
    """Deterministic normalization: NFC, collapse whitespace, strip."""

    if text is None:
        return ""
    normalized = unicodedata.normalize("NFC", text)
    # collapse all whitespace runs to a single space
    return " ".join(normalized.strip(_WHITESPACE).split())


# ---------------------------------------------------------------------------
# Shared ordering/evidence helpers moved verbatim from amendments in STEP08
# and shared by ordering, replay and correction resolution.
# ---------------------------------------------------------------------------


def effective_order_date(op: AmendmentOperation) -> LegalDate:
    """Legal date used for ordering an operation.

    Operations order by their own ``effective_date`` (when they commence).
    ``RETROACTIVE_EFFECT`` additionally applies its effect from a retroactive
    ``new_effective_date`` (used for the created version's legal start), but
    the op itself still orders by its own ``effective_date``.  Unknown dates
    never sort as if known.
    """

    return op.effective_date


def operation_sort_key(op: AmendmentOperation) -> tuple:
    """Total deterministic ordering key."""

    d = effective_order_date(op)
    if is_known(d) and d.value is not None:
        ord_value = d.value.toordinal()
        known_rank = 0
    else:
        ord_value = 0
        known_rank = 1  # unknown dates last; they are not applied anyway
    return (
        known_rank,
        ord_value,
        op.legal_order,
        op.source_amendment_id,
        op.operation_id,
        op.operation_type.value,
        op.target_id,
    )


def _operation_recorded_at(op: AmendmentOperation, fallback: datetime) -> datetime:
    recorded = getattr(op, "recorded_at", None)
    if recorded is not None:
        return ensure_system_time(recorded, "operation.recorded_at")
    return fallback


def _operation_dedup_key(op: AmendmentOperation) -> tuple:
    """Total, input-order-independent key for duplicate operation ids."""

    payload_items = tuple(sorted((op.payload or {}).items()))
    try:
        normalized = replace(op, payload=dict(payload_items))
        content_key = repr(dataclasses.astuple(normalized))
    except Exception:
        content_key = repr(payload_items)
    return (
        operation_sort_key(op),
        _operation_recorded_at(op, REPLAY_EPOCH),
        content_key,
    )


def _op_evidence(op: AmendmentOperation) -> tuple[str, ...]:
    ids: list[str] = []
    if op.evidence_id:
        ids.append(op.evidence_id)
    ids.extend(op.evidence_ids)
    # deterministic, de-duplicated, preserve no order assumptions
    return tuple(sorted(set(ids)))
