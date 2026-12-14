PROJECT: Temporal Legal Intelligence Engine (global-law / temporal-engine)
AGENT: DeepSeek V4.1 Flash (Executive Director, STEP02)
STATUS: تم — D3 issued; decision only, no source/test/commit change
NEED: Ember executes §5–§6 exactly; the lead re-runs §8. No owner action; NOT_READY_BLOCKED and OWNER_DATA_AND_EVIDENCE_GATE unchanged.

# STEP02_DIRECTOR_DECISION.md

Read-only decision step. No source, test, or other repository file was modified, and no commit was made. The only
file created is this one.

Repo: `/media/shehab/DATA/Temporal/global-law`, branch `fix/task-003b-temporal-integrity`. Baseline re-run by me
before deciding: `PYTHONPATH=temporal-engine/src python3 -m unittest discover -s temporal-engine/tests` →
`Ran 439 tests in 0.648s` / `OK`. The tree still carries the uncommitted STEP01 changes (`query.py`, `temporal.py`,
`tests/test_task003b_temporal_integrity.py`, +456/−11); they are inputs to this decision and are not to be disturbed.

## 1. DECISION ID

STEP02-D3 — H1 uncertainty channel: design + first slice.

## 2. STATUS

**Approved.** The lead's recommendation is accepted on Q1–Q6, with three sharpenings that are part of this decision:

1. **Q2 is R-bad, and Instinct acceptance (4) is reinterpreted as CASE 4b only.** CASE 4a (two *known* delays)
   stays EXACT; the reconciliation and the exact per-case values are in §4.2. No silent drop.
2. **Q5 is "no new enum in slice 1"** — the lead's option is accepted, but the derivation of the existing pair and
   the exact serialization tests are now mandatory, not optional, and the enum's deferred shape is costed in §4.5.
3. **New hard condition discovered while deciding:** `tests/test_task003b_temporal_integrity.py:1185-1192`
   (`test_a12_6_exactly_one_exemption_on_real_tree`) pins the single un-operated selector call to **`query.py:99` by
   line number**. Any line added above `query.py:99` breaks an existing test, which D3 forbids editing. All
   `query.py` imports for this slice must therefore extend the existing line 24, never add a line (§5.2).

Nothing in this decision weakens the gates, the F6 guard, or the evidence-before-legacy precedence.

## 3. DECISION (Q1–Q6 in one line each)

- **Q1 — Design (c), split; gate in a new `commencement.py`.** Decision side now; record side (`ProvisionVersion`
  field/storage) deferred. Import DAG `domain ← commencement ← temporal ← amendments` and `query → temporal`.
- **Q2 — R-bad, status-only.** Downgrade iff the gate known at the query's `transaction_time` is
  CONDITIONAL / CONFLICTING / UNKNOWN_COMMENCEMENT. CASE 1/4b downgrade; CASE 2/3/4a/B stay EXACT.
- **Q3 — `UNRESOLVED_AMENDMENT`**, plus `CONFLICTING_SOURCES` on the selection/result only when the gate is
  CONFLICTING; applied only while `uncertainty == EXACT`, after every F6/evidence guard.
- **Q4 — Engine door: yes.** `Commencements` parameter: **no** in slice 1; declared residual with a hard reason
  (`CommencementEvent` has no `recorded_at`, and the gate ignores `known_at` for events — passing them at query
  time would inject post-query knowledge).
- **Q5 — No new public enum in slice 1.** Pin the existing `(version, uncertainty)` pair + 3 exact tests; the
  `NO_VERSION` / `UNVERIFIED_VERSION` single-field enum is a declared STEP03 residual with a costed shape (§4.5).
- **Q6 — Slice 1 = late-commencement path only**, 4 source files + 1 new test file, ~+75 net source lines, 12
  acceptance cases with exact expected values (§6) plus 3 pair/serialization tests (§4.5); record-side field,
  commencements channel, correction-resolved gate inputs, delay-at-base-start, correction-after-delay, R3 boundary
  and the enum are explicitly out of scope.

## 4. DECISION DETAIL

### 4.1 Q1 — design and gate placement

