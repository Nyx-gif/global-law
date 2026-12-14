PROJECT: Temporal Legal Intelligence Engine (global-law / temporal-engine)
AGENT: SubQ Savant (Research — design evidence, STEP03 / H1 slice 2)
STATUS: تم — evidence collected and measured; no code, test, or repo state changed
NEED: المدير يقرر مسار H1 slice 2 بعد هذا التقرير — لا حاجة لإجراء من المالك

# STEP03_H1S2_RESEARCH_REPORT.md

Read-only research step. No source, test, or other repository file was modified, and no commit was
made. The only file created is this one. All probes are synthetic scripts under `/tmp`
(`/tmp/h1s2_probe.py`, `/tmp/h1s2_probe2.py`, `/tmp/h1s2_probe3.py`, `/tmp/h1s2_probe4.py`,
`/tmp/h1s2_matrix.py`), importing the existing synthetic helpers from
`temporal-engine/tests/test_task003b_temporal_integrity.py` (import only); none is a repo
artifact.

Repo: `/media/shehab/DATA/Temporal/global-law`, branch `fix/task-003b-temporal-integrity`.
Baseline re-run by me before researching, with the uncommitted STEP01+STEP02 changes present:

```
PYTHONPATH=temporal-engine/src python3 -m unittest discover -s temporal-engine/tests
Ran 454 tests in 1.003s
OK
```

The working tree carries uncommitted changes I did not make and did not touch:
`temporal-engine/src/temporal_engine/amendments.py`, `query.py`, `temporal.py`,
`tests/test_task003b_temporal_integrity.py`, plus untracked `commencement.py` and
`tests/test_step02_h1_uncertainty.py`. This report was written beside them.

Inputs read: `TASK_003B/STEP02_DIRECTOR_DECISION.md` §4.4 and §5, `TASK_003B/STEP02_CLOSURE.md`,
`TASK_003B/STEP02_H1_RESEARCH_REPORT.md`, and the source files cited below.

---

## 0. Summary

1. **The brief's premise is half true.** `replay_amendments` does call `apply_corrections`
   (`amendments.py:1762`), but it then maps the resolution's effective operations **back to the
   original operations by id** (`1763-1767`). The merged/corrected operations are discarded. The
   `effective_ops` that replay passes to the commencement gate are the caller's original operations
   minus correction operations (and minus cycle members/duplicates), not the resolved set. Replay's
   correction handling is a set of append-only overlays after the legal chain (`2252-2808`), and its
   uncertainty comes from the original operations plus a handful of overlay branches.
2. **The false EXACT is real and reproduced** (D1, D3, D6, D9, D10, D14 in §3): a correction that
   makes a commencement operation conditional/conflicting, or re-types an operation into a
   commencement type, is invisible to the raw gate while replay is non-EXACT. In the measured
   matrix there is no case where the raw selector is non-EXACT while replay's provision is EXACT;
   the only case where raw is strictly harsher than replay is D11
   (`CONFLICTING_SOURCES` vs `UNRESOLVED_AMENDMENT`, both non-EXACT).
3. **Option (b) as specified is not safe.** Passing `apply_corrections(...).effective_operations`
   to the gate creates a **false EXACT** in D4/D5 (a correction that resolves a conditional delay
   to a known date) because replay stays UNRESOLVED on the original conditional operation. It also
   produces false downgrades at transaction times before the correction (D2), when the correction
   target produced no version (D15), and it weakens F6 (D12: PARTIALLY_RECONSTRUCTED → EXACT).
   It fixes D1/D6/D14 and not D3.
