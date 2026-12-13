PROJECT: Temporal Legal Intelligence Engine (global-law / temporal-engine)
AGENT: DeepSeek V4.1 Flash (Executive Director, STEP12-D13 — condition gate fail-closed + fulfillment record)
STATUS: DONE — STEP12-D13 issued. Decision only: no source, test, migration, or commit change; the only file written is this one.
NEED: Ember executes §6 in order and reports §7; the lead re-runs §7. No owner action; NOT_READY_BLOCKED and OWNER_GATE unchanged.

# STEP12_DIRECTOR_DECISION.md

## 1. DECISION ID

**STEP12-D13 — mandatory fail-closed condition gate (V1c) plus a separate
`ConditionFulfillment` record (option ب), threaded through every door.**

Question: approve the measured package as recommended — a conditioned event
never contributes a known date; it contributes `CONDITIONAL` with the new cause
`CONDITION_UNRESOLVED`, with the condition checked before `recorded_at=None`,
plus one separate fulfillment table threaded through all doors (+154/−9, six
files, one table) — or amend it to (أ) fields on the event, (ج) gate-only with
no record ever resolving, or (د) keep ignoring?

**APPROVED — the recommended package: mandatory gate fix (V1c) + option (ب)
separate `ConditionFulfillment`.** No option is left open. (أ), (ج) and (د) are
rejected for the reasons in Q2. Q1–Q6 are binding rulings, not suggestions.
This decision is an oversight decision: it authorizes no commit, stage, push,
PR, merge or tag, and it does not reopen D2–D12.

Count first, as the expert required: **75 conditioned `CommencementEvent`
objects are actually constructed** (1 golden `conditional_event`, 72 in the
STEP09 storage round-trip matrix, 2 standalone storage tests) plus **1 legacy
raw row** (`condition='cond-x'`) decoded on open. **Zero production producers**
construct a conditioned event: `ingestion.py`, `connectors.py`, `api.py` and
`golden.py` never mention `CommencementEvent`; `storage.py:183` is the only
`src` constructor. The hole is therefore prospective in production but **alive
today through storage**: a conditioned row stored in SQLite currently reaches
the gate, makes replay `APPLIED`/`EXACT`, and makes the selector `EXACT`.
After this decision both read `UNRESOLVED_AMENDMENT`. No existing test pins the
wrong behaviour; the only real break is the caller-audit line pin.

## 2. STATUS

**Approved, unconditional for implementation of this slice.** Nothing is
implemented by this file; the only change is this document. Evidence is
`TASK_003B/STEP12_CONDITION_RESEARCH_REPORT.md` plus the lead's package. I read
the current working tree only to pin the anchors this decision names and to
write exact code: `commencement.py:67-146`, `amendments.py:1036-1320`,
`1510-1535`, `1724-1795`, `1927-1935`, `temporal.py:670-692`, `721-725`,
`768-792`, `1002-1012`, `1318-1327`, `query.py:24/91-99/219-231`,
`storage.py:56-86/182-192/327-415/544-615`, both migrations, the caller audit
(`tests/test_step06_caller_audit.py:25-32`, current pin **1727**) and the A12
pin (`tests/test_task003b_temporal_integrity.py:1186-1191`, current
`query.py:99`).

I ran the repository suite before writing: **`595 passed, 9236 subtests
passed`**. The working tree is at HEAD `3dbc3ebe9e4` with STEP01–11
uncommitted. I did not re-run the `/tmp` simulation or re-measure any variant;
the measured matrix in the research report is accepted as the evidence base.
STEP01–11 must not be disturbed semantically beyond what this decision
explicitly approves. `NOT_READY_BLOCKED` and `OWNER_GATE` do not move.

## 3. DECISION

### Q1 — Gate fix: fail-closed, condition before unknown system time (V1c)

**Ruled.** An event whose `condition` is a non-empty string and whose condition
is not proven fulfilled by a valid record:

- **never** enters `known_dates`;
- contributes `CommencementStatus.CONDITIONAL` to the gate (never
  `KNOWN_COMMENCED`, never a date);
- contributes `CONDITIONAL` in `commencement_of`, with
  `missing_causes` containing the new structural cause **`CONDITION_UNRESOLVED`**;
- keeps the free-text condition visible for display/interpretation only. Free
  text **never** grants verification in any option, anywhere.

A **verified** conditioned event behaves as its normal date: it enters
`known_dates` when the date is concretely known and contributes its provisional
`commencement_date`. Verification can only come from the record ruled in Q2,
never from the text.

**Exact `commencement.py` code.** Add `ConditionFulfillment` and
`DatePrecision` to the existing `domain` import. Replace the declarations,
`_consider`, and the event loop of `commencement_gate` with this (the
operations loop and the final resolution block are unchanged):

```python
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

    The gate never returns ``KNOWN_WITH_UNKNOWN_COMMENCEMENT``.
    """
    known_dates: list[LegalDate] = []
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

    def _consider(d: LegalDate | None) -> None:
        nonlocal bad_status
        kind = (
            CommencementStatus.UNKNOWN_COMMENCEMENT
            if d is None
            else legal_date_kind(d)
        )
        if kind == CommencementStatus.KNOWN_COMMENCED:
            assert d is not None
            known_dates.append(d)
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
                _consider(ev.commencement_date)
            _consider(
                LegalDate(
                    value=None,
                    precision=DatePrecision.UNKNOWN,
                    knowledge=DateKnowledge.CONDITIONAL,
                    uncertainty=ev.condition,
                )
            )
            continue
        # 3. Unknown system time is a gap; a verified condition does not fix it.
        if ev_recorded is None:
            _consider(None)
            continue
        _consider(None if ev.unknown_date else ev.commencement_date)
```

The `_consider(None)` rank correction is binding. The current unconditional
`bad_status = UNKNOWN_COMMENCEMENT` (line 97) lets a later undated event lower a
`CONFLICTING`/`CONDITIONAL` verdict, making the gate order-dependent — the
opposite of the rank comment already in the function. This correction is
required for the permutation guard in Q5, changes no existing fixture (no
current fixture combines a bad date with an undated event), and is part of the
mandatory gate fix, not a new feature.

