PROJECT: Temporal Legal Intelligence Engine (global-law / temporal-engine)
AGENT: DeepSeek V4.1 Flash (Executive Director, STEP04 / events slice)
STATUS: تم — STEP04-D5 issued; decision only, no source/test/commit change
NEED: Ember executes §6–§7 exactly; the lead re-runs §7. No owner action; NOT_READY_BLOCKED and OWNER_DATA_AND_EVIDENCE_GATE unchanged.

# STEP04_DIRECTOR_DECISION.md

Read-only decision step. No source, test, migration, or other repository file was modified, and no commit was made.
The only file created is this one.

Repo: `/media/shehab/DATA/Temporal/global-law`, branch `fix/task-003b-temporal-integrity`, HEAD
`3dbc3ebe9e4` plus the uncommitted STEP01+STEP02+STEP03 changes. Baseline re-run by me before deciding:
`PYTHONPATH=temporal-engine/src python3 -m unittest discover -s temporal-engine/tests` → `Ran 473 tests in 1.023s` / `OK`.
The tree's uncommitted files (`amendments.py`, `query.py`, `temporal.py`, `tests/test_task003b_temporal_integrity.py`,
untracked `commencement.py`, `tests/test_step02_h1_uncertainty.py`, `tests/test_step03_h1s2_correction_parity.py`, and
the TASK_003B step documents) are inputs and must not be disturbed semantically.

Evidence base: `TASK_003B/STEP04_EVENTS_RESEARCH_REPORT.md` plus this package. I did not restart the investigation.
I confirmed only the interface points the predicate must use: `CommencementEvent` (`domain.py:601-609`), the gate
(`commencement.py:66-131`), `_require_operations` (`temporal.py:654-660`), `commencement_uncertainty`
(`temporal.py:737-760`), its two call sites (`temporal.py:1280-1282`, `query.py:220-224`), `version_at`
(`temporal.py:970-980`, boundary at `1015`), `commencement_of` (`amendments.py:1179-1399`), its sole caller
(`amendments.py:1797-1811`), the engine (`query.py:91-99`, `query.py:219-229`), and the line-lock audit
(`tests/test_task003b_temporal_integrity.py:853, 921-924, 1186-1195`). I also re-ran the researcher's
`/tmp/step04_probe_sim.py` and two focused probes against the unchanged `/tmp` simulation to pin the A-E values
below; no repository file was touched and no probe code is part of the deliverable.

## 1. DECISION ID

STEP04-D5 — events slice: `CommencementEvent.recorded_at`, the shared commencement gate's event filter, and the
`commencements` channel through `version_at` / `commencement_uncertainty` / `TemporalQueryEngine`, plus
`commencement_of(known_at=...)`.

Question answered: approve the researcher's A + S1 + channel design as the events slice, or amend it. **Approved with
four amendments** (§2), none of which changes any measured A-E value.

## 2. STATUS

**Approved — A + S1 + channel, with the lead's boundary guard.** Amendments to the researcher's recommendation:

1. **Boundary guard adopted (Q4).** `_require_commencements` mirrors `_require_operations` (D2b): `None` raises
   `ValueError` at `version_at` (after `_require_operations`) and at `TemporalQueryEngine.__init__` (before the
   tuple conversion). This closes the measured silent-`()` evasion (§4.6 of the research report) and the
   path-dependent `TypeError`. It was not in the researcher's simulated tree; it is the only unmeasured behaviour
   added by this decision, and it cannot change any existing outcome because no current caller passes `None`.
2. **A-E8 is split and A-E8d is added (Q5).** The minimal A-E fixtures never reach `record_commencement`
   (`replay.commencement` is empty without an `AmendmentInstrument`), so the replay caller's `known_at` wiring would
   otherwise have no test. A-E8d is a measured discriminator: conflicting event recorded T4 plus a known delay op →
   `KNOWN_COMMENCED` with the wiring, `CONFLICTING` without it.