4. **The only measured option with zero false EXACT across the matrix is a narrow, target-scoped,
   known_at-filtered guard on corrections that touch a commencement operation**
   (D0–D15: every replay non-EXACT case stays non-EXACT; the single conservative cost is D15,
   where replay's *provision* is EXACT). A broad "any correction" guard is measurably wrong
   (D7 and D13 false-downgrade although replay is EXACT), which is Instinct's objection (أ) with
   literal values.
5. **Recommendation:** implement the narrow guard inside `commencement_uncertainty`
   (`temporal.py:695-716`) so both doors share it, with a `known_at` filter; defer the
   `apply_corrections` move to a separate pure-refactor slice. Reject (b) as specified. If exact
   parity with replay is required, the only honest path is extracting replay's correction-overlay
   uncertainty rules into a shared function (option d3), which is a larger design than this slice.

---

## 1. Map of `apply_corrections`

### 1.1 Location, boundaries, size

`apply_corrections` is `amendments.py:600-842` (243 lines). The public wrappers are
`resolve_corrections` (`845-846`) and `correct_operation` (`849-869`). The dataclasses it returns
are `Correction` (`235-250`) and `CorrectionResolution` (`253-260`); it constructs `Conflict`
(`220-233`).

### 1.2 Dependency closure (computed from the AST, not by eye)

Transitive local dependencies of `apply_corrections`:

```
Conflict  Correction  CorrectionResolution  REPLAY_EPOCH
_CORRECTION_FIELDS  _OPERATION_FIELD_NAMES
_correction_sort_key  _field_str  _merge_correction  _op_evidence
_operation_dedup_key  _operation_recorded_at
apply_corrections  effective_order_date  operation_sort_key
```

Non-local names reached through that closure: `dataclass`, `Mapping`, `Sequence`, `replace`,
`dataclasses`, `Enum`, `datetime`, and from the package `LegalDate`, `AmendmentOperation`,
`AmendmentOperationType`, `ConflictStatus`, `ExecutionStatus`, plus `ensure_system_time`,
`is_known`, `MIN_TRANSACTION_TIME` (currently in `temporal.py`).

Exact spans in the current tree:

| Symbol | Span | Lines | Role |
|---|---|---|---|
| `REPLAY_EPOCH` | 138 | 1 | deterministic epoch |
| `Conflict` | 220-233 | 14 | conflict record |
| `Correction` | 235-250 | 16 | correction record |
| `CorrectionResolution` | 253-260 | 8 | resolver result |
| `effective_order_date` | 362-372 | 11 | ordering date |
| `operation_sort_key` | 380-398 | 19 | total ordering |
| `_CORRECTION_FIELDS` | 424-435 | 12 | overridable fields |
| `_OPERATION_FIELD_NAMES` | 437 | 1 | field whitelist |
| `_field_str` | 441-448 | 8 | value rendering |
| `_correction_sort_key` | 451-456 | 6 | correction ordering |
| `_operation_recorded_at` | 459-463 | 5 | recorded time |
| `_operation_dedup_key` | 481-494 | 14 | duplicate id key |
| `_merge_correction` | 532-597 | 66 | merge engine |
| `apply_corrections` | 600-842 | 243 | resolver |
| `resolve_corrections` | 845-846 | 2 | alias |
| `correct_operation` | 849-869 | 21 | single correction |
| `_op_evidence` | 881-887 | 7 | evidence ids |
| **Total** | | **454** | |

`_operation_known_at` (`466-478`) is **not** in the closure; it is replay-only and stays.

### 1.3 External importers

- `src/`: only `amendments.py` itself uses the resolver (`1762`), plus its `__all__` entries
  (`110, 122-124`). No other module imports it.
- `tests/`: `tests/test_final_closure_regressions.py:14-19` imports `Conflict` and
  `_merge_correction` **directly from `temporal_engine.amendments`**. No test imports
  `apply_corrections`, `resolve_corrections`, `correct_operation`, or `CorrectionResolution`
  directly, and no test passes a `CORRECT_PREVIOUS_AMENDMENT` operation to a selector
  (`provision_at`, `version_at`, `TemporalQueryEngine`); corrections are passed only to
  `replay_amendments`/`correct_operation`/`_merge_correction`.
- `amendments.__all__` exposes `Correction`, `CorrectionResolution`, `REPLAY_EPOCH`,
  `apply_corrections`, `resolve_corrections`, `correct_operation`, `operation_sort_key`,
  `effective_order_date`; `Conflict` is also in `__all__`.

### 1.4 Cycle analysis for a new `corrections.py`

There is **no cycle** if the new module imports `domain` only and sits below `temporal`:

```
domain ← corrections ← temporal ← amendments
domain ← commencement ← temporal
query → temporal
```

There **is** a cycle if `corrections.py` imports `temporal` for `ensure_system_time`, `is_known`,
or `MIN_TRANSACTION_TIME`: `temporal` would then have to import `corrections` for the selector,
which is impossible. In that variant the selector fix could live only in `query.py` (engine door),
leaving `version_at` raw and the doors divergent.

To be domain-only, the move needs:

- `ensure_system_time(recorded_at)` → `ensure_utc` (`domain.py:196`) in `_operation_recorded_at`.
  Behaviour-identical for reachable inputs because `AmendmentOperation.__post_init__` already
  normalizes `recorded_at` to UTC (the same deviation STEP02 documented for `commencement.py`);
  exception type differs only for malformed input (`NaiveDatetimeError` vs `ValueError`).
- `is_known` (`temporal.py:342`) and `MIN_TRANSACTION_TIME` (`temporal.py:171`) moved to `domain`
  (and re-exported from `temporal`), or duplicated locally. Moving them is ~12 lines; duplicating
  them is the kind of semantic copy Instinct's criterion rejects.
- `operation_sort_key`/`effective_order_date`/`_op_evidence` become `corrections` names that
  `amendments` imports with aliases; `_merge_correction` must stay importable as
  `amendments._merge_correction` for the existing test.

### 1.5 Compatibility notes

Moving the dataclasses changes `Correction.__module__` / `Conflict.__module__` to
`temporal_engine.corrections`, so `repr` and pickle payloads change even though attribute access
through `amendments` keeps working. No in-repo storage path pickles or stores these objects
(`storage.py` has no correction table), but it is an externally observable change worth stating.
The `__all__` re-exports keep `amendments.Correction is corrections.Correction` and the test
import working.

---

## 2. Transaction-time semantics (the decisive question)

### 2.1 What replay actually does

In order, with the current line numbers:

1. `as_of_t` is the explicit `as_of_transaction`; `recorded_sys` is `recorded_at` or
   `transaction_time`, falling back to `as_of_t` only when neither is explicit (`1616-1628`).
2. `all_input_ops` = operations + repeal-derived operations (`1740-1745`).
3. `apply_corrections(all_input_ops)` is called on **all** operations, unfiltered (`1762`).
4. `effective_ops` maps the resolution's ids back to originals (`1763-1767`); correction
   operations are excluded; merged fields are discarded.
5. `corrections_by_target` (provenance only, `applied_correction_ids`) filters each correction by
   `_operation_known_at(corr_op, recorded_sys if _recorded_sys_explicit else None) > as_of_t`
   (`1772-1783`). With no explicit recorded time the fallback is `None`, so a correction with no
   `recorded_at` is dropped at any cutoff.
6. The gate `_gate_for` is called per operation with `known_at` = that operation's own recorded
   time (fallback only when explicit), over `effective_ops` = originals (`1834-1841`).
7. The apply loop processes each original operation. An operation recorded after `as_of_t`
   becomes `PENDING` and marks the target `UNKNOWN_EFFECTIVE_DATE` (`1954-1965`); it is not
   silently ignored.
8. Delay overlays filter by the delay's known time (`2141-2143`) and by the overlay recorded time
   (`2208-2210`).
9. Correction overlays are appended only when the correction is known at `as_of_t`; otherwise
   the application is `PENDING` and nothing changes (`2354-2364`). Cycle/duplicate correction
   checks run **before** this cutoff (`2327-2352`), so those can bump uncertainty even at an
   earlier transaction time.

So the answer to "before or after": **neither for the effective set** — corrections are resolved
globally, but only their ids survive; the time filter is applied later and only to provenance and
overlays.

### 2.2 Correction recorded after `as_of_transaction`

Measured at T2 for a correction recorded T3 (`recorded_at=T3`, `as_of_transaction=T2`):

| Variant | Versions produced | Replay provision uncertainty | Raw selector @T2 | Resolved selector @T2 |
|---|---|---|---|---|
| D2: known delay, correction turns it CONDITIONAL | unchanged (pre-correction chain) | EXACT | EXACT | UNRESOLVED_AMENDMENT |
| D5: conditional delay, correction turns it KNOWN | unchanged (`p1@a1`; the delay applies no text) | UNRESOLVED_AMENDMENT | UNRESOLVED_AMENDMENT | EXACT |

(i) **Correction adds a delay:** before the correction's recorded time it has no effect at all on
versions or uncertainty (D2, replay EXACT). (ii) **Correction removes/neutralizes a delay:** also
no effect; uncertainty stays dominated by the *original* operation, which replay still processes
(D5, replay UNRESOLVED even though the resolved view would be EXACT). At/after T3 the correction
overlay runs, but for commencement targets it ends in "unsupported" or "target version not
produced" branches (§3).

### 2.3 Consequence for the selector interface

A resolution-based selector **must** take `known_at` and filter corrections before merging;
otherwise D2/D5 become false downgrades/upgrades at earlier transaction times. Even with that
filter it cannot match replay literally (D4/D5 false EXACT; D3 false EXACT), because replay's
uncertainty is not a function of the merged effective set. A literal match needs the original
operations *and* replay's overlay-bump rules, not `apply_corrections` alone. Corrections with
`recorded_at is None` add a residual: replay treats them as known at `recorded_sys` when that is
explicit, while the selector has only `transaction_time` and cannot distinguish the two.

---

## 3. Defect reproduction (measured, two doors)

Fixture: `base()`/`prov()` from `test_task003b_temporal_integrity.py`, text operation `a1`
recorded T1 effective 2022-01-01, delays `d1`/`d2` effective 2022-01-01, correction `c1`/`c2`,
query legal date 2023-06-01, replay `recorded_at=T3`, transaction time T3 unless stated. Values
are the literal `UncertaintyStatus` / `ConflictStatus` values printed by `/tmp/h1s2_matrix.py`.
"resolved" = selector called with `apply_corrections(ops).effective_operations`.

| Case | Shape | Replay (provision) | Direct raw | Engine raw | Resolved |
|---|---|---|---|---|---|
| D0 | control: known delay | EXACT | EXACT | EXACT | EXACT |
| D1 | known delay → correction CONDITIONAL (version produced) | UNRESOLVED_AMENDMENT | EXACT | EXACT | UNRESOLVED_AMENDMENT |
| D2 | D1 at T2 (correction not yet known) | EXACT | EXACT | EXACT | UNRESOLVED_AMENDMENT |
| D3 | known delay → correction re-types to REPLACE_TEXT | UNRESOLVED_AMENDMENT | EXACT | EXACT | EXACT |
| D4 | conditional delay → correction KNOWN | UNRESOLVED_AMENDMENT | UNRESOLVED_AMENDMENT | UNRESOLVED_AMENDMENT | EXACT |
| D5 | D4 at T2 | UNRESOLVED_AMENDMENT | UNRESOLVED_AMENDMENT | UNRESOLVED_AMENDMENT | EXACT |
| D6 | known delay → correction CONFLICTING | UNRESOLVED_AMENDMENT | EXACT | EXACT | UNRESOLVED_AMENDMENT |
| D7 | correction on p2 delay; query p1 | EXACT | EXACT | EXACT | EXACT |
| D8 | correction `recorded_at=None`, query T3 | UNRESOLVED_AMENDMENT | PARTIALLY_RECONSTRUCTED | PARTIALLY_RECONSTRUCTED | UNRESOLVED_AMENDMENT |
| D9 | correction chain c1 COND, c2 KNOWN | UNRESOLVED_AMENDMENT | EXACT | EXACT | UNRESOLVED_AMENDMENT |
| D10 | contradictory corrections on d1 | UNRESOLVED_AMENDMENT | EXACT | EXACT | UNRESOLVED_AMENDMENT |
| D11 | correction chain over two delays | UNRESOLVED_AMENDMENT | CONFLICTING_SOURCES | CONFLICTING_SOURCES | CONFLICTING_SOURCES |
| D12 | legacy op re-targeted by correction | UNRESOLVED_AMENDMENT | PARTIALLY_RECONSTRUCTED | PARTIALLY_RECONSTRUCTED | EXACT |
| D13 | unrelated text correction | EXACT | EXACT | EXACT | EXACT |
| D14 | text op → correction re-types to DELAY + CONDITIONAL | UNRESOLVED_AMENDMENT | EXACT | EXACT | UNRESOLVED_AMENDMENT |
| D15 | known delay (no version produced) → correction CONDITIONAL | EXACT | EXACT | EXACT | UNRESOLVED_AMENDMENT |

### 3.1 The brief's case (أ)

"Original known delay, then a correction turns it conditional": **reproduced exactly as D1**.
Replay's target provision is `UNRESOLVED_AMENDMENT` (the correction reaches the overlay loop and
hits the unsupported-type branch, `2461-2482`); the selector today returns `EXACT` on both doors
(raw gate sees only the original known delay). Literal values: replay `UNRESOLVED_AMENDMENT`,
direct `EXACT/NONE`, engine `EXACT/NONE`, resolved `UNRESOLVED_AMENDMENT/NONE`.

