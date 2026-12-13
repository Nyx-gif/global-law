PROJECT: Temporal Legal Intelligence Engine (global-law / temporal-engine)
AGENT: SubQ Savant (Research — design evidence, STEP04 events)
STATUS: تم — evidence collected and measured; no code, test, or repo state changed
NEED: المدير يقرر دلالات recorded_at=None ونطاق commencement_of بعد هذا التقرير؛ لا حاجة لإجراء من المالك

# STEP04_EVENTS_RESEARCH_REPORT.md

Read-only research step. No source, test, or other repository file was modified and no commit was
made; the only repository file created is this one. All probes are synthetic scripts under `/tmp`,
importing the existing synthetic helpers from `temporal-engine/tests/test_task003b_temporal_integrity.py`.
Two probe sources were used:

- `/tmp/step04_probe.py` measures the **current** tree (no change).
- `/tmp/step04_sim/` is a full copy of `temporal-engine/` with the proposed change applied **in the
  copy only** (model field, gate filter, selector/engine `commencements`, `commencement_of`
  `known_at`), and `/tmp/step04_probe_sim.py` measures it. It is a simulation, not repository code.

Repo: `/media/shehab/DATA/Temporal/global-law`, branch `fix/task-003b-temporal-integrity`, HEAD
`3dbc3ebe9e4` plus the uncommitted STEP01+02+03 changes (not touched). Baseline re-run before
researching:

```
PYTHONPATH=temporal-engine/src python3 -m unittest discover -s temporal-engine/tests
Ran 473 tests in 0.803s
OK
```

The `/tmp` copy runs the same 473 tests with one extra skip
(`test_phase_docs_make_no_performance_claims`, skipped because `TASK_003_A` docs are not part of the
copied directory); that skip is an artefact of the copy, not of the change.

Inputs read: `TASK_003B/STEP02_DIRECTOR_DECISION.md` §4.4 (R-H1-EVENTS), `TASK_003B/STEP03_CLOSURE.md`,
`TASK_003B/STEP03_DIRECTOR_DECISION.md` (events lines), `TASK_003B/STEP03_H1S2_RESEARCH_REPORT.md`
(events note), and the source files cited below.

## 1. Model change (`CommencementEvent.recorded_at`)

### 1.1 Current shape

`domain.py:601-609`: frozen dataclass, seven required fields, no defaults, no `__post_init__`.
The precedent to mirror is `AmendmentOperation` (`domain.py:567` field, `domain.py:569-587`
`__post_init__`; the recorded-time branch is `domain.py:583-587`).

### 1.2 Producers and consumers (complete inventory)

`grep CommencementEvent` over `temporal-engine/` returns exactly 8 references:

| Place | Use |
|---|---|
| `domain.py:602` | the definition |
| `commencement.py:19,69,107` | gate parameter and loop |
| `amendments.py:56,1184,1596` | `commencement_of` and `replay_amendments` parameters |
| `temporal.py:41` | import only (unused today; STEP02 Iceman note ICM-S02-001) |

**Zero constructions** in `src/` and `tests/` (including `dataclasses.replace`, helper factories, and
positional construction). Nothing serializes the type: `storage.py` has no read/write path (§6),
`api.py`/`openapi.json`/`ingestion.py`/`connectors.py` never mention it, and the golden dataset
(`golden_synthetic_dataset.json`) has no event record. The only equality/hash consumers would be a
future storage round-trip or a test literal, and neither exists.

### 1.3 Proposed change

```python
    recorded_at: datetime | None = None

    def __post_init__(self) -> None:
        if self.recorded_at is not None:
            try:
                object.__setattr__(self, "recorded_at", ensure_utc(self.recorded_at))
            except Exception as exc:
                raise ValueError("CommencementEvent.recorded_at must be a timezone-aware datetime") from exc
```

`recorded_at` must stay the **last** field: every existing field is required, so a defaulted field
before one of them would be a `TypeError` at class creation. `datetime` and `ensure_utc` are already
imported in `domain.py`.

### 1.4 Measured safety (in `/tmp/step04_sim`)