Take **(c)**: the query decision is computed from passed operations; nothing is stored, so a stale or leaky stored
uncertainty is structurally impossible. Option (a) is rejected for this slice for the proven reasons: inside
`_close_and_append_version` the state is still EXACT for the very version that lies (research §1.5/§3.2), and a
final-state stamp attaches T3 knowledge to a version recorded T1 and is not transaction-filtered. It is rejected for
slice 1, not forever.

**Gate placement: new `src/temporal_engine/commencement.py` importing `domain` only.** It hosts, moved verbatim,
`_COMMENCEMENT_TYPES` (as `COMMENCEMENT_TYPES`), `CommencementStatus`, `_legal_date_kind` (as `legal_date_kind`) and
`_commencement_gate` (as `commencement_gate`). The one edit inside the moved body: `ensure_system_time(op_recorded)`
at `amendments.py:1268` becomes `ensure_utc(op_recorded)` from `domain` (behaviour-identical for every reachable
input: `AmendmentOperation.__post_init__`, `domain.py:583-587`, already normalizes `recorded_at` to UTC; the temporal
exception classes are unreachable for a constructed operation and cannot be imported here without a cycle).

Import direction proof (run after implementation; §8.1):

```
temporal_engine.commencement  imports only temporal_engine.domain
temporal_engine.temporal      imports domain + commencement
temporal_engine.amendments    imports domain + temporal + commencement
temporal_engine.query         imports domain + temporal
```

No module that `commencement` imports may import it back, so no cycle is possible. `commencement` must **not**
import `temporal`, `amendments`, or `query`.

`amendments.py` keeps its internal names by import aliases (no call-site churn, no behaviour change):

```python
from .commencement import (
    COMMENCEMENT_TYPES as _COMMENCEMENT_TYPES,
    CommencementStatus,
    commencement_gate as _commencement_gate,
    legal_date_kind as _legal_date_kind,
)
```

The public name `amendments.CommencementStatus` survives (module attribute from the import); no test imports these
symbols today (verified by `grep` over `tests/`), and no other `src` module uses them (verified).

### 4.2 Q2 — predicate and per-case fate

**R-bad, exactly:**

```python
# temporal.py — the selector-side decision channel
_BAD_COMMENCEMENT = frozenset({
    CommencementStatus.CONDITIONAL,
    CommencementStatus.CONFLICTING,
    CommencementStatus.UNKNOWN_COMMENCEMENT,
})

def commencement_uncertainty(
    target_id: str,
    operations: Sequence[AmendmentOperation],
    *,
    known_at: datetime | None = None,
) -> tuple[UncertaintyStatus, ConflictStatus] | None:
    """R-bad: refuse EXACT when the commencement gate replay honours is bad.

    Returns (UNRESOLVED_AMENDMENT, CONFLICTING_SOURCES) for a CONFLICTING gate,
    (UNRESOLVED_AMENDMENT, NONE) for CONDITIONAL/UNKNOWN_COMMENCEMENT, else None.
    ``known_at`` is the query's transaction_time (None = no system-time filter).
    No ``commencements`` argument in slice 1: events carry no recorded_at, so
    they are passed to the gate as ``()`` (see R-H1-EVENTS).
    """
    status, _date, _recorded = commencement_gate(
        target_id, operations, (), known_at=known_at
    )
    if status is CommencementStatus.CONFLICTING:
        return UncertaintyStatus.UNRESOLVED_AMENDMENT, ConflictStatus.CONFLICTING_SOURCES
    if status is not None and status in _BAD_COMMENCEMENT:
        return UncertaintyStatus.UNRESOLVED_AMENDMENT, ConflictStatus.NONE
    return None
```

It is placed in `temporal.py` (not `commencement.py`) on purpose: `commencement.py` owns the *gate* that replay and
the selector share; `temporal.py` owns the *selector decision*; `query.py` mirrors the selector decision. Replay never
imports the predicate, so the gate cannot drift toward the selector, and the predicate cannot drift away from the
gate.

**Why R-bad and not R-start.** A known late delay is knowledge, not uncertainty. In CASE B and CASE 4a the winner is
the predecessor overlay produced by the delay itself, recorded at T3 and correct as of T3; its text and interval are
fully determined. R-start would downgrade them (known gate date > winner start), replacing a false EXACT with a false
UNKNOWN and making EXACT unreachable for any target that ever received a known delay. R-bad preserves replay's own
distinction: replay blocks/marks only when the gate is CONDITIONAL/CONFLICTING/UNKNOWN
(`amendments.py:2104-2116`), never because a known date is "late".