Nuance: if the delay never produced a version (D15), replay's *provision* stays `EXACT` while the
`ReplayResult` aggregate is `UNRESOLVED_AMENDMENT` because the correction application is
unresolved (`2935-2943`). The differential oracle must therefore be
`ReplayedProvision.uncertainty` for the target, as the brief says, never the aggregate.

### 3.2 The brief's case (ب)

"Original conditional delay, then a correction removes it or makes it known": **the stated
replay value does not reproduce**. Replay is `UNRESOLVED_AMENDMENT`, not `EXACT` (D4/D5), because
the original conditional delay is still processed and `_apply_operation` bumps the state
(`3394-3408`). The selector raw is also `UNRESOLVED_AMENDMENT`; the *resolved* selector is
`EXACT`, i.e. option (b) would introduce a false EXACT here, not remove one. In the measured
matrix the only case where replay's provision is EXACT while the resolved selector is not is D15
(false downgrade); the single-text variants of D9/D10 in `/tmp/h1s2_probe.py` (S8/S9) show the
same direction when no delay overlay version is produced.

### 3.3 Correction semantics measured along the way

- A correction's `new_effective_date` attribute is merged into the target's `effective_date`, not
  its `new_effective_date` (`_merge_correction`, `552-553`); the gate reads `new_effective_date`
  (`commencement.py:124`). The attribute-route probe variants (S2/S4 in `/tmp/h1s2_probe.py`)
  confirm the gate does not see that change, while the payload `field`/`value` route (D2/D4) does
  change `new_effective_date`.