3. **A-E9 is not a new test.** `test_a12_6`, `test_a12_7`, and `test_case12_production_selector_calls_must_pass_operations`
   already assert it; duplicating them would add drift. N counts only new tests: **12**, suite **473 → 485**.
4. **`ensure_utc` is imported from `.domain`** (its home, `domain.py:196`). The measured simulation imported it through
   `.temporal`'s re-export; the same function object, and `.domain` does not add a new dependency edge.

Nothing here weakens F6 raw-input precedence, evidence-before-legacy, H1 R-bad, the narrow correction guard (d1), the
two doors, or `query.py:99`'s line lock. No `_merge_correction` code is touched, so the STEP03 Instinct co-change rule
is **not triggered** (confirmed: the planned diff contains no merge-route change).

## 3. DECISION (Q1–Q6 in one line each)

- **Q1 — A.** `recorded_at is None` in the shared gate calls `_consider(None)` (→ `UNKNOWN_COMMENCEMENT`), and
  `recorded_at > known_at` is excluded with strict `>` after `ensure_utc`; the `unknown_date` path is preserved.
  B/B'/C/D remain rejected.
- **Q2 — S1.** `commencement_of` gains a last keyword-only `known_at: datetime | None = None` and filters events at
  the top of its event loop (None → `MISSING_COMMENCEMENT`; later-than-cutoff → plain skip); replay feeds
  `recorded_sys if _recorded_sys_explicit else None`; `as_of_legal` is orthogonal and unchanged.
- **Q3 — Channel approved.** `commencement_uncertainty(target_id, operations, commencements=(), *, known_at=None)`
  (positional third, mirroring the gate), `version_at(..., operations=(), commencements=())` (keyword-only), and
  `TemporalQueryEngine(..., evidence=None, commencements=())` (appended last for positional compatibility); wrappers
  unchanged via `**kwargs`; tuple conversion at `query.py:93`; `query.py:99` byte-identical; CASE12 audit unaffected.
- **Q4 — Adopt `_require_commencements`.** Placed in `version_at` immediately after `_require_operations(operations)`
  and on `query.py:93` immediately after `_require_operations(operations)`; message names both `None` and
  `commencements=()`; `()` and `[]` stay valid (A-E10).
- **Q5 — Adopt A-E1..A-E10 with A-E8 split a/b/c plus A-E8d.** 12 new tests in
  `temporal-engine/tests/test_step04_events_recorded_at.py`; suite 473 → 485; A-E9 stays covered by the existing
  audit tests, not duplicated.
- **Q6 — No storage, no ALTER, no API/OpenAPI/ingestion/connector change, no existing-test edits.** Files: `domain.py`,
  `commencement.py`, `temporal.py`, `amendments.py`, `query.py`, the new test file, this decision. Residuals declared
  in §5.

## 4. RATIONALE

### 4.1 Q1 — `recorded_at=None` is unknown time, not always-known

The gate is shared by replay and both selector doors, so the rule must live there once. Option A is the only option
where replay `UNRESOLVED_AMENDMENT` and selector `UNRESOLVED_AMENDMENT / NONE` agree without a second predicate;
B keeps today's silent "known" (violates Instinct criterion 1 and fails the distinguishing A-E3), B' splits the doors
and needs a new F6-style predicate, C is observationally B for this case and hides a possibly-known event, D
duplicates the rule outside the gate and splits the doors.

Exact gate shape (`commencement.py:107-109` replaced by):

```python
    for ev in commencements:
        if ev.target_id != target_id:
            continue
        ev_recorded = getattr(ev, "recorded_at", None)
        if ev_recorded is None:
            # Unknown system time is a gap, not "known": same lesson as F6.
            _consider(None)
            continue
        if known_at is not None and ensure_utc(ev_recorded) > known_at:
            continue
        _consider(None if ev.unknown_date else ev.commencement_date)
```