**Instinct acceptance (4) reconciliation.** "Two delays before/after — the later downgrades" is true only when the
later delay is *conditional* (CASE 4b). Under R-start it would also fire for two known delays (4a) and for B, which
contradicts the criteria that known-delay queries stay EXACT (3) and that only the conditional channel is being
closed. Reinterpreted as 4b-only, every criterion holds; 4a is stated separately and stays EXACT.

Exact expected outcomes (**S** = `SYNTHETIC_NOT_REAL_EGYPTIAN_LAW`; all fixtures synthetic, replayed with
`recorded_at=T3`; T1/T2/T3 = 2024-01-01/02-01/03-01 UTC):

| Case | Ops (recorded → new_effective_date) | Query | version | uncertainty | conflict_status |
|---|---|---|---|---|---|
| 1 (Instinct 1) | `a1` T1; `d1` CONDITIONAL T3 | 2023-06-01 @T3 | `p1@a1` | **UNRESOLVED_AMENDMENT** | NONE |
| 2 (Instinct 2) | same versions, `operations=[a1]` | 2023-06-01 @T3 | `p1@a1` | EXACT | NONE |
| 3 (Instinct 3) | `a1` T2; `d1` KNOWN 2023-01-01 T1 | 2023-06-01 @T3 | `p1@a1` | EXACT | NONE |
| 4a | `a1` T2; `d-early` KNOWN 2023-01-01 T1; `d-late` KNOWN 2024-01-01 T3 | 2023-06-01 @T3 | `p1@d-late-predecessor` | **EXACT** | NONE |
| 4b (Instinct 4) | `a1` T2; `d-early` KNOWN 2023-01-01 T1; `d-late` CONDITIONAL T3 | 2023-06-01 @T3 | `p1@a1` | **UNRESOLVED_AMENDMENT** | NONE |
| B | `a1` T1; `d1` KNOWN 2023-01-01 T3 | 2022-06-01 @T3 | `p1@d1-predecessor` | **EXACT** | NONE |
| 5 (Instinct 5) | `a1` T1; `legacy` recorded_at=None | 2023-06-01 @T3 | `p1@legacy` | PARTIALLY_RECONSTRUCTED | NONE |

Load-bearing assertions beyond the enum: CASE 3 start `2023-01-01` and text `S delayed-new`; CASE 4a and CASE B text
`S original` (predecessor overlays); CASE 4b and CASE 1 text `S delayed-new` (the version is still the in-force text,
only the EXACT claim is refused). Version ids are as measured by research §5; if a fixture rebuild produces a
different overlay id, the text + interval assertions are the meaning and the id may be adjusted in the *new* test file
only.

### 4.3 Q3 — downgrade values, conflict status, precedence

- Gate CONDITIONAL or UNKNOWN_COMMENCEMENT → `(UncertaintyStatus.UNRESOLVED_AMENDMENT, ConflictStatus.NONE)`.
- Gate CONFLICTING → `(UNRESOLVED_AMENDMENT, CONFLICTING_SOURCES)`. This mirrors
  `amendments.py:2104-2116` exactly ("conditional/conflicting/unknown; text operation not applied", conflict status
  `CONFLICTING_SOURCES` iff the gate is conflicting).
- `PARTIALLY_RECONSTRUCTED` is **not** used here; it stays the F6/C2 reconstruction-gap value. `UNRESOLVED_AMENDMENT`
  is already in `UncertaintyStatus` (`domain.py:97`) and is new only as an *output value of the selector*.
- Precedence: apply only when `uncertainty == UncertaintyStatus.EXACT`, **after** the F6/legacy guard and after every
  evidence branch. H1 can only refuse an EXACT claim; it can never upgrade or overwrite an existing downgrade. A case
  that is both F6 and H1 reports PARTIALLY_RECONSTRUCTED (CASE 9).
- On the engine door, `reason` must be set to `UncertaintyStatus.UNRESOLVED_AMENDMENT.value` in the H1 branch only
  (F6 and all other branches keep `selection.reason` unchanged). Without it the API would emit an error whose message
  is the literal `"ok"`.

### 4.4 Q4 — doors, commencements, residuals