- Model change alone: `Ran 473 tests ... OK (skipped=1)`.
- Two events differing only in `recorded_at` compare unequal; the type stays hashable;
  `dataclasses.replace(e, recorded_at=T2)` works; `asdict` gains the key `recorded_at`.
- A naive `recorded_at` raises `ValueError: CommencementEvent.recorded_at must be a timezone-aware datetime`.
- Full change (model + gate + selector/engine + `commencement_of`): `Ran 473 tests ... OK (skipped=1)`.

No equality/hash/serialization/test literal breaks today because there are no instances to break.
The residual risk is only future code that constructs the event positionally with seven arguments
and then relies on the old `repr`/`asdict` shape; both are unmeasured surfaces with zero current users.

## 2. Gate filtering (`commencement_gate`)

### 2.1 Today

`commencement.py:107-109`:

```python
    for ev in commencements:
        if ev.target_id == target_id:
            _consider(None if ev.unknown_date else ev.commencement_date)
```

`known_at` is applied only to operations (`commencement.py:119-123`: `recorded_at > known_at` is
skipped; `recorded_at is None` is **included**). Events bypass `known_at` entirely, and `condition`
is never read by the gate. `_consider(None)` sets `bad_status = UNKNOWN_COMMENCEMENT`, which
outranks known dates (`commencement.py:126-130`), so one bad event overrides a known operation date.

### 2.2 Proposed rule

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

- `>` (not `>=`) mirrors the operation filter: an event recorded exactly at the cutoff is known.
- `ensure_utc` mirrors the operation branch; the domain field is already UTC-normalized, but the
  gate also accepts duck-typed events.
- `recorded_at is None` → `_consider(None)` → `UNKNOWN_COMMENCEMENT` → R-bad maps to
  `(UNRESOLVED_AMENDMENT, NONE)` in both selector doors (`temporal.py:751-759`).

### 2.3 Measured effect (target p1, text op `a1`, query legal date 2023-06-01, `known_at=T3`)

| Event | Gate today with `[e]` | Gate with filter | Replay today | Replay filtered | Selector today (passes `()`) | Selector with channel |
|---|---|---|---|---|---|---|
| conditional, known date 2023-01-01, T3 | `KNOWN_COMMENCED` | `KNOWN_COMMENCED` | `EXACT` (op interval starts 2023-01-01) | `EXACT` (2022-01-01) | `EXACT` | `EXACT` |
| known date, recorded T4 | `KNOWN_COMMENCED` | `None` (excluded) | `EXACT` (interval 2023-01-01) | `EXACT` (2022-01-01) | `EXACT` | `EXACT` |
| `unknown_date=True`, T1 | `UNKNOWN_COMMENCEMENT` | `UNKNOWN_COMMENCEMENT` | `UNRESOLVED_AMENDMENT` | `UNRESOLVED_AMENDMENT` | **`EXACT` (false EXACT)** | `UNRESOLVED_AMENDMENT` |
| known date, recorded `None` | `KNOWN_COMMENCED` | `UNKNOWN_COMMENCEMENT` | `EXACT` | `UNRESOLVED_AMENDMENT` | `EXACT` | `UNRESOLVED_AMENDMENT` |
| `unknown_date`, recorded `None` | `UNKNOWN_COMMENCEMENT` | `UNKNOWN_COMMENCEMENT` | `UNRESOLVED_AMENDMENT` | `UNRESOLVED_AMENDMENT` | `EXACT` | `UNRESOLVED_AMENDMENT` |
| event on p2 | `None` | `None` | `EXACT` | `EXACT` | `EXACT` | `EXACT` |

The `unknown_date` row is the measured R-H1-EVENTS false EXACT: replay refuses while the selector
claims EXACT because it passes `()`. The `None` row is the measured F6 lesson: today `None` is
silently treated as known; with `_consider(None)` both doors downgrade.

### 2.4 `None` semantics: events vs operations

Operations: `recorded_at=None` is included by the gate (no date filter), and a **separate**
selector-only predicate, `_legacy_operation_precedes` (`temporal.py:663-686`), downgrades the
selector to `PARTIALLY_RECONSTRUCTED`. Events have no such separate predicate, and adding one
would make the doors disagree (replay `EXACT` vs selector `PARTIALLY_RECONSTRUCTED`) because the
gate is shared. Putting `_consider(None)` inside the shared gate keeps both doors at
`UNRESOLVED_AMENDMENT`; §7 costs the alternatives.