- Target filter first: only the target's events can downgrade it.
- `None` → `_consider(None)` → `bad_status = UNKNOWN_COMMENCEMENT`; because events are considered before operations,
  a known operation date cannot rescue it (`bad_status` outranks `known_dates`), and both doors see the same result.
- Strict `>`: an event recorded exactly at the cutoff is known (A-E8c pins this).
- `ensure_utc` on the event time mirrors the operation branch; `known_at` is already UTC-normalized by both doors
  (`version_at` normalizes `transaction_time`; `_from_selection` calls `ensure_system_time`).
- `unknown_date` keeps its old `_consider(None)` meaning; the `condition` remainder is out of scope (§5).

### 4.2 Q2 — `commencement_of` filters by the same rule

`commencement_of` is the summary the replay publishes (`ReplayResult.commencement`, `OperationApplication.commencement_status`)
and its only caller is `record_commencement` inside `replay_amendments` (`amendments.py:1797-1811`; no test, API, or
ingestion caller — grep evidence in the research report §3.2, re-confirmed here). Without S1, an event recorded after
the replay's cutoff still reports `KNOWN_COMMENCED`, diverging from the gate for the same list.

Signature (last keyword-only parameter):

```python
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
) -> CommencementResult:
```

Filter at the very top of the event loop, before any collection:

```python
    for ev in sorted(
        [e for e in commencements if e.target_id == target_id],
        key=lambda e: (e.event_id,),
    ):
        if ev.recorded_at is None:
            missing_flag = True
            continue
        if known_at is not None and ensure_utc(ev.recorded_at) > known_at:
            continue
        event_ids.append(ev.event_id)
        ...
```

- Filtered events contribute no `event_id`, evidence, source, condition, or date: an event not yet known at the
  cutoff is not knowledge, so it must not leak provenance either (intended, §5).
- `recorded_at=None` is cutoff-independent (`MISSING_COMMENCEMENT` with `known_at` set or not); A-E8b pins both.
- `as_of_legal` is untouched: it evaluates the chosen legal date later (`amendments.py:1330`), and filtering an event
  out simply removes it from `known_dates`.
- Replay source mirrors `_operation_known_at` (`amendments.py:466-478`): `recorded_sys if _recorded_sys_explicit else None`.
  Using `as_of_transaction` as fallback would make the filter vacuous for unknown-time events, the documented reason
  operations avoid it.
- `ensure_utc` import: add to the `.domain` import block (`amendments.py:52-76`); do not import through `.temporal`.

### 4.3 Q3 — the channel and the line lock

Signatures (exact):

```python
def commencement_uncertainty(
    target_id: str,
    operations: Sequence[AmendmentOperation],
    commencements: Sequence[CommencementEvent] = (),
    *,
    known_at: datetime | None = None,
) -> tuple[UncertaintyStatus, ConflictStatus] | None:
    ...
    status, _date, _recorded = commencement_gate(
        target_id, operations, commencements, known_at=known_at
    )
```

```python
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
) -> VersionSelection:
```

The H1 call becomes:

```python
        _gate_uncertainty = commencement_uncertainty(
            _version_target_id(winner), operations, commencements, known_at=t
        )
```

Engine (append last; `evidence` keeps its third position):

```python
    def __init__(self, versions: Sequence[ProvisionVersion] = (), operations: Sequence[AmendmentOperation] = (), evidence: Mapping[str, EvidenceRecord] | None = None, commencements: Sequence[CommencementEvent] = ()) -> None:
        self.versions = tuple(versions)
        _require_operations(operations); _require_commencements(commencements); self.operations = tuple(operations); self.commencements = tuple(commencements)
```

and in `_from_selection`:

```python
            _gate_uncertainty = commencement_uncertainty(
                provision_id,
                self.operations,
                self.commencements,
                known_at=ensure_system_time(transaction_time) if transaction_time is not None else None,
            )
```