- **Direct door (`version_at`): yes.** Insert after the F6 block (`temporal.py:1186-1196`), before the final
  `return VersionSelection(...)` at `1198`:

```python
    if winner is not None and uncertainty == UncertaintyStatus.EXACT:
        _gate_uncertainty = commencement_uncertainty(
            _version_target_id(winner), operations, known_at=t
        )
        if _gate_uncertainty is not None:
            uncertainty, _gate_conflict = _gate_uncertainty
            if _gate_conflict is not ConflictStatus.NONE:
                conflict_status = _gate_conflict
```

  Also extend the `operations` docstring (`temporal.py:920-927`) with: operations should be the *effective*
  (post-correction) set; a commencement operation on the same target whose gate is conditional/conflicting/unknown
  at `transaction_time` refuses EXACT (`UNRESOLVED_AMENDMENT`). `t` is already `ensure_system_time`-normalized;
  `None` means no system-time filter and therefore all passed operations are considered.

- **Engine door (`query.py`): yes.** In `_from_selection`, after the evidence/F6 `elif` chain (ends `query.py:216`),
  before `return QueryResult(` (line 217):

```python
        if version is not None and uncertainty == UncertaintyStatus.EXACT:
            _gate_uncertainty = commencement_uncertainty(
                provision_id,
                self.operations,
                known_at=ensure_system_time(transaction_time) if transaction_time is not None else None,
            )
            if _gate_uncertainty is not None:
                uncertainty, _gate_conflict = _gate_uncertainty
                reason = UncertaintyStatus.UNRESOLVED_AMENDMENT.value
                if _gate_conflict is not ConflictStatus.NONE:
                    conflict_status = _gate_conflict
```

  `conflict_status` is initialized to `selection.conflict_status` and `reason` to `selection.reason` at the top of
  `_from_selection`; both are then passed to `QueryResult` (`conflict_status=conflict_status`, `reason=reason`).
  The `elif` chain itself is not restructured.

- **Commencements parameter: not in slice 1; declared residual STEP02-R-H1-EVENTS.** Reason stronger than cost:
  `CommencementEvent` (`domain.py:602`) carries no `recorded_at`, and `commencement_gate` applies `known_at` only
  to *operations* (`amendments.py:1267-1269`), never to events. A query-time `commencements=` parameter would
  therefore inject events recorded after the query's transaction time — exactly the leak this decision exists to
  prevent. The predicate therefore has no `commencements` parameter in slice 1 and passes `()` to the gate, so the
  leak is impossible by construction; the shared gate keeps its `commencements` parameter because replay needs it.
  Slice 2 adds the selector-side parameter only after a recording-time model for commencement events exists (new
  field or wrapper) — a separate decision.
  Residual false EXACT: a target whose only commencement input is a `CommencementEvent` remains EXACT in the selector.

- **Correction-resolved inputs: declared residual STEP02-R-H1-INPUTS.** Replay passes `effective_ops`
  (`amendments.py:1865-1870`); the selector passes the caller's list. The predicate is therefore documented to
  require the effective set. Passing a corrected-away commencement operation can only *add* uncertainty
  (fail-safe), never remove it; `temporal.py` cannot resolve corrections itself (that logic lives in `amendments`).

### 4.5 Q5 — the NO_VERSION / UNVERIFIED_VERSION distinction

**No new public enum in slice 1.** Reasons:

1. The distinction is already carried by the existing pair and is total: `version is None` ⇒ NO_VERSION;
   `version is not None and uncertainty != EXACT` ⇒ UNVERIFIED_VERSION. H1 changes the second member's value, not
   the discriminator.
2. The only thing that collapses is the convenience booleans `VersionSelection.is_exact` / `is_unknown`
   (`temporal.py:615-621`), which are lossy by design (both states yield `is_unknown == True`). A new field would
   duplicate derived state; storing it would be a second source of truth that can contradict the pair.
3. The enum is orthogonal to the bug and to the H1 slice; adding it changes the public contract under the same gate
   as the semantic fix, making review and revert harder.

Mandatory tests in the new file (this is what "serialize distinctly" is pinned to):