**Exact `commencement_of` code.** Add `verified_condition_event_ids` to the
`commencement` import and `ConditionFulfillment` to the `domain` import. Replace
the explicit-event loop with this (the operations/instrument/amendment loops
and all resolution branches stay as they are, except the one final branch
shown):

```python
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
```

Change the final conditional branch from
`if conditional_flag or condition is not None:` to:

```python
    if conditional_flag:
```

Reason: after this change the free-text `condition` may be present on a
**verified** event whose outcome is known or missing; the text must not
re-conditionalise that outcome. The text still populates
`CommencementResult.condition` for every surviving event. This is neutral on
the current tree (a verified event always has a concrete known date and reaches
the `known_dates` branch first); it keeps the "text is display only" rule true
by construction.

**Placement rules, in order (binding).**

1. Event target filter.
2. Cutoff exclusion when `recorded_at` is known and `> known_at`. A conditioned
   event after the cutoff is excluded, not `CONDITIONAL`.
3. The condition check (before `recorded_at is None`). An unverified condition
   with unknown system time reads `CONDITIONAL` plus `EVENT_UNKNOWN` in
   `commencement_of`, never a bare `MISSING_COMMENCEMENT`.
4. `recorded_at is None` ⇒ `UNKNOWN_COMMENCEMENT` (gate) / `EVENT_UNKNOWN`
   (`commencement_of`).
5. `unknown_date`/date-kind classification. An unverified conditioned event
   never appends to `known_dates`. In the gate, a conflicting date on that same
   event is contributed before the condition, so `CONFLICTING` still outranks
   `CONDITIONAL`; other bad date kinds contribute `CONDITIONAL` through the
   condition branch. In `commencement_of`, the date kind still contributes
   `CONFLICTING`/`NOT_APPLICABLE`/`CONDITIONAL` beside the condition cause.

**`missing_causes` and the STEP06 invariant.** `CONDITION_UNRESOLVED` is a
structural cause like the existing four. It is added exactly when an
unverified conditioned event survives the cutoff. `missing_flag` is set in the
same branch, so `missing_flag ⇔ missing_causes != ()` is preserved: a
conditioned-only target has `missing_flag=True` with
`("CONDITION_UNRESOLVED",)`; a verified conditioned event sets neither from the
condition. `CommencementResult` docstring must list the cause:
`EVENT_UNKNOWN, OPERATION_UNKNOWN, INSTRUMENT_UNKNOWN, MISSING_AMENDMENT,
CONDITION_UNRESOLVED`.

**Date exposure.** No `CommencementResult` field is added in this slice. A
verified conditioned event exposes the **provisional** event date as
`commencement_date`; the fulfillment date remains on the record (Q2). No
provisional date is stored on the event or synthesised anywhere else.

### Q2 — Record shape: separate `ConditionFulfillment` (option ب)

**Ruled.** Option (ب). (أ) is rejected because `CommencementEvent` is frozen and
the table is INSERT-only with no UPDATE path; a late fulfillment could never be
recorded without breaking the append-only architecture. (ج) is rejected because
a conditioned provision could then never resolve after a real-world fulfillment,
leaving conditionally-commenced text permanently inapplicable. (د) is rejected
by the expert's binding ruling.

**Placement.** The dataclass lives in `src/temporal_engine/domain.py`,
immediately after `CommencementEvent` (after current line 753). It is a
persisted domain value object used by storage and the gate; `domain.py` is its
home, not `commencement.py` and not `storage.py`.

**Exact dataclass.**

```python
@dataclass(frozen=True)
class ConditionFulfillment:
    """A record that the condition on one commencement event was fulfilled.

    The free-text ``CommencementEvent.condition`` is display/interpretation
    only; this record is the decision.  ``fulfilled_at`` is the legal date the
    condition was met and is evidence metadata — it does not replace the
    event's provisional commencement date.  ``recorded_at`` is system time: a
    record with ``None``, or one recorded after a caller's cutoff, never
    resolves the condition.
    """

    fulfillment_id: str
    condition_event_id: str
    fulfilled_at: LegalDate
    evidence_id: str
    source_amendment_id: str | None = None
    recorded_at: datetime | None = None

    def __post_init__(self) -> None:
        if self.recorded_at is not None:
            try:
                object.__setattr__(self, "recorded_at", ensure_utc(self.recorded_at))
            except Exception as exc:
                raise ValueError(
                    "ConditionFulfillment.recorded_at must be a timezone-aware datetime"
                ) from exc
```

Field rules, binding:

- `fulfillment_id`, `condition_event_id`, `evidence_id` are required strings.
  The dataclass itself does not reject an empty string so a legacy/raw row
  remains decodable; `append_condition_fulfillment` rejects empty at the write
  door (Q3), and the verification helper ignores empty evidence. Fail-closed is
  preserved at both doors.
- `fulfilled_at` is a `LegalDate`. Any knowledge/precision is round-tripped
  faithfully; **only** `DateKnowledge.KNOWN` with a concrete value can verify
  (Q2 helper). An unknown/conditional/conflicting fulfillment date is stored
  for audit but never resolves.
- `recorded_at` is aware UTC; `None` is allowed for historical/legacy rows but
  never verifies. A naive datetime raises `ValueError`, matching
  `CommencementEvent`.

**The single opinion** lives in `commencement.py`, immediately after
`legal_date_kind`, before `commencement_gate`. Add
`ConditionFulfillment` to the `domain` import. Exact code:

```python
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
```

The five checks are the complete rule: (1) the event is in the supplied set and
is a conditioned event with a concrete KNOWN date; (2) the record names that
event; (3) the record has evidence; (4) the record's `fulfilled_at` is a
concrete KNOWN date; (5) the record's `recorded_at` is known and `<= known_at`
when a cutoff is given. Event system time is a **separate** cutoff applied by
the gate/`commencement_of`; the helper deliberately does not conflate the
event's knowledge time with the condition's resolution.

**Multiple records: existential any-valid.** This is the binding rule, not
latest-recorded and not disagreement⇒unverified. Any one record satisfying all
five checks resolves the event. Under the date ruling below the fulfillment
date is not the commencement date, so two valid records with different
`fulfilled_at` values cannot change the legal date; refusing resolution on that
disagreement would let an evidentiary detail block a proven fulfillment. A
negative "condition failed" record is not representable in this slice and must
not be simulated by a malformed fulfillment; it is a future record type and a
future decision.