- Wrappers need no edit: all six (`at_legal_time`, `at_system_time`, `version_at_legal_time`,
  `version_at_transaction_time`, `provision_at`, `instrument_at`, `temporal.py:1311-1392`) forward `**kwargs`; the
  simulation measured all six passing `commencements=` with zero edits.
- `query.py:99` stays untouched: the engine applies the predicate once in `_from_selection`, exactly as for F6/H1;
  passing events there would apply the gate twice.
- CASE12 audit: the scanner (`tests/test_task003b_temporal_integrity.py:853`) counts calls to
  `version_at/provision_at/at_legal_time/at_system_time/version_at_legal_time/version_at_transaction_time/instrument_at`
  without `operations=`. No new selector call is added (`commencement_uncertainty` is not a selector), and line 99
  keeps its identity, so the exemption set stays exactly one.

`query.py` line-lock plan (current line numbers; every addition is on an existing line except the one argument line
below line 99):

| Point | Change | Line delta |
|---|---|---|
| line 22 `UncertaintyStatus,` | append `CommencementEvent` on the same line | 0 |
| line 24 `.temporal` import | append `, _require_commencements` on the same line | 0 |
| line 91 `__init__` | append `, commencements: Sequence[CommencementEvent] = ()` after `evidence` | 0 |
| line 93 | add `_require_commencements(commencements); self.commencements = tuple(commencements)` on the same line | 0 |
| lines 220-224 | add `self.commencements,` as third positional argument (new line is fine: below 99) | +1 below 99 |
| line 99 | **no change** — byte-identical `provision_at` call | 0 |

The measured failure mode is real (research §4.5): one added import line shifted the exemption and broke
`test_a12_6`, `test_a12_7`, and CASE12.

### 4.4 Q4 — boundary guard

The probe showed `provision_at(..., commencements=None)` is silently accepted when no winner is selected
(`MISSING_BASELINE_TEXT`) and raises a bare `TypeError` only when the gate is reached; the engine raises at
construction only because it calls `tuple(None)`. `None` is not a synonym for "no events", and the failure must not
depend on the query path. Mirror D2b:

```python
def _require_commencements(commencements: object) -> None:
    """Reject ``None``: it is not a synonym for "no commencement events"."""
    if commencements is None:
        raise ValueError(
            "commencements must be a Sequence[CommencementEvent]; got None. "
            "Pass commencements=() to assert that the caller has no commencement-event context."
        )
```

Call sites: `version_at` line immediately after `_require_operations(operations)` (before sequence construction and
before the unknown-legal-date return), and `query.py:93` after `_require_operations` (so an operations-`None` error
still wins with the D2b message). `commencement_uncertainty` stays unguarded: it is internal and both entry points
are guarded. `()` and `[]` remain valid.

### 4.5 Q5 — acceptance values

All values below are measured in `/tmp/step04_sim` (proposed change) with the shared fixtures: `base()`, text op
`a1` effective 2022-01-01 recorded T3 (`"delayed-new"`, `old_text="original"`), legal query 2023-06-01,
`recorded_at=T3` for replay, `transaction_time=T3`, `T1..T4 = 2024-01-01..04-01 UTC`. Oracle for the replay door is
`replay.provision("p1").uncertainty` (never the aggregate).