- `test_no_version_vs_unverified_version_pair_is_distinct` — (a) `provision_at([], "p1", date(2023, 1, 1))` →
  `version is None`, `MISSING_BASELINE_TEXT`; (b) CASE 1 direct door → `version is not None`,
  `UNRESOLVED_AMENDMENT`. Assert `is_exact` False and `is_unknown` True for **both** (the collapse is now documented
  behaviour), and `version is None` vs `is not None` (the discriminator).
- `test_uncertainty_values_serialize_distinctly` — for all seven `UncertaintyStatus` values,
  `json.dumps(value.value)` is pairwise distinct and no value is `true`/`1` (guards against a bool/float encoding).
- `test_no_version_and_unverified_serialize_distinctly` — `json.dumps({"version": v if ..., "uncertainty": ...})`
  differs between (a) and (b): `"version": null` vs `"version": "p1@a1"`.

**Deferred shape, if the owner later requires a single field (STEP03, not now):** `class VersionGap(str, Enum)` in
`domain.py` with `NO_VERSION = "NO_VERSION"`, `UNVERIFIED_VERSION = "UNVERIFIED_VERSION"`; exposed as a derived
read-only `@property version_gap -> VersionGap | None` on `VersionSelection` and `QueryResult` (`None` = verified),
never stored, never in replay/storage/OpenAPI schemas. It must not be added to `UncertaintyStatus` (one value would
then conflate existence with verification).

### 4.6 Q6 — scope and acceptance

Files and sizes (net):

| File | Change | Size |
|---|---|---|
| `src/temporal_engine/commencement.py` | **new** — docstring, imports from `domain`, `COMMENCEMENT_TYPES`, `CommencementStatus`, `legal_date_kind`, `commencement_gate` | ~120 lines |
| `src/temporal_engine/amendments.py` | delete four moved definitions (`156-161`, `169-180`, `1198-1211`, `1214-1279`); add commencement import block (+ alias comment) | −98 / +8 |
| `src/temporal_engine/temporal.py` | import `CommencementEvent` (domain) + `CommencementStatus, commencement_gate` (commencement); add `_BAD_COMMENCEMENT` + `commencement_uncertainty` (~24 lines); H1 block (~7); docstring (+4) | +37 / −0 |
| `src/temporal_engine/query.py` | extend line 24 import; `conflict_status`/`reason` locals; H1 branch (~9) | +12 / −1 |
| `tests/test_step02_h1_uncertainty.py` | **new** — 15 tests (12 acceptance below + 3 in §4.5), reusing `SYNTHETIC, T1, T2, T3, base, op, prov` from `test_task003b_temporal_integrity` (import only; that file is not edited) | ~240 lines |

Total ≈ **+75 net source lines**, no model field, no storage, no migration, no OpenAPI change.

Acceptance cases (each asserts both doors unless stated; CASE 1 also asserts the API-facing `reason` on the engine
door):

1. CASE 1 — `UNRESOLVED_AMENDMENT`, `NONE`, `p1@a1`, `is_exact` False, reason `UNRESOLVED_AMENDMENT`.
2. CASE 2 — `EXACT`, `NONE`, `p1@a1`.
3. CASE 3 — `EXACT`, delay applied (start `2023-01-01`, text `S delayed-new`).
4. CASE 4a — `EXACT`, text `S original`, start `2020-01-01`, end `2024-01-01`.
5. CASE 4b — `UNRESOLVED_AMENDMENT`, `NONE`, `p1@a1`.
6. CASE B — `EXACT`, text `S original` (known delay is not uncertainty).
7. CASE 5 — `PARTIALLY_RECONSTRUCTED` unchanged (Instinct 5).
8. CASE 6 (transaction time) — CASE 1 fixture queried `@T2` → `EXACT`: T3 knowledge does not leak backwards.
9. CASE 7 (conflicting gate) — `d1` with a `DateKnowledge.CONFLICTING` `new_effective_date`, `@T3` →
   `UNRESOLVED_AMENDMENT` + `CONFLICTING_SOURCES` (replay parity, `amendments.py:2104-2116`).
10. CASE 8 (unknown gate) — `d1` with `LegalDate.unknown()` → `UNRESOLVED_AMENDMENT` + `NONE`.
11. CASE 9 (F6 precedence) — CASE 5 ops plus a CONDITIONAL delay on the same target → `PARTIALLY_RECONSTRUCTED`
    (F6 wins; H1 cannot overwrite).