### 2.5 `condition`

The gate never reads `ev.condition`; `commencement_of` does (`amendments.py:1221-1223`), but a known
date wins there too (`amendments.py:1325` before `1360`). Measured: a conditional event with a known
date is `KNOWN_COMMENCED` in both, so it does **not** downgrade either door. A conditional event with
`unknown_date=True` diverges: gate `UNKNOWN_COMMENCEMENT`, `commencement_of` `CONDITIONAL`. Honouring
`condition` in the gate is a separate semantic change (it would alter replay) and is not in
Instinct's stated scope; it stays a documented residual.

## 3. `commencement_of`

### 3.1 Today

`amendments.py:1179-1399`. Signature: `target_id` plus keyword-only `instrument`, `amendment`,
`commencements=()`, `operations=()`, `amendments=()`, `instruments=()`, `as_of_legal`. Precedence:
events (sorted by `event_id` only) → commencement operations → instrument/amendment fields →
retroactive flag. Event handling (`amendments.py:1211-1237`): collects id/evidence/source, sets
`conditional_flag` on `condition`, `missing_flag` on `unknown_date`, otherwise classifies
`commencement_date`. Resolution order: conflicting dates → known date (earliest) → not applicable →
conditional → missing → missing. There is no transaction-time parameter.

### 3.2 Callers

Only `record_commencement` inside `replay_amendments` (`amendments.py:1797-1811`), which fills
`ReplayResult.commencement` and `OperationApplication.commencement_status`. It does **not** drive
`ReplayedProvision.uncertainty` (that comes from `_mark_target`/`_bump`). No test, API, or ingestion
caller exists.

### 3.3 Proposed `known_at`

Add `known_at: datetime | None = None` as the last keyword-only parameter and filter events before
any other event handling:

```python
        if ev.recorded_at is None:
            missing_flag = True
            continue
        if known_at is not None and ensure_utc(ev.recorded_at) > known_at:
            continue
```

`ensure_utc` must be imported in `amendments.py` (it is not today; `ensure_system_time` is).

### 3.4 Where `known_at` comes from in replay

Mirror `_operation_known_at` (`amendments.py:466-478`): pass
`recorded_sys if _recorded_sys_explicit else None` at `amendments.py:1800-1809`. Using
`as_of_transaction` as a fallback would make the filter vacuous for events with unknown recorded
time, exactly the reason documented for operations. With nothing explicit, `known_at=None` and the
only new behaviour is the `None`-recorded downgrade.

### 3.5 Measured (simulation)

| Case | Today | With `known_at` |
|---|---|---|
| event T3, `known_at=T3` | `KNOWN_COMMENCED` 2023-01-01 | `KNOWN_COMMENCED` 2023-01-01 |
| event T4, `known_at=T3` | `KNOWN_COMMENCED` 2023-01-01 | `MISSING_COMMENCEMENT`, date `None` |
| event `None`, `known_at=T3` | `KNOWN_COMMENCED` 2023-01-01 | `MISSING_COMMENCEMENT`, date `None` |
| event T3, `known_at=None` | `KNOWN_COMMENCED` | `KNOWN_COMMENCED` |

### 3.6 Tension to record explicitly

`recorded_at=None` means "unknown time", so every event with a known legal date but no recorded time
now makes `commencement_of` report `MISSING_COMMENCEMENT` (unless an instrument/amendment field
supplies a known date first, because the known-date branch wins). That is Instinct's intended
downgrade for the selector; for `commencement_of` it is a conservative summary, not an uncertainty
enum, and its `.missing` property covers it. The residual is that a target with a known instrument
date can still report `KNOWN_COMMENCED` while the gate reports `UNKNOWN_COMMENCEMENT`; the two
functions answer different questions (summary vs gate) and are not unified by this slice.

## 4. Selector and engine channel

### 4.1 `version_at` (`temporal.py:970-980`)

Add `commencements: Sequence[CommencementEvent] = ()` after `operations` (keyword-only). Pass it at
the H1 call (`temporal.py:1280-1282`):