| ID | Fixture | replay | direct | engine | extra assertions |
|---|---|---|---|---|---|
| A-E1 | event `unknown_date=True` recorded T1 | `UNRESOLVED_AMENDMENT` | `UNRESOLVED_AMENDMENT` / `NONE` | same, reason `UNRESOLVED_AMENDMENT` | direct reason `UNRESOLVED_AMENDMENT` |
| A-E2 | event known 2023-01-01 recorded T4 | `EXACT` | `EXACT` / `NONE`, version `p1@a1` | same | interval start 2022-01-01 both doors |
| A-E3 | event known 2023-01-01 recorded `None` | `UNRESOLVED_AMENDMENT` | `UNRESOLVED_AMENDMENT` / `NONE` | same | — (the case that distinguishes A from B) |
| A-E4 | event on p2 recorded T1 | `EXACT` | `EXACT` / `NONE`, version `p1@a1` | same | p1 unaffected |
| A-E5 | event conflicting-date recorded T3 | `UNRESOLVED_AMENDMENT` | `UNRESOLVED_AMENDMENT` / `CONFLICTING_SOURCES` | same | — |
| A-E6 | E1/E2/E3 fixtures with matched cutoffs | parity | parity | parity | `replay.uncertainty == direct.uncertainty == engine.uncertainty` per case |
| A-E7 | model | — | — | — | naive → `ValueError`; +02:00 → normalized to T3; events differing only in `recorded_at` unequal; hashable |
| A-E8a | `commencement_of(known_at=T3)`, event recorded T4 | — | `MISSING_COMMENCEMENT`, date `None` | — | `known_at=None` → `KNOWN_COMMENCED`, 2023-01-01 |
| A-E8b | same, event recorded `None` | — | `MISSING_COMMENCEMENT` | — | also `MISSING_COMMENCEMENT` with `known_at=None` |
| A-E8c | same, event recorded T3, `known_at=T3` | — | `KNOWN_COMMENCED`, 2023-01-01 | — | boundary `>` is inclusive |
| A-E8d | ops `[a1 T3, delay d1 T2 → 2023-01-01]`, conflicting event T4 | `EXACT` | — | — | every p1 `replay.commencement` entry `KNOWN_COMMENCED` 2023-01-01; `a1` application status `KNOWN_COMMENCED` |
| A-E10 | `commencements=None` | — | `ValueError` | `ValueError` | message contains `None` and `commencements=()`; `()` accepted |

A-E9 is not a row: it is the existing `test_a12_6`, `test_a12_7`, and
`test_case12_production_selector_calls_must_pass_operations`; the new file does not duplicate them.

A-E6 matched-cutoff definition (literal parity is asserted only here): text op `recorded_at == replay recorded_at ==
query transaction_time == T3`; events recorded T1/T3/T4/None as the case requires. Replay is target-level and the
selector version-level, so unmatched cutoffs are a documented F6-class divergence, not tested.

A-E8d rationale: with only text operations minus an `AmendmentInstrument`, `replay.commencement` is empty, so the
caller source cannot be observed (measured). Adding a known delay op makes the gate non-`None` and reaches
`record_commencement`. Measured under the proposed change: `[("p1", "KNOWN_COMMENCED", 2023-01-01)]`, application
`a1 → KNOWN_COMMENCED`, provision `EXACT`, interval 2023-01-01. Measured on the current tree with the same fixture
and a 7-field event: `p1 → CONFLICTING`; therefore A-E8d fails if `known_at=` is not passed by the replay caller.

No measured A-E value is changed by the four amendments in §2.

### 4.6 Q6 — scope

In scope: the five `src` files, the new test file, this decision. Explicitly out of scope: `storage.py`, migrations
(the `commencement_events` table exists only in `migrations/001_initial.sql:197-206`, its rollback, and the
expected-table set `storage.py:225`; there is no read/write path, so no column and no `ALTER` this slice), `api.py`,
`openapi.json`, `ingestion.py`, `connectors.py`, the golden dataset, the six wrappers, and every existing test.
No commit, push, PR, or merge.

## 5. RISKS

1. **Boundary guard is unmeasured.** It is safe by construction (no caller passes `None`), but it is the one line not
   covered by the `/tmp` 473-green run. If a hidden internal path passes `None`, it now fails fast with `ValueError`
   instead of a path-dependent `TypeError` — fail-closed; report it, do not weaken the guard.