12. CASE 10 (isolation) — CONDITIONAL delay targeting `p2`, query `p1` → `EXACT`.

(12 acceptance methods; CASE 1 covers both doors in one method. §4.5 adds the 3 pair/serialization tests: 15 new
tests in the file, 439 → 454.)

Explicitly **out of scope** for slice 1:

- record-side field on `ProvisionVersion`, storage column, ALTER pattern, round-trip test (option (a));
- `commencements=` parameter and the events channel (residual R-H1-EVENTS);
- correction-resolved gate inputs / `apply_corrections` parity (residual R-H1-INPUTS);
- the dedicated `NO_VERSION` / `UNVERIFIED_VERSION` enum (Q5, deferred shape);
- conditional-from-origin beyond the late path, delay-at-base-start edge (`amendments.py:2278-2280`),
  correction-after-delay, R3 boundary;
- `compare_versions_at_dates` presentation (it maps any non-EXACT side to `PARTIALLY_RECONSTRUCTED` today; noted,
  not changed);
- any API/OpenAPI, auth, DB, or real-data work.

## 5. EXECUTION CONDITIONS (binding on Ember)

1. Implement §4.1–§4.4 exactly. Move the four definitions verbatim except the one `ensure_utc` substitution; no other
   behavioural edit in the moved code. In `_from_selection`, replace the constructor's
   `conflict_status=selection.conflict_status` and `reason=selection.reason` with the two locals described in §4.4.
2. `query.py` line-lock: extend the existing `from .temporal import ...` line 24 with `ensure_system_time` and
   `commencement_uncertainty`. **Do not add or delete any line above line 99** — `test_a12_6` asserts
   `len(exempted) == 1` and `"query.py:99"`, and editing that test is forbidden. Add no new selector call.
3. `temporal.py` imports: add `CommencementEvent` to the `from .domain import (...)` list and a new
   `from .commencement import CommencementStatus, commencement_gate` directly after it. `commencement.py` imports
   only from `.domain` (plus `__future__`). Define `_BAD_COMMENCEMENT` and `commencement_uncertainty` immediately
   after `_legacy_operation_precedes` (`temporal.py:660-683`), before `_version_transaction_key`.
4. Do not edit `tests/test_task003b_temporal_integrity.py` (it carries STEP01 changes). New tests go in the new file
   and may import its helpers; existing fixtures are used as-is.
5. No commit, push, PR, or merge. No gate, auth, DB, migration, storage, or API change. Synthetic data only.
6. If any existing test fails for a reason not listed in §7, stop and report the failing test and the exact diff —
   do not edit the test to fit the change.
7. Report the `git status --short` and `git diff --stat` for the slice, and state explicitly that STEP01 changes were
   left untouched.

## 6. RATIONALE (why this is the right minimum)

- The bug is a missing *channel*, not missing data: replay already computes `UNRESOLVED_AMENDMENT` for the pinned
  fixture. Option (c) supplies the channel from the caller's operations at query time and stores nothing, so the
  "stale/leaky stored uncertainty" risk is removed by construction rather than mitigated.
- `known_at=transaction_time` makes the fix transaction-time correct for free: at T2 the T3 delay is filtered out
  and the pre-T3 belief is preserved (CASE 6), which is the C1/C2 stance (`amendments.py:2355-2362`).
- Reusing the replay gate (one home) satisfies the expert constraint without a copy; `R-bad` keeps the selector's
  decision aligned with the only place replay refuses EXACT (`amendments.py:2104-2116`).
- `UNRESOLVED_AMENDMENT` is the value replay already produces for this state; emitting anything else would give two
  names to one legal situation and force callers to translate.
- Both doors are needed because the pinned false EXACT is reachable through `version_at` directly and through
  `TemporalQueryEngine.retrieve_provision_as_of`; the F6 slice established that a fix on one door only is a
  regression waiting to happen.
- No enum, no field, no storage: the smallest slice that changes the answer from EXACT to UNRESOLVED_AMENDMENT and
  remains reversible.

## 7. RISKS

- **R1 gate-input divergence.** Selector sees the caller's raw operations; replay sees `effective_ops`
  (post-correction) and `commem_events`. Direction is fail-safe (extra uncertainty) except a corrected-away
  commencement op, which can over-downgrade. Mitigation: documented contract (§4.4), residual R-H1-INPUTS, CASE 9/10.