**Verified commencement date: provisional event date.** The gate and
`commencement_of` use `ev.commencement_date` unchanged — the date the
instrument appoints "if the condition is met" (`MAX` is not used; the
fulfillment date is not used). Legal rationale: the commencement provision fixes
the date; the record proves the condition was satisfied, it does not appoint a
new date. Using `max(provisional, fulfilled_at)` would let evidence amend the
instrument's date; using `fulfilled_at` alone would turn every conditional
commencement into "commences when satisfied", which is a different drafting.
`MAX`/fulfillment-date readings are declared policy residuals in Q6, not
defaults. A record whose `fulfilled_at` is later than the event date still
resolves **to the provisional date**; this is pinned by a guard test.

**Fulfillment for an unconditioned event: ignored by the opinion, stored by
storage.** `verified_condition_event_ids` only considers events with a truthy
`condition`, so such a record cannot alter any verdict. Appending it is not
rejected (append-only audit may contain historical/erroneous records); the
storage append still requires non-empty ids/evidence. No exception is invented
for a case that cannot open the gate.

### Q3 — Threading, storage fetch, and the two-authority guard

**Parameter placement, with defaults that preserve every current caller.**
`fulfillments` is always keyword-only and defaults to `()`:

```python
def commencement_gate(
    target_id: str,
    operations: Sequence[AmendmentOperation],
    commencements: Sequence[CommencementEvent],
    *,
    known_at: datetime | None = None,
    fulfillments: Sequence[ConditionFulfillment] = (),
) -> tuple[CommencementStatus | None, LegalDate | None, datetime | None]: ...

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
) -> CommencementResult: ...

def commencement_uncertainty(
    target_id: str,
    operations: Sequence[AmendmentOperation],
    commencements: Sequence[CommencementEvent] = (),
    *,
    known_at: datetime | None = None,
    fulfillments: Sequence[ConditionFulfillment] = (),
) -> tuple[UncertaintyStatus, ConflictStatus] | None: ...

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
) -> VersionSelection: ...

def operation_ordering_date(
    op: AmendmentOperation,
    *,
    strategy: OrderingDateStrategy = OrderingDateStrategy.ADJUSTED,
    operations: Sequence[AmendmentOperation] = (),
    commencements: Sequence[CommencementEvent] = (),
    known_at: datetime | None = None,
    gate_cache: dict[tuple[str, str | None], tuple[CommencementStatus | None, LegalDate | None, datetime | None]] | None = None,
    fulfillments: Sequence[ConditionFulfillment] = (),
) -> LegalDate: ...

def operation_partial_order(
    operations: Sequence[AmendmentOperation],
    *,
    strategy: OrderingDateStrategy = OrderingDateStrategy.ADJUSTED,
    commencements: Sequence[CommencementEvent] = (),
    known_at: datetime | None = None,
    gate_cache: dict[tuple[str, str | None], tuple[CommencementStatus | None, LegalDate | None, datetime | None]] | None = None,
    fulfillments: Sequence[ConditionFulfillment] = (),
) -> PartialOrder: ...

def detect_conflicts(
    operations: Sequence[AmendmentOperation],
    *,
    strategy: OrderingDateStrategy = OrderingDateStrategy.ADJUSTED,
    commencements: Sequence[CommencementEvent] = (),
    known_at: datetime | None = None,
    fulfillments: Sequence[ConditionFulfillment] = (),
) -> tuple[Conflict, ...]: ...
```

`replay_amendments` adds the parameter after `commencements` (keyword-only
section):

```python
    commencements: Sequence[CommencementEvent] = (),
    fulfillments: Sequence[ConditionFulfillment] = (),
    storage: object | None = None,
```

`TemporalQueryEngine.__init__` extends current line 91 **in place**:

```python
    def __init__(self, versions: Sequence[ProvisionVersion] = (), operations: Sequence[AmendmentOperation] = (), evidence: Mapping[str, EvidenceRecord] | None = None, commencements: Sequence[CommencementEvent] = (), *, storage: object | None = None, fulfillments: Sequence[ConditionFulfillment] = ()) -> None:
```

and replaces line 93 **in place** with this complete line (no new lines):

```python
        _require_operations(operations); _require_commencements(commencements); _require_commencement_sources(storage, commencements); _require_condition_fulfillment_sources(storage, fulfillments); self.operations = tuple(operations); self.commencements = tuple(commencements); self.fulfillments = tuple(fulfillments); self.storage = storage
```

Add `ConditionFulfillment` to the existing `domain` import (line 22) and the
guard to the existing `temporal` import (line 24), both in place. No new line
may be added above line 99 (Q5/A12).

**Guard: explicit fulfillments and storage are two authorities — explicit
error, no precedence.** Add immediately after
`_require_commencement_sources` in `temporal.py` (after current line 692):

```python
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
```

Add it to `query.py`'s temporal import (line 24) and to `amendments.py`'s
existing `.temporal` import block (current lines 97-112), then call it in the
engine constructor and at the top of `replay_amendments`, beside the existing
commencement guard. `storage` + `fulfillments=()` is accepted;
`storage` + explicit records is always the error above. This mirrors STEP10's
explicit-error discipline so a forgotten parameter fails visibly at the door
rather than silently failing closed forever.

**Storage protocol and helper.** Add `ConditionFulfillment` to the storage
`domain` import; add to the `Storage` protocol:

```python
    def append_condition_fulfillment(self, fulfillment: ConditionFulfillment) -> None: ...
    def list_condition_fulfillments(
        self, known_at: datetime | None = None
    ) -> tuple[ConditionFulfillment, ...]: ...
```

Add after `commencement_events_for` (after current line 86):

```python
def condition_fulfillments_for(
    storage: Storage,
    known_at: datetime | None = None,
) -> tuple[ConditionFulfillment, ...]:
    """The one fetch for condition fulfillments; no semantic filtering.

    ``known_at`` is pushed into SQL on ``recorded_at`` only (inclusive).  With
    ``known_at=None`` the fetch is open and the gate applies each caller's
    cutoff.  An open fetch may include undated records; the
    verification helper ignores them, because an unknown system time is never
    "known".  This helper adds no meaning: the gate owns the verdict.
    """
    return storage.list_condition_fulfillments(known_at=known_at)
```