2. **`condition` is ignored by the gate** (pre-existing, measured): a conditional event with a known date stays
   `KNOWN_COMMENCED` in both doors and in `commencement_of`; a conditional event with `unknown_date=True` still
   diverges (`UNKNOWN_COMMENCEMENT` vs `CONDITIONAL`). Out of scope.
3. **Cutoff mismatch.** Replay gates at each operation's recorded time (or the explicit replay time); the selector
   uses the query's `transaction_time`. Literal parity holds only at matched cutoffs; replay is target-level,
   the selector version-level (same class as the documented F6 divergence).
4. **`commencement_of` vs gate divergence** remains possible from instrument/amendment fields: a target with a known
   instrument date can report `KNOWN_COMMENCED` while the gate reports `UNKNOWN_COMMENCEMENT`. They answer different
   questions (summary vs gate) and are not unified by this slice.
5. **Storage deferred.** The field is memory-only: no serializer, no row mapper, no append/list API, no ingestion
   path. A future storage slice needs a `recorded_at TEXT` column, an `ALTER TABLE` on reopen (precedent:
   `storage.py:246`), a mapper, a JSON field, and an ingestion/API producer.
6. **Conservative whole-target downgrade.** One event with unknown recorded time refuses EXACT for the whole target
   even when another source has a known date. Intended (unknown is never "known"), but it is a widening.
7. **Pre-existing `_consider(None)` overwrite quirk.** `_consider(None)` assigns `bad_status` directly, so a `None`
   event processed after a conflicting event can replace `CONFLICTING` with `UNKNOWN_COMMENCEMENT`. This predates the
   slice (unknown-date events already do it); unchanged here; A-E5 uses a single conflicting event so it is not
   affected.
8. **Filtered events lose provenance** in `CommencementResult` (`event_ids`, evidence, source, condition are not
   collected). Intended; only `replay.commencement` consumers see it and there are none outside replay today.
9. **8th positional argument now means `recorded_at`.** Zero constructions exist today; future callers must pass it
   by keyword.

## 6. EXECUTION CONDITIONS

Implement exactly these; do not re-derive. Follow the existing comment style; do not rename anything.

### 6.1 `src/temporal_engine/domain.py` — `CommencementEvent`

Append as the **last** field plus the `AmendmentOperation`-pattern validator (message exact):

```python
    recorded_at: datetime | None = None

    def __post_init__(self) -> None:
        if self.recorded_at is not None:
            try:
                object.__setattr__(self, "recorded_at", ensure_utc(self.recorded_at))
            except Exception as exc:
                raise ValueError(
                    "CommencementEvent.recorded_at must be a timezone-aware datetime"
                ) from exc
```

`datetime` and `ensure_utc` are already imported in `domain.py`. Do not add defaults to the seven required fields and
do not reorder them (a defaulted field before a required one is a `TypeError` at class creation).

### 6.2 `src/temporal_engine/commencement.py` — gate

Replace lines 107-109 with the block in §4.1. Update the `known_at` paragraph of the gate docstring (lines 76-80) so
it states that events recorded after `known_at` do not gate yet and an event with unknown recorded time gates as
`UNKNOWN_COMMENCEMENT`. No other gate change; `_consider`, the ranking, and the operation branch stay byte-identical.

### 6.3 `src/temporal_engine/temporal.py`

1. After `_require_operations` (line 660), add `_require_commencements` exactly as in §4.4.
2. `commencement_uncertainty` (line 737): add the positional third parameter `commencements: Sequence[CommencementEvent] = ()`
   before `*`; pass it to `commencement_gate`; replace the obsolete docstring paragraph ("No ``commencements``
   argument in slice 1: events carry no ``recorded_at``...") with the new behaviour (events with unknown recorded
   time or recorded after `known_at` refuse EXACT; never grant it).
3. `version_at` (line 970): add keyword-only `commencements: Sequence[CommencementEvent] = ()` after `operations`;
   add `_require_commencements(commencements)` immediately after `_require_operations(operations)` (line 1015);
   pass `commencements` at the H1 call (lines 1280-1282); extend the `operations` docstring bullet with a
   `commencements` bullet (same gate; unknown/later-than-`transaction_time` refuses EXACT; `None` rejected).