- **R2 output-value novelty.** `version_at` never emitted `UNRESOLVED_AMENDMENT` before. Mitigation: it is an
  existing `UncertaintyStatus`; API maps any non-EXACT to `ApiError(code=value)`; comparison already collapses
  non-EXACT to `PARTIALLY_RECONSTRUCTED`; census over the selector call sites that pass `operations` (14 grep hits:
  9 legacy text-op F6 cases, 4 `operations=None` rejection cases, 1 empty-ops case) shows zero commencement
  operations; baseline re-run green (439). Ember must not "fix" any consumer that now shows the new value.
- **R3 transaction-time leak.** Required: `known_at` is always the query's `transaction_time` (or `None` = no
  filter). A final-state or write-time design would leak; (c) has no stored state. CASE 6 is the guard.
- **R4 over-downgrade.** R-bad fires only on bad status and is target-level/date-insensitive (replay's gate check
  also precedes its `as_of_legal` check, so this is parity). A conditional delay therefore downgrades queries that
  are legally before it could bite; fail-safe, documented, not narrowed in this slice.
- **R5 baseline.** No existing test edited; new tests only; `query.py:99` line-lock; the moved definitions are not
  imported by any test or other `src` module (verified).
- **R6 import cycle.** `commencement.py` imports `domain` only; proof commands in §8.1. If any of them shows
  `temporal_engine.temporal` or `temporal_engine.amendments` loaded by `commencement`, stop — the placement is wrong.
- **R7 events channel.** Declared residual (§4.4): a target whose commencement is only a `CommencementEvent` can
  still be a false EXACT. This is a known, named gap, not an accepted permanent state.
- **R8 reason string.** Engine door must set `reason` in the H1 branch; otherwise the API error message is `"ok"`.
  Covered by CASE 1.

## 8. VALIDATION (the lead runs this; Ember reports the raw output)

8.1 Cycle and identity proofs:

```
PYTHONPATH=temporal-engine/src python3 -c "import temporal_engine.commencement, sys; assert 'temporal_engine.temporal' not in sys.modules and 'temporal_engine.amendments' not in sys.modules; print('commencement: domain-only OK')"
PYTHONPATH=temporal-engine/src python3 -c "import temporal_engine.temporal, sys; assert 'temporal_engine.amendments' not in sys.modules; print('temporal: no amendments import OK')"
PYTHONPATH=temporal-engine/src python3 -c "import temporal_engine.amendments as a, temporal_engine.commencement as c; assert a._commencement_gate is c.commencement_gate and a._legal_date_kind is c.legal_date_kind and a.CommencementStatus is c.CommencementStatus; print('amendments aliases: single implementation OK')"
```

8.2 Targeted suite:

```
PYTHONPATH=temporal-engine/src python3 -m unittest discover -s temporal-engine/tests -p 'test_step02_h1_uncertainty.py' -v
→ Ran 15 tests ... OK
```

8.3 Full baseline:

```
PYTHONPATH=temporal-engine/src python3 -m unittest discover -s temporal-engine/tests
→ Ran 454 tests ... OK        # 439 baseline + 15 new; any other count is a failure to explain
```

8.4 Tree check: `git status --short` shows exactly the three modified source files (`query.py`, `temporal.py`,
`amendments.py`), the new `commencement.py`, the new test file, and this decision document. `git diff` shows the H1
hunks as additive; no pre-existing STEP01 hunk may be altered (the same files also carry STEP01, so the diff is
read per hunk, not by file).

## 9. HUMAN APPROVAL

None required for slice 1: synthetic only, no gate change, no real Egyptian data/rights, no production auth/DB, no
commit/push/PR/merge. `NOT_READY_BLOCKED` and `OWNER_DATA_AND_EVIDENCE_GATE` remain in force and unchanged.

Owner approval would be required before: the record-side field/storage/migration (option a), a `commencements=`
public parameter, a new public enum field, or any change to the uncertainty gates. If the owner rejects the
`UNRESOLVED_AMENDMENT` output value, the fallback is `PARTIALLY_RECONSTRUCTED` in the same two insertion points —
that is a one-line change in `commencement_uncertainty` and a new decision, not an implementation detail.