```python
        _gate_uncertainty = commencement_uncertainty(
            _version_target_id(winner), operations, commencements, known_at=t
        )
```

`CommencementEvent` is already imported at `temporal.py:41`, so no import change is needed there.

### 4.2 `commencement_uncertainty` (`temporal.py:737-760`)

Add `commencements: Sequence[CommencementEvent] = ()` and pass it to the gate instead of `()`.
`known_at` semantics are unchanged. `_correction_gate_relevant` is unrelated (it is a correction
guard, not an events guard) and needs no change.

### 4.3 Wrappers

`at_legal_time`, `at_system_time`, `version_at_legal_time`, `version_at_transaction_time`,
`provision_at`, `instrument_at` all already forward `**kwargs` (`temporal.py:1311-1392`); measured in
the simulation that all six forward `commencements=` with **zero code changes**.

### 4.4 Engine (`query.py`)

- `__init__` (`query.py:91`): add `commencements: Sequence[CommencementEvent] = ()` **on the same
  line** (it is already a single long line) and store it on line 93 (same line as
  `self.operations = ...`).
- `_from_selection` (`query.py:219-229`): pass `self.commencements` to the existing
  `commencement_uncertainty` call.
- `provision_at` at `query.py:99` **stays unchanged**: the engine applies the predicate in
  `_from_selection` exactly as it does for F6 and H1, and passing events there would apply the gate
  twice.

### 4.5 Line lock (`test_a12_6` / `test_a12_7`) — measured, not hypothetical

The audit exempts a selector call **by identity**: `query.py:99` and `provision_at`
(`test_task003b_temporal_integrity.py:921-924`, assertion at `1191`). Adding one import line for
`CommencementEvent` in the multi-line `.domain` import block moved `provision_at` to line 100 and
produced three failures in the `/tmp` simulation:

```
FAIL: test_a12_6_exactly_one_exemption_on_real_tree  (0 != 1)
FAIL: test_a12_7_real_tree_is_green  (query.py:100: call to provision_at without operations=)
FAIL: test_case12_production_selector_calls_must_pass_operations
```

A line-preserving import (append the name to an existing import line, e.g. the
`UncertaintyStatus,` line) keeps all 473 tests green. Any implementation must keep every added
query.py line inside an existing line, or update the exemption deliberately (not recommended: the
exemption count is itself the guard).

### 4.6 `commencements=None` boundary

Measured in the simulation: `provision_at(..., commencements=None)` is silently accepted when no
winner is selected (`MISSING_BASELINE_TEXT`) and raises `TypeError: 'NoneType' object is not
iterable` only when the gate is reached; the engine raises the same `TypeError` at construction
because it stores `tuple(commencements)`. A `_require_commencements` guard mirroring
`_require_operations` (`temporal.py:654-660`) is recommended for the same reason operations has
one: `None` is not a synonym for "no events", and the failure must not depend on the query path.
It is optional scope; if adopted, its call in `query.py` must also stay on an existing line.

## 5. Probes and differential

All fixtures are synthetic (`SYNTHETIC_NOT_REAL_EGYPTIAN_LAW`), T1/T2/T3/T4 =
2024-01-01/02-01/03-01/04-01 UTC, legal query 2023-06-01, `base()` and `op()` from
`test_task003b_temporal_integrity.py`.

**Today (repo code, no simulation):**

| Case | replay `ReplayedProvision.uncertainty` | selector `provision_at` | engine |
|---|---|---|---|
| (أ) conditional known-date event recorded T3, text op T1 | `EXACT` (interval start 2023-01-01) | `EXACT` | `EXACT` |
| (ب) event recorded T4, text op T3 | `EXACT` (interval start 2023-01-01) | `EXACT` | `EXACT` |
| (ج) `unknown_date` event recorded T1 | `UNRESOLVED_AMENDMENT` (version `base`) | `EXACT` (version `p1@a1`) | `EXACT` |
| (د) event on p2 | `EXACT` | `EXACT` | `EXACT` |
| (هـ) `recorded_at=None`, known date | `EXACT` | `EXACT` | `EXACT` |

