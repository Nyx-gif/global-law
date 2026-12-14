"""Commencement gate shared by amendment replay and version selection.

Imports :mod:`temporal_engine.domain` only, so ``commencement`` sits below
both ``temporal`` and ``amendments`` in the import DAG and no cycle is
possible.  The definitions here were moved verbatim from ``amendments``;
the only edit inside the moved body is ``ensure_utc`` (from ``domain``)
in place of ``ensure_system_time`` for an operation's ``recorded_at``,
which domain already normalizes to UTC.
"""
from __future__ import annotations

from datetime import date, datetime
from enum import Enum
from typing import Sequence

from .domain import (
    AmendmentOperation,
    AmendmentOperationType,
    CommencementEvent,
    ConditionFulfillment,
    ConflictStatus,
    DatePrecision,
    DateKnowledge,
    ExecutionStatus,
    LegalDate,
    ValidationStatus,
    ensure_utc,
)

COMMENCEMENT_TYPES = frozenset(
    {
        AmendmentOperationType.DELAY_COMMENCEMENT,
        AmendmentOperationType.SET_EFFECTIVE_DATE,
    }
)


class CommencementStatus(str, Enum):
    """Whether (and when) something commences.  Missing is never "in force"."""

    KNOWN = "KNOWN"
    KNOWN_COMMENCED = "KNOWN_COMMENCED"
    COMMENCED = "KNOWN_COMMENCED"
    KNOWN_WITH_UNKNOWN_COMMENCEMENT = "KNOWN_WITH_UNKNOWN_COMMENCEMENT"
    NOT_YET_COMMENCED = "NOT_YET_COMMENCED"
    MISSING_COMMENCEMENT = "MISSING_COMMENCEMENT"
    UNKNOWN_COMMENCEMENT = "UNKNOWN_COMMENCEMENT"
    CONDITIONAL = "CONDITIONAL"
    CONFLICTING = "CONFLICTING"
    NOT_APPLICABLE = "NOT_APPLICABLE"


# Gate verdicts that come with a date at which text may be applied: a settled
# commencement, and a disputed one whose latest safe date still places text.
# A consumer that places text uses the date in both verdicts; a consumer that
# reports certainty treats only KNOWN_COMMENCED as settled.
GATE_DATE_STATUSES = frozenset(
    {
        CommencementStatus.KNOWN_COMMENCED,
        CommencementStatus.CONFLICTING,
    }
)


def legal_date_kind(d: LegalDate) -> CommencementStatus:
    if d.knowledge == DateKnowledge.KNOWN and d.value is not None:
        return CommencementStatus.KNOWN_COMMENCED
    if d.knowledge == DateKnowledge.UNKNOWN:
        return CommencementStatus.UNKNOWN_COMMENCEMENT
    if d.knowledge == DateKnowledge.NOT_APPLICABLE:
        return CommencementStatus.NOT_APPLICABLE
    if d.knowledge == DateKnowledge.BEFORE_RECORD:
        return CommencementStatus.KNOWN_COMMENCED
    if d.knowledge == DateKnowledge.CONFLICTING:
        return CommencementStatus.CONFLICTING
    if d.knowledge == DateKnowledge.CONDITIONAL:
        return CommencementStatus.CONDITIONAL
    return CommencementStatus.UNKNOWN_COMMENCEMENT


def verified_condition_event_ids(
    events: Sequence[CommencementEvent],
    fulfillments: Sequence[ConditionFulfillment] = (),
    known_at: datetime | None = None,
) -> frozenset[str]:
    """Event ids whose condition a supplied record proves fulfilled by ``known_at``.

    The single opinion on condition resolution, shared by the gate and
    ``commencement_of``; neither caller re-implements a rule.  An event
    qualifies only when it carries free-text ``condition``, is not
    ``unknown_date``, and has a concrete KNOWN date.  A record resolves it only
    when it names that event, carries a non-empty ``evidence_id``, has a
    non-empty KNOWN ``fulfilled_at``, and its own ``recorded_at`` is known and
    not after ``known_at``.  Any missing piece leaves the event unresolved: an
    unknown system time is never "known", a record after the cutoff is not
    known yet, and free text alone never resolves anything.

    Evidence existence is not checked here: this is a pure function with
    no evidence registry to consult, so it trusts any non-empty
    ``evidence_id``.  Existence is enforced at the only door that owns
    the registry — storage, via the ``evidence_id`` foreign key — and
    an in-memory caller is responsible for the integrity of its own
    evidence ids precisely because the gate cannot look them up.
    """
    conditioned = {
        ev.event_id
        for ev in events
        if getattr(ev, "condition", None)
        and not ev.unknown_date
        and ev.commencement_date.knowledge is DateKnowledge.KNOWN
        and ev.commencement_date.value is not None
    }
    verified: set[str] = set()
    for record in fulfillments:
        if record.condition_event_id not in conditioned:
            continue
        if not record.evidence_id:
            continue
        if (
            record.fulfilled_at.knowledge is not DateKnowledge.KNOWN
            or record.fulfilled_at.value is None
        ):
            continue
        if record.recorded_at is None:
            continue
        if known_at is not None and ensure_utc(record.recorded_at) > known_at:
            continue
        verified.add(record.condition_event_id)
    return frozenset(verified)