- Corrections to a delay can be silently dropped: if no version `p1@<delay-op>` exists, replay
  records an UNRESOLVED application but bumps no state (D15), and the provision stays EXACT.
- Several correction failure branches return UNRESOLVED applications **without** `_bump`
  (`2490-2500`, `2579-2588`, `2615-2624`), so replay's uncertainty is not "the correction failed";
  it is a specific subset of failures. This is why a resolver-level fix cannot mirror it.
- `ReplayResult.uncertainty` can be non-EXACT for a different provision (D7: p1 EXACT, aggregate
  UNRESOLVED because the p2 correction application is unresolved).

---

## 4. Options, costed

Legend: "EXACT parity" = for every case, selector EXACT iff replay provision EXACT. Option (a)'s
"broad guard" and the "narrow guard" were simulated in `/tmp/h1s2_matrix.py` (not repo code).

### 4.1 Summary table

| Option | Files / size | Compatibility | Remaining divergence (measured) |
|---|---|---|---|
| **S** status quo (raw) | 0 | none | false EXACT: D1, D3, D6, D9, D10, D14; D15's correction is invisible (replay provision EXACT anyway) |
| **(a) broad guard** | `temporal.py` +~10; tests ~150 | none | false downgrade D7, D13 (replay EXACT) |
| **(b) move + resolved gate** | `corrections.py` new ~490; `amendments.py` −454/+~18; `domain.py` +~12 (or duplicates); `temporal.py` +~12 (known_at filter + call); tests ~200 | module path of `Correction`/`Conflict`; `_merge_correction` via alias | false EXACT: D3, D4, D5; false downgrade: D2, D15; F6 regression D12 (PARTIALLY → EXACT) |
| **(b2) move into `commencement.py`** | same 454 moved, no new module | same | same as (b) |
| **(c) ValueError** | `temporal.py` +3; tests | breaks every caller passing full operation history; no selector test passes corrections today, so the 454 stay green, but the engine becomes unusable with a project's history | no false EXACT inside the gate, but no answer either; leaves the engine unable to query corrected histories |
| **(d1) narrow guard** | `temporal.py` +~30-40; tests ~200 | none | conservative: D15 (replay provision EXACT); no false EXACT in D0–D15 |
| **(d2) move + compare original vs merged** | (b) + (d1) ≈ +70 net source on top of 454 moved | same as (b) | same as (d1), plus the (b) F6 placement constraint |
| **(d3) extract replay's correction-uncertainty rules** | new shared function taking versions + operations; design not yet sized (the overlay loop is ~550 lines) | none if aliased | only path that could reach exact parity; needs its own research/decision |