**Exact table DDL** in `migrations/001_initial.sql`, immediately after the
`commencement_events` table (after current line 213):

```sql
CREATE TABLE condition_fulfillments (
    fulfillment_id TEXT PRIMARY KEY,
    condition_event_id TEXT NOT NULL REFERENCES commencement_events(event_id),
    fulfilled_at_json TEXT NOT NULL,
    evidence_id TEXT NOT NULL,
    source_amendment_id TEXT,
    recorded_at TEXT
);
```

Add the index beside the other indexes (after current line 259):

```sql
CREATE INDEX idx_condition_fulfillments_event_recorded
    ON condition_fulfillments(condition_event_id, recorded_at);
```

Add the append-only triggers beside the existing ones (after current line 268):

```sql
CREATE TRIGGER condition_fulfillments_append_only_update BEFORE UPDATE ON condition_fulfillments BEGIN SELECT RAISE(ABORT, 'append-only'); END;
CREATE TRIGGER condition_fulfillments_append_only_delete BEFORE DELETE ON condition_fulfillments BEGIN SELECT RAISE(ABORT, 'append-only'); END;
```

Add to `migrations/001_initial.rollback.sql`, at the top and **before**
`DROP TABLE IF EXISTS commencement_events;`:

```sql
DROP INDEX IF EXISTS idx_condition_fulfillments_event_recorded;
DROP TABLE IF EXISTS condition_fulfillments;
```

The FK is to `commencement_events(event_id)` only. `evidence_id` is a required
string pointer, not an FK: the gate has no evidence index, so it can require
the pointer to be present but cannot test whether the referenced evidence row
exists. A dangling non-empty id therefore resolves; evidence existence remains
the provenance layer's check, not the gate's. This is a declared residual, not
a verification claim.

**Old databases.** In `SQLiteStorage.initialize`, in the existing-database
branch (after the commencement indexes, before `return` at current line 412),
execute exactly:

```python
                self.connection.execute(
                    "CREATE TABLE IF NOT EXISTS condition_fulfillments ("
                    "fulfillment_id TEXT PRIMARY KEY, "
                    "condition_event_id TEXT NOT NULL REFERENCES commencement_events(event_id), "
                    "fulfilled_at_json TEXT NOT NULL, "
                    "evidence_id TEXT NOT NULL, "
                    "source_amendment_id TEXT, "
                    "recorded_at TEXT)"
                )
                self.connection.execute(
                    "CREATE INDEX IF NOT EXISTS idx_condition_fulfillments_event_recorded "
                    "ON condition_fulfillments(condition_event_id, recorded_at)"
                )
                self.connection.execute(
                    "CREATE TRIGGER IF NOT EXISTS condition_fulfillments_append_only_update "
                    "BEFORE UPDATE ON condition_fulfillments BEGIN SELECT RAISE(ABORT, 'append-only'); END"
                )
                self.connection.execute(
                    "CREATE TRIGGER IF NOT EXISTS condition_fulfillments_append_only_delete "
                    "BEFORE DELETE ON condition_fulfillments BEGIN SELECT RAISE(ABORT, 'append-only'); END"
                )
```

**Do not add `condition_fulfillments` to `_expected_tables`** (current lines
334-340). Adding it would make every pre-STEP12 database raise "partial temporal
database" before the migration can create the table. The table is created
idempotently instead; `_expected_tables` remains the pre-STEP12 core set.

**Append and list.** Exact methods in `SQLiteStorage`, after
`list_commencement_events`:

```python
    def append_condition_fulfillment(self, fulfillment: ConditionFulfillment) -> None:
        if (
            not fulfillment.fulfillment_id
            or not fulfillment.condition_event_id
            or not fulfillment.evidence_id
        ):
            raise ValueError(
                "condition fulfillment requires fulfillment_id, "
                "condition_event_id and evidence_id"
            )
        with self.connection:
            self.connection.execute(
                """
                INSERT INTO condition_fulfillments(
                    fulfillment_id, condition_event_id, fulfilled_at_json,
                    evidence_id, source_amendment_id, recorded_at
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    fulfillment.fulfillment_id,
                    fulfillment.condition_event_id,
                    _legal_date_json(fulfillment.fulfilled_at),
                    fulfillment.evidence_id,
                    fulfillment.source_amendment_id,
                    _iso_dt(fulfillment.recorded_at),
                ),
            )

    def list_condition_fulfillments(
        self, known_at: datetime | None = None
    ) -> tuple[ConditionFulfillment, ...]:
        """All records, or only ``recorded_at <= known_at`` (inclusive).

        The SQL filter is on ``recorded_at`` only; ``target_id``, condition
        text, evidence and fulfillment date are never filtered in SQL.  A
        naive ``known_at`` raises ``ValueError``; undated rows are excluded by
        a cutoff and returned by an open fetch.
        """
        cutoff = _iso_dt(known_at)  # ensure_utc: naive -> ValueError
        sql = "SELECT * FROM condition_fulfillments"
        params: tuple[object, ...] = ()
        if cutoff is not None:
            sql += " WHERE recorded_at <= ?"
            params = (cutoff,)
        sql += " ORDER BY condition_event_id, recorded_at, fulfillment_id"
        rows = self.connection.execute(sql, params).fetchall()
        return tuple(_condition_fulfillment_from_row(row) for row in rows)
```

Add the decoder beside `_commencement_event_from_row`:

```python
def _condition_fulfillment_from_row(row: sqlite3.Row) -> ConditionFulfillment:
    return ConditionFulfillment(
        fulfillment_id=row["fulfillment_id"],
        condition_event_id=row["condition_event_id"],
        fulfilled_at=_legal_date_from_json(json.loads(row["fulfilled_at_json"])),
        evidence_id=row["evidence_id"],
        source_amendment_id=row["source_amendment_id"],
        recorded_at=_datetime_from_json(row["recorded_at"]),
    )
```