**Simulated (proposed change, matched cutoff: text op recorded T3, query T3):**

| Case | replay | selector | engine | gate |
|---|---|---|---|---|
| conditional known-date event T3 | `EXACT` | `EXACT` | `EXACT` | `KNOWN_COMMENCED` |
| event T4 (after cutoff) | `EXACT` | `EXACT` | `EXACT` | `None` |
| `unknown_date` event T1 | `UNRESOLVED_AMENDMENT` | `UNRESOLVED_AMENDMENT` | `UNRESOLVED_AMENDMENT` | `UNKNOWN_COMMENCEMENT` |
| event on p2 | `EXACT` | `EXACT` | `EXACT` | `None` |
| `recorded_at=None`, known date | `UNRESOLVED_AMENDMENT` | `UNRESOLVED_AMENDMENT` | `UNRESOLVED_AMENDMENT` | `UNKNOWN_COMMENCEMENT` |
| `recorded_at=None`, `unknown_date` | `UNRESOLVED_AMENDMENT` | `UNRESOLVED_AMENDMENT` | `UNRESOLVED_AMENDMENT` | `UNKNOWN_COMMENCEMENT` |
| conflicting-date event T3 | `UNRESOLVED_AMENDMENT` | `UNRESOLVED_AMENDMENT` + `CONFLICTING_SOURCES` | same | `CONFLICTING` |

With matched cutoffs every measured row agrees between replay and both selector doors. **Literal
"same verdict" is only achievable when the cutoffs match**, because replay's gate uses the
*operation's* recorded time (`_gate_for`, `amendments.py:1834-1841`) while the selector uses the
query's `transaction_time`. Mismatches were measured:

- op recorded T1, `unknown_date` event T3, query T3: gate at op cutoff `None`, at query cutoff
  `UNKNOWN_COMMENCEMENT`; replay `EXACT`, selector `UNRESOLVED_AMENDMENT`. The selector is
  stricter; no false EXACT.
- op recorded T3, `unknown_date` event T3, query T2: replay `UNRESOLVED_AMENDMENT`, selector
  `EXACT` on `base` (the event was not known at T2). This is the same class as the documented F6
  divergence: `ReplayedProvision.uncertainty` is target-level, the selector's version is
  version-level, and neither is wrong at its own cutoff.

These are pre-existing design deviations, not new defects. The differential acceptance case should
therefore fix the cutoff explicitly (all recorded times equal to the query transaction time).

## 6. Storage

Confirmed absent: `commencement_events` appears only in the migration
(`migrations/001_initial.sql:197-206`), its rollback (`001_initial.rollback.sql:10`), and the
expected-table set in `storage.py:225`. `SQLiteStorage` has no append/list method for events (only
provision versions, amendment operations, audit records), `ingestion.py`/`api.py`/`openapi.json`
never mention them, and there is no row mapper. Excluding the `ALTER`/column from this slice is
therefore justified. A later storage path would need: a `recorded_at TEXT` column in
`commencement_events` plus an `ALTER TABLE ... ADD COLUMN` on reopen for older databases (the exact
precedent already exists for `amendment_operations.recorded_at`, `storage.py:246` inside the
reopen block), an
`append_commencement_event`/`list_commencement_events` pair on the `Storage` protocol and
`SQLiteStorage`, a row mapper reusing `_legal_date_from_columns`/`_datetime_from_json`, JSON
serialization of `recorded_at`, and an ingestion/API path that constructs events in the first
place.

## 7. Options and recommendation

### 7.1 `recorded_at=None` semantics

| Option | Gate | Replay | Selector | Verdict |
|---|---|---|---|---|
| **A. `_consider(None)` in the shared gate** | `UNKNOWN_COMMENCEMENT` | `UNRESOLVED_AMENDMENT` | `UNRESOLVED_AMENDMENT` | **Recommended.** Both doors agree; matches Instinct's "unknown, not always known"; one rule in one place. |
| B. Treat as known (today) | date used | `EXACT` | `EXACT` | Violates Instinct criterion 1; the distinguishing case does not downgrade. |
| B'. Known in gate + F6-style selector guard | date used | `EXACT` | `PARTIALLY_RECONSTRUCTED` | Doors disagree; needs a new predicate; F6-style value is not available from the gate. |
| C. Exclude from the gate | ignored | `EXACT` | `EXACT` | Same observable as B for this case, and hides a possibly-known event. |
| D. `_consider(None)` only in the selector | date used | `EXACT` | `UNRESOLVED_AMENDMENT` | Doors disagree; duplicates the rule outside the shared gate. |