### 4.2 Option details

**(a) Broad guard.** If any correction is known at `known_at`, refuse EXACT. Measured: D7
(correction on p2, query p1) and D13 (text correction) would downgrade although replay is EXACT.
This is Instinct's objection (أ) with literal values.

**(b) Move `apply_corrections` to a shared domain-only module and call it in the selector before
the gate.** The move itself is 454 lines plus the dependencies in §1.4. It needs a `known_at`
parameter (or a pre-filter) or it downgrades at T2 (D2). Even with that, it produces false EXACT
in D4/D5 (the original conditional op still bumps replay while the merged view is known) and D3
(the merged op is no longer a commencement op, so no gate signal, while replay bumps for the
unsupported payload change). It does fix D1/D6/D14. If placed at `version_at` entry rather than
inside `commencement_uncertainty`, it changes F6's input and loses D12's PARTIALLY verdict.
`CommencementEvent` is untouched by this option.

**(b2) Move into `commencement.py`.** Same code and semantics as (b), one fewer module, but mixes
the commencement gate (~131 lines) with correction resolution (~490) under one name.

**(c) ValueError when corrections are present.** Cheap and loud, but it forbids the documented
use of the selector with a project's operation history; the alternative is silently ignoring
corrections, which is the current defect. It also cannot be the engine's answer for a real query
over corrected records.