**Engine storage-mode fetch.** In `query._from_selection`, replace the storage
branch (current lines 221-231) with:

```python
            if self.storage is not None:
                from .storage import commencement_events_for, condition_fulfillments_for
                commencements = commencement_events_for(self.storage, provision_id, known_at)
                fulfillments = condition_fulfillments_for(self.storage, known_at)
            else:
                commencements = self.commencements
                fulfillments = self.fulfillments
            _gate_uncertainty = commencement_uncertainty(
                provision_id,
                self.operations,
                commencements,
                known_at=known_at,
                fulfillments=fulfillments,
            )
```

`known_at` is already `ensure_system_time(transaction_time)` or `None`, so the
storage fetch uses the same cutoff as the event fetch. The local import stays
inside the method: no module-level storage import may be added above
`query.py:99`.

**Replay fetch and threading.** At the `commem_events` line (current line 1721):

```python
    commem_events = list(commencement_events_for(storage)) if storage is not None else list(commencements)
    condition_records = condition_fulfillments_for(storage) if storage is not None else tuple(fulfillments)
```

Extend `amendments.py`'s existing storage import (current line 96) to
`from .storage import commencement_events_for, condition_fulfillments_for`.
`storage` replay is an **open** fetch; the gate applies each operation's own
`known_at` inside `verified_condition_event_ids`, exactly as the current event
path applies each operation's cutoff. Thread `fulfillments=condition_records`
into all five places that can decide a date or a verdict:

1. `record_commencement` → `commencement_of(..., fulfillments=condition_records)`;
2. `_gate_for` → `_commencement_gate(..., fulfillments=condition_records)`;
3. `detect_conflicts(..., fulfillments=condition_records)`;
4. the replay `operation_partial_order(..., fulfillments=condition_records)`;
5. `_adjusted_legal_date` → `operation_ordering_date(..., fulfillments=condition_records)`.

`operation_ordering_date`, `operation_partial_order` and `detect_conflicts`
must forward `fulfillments` through their own internal calls; otherwise the
conflict pre-pass and the ordering pass would see `CONDITIONAL` while the
application pass sees `KNOWN_COMMENCED`. The gate cache key stays
`(target_id, known_at)`; a cache must not outlive one fulfillment set. State
that in the `operation_ordering_date` docstring.

**Storage authority rule.** Engine storage mode and replay storage mode must
fetch fulfillments. A door that forgets the second sequence fails **closed**
(the condition never resolves) but is a wiring defect; the guard tests in Q5
cover engine, selector, replay, and storage-vs-memory equality.

### Q4 — Invariants: STEP05, STEP06 property/symmetry, rank

**STEP05 mixed status.** An unverified conditioned event beside a known event
sets `missing_flag` and `CONDITION_UNRESOLVED`; with one concrete known date the
existing mixed branch returns `KNOWN_WITH_UNKNOWN_COMMENCEMENT` with that known
date and the condition cause. The gate for the same input is `CONDITIONAL`
(bad dominates known), which is the correct fail-closed split: the analysis
shows the date it would take, the gate refuses to apply text on it.
`CommencementResult.missing` stays `False` for `CONDITIONAL` and mixed, exactly
as STEP05 fixed; `missing` remains only `MISSING_COMMENCEMENT` /
`UNKNOWN_COMMENCEMENT`.

**STEP06 property (9072).** The condition dimension is **proven orthogonal, not
added** to the generator. The generator's event axis constructs every
`CommencementEvent` with `condition=None` (`tests/test_step06_property.py:124-137`);
the condition branch is reachable only through a truthy `condition`, which no
generated event carries. Therefore all 9072 combinations keep their existing
path and the count stays 9072. Adding a condition axis would change the
documented count and is a future decision; the new guard tests cover the
event-only dimension instead.

**STEP06 symmetry.** `test_step06_symmetry` compares amendment-side and
instrument-side results (including `condition`) for the same event sequence.
`ConditionFulfillment` is event-scoped and is passed identically to both sides;
with `fulfillments=()` the verified set is empty, so an unverified conditioned
event is identical on both sides. Symmetry is unaffected; the new cause can only
come from an event, and both sides receive the same events.

**Rank and `_BAD_COMMENCEMENT`.** `CONDITIONAL` is already in
`_BAD_COMMENCEMENT` (`temporal.py:721-725`), so `commencement_uncertainty`
already maps it to `(UNRESOLVED_AMENDMENT, NONE)` and the selector already
refuses `EXACT`. No new status is added, no new warning class is needed, and
`test_ac10_gate_never_emits_new_status` stays green. The caller-inventory test
covers `commencement_of` call sites only; this slice adds no call site, only
defaulted parameters, so its allowlist shape is unchanged (the integer moves;
§6.2).

### Q5 — Acceptance, files and counts

**Files that may change** (nothing else; STEP01–11 source stays semantically
untouched):

| file | change |
|---|---|
| `src/temporal_engine/domain.py` | `ConditionFulfillment` dataclass after `CommencementEvent` |
| `src/temporal_engine/commencement.py` | imports; `verified_condition_event_ids`; gate signature/`_consider`/event loop |
| `src/temporal_engine/amendments.py` | imports; cause docstring; `commencement_of` loop/final branch; signatures/threading for replay, ordering, conflicts |
| `src/temporal_engine/temporal.py` | `ConditionFulfillment` import; `_require_condition_fulfillment_sources`; `commencement_uncertainty` and `version_at` signatures/pass-through/docstrings |
| `src/temporal_engine/query.py` | in-place lines 22/24/91/93; `self.fulfillments`; `_from_selection` fetch/pass-through |
| `src/temporal_engine/storage.py` | imports; protocol methods; `condition_fulfillments_for`; decoder; append/list; `initialize` old-DB block |
| `migrations/001_initial.sql` | table + index + two append-only triggers |
| `migrations/001_initial.rollback.sql` | index + table drops |
| `tests/test_step06_caller_audit.py` | the allowlist integer only, recomputed (§6.2) |
| `tests/test_step12_condition_gate.py` | **new** file, exactly 20 test methods |