4. No wrapper edits; no import change (`CommencementEvent` is already imported at `temporal.py:41`).

### 6.4 `src/temporal_engine/amendments.py`

1. Add `ensure_utc,` after `ValidationStatus,` in the `.domain` import block (lines 52-76). Do not import it
   through `.temporal`.
2. `commencement_of` (line 1179): add `known_at: datetime | None = None` last keyword-only; insert the two-branch
   filter at the top of the event loop as in §4.2; document `known_at` in the docstring (events after the cutoff are
   not known; unknown recorded time is missing, never "known").
3. `record_commencement` call (lines 1800-1809): add immediately after `as_of_legal=as_of_legal,`:
   `known_at=recorded_sys if _recorded_sys_explicit else None,`.

### 6.5 `src/temporal_engine/query.py` — line lock

Apply exactly the table in §4.3. Final shapes:

- line 22: `    UncertaintyStatus, CommencementEvent,`
- line 24: append `, _require_commencements` to the existing single-line `.temporal` import
- line 91: `..., evidence: Mapping[str, EvidenceRecord] | None = None, commencements: Sequence[CommencementEvent] = ()) -> None:`
- line 93: `        _require_operations(operations); _require_commencements(commencements); self.operations = tuple(operations); self.commencements = tuple(commencements)`
- lines 220-224: `provision_id, self.operations, self.commencements, known_at=...`
- line 99: byte-identical.

`Sequence` and `Mapping` are already imported. `_require_commencements` must be exported from `.temporal` by its
definition there, so the line-24 import works.

### 6.6 New test file — `temporal-engine/tests/test_step04_events_recorded_at.py`

Synthetic only (`SYNTHETIC_NOT_REAL_EGYPTIAN_LAW`). Import helpers from `test_task003b_temporal_integrity` only
(`SYNTHETIC, T1, T2, T3, T4, base, op, prov`), following `test_step03_h1s2_correction_parity.py`. Header docstring
names STEP04-D5, the oracle (`replay.provision("p1").uncertainty`, never the aggregate), and the 12 cases.

Shared fixtures:

```python
LEGAL = date(2023, 6, 1)
OPS = [op("a1", date(2022, 1, 1), "delayed-new", recorded_at=T3, old_text="original")]
CONF = LegalDate(value=None, precision=DatePrecision.UNKNOWN,
                 knowledge=DateKnowledge.CONFLICTING, uncertainty="conflicting")

def _ev(eid, *, d=date(2023, 1, 1), condition=None, unknown=False, recorded=T3, target="p1"):
    return CommencementEvent(eid, target,
                             LegalDate.unknown() if unknown else LegalDate.known(d),
                             condition, unknown, "ev", "amd", recorded)

def _run(events, ops=None, txn=T3):
    ops = OPS if ops is None else ops
    rev = replay_amendments(base_versions=[base()], operations=ops, provisions=prov(),
                            commencements=events, recorded_at=T3)
    direct = provision_at(rev.versions, "p1", LEGAL, transaction_time=txn,
                          operations=ops, commencements=events)
    engine = TemporalQueryEngine(versions=rev.versions, operations=ops,
                                 commencements=events).retrieve_provision_as_of(
                                     "p1", LEGAL, transaction_time=txn)
    return rev, direct, engine
```

Twelve test methods, values from §4.5:

1. `test_ae1_unknown_date_event_downgrades_both_doors`
2. `test_ae2_event_after_cutoff_is_excluded_both_doors`
3. `test_ae3_event_with_unknown_recorded_time_downgrades_both_doors`
4. `test_ae4_event_on_other_target_does_not_gate`
5. `test_ae5_conflicting_event_downgrades_with_conflicting_sources`
6. `test_ae6_matched_cutoff_differential_parity`
7. `test_ae7_model_recorded_at_validation_and_equality`
8. `test_ae8a_commencement_of_event_after_cutoff_missing`
9. `test_ae8b_commencement_of_unknown_recorded_time_missing`
10. `test_ae8c_commencement_of_event_at_cutoff_commenced`
11. `test_ae8d_replay_caller_uses_explicit_recorded_sys`
12. `test_ae10_commencements_none_raises_at_every_entry`

A-E6 loops over the A-E1/A-E2/A-E3 fixtures with `subTest`. A-E2 also asserts
`rev.provision("p1").version_chain[-1].legal_interval.start.value == date(2022, 1, 1)` (measured) as the proof the
event was excluded rather than applied. A-E8a/b/c call
`commencement_of("p1", commencements=[_ev(...)], operations=OPS, known_at=...)`; A-E8d uses
`op("d1", date(2022, 1, 1), None, otype=AmendmentOperationType.DELAY_COMMENCEMENT, recorded_at=T2,
new_effective_date=date(2023, 1, 1))` and a conflicting event recorded T4. A-E10 uses one helper that asserts
`ValueError` containing `None` and `commencements=()` over `version_at([], None, commencements=None)`,
`provision_at([], "p1", LEGAL, commencements=None)`, `at_legal_time([], None, commencements=None)`,
`instrument_at([], "i", None, commencements=None)`, `TemporalQueryEngine(versions=[], commencements=None)`, then
asserts `()` and `[]` are accepted. No existing test file is edited.

### 6.7 Allowed file set and do-not list

Allowed writes: `domain.py`, `commencement.py`, `temporal.py`, `amendments.py`, `query.py`, the new test file, this
decision. Nothing else. Do not touch storage/migrations/api/openapi/ingestion/connectors/golden data/wrappers or any
existing test. Do not change `_merge_correction` or `_gate_for` (Instinct co-change rule: not triggered). Do not
commit, push, or open a PR. Do not add real data, rights, or evidence; `NOT_READY_BLOCKED` and
`OWNER_DATA_AND_EVIDENCE_GATE` stay as they are.

## 7. VALIDATION

Run from `/media/shehab/DATA/Temporal/global-law`:

```bash
PYTHONPATH=temporal-engine/src python3 -m unittest discover -s temporal-engine/tests
# expected: Ran 485 tests ... OK  (baseline before the change: Ran 473 ... OK)

PYTHONPATH=temporal-engine/src:temporal-engine/tests python3 -m unittest -v test_step04_events_recorded_at
# expected: Ran 12 tests ... OK

PYTHONPATH=temporal-engine/src:temporal-engine/tests python3 -m unittest -v \
  test_task003b_temporal_integrity.F6Case12AuditV2 \
  test_task003b_temporal_integrity.F6DirectVersionAtLegacyDowngrade.test_case12_production_selector_calls_must_pass_operations
# expected: OK; query.py:99 is still the only exemption

git diff --check
git diff --stat
git status --short
```

Acceptance gates: (1) 485 tests green and exactly 12 new; (2) `test_a12_6`/`test_a12_7`/CASE12 green with
`query.py:99` byte-identical (no added/removed line at 99 in `git diff`); (3) only the allowed file set changed, on
top of the pre-existing uncommitted STEP01-03 inputs; (4) A-E1..A-E10 values exactly as §4.5; (5) no commit/push/PR.

## 8. HUMAN APPROVAL

No owner action is required for this synthetic slice. `NOT_READY_BLOCKED` and `OWNER_DATA_AND_EVIDENCE_GATE` are
unchanged; no real data, rights, or evidence is used. The lead's approval is recorded for the boundary-guard
amendment (Q4) and the A-E8d addition (Q5), both of which are unmeasured in the researcher's simulation and are
validated by the 485-test run above. Commit, push, PR, and merge remain unauthorized.