**(d1) Narrow guard.** Inside `commencement_uncertainty`, before calling the gate:

```
for c in operations where c is a correction known at known_at:
    t = operation c.corrects_operation_id (must exist)
    merged_target = c.payload.get("target_id", t.target_id)
    if merged_target != target_id: continue
    if t.operation_type in COMMENCEMENT_TYPES
       or c.payload.get("operation_type") in COMMENCEMENT_TYPES
       or c.payload.get("field") in {"new_effective_date", "effective_date", "operation_type"}
       or c.new_effective_date is not None:
        return UNRESOLVED_AMENDMENT (CONFLICTING_SOURCES if the merged date is conflicting)
```

Measured EXACT parity in D0–D15 (table §3). Cost: it is a guard on divergence, not duplication
removal, exactly the thing Instinct prefers not to do; and it over-downgrades D15. It also cannot
see corrections the caller omits, like the gate itself (CASE 2 in `test_step02_h1_uncertainty.py`).

**(d2) Move + compare original and merged.** Resolve corrections (with `known_at`) and refuse
EXACT when the original or merged operation is a commencement op and the gate-relevant fields
(`operation_type`, `new_effective_date`, `target_id`) differ. This uses the real merge semantics
instead of a hand-written field list, at the cost of (b). It has the same measured EXACT parity
and the same D15 over-downgrade as (d1). It must be called inside `commencement_uncertainty`, not
at `version_at` entry, to keep F6 on raw operations: the engine door calls
`provision_at(self.versions, ...)` without operations (`query.py:99`), so its F6/H1 live in
`_from_selection` (`query.py:211-229`), while the direct door's live in `version_at`
(`temporal.py:1226-1242`). Resolving at `version_at` entry would change only the direct door's F6
and make the two doors disagree.

**(d3) Extract replay's correction-uncertainty rules.** The only option that can match replay
literally: a shared function that, given versions and operations, reproduces the bump decisions
of `2252-2808` (unsupported type, unsupported payload keys, missing target version, downstream
original, contradictory corrections, cycle, causal order, and the branches that deliberately do
not bump). This is the long-term parity path; it is not a slice-2-sized change.

---

## 5. Differential test design (acceptance criterion)

### 5.1 Harness

New file `temporal-engine/tests/test_step03_h1s2_correction_parity.py`, importing the synthetic
helpers from `test_task003b_temporal_integrity.py` (import only, never editing it). For each case
`(operations, transaction_time, query_target, legal_date)`:

```
replay = replay_amendments(base_versions=[base()], operations=operations,
                           provisions=prov(), recorded_at=T3,
                           as_of_transaction=transaction_time)
expected = replay.provision(query_target).uncertainty          # never replay.uncertainty
direct = provision_at(replay.versions, query_target, legal_date,
                      transaction_time=transaction_time, operations=operations)
engine = TemporalQueryEngine(versions=replay.versions, operations=operations)\
             .retrieve_provision_as_of(query_target, legal_date, transaction_time)
```

Assertions:

1. **Door parity (hard):** `direct.uncertainty == engine.uncertainty` for every case. Measured
   true in D0–D15.
2. **No false EXACT (hard):** if `expected != EXACT` then `direct.uncertainty != EXACT` and
   `engine.uncertainty != EXACT`. This is the safety invariant; it passes for (d1)/(d2),
   fails for the status quo (D1, D3, D6, D9, D10, D14) and for (b) (D3, D4, D5).