def commencement_gate(
    target_id: str,
    operations: Sequence[AmendmentOperation],
    commencements: Sequence[CommencementEvent],
    *,
    known_at: datetime | None = None,
    fulfillments: Sequence[ConditionFulfillment] = (),
) -> tuple[CommencementStatus | None, LegalDate | None, datetime | None]:
    """Earliest/latest safe commencement gate for text operations on a target.

    Only explicit commencement events and honourable DELAY/SET operations for
    the target participate.  When ``known_at`` is given, events and records
    recorded after it do not gate yet, and an event with unknown recorded time
    gates as ``UNKNOWN_COMMENCEMENT``.

    A conditioned event never contributes a known date.  It contributes
    ``CONDITIONAL`` until a supplied :class:`ConditionFulfillment` proves the
    condition fulfilled by ``known_at``; the free-text condition alone never
    resolves anything.  A conditional/conflicting/unknown commencement date
    fails closed (returned status, no date); with several known delay/set
    dates the latest is the safe gate.

    Distinct known dates pooled across the visible sources -- each event
    counted separately, SET/DELAY operations contributing only their single
    latest known ``new_effective_date`` -- are a dispute, exactly as in
    ``commencement_of``: the gate returns ``CONFLICTING``, not a claim that
    the commencement is settled, together with the latest safe date.  The
    status says the sources disagree; the date says where text is applied
    until an authorized reviewer resolves the disagreement.  A consumer that
    reports certainty must treat ``CONFLICTING`` as refusing it; a consumer
    that places text may use the returned date, which is why the date is
    carried rather than dropped.  A source-level conflicting/conditional/
    unknown date still returns its status with no date at all.

    The gate never returns ``KNOWN_WITH_UNKNOWN_COMMENCEMENT``.
    """

    event_known_dates: list[LegalDate] = []
    operation_known_dates: list[LegalDate] = []
    known_recorded: list[datetime] = []
    bad_status: CommencementStatus | None = None
    bad_rank = {
        CommencementStatus.UNKNOWN_COMMENCEMENT: 0,
        CommencementStatus.CONDITIONAL: 1,
        CommencementStatus.CONFLICTING: 2,
    }
    verified_ids = verified_condition_event_ids(
        commencements, fulfillments, known_at
    )

    def _consider(d: LegalDate | None, known: list[LegalDate]) -> None:
        nonlocal bad_status
        kind = (
            CommencementStatus.UNKNOWN_COMMENCEMENT
            if d is None
            else legal_date_kind(d)
        )
        if kind == CommencementStatus.KNOWN_COMMENCED:
            assert d is not None
            known.append(d)
            return
        # Conflicting dominates conditional, which dominates unknown.  The rank
        # must also apply to `None` (unknown system time), or event order would
        # decide whether a conflict/condition survives.
        if kind in bad_rank and (
            bad_status is None
            or bad_rank[kind] > bad_rank.get(bad_status, -1)  # type: ignore[arg-type]
        ):
            bad_status = kind

    for ev in commencements:
        if ev.target_id != target_id:
            continue
        ev_recorded = getattr(ev, "recorded_at", None)
        # 1. A known system time is cut first: a conditioned event recorded
        #    after the cutoff is not known yet and contributes nothing.
        if (
            ev_recorded is not None
            and known_at is not None
            and ensure_utc(ev_recorded) > known_at
        ):
            continue
        # 2. Condition before recorded_at is None (V1c): an unresolved
        #    condition is a visible CONDITIONAL, never a bare UNKNOWN and
        #    never a known date.  A conflicting date on the conditioned event
        #    itself is not masked by the condition: conflict still outranks it.
        if getattr(ev, "condition", None) and ev.event_id not in verified_ids:
            if (
                not ev.unknown_date
                and legal_date_kind(ev.commencement_date)
                == CommencementStatus.CONFLICTING
            ):
                _consider(ev.commencement_date, event_known_dates)
            _consider(
                LegalDate(
                    value=None,
                    precision=DatePrecision.UNKNOWN,
                    knowledge=DateKnowledge.CONDITIONAL,
                    uncertainty=ev.condition,
                ),
                event_known_dates,
            )
            continue
        # 3. Unknown system time is a gap; a verified condition does not fix it.
        if ev_recorded is None:
            _consider(None, event_known_dates)
            continue
        _consider(
            None if ev.unknown_date else ev.commencement_date, event_known_dates
        )
    for op in operations:
        if op.target_id != target_id or op.operation_type not in COMMENCEMENT_TYPES:
            continue
        if op.execution_status != ExecutionStatus.PENDING:
            continue
        if op.validation_status == ValidationStatus.INVALID:
            continue
        if op.conflict_status in {ConflictStatus.CONFLICTING_SOURCES, ConflictStatus.UNRESOLVED}:
            continue
        op_recorded = getattr(op, "recorded_at", None)
        if known_at is not None and op_recorded is not None and ensure_utc(op_recorded) > known_at:
            continue
        if op_recorded is not None:
            known_recorded.append(ensure_utc(op_recorded))
        _consider(op.new_effective_date, operation_known_dates)

    if bad_status is not None:
        return bad_status, None, (max(known_recorded) if known_recorded else None)
    # Pool the known dates the way ``commencement_of`` pools them: each
    # commencement event counts on its own, while SET/DELAY operations
    # contribute only their single latest known date, so sequential delays
    # never dispute each other but one operation date can dispute an event
    # date.  More than one distinct date is a dispute: report it as
    # ``CONFLICTING`` and carry the latest safe date rather than claiming the
    # commencement is settled.  The verdict and the date are both needed -- a
    # status-only conflict would make callers drop text that must still apply
    # at the latest safe date, which is a worse error than the one this fixes.
    _valued_operation_dates = [
        d for d in operation_known_dates if d.value is not None
    ]
    pooled_known_dates = list(event_known_dates)
    if _valued_operation_dates:
        pooled_known_dates.append(
            max(_valued_operation_dates, key=lambda d: d.value)
        )
    elif operation_known_dates:
        pooled_known_dates.extend(operation_known_dates)
    _recorded_at = max(known_recorded) if known_recorded else None
    if len({d.value for d in pooled_known_dates if d.value is not None}) > 1:
        return (
            CommencementStatus.CONFLICTING,
            max(pooled_known_dates, key=lambda d: d.value or date.min),
            _recorded_at,
        )
    if pooled_known_dates:
        return (
            CommencementStatus.KNOWN_COMMENCED,
            max(pooled_known_dates, key=lambda d: d.value or date.min),
            _recorded_at,
        )
    return None, None, None