The measured floor was +154/−9 across six `src` files. This ruling places the
dataclass in `domain.py`, threads the three ordering helpers, and adds the
append-only triggers, the old-DB block and the guard; the expected source range
is roughly +210 to +250 in `src` across **seven** files, plus migrations and
tests. Ember records the actual `git diff --stat`; do not manufacture a diff to
hit a predicted number.

**Guard tests — exactly 20 methods in the new file** (class grouping is a
suggestion; the names and assertions are binding). No `subTest` is used in the
new file, so the subtest total stays 9236.

`ConditionGateFailClosed` (8):

1. `test_conditioned_known_date_gate_is_conditional` — a conditioned event with
   a concrete known date yields `(CONDITIONAL, None, None)` from the gate.
2. `test_conditioned_known_date_engine_and_selector_are_unresolved` — engine
   `TemporalQueryEngine` and `version_at` both return
   `UNRESOLVED_AMENDMENT`; neither `EXACT`.
3. `test_conditioned_known_date_replay_is_unresolved` — replay application is
   `UNRESOLVED`, not `APPLIED`.
4. `test_conditioned_undated_event_reads_conditional_with_both_causes` — gate
   `CONDITIONAL`; `commencement_of` `CONDITIONAL` with
   `("CONDITION_UNRESOLVED", "EVENT_UNKNOWN")` and the condition text visible.
5. `test_conditioned_plus_known_is_mixed_with_condition_cause` — gate
   `CONDITIONAL`; `commencement_of`
   `KNOWN_WITH_UNKNOWN_COMMENCEMENT` at the known date with
   `CONDITION_UNRESOLVED`.
6. `test_conditioned_plus_conflicting_stays_conflicting_with_cause` — both a
   separate conflicting event and a conditioned event whose own date is
   conflicting: gate `CONFLICTING`; `commencement_of` `CONFLICTING` plus the
   cause. The conditioned event's own conflict is not masked by the condition.
7. `test_conditioned_order_is_independent` — every permutation of two
   conditioned events, and of a conditioned known-date event beside an
   **unconditioned** undated event, gives the same verdict (`CONDITIONAL`); the
   second pair exercises the `_consider(None)` rank fix. (A conditioned undated
   event takes the condition branch before `_consider(None)` and does not
   exercise the rank fix.)
8. `test_conditioned_event_after_cutoff_is_excluded` — a conditioned event
   recorded after `known_at` contributes nothing: gate is not `CONDITIONAL`,
   `commencement_of` has no `CONDITION_UNRESOLVED`.

`ConditionFulfillmentResolution` (8):

9. `test_fulfillment_inside_cutoff_resolves_to_provisional_date` — event date
   `2020-01-15`, fulfillment date later, record inside cutoff: gate and
   `commencement_of` return `KNOWN_COMMENCED` at `2020-01-15`, never the
   fulfillment date.
10. `test_fulfillment_at_cutoff_is_inclusive` — `recorded_at == known_at`
    resolves.
11. `test_fulfillment_after_cutoff_does_not_resolve` — stays `CONDITIONAL`.
12. `test_fulfillment_with_unknown_recorded_time_does_not_resolve` — stays
    `CONDITIONAL`.
13. `test_fulfillment_without_evidence_does_not_resolve` — an in-memory record
    with empty `evidence_id` stays `CONDITIONAL`; `append_condition_fulfillment`
    rejects the same record with `ValueError`.
14. `test_fulfillment_with_unknown_fulfilled_at_does_not_resolve` — a record
    whose `fulfilled_at` is `LegalDate.unknown()`/CONDITIONAL stays
    `CONDITIONAL`.
15. `test_fulfillment_for_unconditioned_event_is_ignored` — a record naming an
    unconditioned event leaves the verdict unchanged and the helper set empty.
16. `test_any_valid_fulfillment_resolves_regardless_of_date_disagreement` — two
    valid records with different `fulfilled_at` values still resolve to the
    single provisional date (existential rule).

`ConditionFulfillmentStorage` (2):

17. `test_storage_roundtrip_and_recorded_at_cutoff` — append a conditioned
    event and records at inside/after/`None`; open list returns all three in
    deterministic order with faithful `LegalDate`/`recorded_at`; cutoff list
    returns only the inside record; the rollback script drops the table and its
    index.
18. `test_old_database_opens_and_gains_condition_table` — create a file DB, seed
    and append an event, close, drop `condition_fulfillments` raw to simulate a
    pre-STEP12 DB, reopen: the table, index and both triggers exist, prior rows
    are intact, a new fulfillment appends, and a second reopen is idempotent.

`ConditionFulfillmentWiring` (2):

19. `test_two_authority_and_none_guards` — engine and replay reject
    `storage` + explicit `fulfillments` with a `ValueError` naming both; both
    reject `fulfillments=None`.
20. `test_storage_and_memory_agree_at_both_doors` — on the conditioned
    scenario, storage-mode engine result equals memory-mode `QueryResult`;
    storage-mode replay application status/text/uncertainty equals the
    memory-mode replay with explicit events and records.

**Golden.** `STEP08` must stay **0/19 changed**. The golden projection includes
`commencement` status and `missing_causes`, but the only conditioned golden
scenario (`conditional_event`) is refused by the replay gate branch before
`record_commencement`, so its `commencement` projection is `[]` both before and
after; the new cause never reaches the fixture. No regeneration is authorized.
If any of the 19 projection entries differ, stop and report the exact entry;
the lead must approve before any fixture edit.

**Counts.** Baseline observed now: `595 passed, 9236 subtests passed`. Expected
after the 20 new methods, no deletions/skips: **`615 passed, 9236 subtests
passed`**. Any other count is a failure to investigate, not a new expectation.
`test_step08_replay_golden.py` remains `1 passed, 19 subtests passed`.

### Q6 — Scope and declared residuals

- **No producer.** This slice adds no ingestion/connectors/API/golden producer
  for conditioned events or fulfillments. `append_condition_fulfillment` is the
  only write path; production constructs none. The hole is prospective in
  production and closed through storage today.
- **No text normalization.** `condition` remains verbatim display/uncertainty
  text; no parsing, keyword matching, or normalization. A condition with text
  `"fulfilled"` grants nothing without a record.