3. **Pinned values (hard):** every case asserts its exact measured value from §3, so a change in
   either direction is visible.
4. **Conservative-exception register (hard):** the set of cases where `expected == EXACT` but the
   selector is not EXACT must equal the registered set exactly. Under (d1) the register is
   `{D15}`; under the status quo it is empty; under (b) it is `{D2, D15}`. A new divergence fails.
5. **Transaction-time cases:** D2 and D5 at T2 must produce the T2 verdicts measured above
   (EXACT and UNRESOLVED_AMENDMENT respectively); D1/D4 at T3 must not be more certain than
   replay.

### 5.2 Why exact-value equality (Instinct's literal wording) is not enforceable as-is

The selector legitimately differs from replay *by design* in pre-existing ways unrelated to
corrections: F6 makes a legacy operation `PARTIALLY_RECONSTRUCTED` while replay is EXACT (probe
E1: legacy text op, no correction), and the selector can report `CONFLICTING_SOURCES` where
replay's provision is `UNRESOLVED_AMENDMENT` (D11). A test asserting full enum equality would fail on the current tree
before any correction case. The enforceable form is `EXACT`-parity (assertions 1–4) plus a
register; if the director wants full equality, it must be scoped to the H1 channel or come after a
decision to align F6/conflict reporting, which is outside this slice.

---

## 6. Final matrix and recommendation

| Criterion | S raw | (a) broad | (b) resolved | (c) ValueError | (d1) narrow |
|---|---|---|---|---|---|
| Fixes D1/D6/D14 false EXACT | no | yes | yes | n/a | yes |
| Fixes D3 false EXACT | no | yes | **no** | n/a | yes |
| No false EXACT in D0–D15 | **no** | yes | **no** (D4/D5) | n/a | **yes** |
| No false downgrade vs replay | yes | **no** (D7/D13) | **no** (D2/D15) | n/a | D15 only |
| Keeps F6 (D12) | yes | yes | **no** | yes | yes |
| Honours `known_at` | n/a | yes | needs new param | n/a | yes |
| Duplication removed | no | no | yes | no | no |
| Source churn | 0 | ~10 | ~950 | ~3 | ~35 |

**Recommendation:** (d1) for this slice. It is the only measured option with no false EXACT, it
needs no module move, it preserves F6, and it can be placed inside `commencement_uncertainty` so
both doors share one decision. Its documented cost is the D15 conservative downgrade; the register
in §5 makes that visible rather than silent. If the director wants the shared-resolver direction,
sequence it as a separate pure-refactor slice (move 454 lines, 454 tests green, no behaviour
change) and only then add the original-vs-merged comparison (d2); mixing the move with the
semantic change would make the diff unreviewable, which is Instinct's own slice-separation
argument.

**Rejected alternative:** (b) as specified. It does not remove the divergence it aims at (D3),
it introduces a false EXACT where the current selector is safe (D4/D5), it needs a new
`known_at` parameter to avoid pre-correction downgrades (D2), and it weakens F6 (D12), all at ~950
lines of churn.

**Events slice (out of scope, per Instinct's condition 3):** `recorded_at` on
`CommencementEvent` is explicitly not part of this slice. For later planning only: the model is
`domain.py:602-609` (no recorded time field), the gate ignores `known_at` for events entirely
(`commencement.py:107-109`), the storage schema has a `commencement_events` table
(`storage.py:225`), and `commencement_uncertainty` currently passes `()` for events
(`temporal.py:709-711`). The cost glimpse is: one model field, one storage column/round-trip, the
construction path that populates events, a `commencements=` selector parameter, and a gate edit to
filter events by known time; that is a separate decision, not costed here.

---

## Verification limits

- All probes are synthetic (`SYNTHETIC_NOT_REAL_EGYPTIAN_LAW`) and live in `/tmp`; no real data
  was used.
- The full suite was re-run once: 454 tests, OK, with the uncommitted STEP01+STEP02 changes.
- The narrow-guard and broad-guard rows are simulations in `/tmp/h1s2_matrix.py`, not repository
  code; the exact predicate wording is a design proposal, not an implemented check.
- The exact-parity question beyond the 16 measured cases is open: the matrix is representative of
  the correction shapes the resolver supports, but not exhaustive over multi-provision chains or
  every malformed-input branch.