def commencement_events_after_ceiling(
    target_id: str,
    commencements: Sequence[CommencementEvent],
    known_at: datetime | None,
) -> int:
    """This target's commencement events that ``known_at`` cut.

    One opinion on the cut, shared by ``commencement_of``, the version
    selector and the query door, so a count shown at one door can never
    disagree with the gate that produced the same verdict.  The cut is the
    gate's own strict ``>``: a record recorded exactly at ``known_at`` is
    known.  A record with no ``recorded_at`` is not counted -- the count
    reports records the ceiling hid, not records that never carried a
    system time.  No ceiling (``None``) cuts nothing.
    """
    if known_at is None:
        return 0
    return sum(
        1
        for ev in commencements
        if ev.target_id == target_id
        and ev.recorded_at is not None
        and ensure_utc(ev.recorded_at) > known_at
    )


def condition_fulfillments_after_ceiling(
    target_id: str,
    commencements: Sequence[CommencementEvent],
    fulfillments: Sequence[ConditionFulfillment],
    known_at: datetime | None,
) -> int:
    """This target's condition fulfillments that ``known_at`` cut.

    Scoped through the target's own events (``condition_event_id``), the
    scope the gate uses: another target's fulfillment never inflates this
    count.  Same strict ``>`` cut, same treatment of a missing
    ``recorded_at``, and no ceiling (``None``) cuts nothing.
    """
    if known_at is None:
        return 0
    target_event_ids = {ev.event_id for ev in commencements if ev.target_id == target_id}
    return sum(
        1
        for record in fulfillments
        if record.condition_event_id in target_event_ids
        and record.recorded_at is not None
        and ensure_utc(record.recorded_at) > known_at
    )