- **Residual: retroactive reading.** Under Q2 a valid record resolves to the
  provisional event date even when `fulfilled_at` is later. A consumer that
  needs "never before fulfillment" must apply `max` itself using the stored
  record; that policy is not in this engine. This is the legal-semantics
  residual the research flagged.
- **Residual: multiple records.** Existential any-valid means two valid records
  with different dates both resolve; there is no latest-wins and no
  disagreement conflict. A future negative/adjudication record needs its own
  decision.
- **Residual: fulfillment before the event's recorded time.** The helper checks
  the fulfillment's own system time, not `fulfillment.recorded_at >=
  event.recorded_at`; a backfilled record may resolve at a cutoff where the
  event is known. Declared, not silently assumed.
- **Residual: provenance surface.** A resolved `CommencementResult` does not add
  the record's evidence id or fulfillment date to its tuples; the record is
  queryable via storage. Adding that is a provenance step, not this gate fix.
- **Residual: dangling evidence id.** Verification requires a non-empty
  `evidence_id` but cannot check that the evidence row exists; a dangling
  non-empty id resolves. Adding an evidence index/check to the gate is a
  provenance step, not this gate fix.
- **Residual: SQLite only.** Synthetic SQLite evidence; no production database,
  no real data, no owner-gate movement.
- **Residual: a door that forgets `fulfillments` fails closed but never
  resolves.** Guard tests cover the engine, selector, replay and storage doors;
  a new future door must repeat the wiring and the tests.
- **No commit.** This decision authorizes no commit, stage, push, PR, merge or
  tag. STEP01–11 stay uncommitted; `NOT_READY_BLOCKED` and `OWNER_GATE` are
  unchanged; D2–D12 stand.

## 4. RATIONALE

The expert ruling is the premise: a field named `condition` on a commencement
event is presumed to open commencement until proven otherwise, and between two
readings the fail-closed one wins. Today the engine does the opposite — a
conditioned row in SQLite yields `EXACT` at both the replay and the selector
doors. The gate is the single meaning-maker, so the fix belongs inside its event
loop, not in SQL and not in a consumer. Checking the condition before
`recorded_at=None` is deliberate: an unknown system time and an unresolved
condition are different gaps, and the decision must show the condition cause
instead of collapsing it into a bare unknown. The `_consider(None)` rank
correction is part of the same fail-closed rule: a weaker later source must not
erase a stronger earlier verdict, or event order decides the law.

Option (ب) is the only shape that keeps the record a real, separate, append-only
fact. The event is frozen and INSERT-only; (أ) cannot record a later
fulfillment without an UPDATE, and (ج) would keep a genuinely fulfilled
condition permanently inapplicable. Option (ب) also keeps free text in its
proper place: display only. The second sequence through every door is the price;
the guard makes a forgotten door visible rather than silently non-resolving,
and the conflict tests prove the engine, selector and replay all consume the
same records.

The provisional-date ruling follows the instrument: the commencement event
appoints the date; the record proves the condition, it does not legislate a new
date. `MAX` is rejected because it lets evidence amend the instrument; the
fulfillment date is rejected because it converts every conditional clause into
"commences when satisfied". The existential multiple-record rule follows from
that same ruling: once the date is not taken from the records, disagreement on
the fulfillment date cannot change the commencement verdict. The record still
must be complete (event + evidence + known fulfillment date + known system time
inside the cutoff); an incomplete record fails closed.

## 5. RISKS

- **Second sequence through every door.** A door that forgets `fulfillments`
  fails closed (never resolves) but produces a wrong "unresolved" instead of the
  record's answer. Mitigated by threading all five internal decision points and
  by test 20 (storage-vs-memory at both doors), not eliminated for future doors.
- **Resolution can reveal a conflict.** A verified conditioned date beside a
  different known date becomes `CONFLICTING`, and the gate refuses. That is
  correct fail-closed behaviour but will look like a regression to a caller who
  expected the condition fix to make everything `EXACT`.
- **Retroactivity.** The provisional-date ruling can make a provision legally
  effective before the condition was fulfilled. Declared in Q6; `MAX` is a
  future policy, not a hidden default.
- **Evidence pointer without FK.** `condition_fulfillments.evidence_id` is not
  an FK to `evidence`; a dangling id is possible. Verification requires only a
  non-empty id, mirroring the gate's lack of an evidence index; a future
  provenance step must check existence, because this gate cannot.
- **Open replay fetch.** Replay loads all fulfillment rows; a large table is
  loaded whole. The cost is the same class as STEP10's open event fetch and is
  accepted for explicit cutoff semantics.
- **Cache scope.** `operation_ordering_date`'s `gate_cache` key does not include
  the fulfillment set; a caller must not reuse a cache across different record
  sets. The docstring states this; replay builds one cache per run.
- **Pin fragility.** The caller-audit integer moves with every line added above
  `amendments.py:1727`; A12-6 stays at `query.py:99` only because this decision
  requires in-place extensions and a local import below line 99. Both are
  checked in §7.
- **Dataclass permissiveness.** `ConditionFulfillment` accepts empty strings so
  legacy rows decode; storage append and the helper are the enforcing doors.
  A fake/duck-typed storage that bypasses `append_condition_fulfillment` can
  store an empty-evidence row; it still never verifies.
- **Synthetic only.** All evidence is synthetic SQLite; no production claim, no
  owner-gate change.

## 6. EXECUTION CONDITIONS

### 6.1 Order

1. **Baseline before edits.** From `global-law/temporal-engine`, run
   `PYTHONPATH=src python3 -m pytest -q`; record `595 passed, 9236 subtests
   passed`. Record `sha256sum` of
   `tests/fixtures/step08_replay_golden.json` (current
   `4865a153f4418ea8266bbae60366bb3183e3cade95985d8cae2f32c9b3dab7fb`) and
   `tests/fixtures/step09_legacy_schema_001.sql` (current
   `5006654f964fd44a07b0e48fc30161bd2b6c141105195167a4dabfe30b23468f`), plus
   `git status --short`.
2. `domain.py`: add the dataclass after `CommencementEvent`.
3. `commencement.py`: imports, helper, gate signature/`_consider`/event loop.
4. `storage.py`: protocol, helper, decoder, append/list, `initialize` block.
5. Migrations: table, index, triggers, rollback.
6. `amendments.py`: imports, cause docstring, `commencement_of` loop/final
   branch, then signatures and forwarding for `replay_amendments`,
   `operation_ordering_date`, `operation_partial_order`, `detect_conflicts`.
7. `temporal.py`: import, guard, `commencement_uncertainty`, `version_at`.
8. `query.py`: in-place lines 22/24/91/93 and the `_from_selection` block.
   Immediately confirm `grep -n "selection = provision_at"
   src/temporal_engine/query.py` still prints `99`.
9. **Same change:** run `grep -n "res = commencement_of("
   src/temporal_engine/amendments.py` and write the observed integer into
   `tests/test_step06_caller_audit.py`. Do not touch any other existing test.
10. Add `tests/test_step12_condition_gate.py` with exactly the 20 methods in
    Q5.
11. Run §7 in full and record actual output.

No source edit starts until step 1's baseline is recorded. The caller-audit
failure between steps 8 and 9 is the live pin, not a bug.

### 6.2 Pin procedure

```bash
grep -n "res = commencement_of(" src/temporal_engine/amendments.py
# the observed integer wins; current is 1727 before edits
```

Update only the integer in `tests/test_step06_caller_audit.py` (current line
31). Do not copy a predicted number from this document; the added lines in
`commencement_of`/replay move it. Do not edit the reason text or the audit
logic. If the observed delta is surprising, report it; do not "correct" the
source to reach a predicted line.

### 6.3 A12 and query.py preservation

Do not add any line above `query.py:99`, and do not add a module-level storage
import. After the edits:

```bash
grep -n "selection = provision_at" src/temporal_engine/query.py   # 99
PYTHONPATH=src python3 -m pytest -q tests/test_task003b_temporal_integrity.py -k a12
# 7 passed, 76 deselected
```

If either check disagrees, stop and report; A12-6/A12-7 are not authorized for
editing.

### 6.4 Test seeding

Reuse the existing STEP10 `_seed_chain` pattern (`jurisdictions`, `sources`,
`evidence`, plus instrument/amendment parents) and the STEP09 append methods;
do not invent a second seeding style. The new test file may import helpers from
`test_step10_wiring`/`step08_scenarios` the same way existing tests do. All rows
are synthetic (`SYNTHETIC_NOT_REAL_EGYPTIAN_LAW`); no real data.

### 6.5 Do not touch

No change to `NOT_READY_BLOCKED`, `OWNER_GATE`, `_BAD_COMMENCEMENT`, the
commencement `CommencementStatus` enum, the STEP08 golden fixture, the STEP09
legacy fixture, `_expected_tables`, or any STEP01–11 semantic behaviour beyond
the gate/cause/record wiring above. No commit, stage, push, PR, merge or tag.

## 7. VALIDATION

Run from `global-law/temporal-engine`; record actual output for each.

### 7.1 Baseline and final suite

```bash
PYTHONPATH=src python3 -m pytest -q
```

Before: `595 passed, 9236 subtests passed`. After: `615 passed, 9236 subtests
passed` expected. Any other count is a failure to investigate.

### 7.2 New guard tests

```bash
PYTHONPATH=src python3 -m pytest -q tests/test_step12_condition_gate.py
# 20 passed
```

### 7.3 Invariants, pins and storage

```bash
grep -n "res = commencement_of(" src/temporal_engine/amendments.py
PYTHONPATH=src python3 -m pytest -q tests/test_step06_caller_audit.py
PYTHONPATH=src python3 -m pytest -q tests/test_task003b_temporal_integrity.py -k a12
PYTHONPATH=src python3 -m pytest -q \
  tests/test_step05_mixed_commencement.py \
  tests/test_step06_property.py \
  tests/test_step06_symmetry.py \
  tests/test_step09_commencement_storage.py \
  tests/test_step10_wiring.py