### 7.2 `commencement_of` scope

| Option | Effect | Verdict |
|---|---|---|
| S0. Leave it unchanged | Event T4 still reported `KNOWN_COMMENCED` after the cutoff; `None` still `KNOWN_COMMENCED` | Diverges from the gate for the same event list |
| **S1. Add `known_at` + filter (recommended)** | T4 → `MISSING_COMMENCEMENT`; `None` → `MISSING_COMMENCEMENT`; T3 → `KNOWN_COMMENCED` | Consistent with the gate; only caller supplies `recorded_sys if explicit else None` |
| S2. S1 + pass `as_of_transaction` as fallback | Filter also at the replay cutoff | Contradicts the documented `_operation_known_at` rationale (vacuous filtering); not recommended |

### 7.3 Recommendation

Adopt **A + S1** and the selector/engine channel of §4: `recorded_at` last field with UTC
`__post_init__`; gate filter as in §2.2; `commencements` on `version_at`, `commencement_uncertainty`
and `TemporalQueryEngine`; `known_at` on `commencement_of` fed by
`recorded_sys if _recorded_sys_explicit else None`; no storage/ALTER; no wrapper changes; keep
`query.py:99` and its exemption untouched. Add `_require_commencements` only if the director wants
the operations boundary symmetry (§4.6).

### 7.4 Proposed acceptance cases (literal values)

| ID | Fixture | Expected |
|---|---|---|
| A-E1 | `unknown_date` event recorded T1, text op T3, query T3 | replay `UNRESOLVED_AMENDMENT`; direct and engine `UNRESOLVED_AMENDMENT` / `NONE`; engine reason `UNRESOLVED_AMENDMENT` |
| A-E2 | known-date event recorded T4, text op T3, query T3 | both doors `EXACT`; replay interval start 2022-01-01 (event excluded, not 2023-01-01) |
| A-E3 | known-date event `recorded_at=None`, text op T3 | both doors `UNRESOLVED_AMENDMENT` / `NONE` (the case that distinguishes A from B) |
| A-E4 | event on p2 | p1 stays `EXACT` |
| A-E5 | conflicting-date event recorded T3 | selector/engine `UNRESOLVED_AMENDMENT` + `CONFLICTING_SOURCES` |
| A-E6 | differential: same events on replay and selector with matched cutoffs | `ReplayedProvision.uncertainty == selector.uncertainty` for A-E1/A-E2/A-E3 |
| A-E7 | model: naive `recorded_at` | `ValueError`; aware offset normalized to UTC; two events differing only in `recorded_at` are unequal |
| A-E8 | `commencement_of(known_at=T3)` | event T4 → `MISSING_COMMENCEMENT`; event `None` → `MISSING_COMMENCEMENT`; event T3 → `KNOWN_COMMENCED` |
| A-E9 | line lock | `test_a12_6` passes and `query.py:99` is still the only exemption |
| A-E10 | boundary (if the guard is adopted) | `commencements=None` raises `ValueError` at every entry, including when no version is selected |

## 8. Limits and residuals

- All measurements are synthetic and live in `/tmp`; the simulation tree is not repository code and
  the exact predicate wording is a design proposal.
- The gate still ignores `ev.condition`; conditional events with a known date do not downgrade
  either door (pre-existing, measured).
- Cutoff mismatch between replay (operation recorded time) and selector (query transaction time)
  produces documented divergences; literal differential parity requires matched cutoffs.
- `commencement_of` can still report `KNOWN_COMMENCED` from instrument/amendment fields while the
  gate reports `UNKNOWN_COMMENCEMENT`.
- The storage path for events does not exist; the model field is memory-only in this slice.
- `recorded_at=None` on an event downgrades the whole target even when another source has a known
  date (conservative by construction).