grep -n "selection = provision_at" src/temporal_engine/query.py   # 99
```

Expected: caller audit passes after the integer update; A12 `7 passed, 76
deselected`; the five invariant/storage files pass unchanged; `query.py:99`
still prints. The STEP10 SQL audit still sees exactly two
`commencement_events` SELECTs; the new fulfillment SELECT is a different table
and must not alter that count.

### 7.4 Golden and boundaries

```bash
PYTHONPATH=src python3 -m pytest -q \
  tests/test_step08_replay_golden.py \
  tests/test_step08_module_boundaries.py
sha256sum tests/fixtures/step08_replay_golden.json
```

Expected: golden `1 passed, 19 subtests passed`; fixture hash unchanged
(`4865a1...`); module boundaries pass. If any projection entry changes, stop and
enumerate it; do not regenerate the fixture.

### 7.5 Storage and wiring evidence

Test 18 must show an old DB reopening with the new table, index and triggers,
prior event rows intact, and a second reopen idempotent. Test 20 must show
storage-mode engine `QueryResult` equality and replay status/text/uncertainty
equality against memory mode on the conditioned scenario. Test 17 must show the
cutoff is inclusive and filters `recorded_at` only.

### 7.6 Diff and no-commit proof

```bash
git diff --check
git diff --stat
git status --short
```

Expected: `git diff --check` silent; compared with the step-1 baseline, the
**delta** is exactly the ten files in Q5 (the pre-existing STEP01–11 changes in
`git diff --name-only` remain and are not part of this slice); the new test file
is untracked; no commit/stage/push. `NOT_READY_BLOCKED` and `OWNER_GATE` are not
touched.

## 8. HUMAN APPROVAL

None required for this decision or for implementing this slice: it is an
internal, synthetic, append-only engine change, with `NOT_READY_BLOCKED` and
`OWNER_GATE` unchanged and D2–D12 standing. The slice stays uncommitted, exactly
like STEP01–11. **This decision authorizes no commit, stage, push, PR, merge or
tag.** The only authorized existing-test edit is the caller-audit integer;
A12-6/A12-7, the golden fixture, the legacy fixture and all STEP01–11 semantic
behaviour are not authorized for editing. Whoever commits later needs a separate
authorization, and the intended shape is one reviewable change for the gate, the
record, the storage wiring, the pin update and the new tests together.
