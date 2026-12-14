PROJECT: Temporal Legal Intelligence Engine (global-law / temporal-engine)
AGENT: DeepSeek V4.1 Flash (Executive Director, STEP03 / H1 slice 2)
STATUS: تم — STEP03-D4 issued; decision only, no source/test/commit change
NEED: Ember executes §6–§7 exactly; the lead re-runs §7. No owner action; NOT_READY_BLOCKED and OWNER_DATA_AND_EVIDENCE_GATE unchanged.

# STEP03_DIRECTOR_DECISION.md

Read-only decision step. No source, test, or other repository file was modified, and no commit was made. The only
file created is this one.

Repo: `/media/shehab/DATA/Temporal/global-law`, branch `fix/task-003b-temporal-integrity`. Baseline re-run by me
before deciding: `PYTHONPATH=temporal-engine/src python3 -m unittest discover -s temporal-engine/tests` →
`Ran 454 tests in 1.007s` / `OK`. The tree carries the uncommitted STEP01+STEP02 changes (`amendments.py`, `query.py`,
`temporal.py`, `tests/test_task003b_temporal_integrity.py`, plus untracked `commencement.py` and
`tests/test_step02_h1_uncertainty.py`); they are inputs and are not to be disturbed semantically.

Evidence base: `TASK_003B/STEP03_H1S2_RESEARCH_REPORT.md` (measured D0–D15) plus this package. I additionally verified
only the four interface points the predicate must use — `commencement_uncertainty` (`temporal.py:695-716`), its two
call sites (`temporal.py:1235-1242`, `query.py:219-229`), the operation fields (`domain.py:549-561`), and the merge
routes (`amendments.py:566-587`) — so §6 is implementable as written. No defect investigation was restarted.

## 1. DECISION ID

STEP03-D4 — H1 slice 2: a raw-input, target-scoped correction guard for the commencement uncertainty channel.

## 2. STATUS

**Approved — option (d1).** The lead's recommendation is accepted on Q1–Q6, with five sharpening corrections to the
researcher's §4.2 pseudocode. None of them changes any pinned D0–D15 value in §4.3; each closes an unmeasured hole
conservatively (it can only refuse EXACT, never grant it).

1. **Placement is gate-first, guard-last inside `commencement_uncertainty`, not "before calling the gate."** The
   research pseudocode would run before `commencement_gate`; that would replace D11's measured
   `CONFLICTING_SOURCES` with `UNRESOLVED_AMENDMENT/NONE` unless the guard re-implemented conflict detection. The
   guard therefore runs only when the existing gate returns `None` (i.e. when the gate would otherwise allow EXACT).
2. **Target scope includes both the correction's effective target and the corrected operation's current target.**
   `merged_target != target_id → skip` alone leaves a false-EXACT hole when a correction moves a commencement
   target out of the queried provision. `target_id in {t.target_id, merged_target}` is conservative and changes no
   D0–D15 value.
3. **The merge engine's field routes are mirrored, not a hand-picked subset:** `corrected_field` is accepted as an
   alias of `field`, and `field: "target_id"` + `value` changes the effective target exactly as
   `_merge_correction` does. These are mechanical equivalences, not new semantics.
4. **The guard never manufactures `CONFLICTING_SOURCES`.** It returns
   `(UNRESOLVED_AMENDMENT, ConflictStatus.NONE)` on every match. Conflicts remain the gate's job (D11); without
   running the resolver the guard cannot distinguish a genuine conflict from a correction replay treats as merely
   unresolved, and manufacturing it would duplicate the merge semantics this slice avoids.
5. **`recorded_at is None` corrections are treated as known at `known_at`.** This is the selector's only available
   fallback and matches D8's measured replay (`recorded_at=T3` explicit). The residual — replay can skip such a
   correction when its own recorded time was not explicit, while the selector applies it — is conservative, visible
   only as a possible extra downgrade, never as a false EXACT.

Nothing in this decision weakens F6, evidence-before-legacy, the F6→H1 precedence, the two doors, or
`query.py:99`'s line-lock.

## 3. DECISION (Q1–Q6 in one line each)

- **Q1 — (d1), narrow raw-input guard now.** Reject (b) as specified on the measured D3/D4/D5/D12 counterexamples and
  on ~950 lines of mixed refactor+semantics churn; reject (a) on D7/D13, (c) as unusable, (d2)/(d3) as later slices.
- **Q2 — Target-scoped, `known_at`-filtered guard inside `commencement_uncertainty` after the gate.** Match when the
  corrected operation is a commencement type, or the correction re-types it into one / changes
  `new_effective_date`/`effective_date`/`operation_type`, or carries `new_effective_date`; return
  `UNRESOLVED_AMENDMENT/NONE`.
- **Q3 — All 16 cases D0–D15, both doors pinned.** Hard invariants: door parity, no false EXACT, exact pinned values,
  conservative register exactly `{D15}`, oracle = `ReplayedProvision.uncertainty` (never the aggregate); literal
  enum equality rejected in favour of EXACT-parity + register.
- **Q4 — F6 stays on raw operations; resolution happens nowhere in this slice.** The engine door already calls
  `commencement_uncertainty(self.operations, known_at=...)` at `query.py:220-224`; `query.py:99` and the direct
  `provision_at` call are untouched, so no new selector call above line 99 is needed.
- **Q5 — `temporal.py` +~40 net, one new test file (19 tests), no move.** Events, `apply_corrections` move, d2, d3,
  conflict/F6 alignment, record-side storage and real data are out of scope; residuals are listed in §4.5.
- **Q6 — Zero `query.py` changes.** `query.py:24` and `query.py:99` stay byte-identical, `test_a12_6` stays green;
  validation is `454 → 473` tests, all green.

## 4. RATIONALE

### 4.1 Q1 — option and the Instinct reconciliation

Measured against D0–D15 (research §3, §4.1, §6):

| Option | Measured outcome | Ruling |
|---|---|---|
| **S** status quo (raw) | False EXACT in D1, D3, D6, D9, D10, D14 | Rejected — this is the defect slice 2 exists for |
| **(a)** broad "any correction" guard | Fixes those, but false downgrade D7, D13 although replay is EXACT | Rejected — Instinct's objection (أ), confirmed by measurement |
| **(b)** move + resolved gate | False EXACT D3, D4, D5; false downgrade D2, D15; F6 regression D12 (`PARTIALLY` → `EXACT`); needs a new `known_at` parameter or it downgrades at T2; ~950 lines; changes `Correction`/`Conflict.__module__` | **Rejected as specified**; the move is booked separately, not this slice |
| **(b2)** move into `commencement.py` | Same semantics as (b), same measured failures | Rejected for the same reasons |
| **(c)** `ValueError` on corrections | No false EXACT inside the gate, but no answer; forbids the documented selector use over a project's history | Rejected |
| **(d1)** narrow guard | Zero false EXACT in D0–D15; only D15 conservative; ~40 source lines; preserves F6; both doors share it | **Selected** |
| **(d2)** move + compare original vs merged | Same measured behaviour as (d1) plus the full 454-line move and the F6 placement risk | Deferred behind the pure-refactor slice |
| **(d3)** extract replay's overlay rules | The only path to literal parity; ~550-line overlay loop, unsized | Deferred to its own research/decision |

Why (d1) over (b) is evidence, not taste: (b) does **not** fix D3 (the merged operation is no longer a commencement
operation, so the gate goes quiet while replay still bumps), it **introduces** a false EXACT exactly where the
current selector is safe (D4/D5: the original conditional operation still dominates replay even after the merged
view is known), it needs a transaction filter it does not currently have (D2), and it loses D12's
`PARTIALLY_RECONSTRUCTED` because resolving at `version_at` entry changes F6's input. That is a regression against
the safety invariant, at ~950 lines, for a duplication benefit.

**Instinct's remove-duplication principle** is honoured in two ways and consciously overridden in one. Honoured:
the resolver move remains the destination, and the decision names it as the next pure-refactor slice with a hard
no-behaviour-change condition (454 green, no test meaning edited) before (d2) may replace this guard; and no
semantic change is mixed into a 454-line move, which is Instinct's own slice-separation argument. Overridden: the
preference for (b) **now** loses to the measured safety invariant, because (b) as specified is strictly worse on
the defect it targets (D3) and creates new false certainty (D4/D5). The duplication is booked as declared technical
debt, not silently accepted.

The same reasoning rejects the lead's (d2) alternative for this slice: one-implementation purity is not worth
~950 lines of churn plus the F6 placement risk when the guard achieves the measured safety property in ~40 lines.
The move gets its own reviewable diff later.

### 4.2 Q2 — predicate, known-at rule, placement

The exact implementation is §6.1; this section states the rule and its precedence.

- **Input.** The guard reads only `operations` (raw, as passed), the existing `target_id`, and the existing
  `known_at`. It does not call `apply_corrections`, does not merge fields, does not mutate operations, and adds no
  public parameter or return type. `known_at` is already supplied by both call sites
  (`temporal.py:1237`: `t`; `query.py:223`: `ensure_system_time(transaction_time)`), so the public interface of
  `commencement_uncertainty` is unchanged.
- **Known-at rule.** A correction is in play iff `known_at is None` (no transaction filter), or
  `c.recorded_at is None` (selector fallback: treat as known at the cutoff), or
  `ensure_system_time(c.recorded_at) <= known_at`. Equality is known, matching replay's exclusion test
  (`_operation_known_at(...) > as_of_t`). At T2, a correction recorded T3 is filtered — D2/D5 stay as measured.
- **Target scoping.** Resolve `t = by_id[c.corrects_operation_id]`. If the target operation is not supplied, skip
  (same blindness as the gate; declared residual). Effective target is `payload["target_id"]`, else a
  `field/corrected_field == "target_id"` value route, else `t.target_id`. In scope iff
  `target_id in {t.target_id, merged_target}`.
- **Commencement-touching.** Match iff `t.operation_type in COMMENCEMENT_TYPES`, or the payload's
  `operation_type` is a commencement type (works because `AmendmentOperationType` is a `str, Enum`), or
  `field`/`corrected_field` is in `{"new_effective_date", "effective_date", "operation_type"}`, or
  `c.new_effective_date is not None`. The operation-type match covers "target re-type" in both directions: a
  commencement target re-typed away is still caught by `t.operation_type`, and a non-commencement target re-typed
  into commencement is caught by the payload term.
- **Placement and precedence.** Inside `commencement_uncertainty`, **after** the existing gate call and its
  `CONFLICTING`/`_BAD_COMMENCEMENT` returns, **before** `return None`. Rationale: D11's measured
  `CONFLICTING_SOURCES` must survive, and the guard's job is only to remove the gate's *clean* verdict when a known
  correction touches the channel. Both callers already invoke the function only while `uncertainty == EXACT`,
  after the evidence guards (`temporal.py:1217-1224`, `query.py:196-210`) and after F6
  (`temporal.py:1226-1233`, `query.py:211-218`). Therefore the guard can never overwrite `INSUFFICIENT_EVIDENCE`,
  `PARTIALLY_RECONSTRUCTED`, or a gate conflict; D8 and D12 keep their pinned `PARTIALLY` values.
- **Downgrade value.** Always `(UncertaintyStatus.UNRESOLVED_AMENDMENT, ConflictStatus.NONE)`. It never returns
  EXACT and never returns `CONFLICTING_SOURCES`. A correction-introduced conflict outside the gate remains
  `UNRESOLVED_AMENDMENT/NONE` — deliberately less informative than a resolver could be, and declared.

### 4.3 Q3 — differential acceptance and the enum-equality ruling

Oracle: `replay.provision(query_target).uncertainty`, **never** `replay.uncertainty`. D15 proves the difference
(aggregate `UNRESOLVED_AMENDMENT`, provision `EXACT`); D7 proves the reverse (provision `EXACT`, aggregate
`UNRESOLVED_AMENDMENT`). Using the aggregate would either hide D15's over-downgrade or invent downgrades D7 does not
have.

Required cases: all 16, both doors. `UNRESOLVED` below means `UNRESOLVED_AMENDMENT`; `PARTIALLY` means
`PARTIALLY_RECONSTRUCTED`. All cases are at transaction time T3 except D2/D5 at T2.

| Case | T | Replay provision | Direct (d1) | Engine (d1) | Note |
|---|---|---|---|---|---|
| D0 | T3 | EXACT | EXACT | EXACT | control: known delay |
| D1 | T3 | UNRESOLVED | UNRESOLVED | UNRESOLVED | guard hit; conflict `NONE` |
| D2 | **T2** | EXACT | EXACT | EXACT | correction recorded T3 is filtered |
| D3 | T3 | UNRESOLVED | UNRESOLVED | UNRESOLVED | commencement op re-typed away |
| D4 | T3 | UNRESOLVED | UNRESOLVED | UNRESOLVED | gate already bad; guard not applied |
| D5 | **T2** | UNRESOLVED | UNRESOLVED | UNRESOLVED | original conditional op still dominates |
| D6 | T3 | UNRESOLVED | UNRESOLVED | UNRESOLVED | correction `CONFLICTING`; guard conflict `NONE` |
| D7 | T3 | EXACT | EXACT | EXACT | correction on p2, query p1 |
| D8 | T3 | UNRESOLVED | PARTIALLY | PARTIALLY | F6 precedes; not a register case |
| D9 | T3 | UNRESOLVED | UNRESOLVED | UNRESOLVED | correction chain over a commencement op |
| D10 | T3 | UNRESOLVED | UNRESOLVED | UNRESOLVED | contradictory corrections; conflict `NONE` |
| D11 | T3 | UNRESOLVED | UNRESOLVED | UNRESOLVED | both doors conflict `CONFLICTING_SOURCES` |
| D12 | T3 | UNRESOLVED | PARTIALLY | PARTIALLY | F6 preserved; (b) would report EXACT |
| D13 | T3 | EXACT | EXACT | EXACT | text-only correction |
| D14 | T3 | UNRESOLVED | UNRESOLVED | UNRESOLVED | text op re-typed into commencement |
| D15 | T3 | **EXACT** | UNRESOLVED | UNRESOLVED | **register: sole conservative over-downgrade** |

Hard assertions:

1. **Door parity:** `direct.uncertainty == engine.uncertainty` for every case; additionally
   `direct.conflict_status == engine.conflict_status` is required for D11 (both `CONFLICTING_SOURCES`).
2. **No false EXACT:** if the replay provision is not EXACT, neither door may be EXACT.
3. **Pinned values:** each door equals the table exactly; guard-hit cases assert conflict `NONE` (D1, D3, D6, D9,
   D10, D14, D15), and D11 asserts `CONFLICTING_SOURCES`.
4. **Conservative register:** `{case ∈ D0–D15 : replay == EXACT and selector != EXACT} == {D15}` exactly. D8 and D12
   are non-EXACT on both sides and therefore do not enter the register; they are pre-existing F6 divergences in
   kind, not conservative downgrades relative to an EXACT replay. A new disagreement fails the slice.
5. **Transaction time:** D2/D5 at T2 assert the table values; D1/D4 at T3 are not more certain than replay.
6. **Harness discipline:** import `base`/`prov` (and only those helpers) from
   `tests/test_task003b_temporal_integrity.py`; never edit that file or any existing test. Build
   `replay_amendments(base_versions=[base()], operations=operations, provisions=prov(), recorded_at=T3,
   as_of_transaction=transaction_time)`, then feed `replay.versions` and the **raw** `operations` to both selectors.
   Never feed `apply_corrections(...).effective_operations` — that is the rejected (b) interface and would turn D4/D5
   into false EXACT.

**Literal enum equality is rejected as the gate.** It fails on the current tree before slice 2: D8/D12 report
`PARTIALLY_RECONSTRUCTED` where replay's provision is `UNRESOLVED_AMENDMENT` (F6), and D11 reports
`CONFLICTING_SOURCES` where replay says `UNRESOLVED_AMENDMENT`. The enforceable form is EXACT-parity plus the
register above, pinned per case. If full enum equality is ever wanted, it must be scoped to the H1 channel after
separate F6/conflict-alignment decisions — explicitly outside this slice.

### 4.4 Q4 — F6, both doors, and `query.py:99`

- **F6 stays on raw operations, unchanged.** No `apply_corrections` call, no resolved set, no early resolution at
  `version_at` entry. `_legacy_operation_precedes` inputs at `temporal.py:1229` and `query.py:214` are untouched.
  D12 stays `PARTIALLY_RECONSTRUCTED` in both doors.
- **No resolution in this slice.** A future original-vs-merged comparison (d2) may only live inside
  `commencement_uncertainty`, below `query.py:99`, and must keep F6/evidence on raw operations. It must never be
  placed at `version_at` entry (changes only the direct door's F6) or in `provision_at` (would require forwarding
  operations at `query.py:99` and break the line-lock test).
- **Engine door gets the guard without a new call above line 99.** `query.py:99` still calls `provision_at` with no
  operations. The engine's `_from_selection` already holds `self.operations` and already calls
  `commencement_uncertainty(provision_id, self.operations, known_at=...)` at `query.py:219-229`. Adding the check
  inside that function is below the line-lock, adds no selector call, and requires no change to `query.py`.
- **Direct door.** `version_at` already calls the same function with `operations` and `t` at
  `temporal.py:1235-1242`. Door parity is structural: one function, two existing callers.
- **Precedence.** Evidence guards run first at both sites, then F6, then the H1 gate, then the new guard. H1 R-bad
  still applies only while the value is EXACT. Nothing here can upgrade a value.

### 4.5 Q5 — scope, size, out-of-scope, residuals

| File | Change |
|---|---|
| `temporal-engine/src/temporal_engine/temporal.py` | +~40/−2 net: extend the two existing import blocks, add `_correction_gate_relevant`, add one guarded return in `commencement_uncertainty`. This is the **only** source file touched. |
| `temporal-engine/tests/test_step03_h1s2_correction_parity.py` | New, ~250 lines, 19 tests (16 per-case pins + door-parity, no-false-EXACT, register). Import-only reuse of the existing synthetic helpers. |

No change to `query.py`, `amendments.py`, `commencement.py`, `domain.py`, `storage.py`, or any existing test.

Out of scope, confirmed:

- **Events slice:** `recorded_at` on `CommencementEvent` stays out. The research cost glimpse (one model field, one
  storage column/round-trip, construction path, a `commencements=` selector parameter, a gate known-time filter) is
  accepted as a separate decision; it is not re-scoped into this slice.
- **`apply_corrections` move (454 lines):** deferred to a separate pure-refactor slice (454 tests green, no
  behaviour change, `amendments._merge_correction` import compatibility preserved). Not authorized here.
- **d2 original-vs-merged comparison:** deferred behind that move.
- **d3 replay overlay extraction:** deferred to its own research/decision.
- Conflict-status or F6 enum alignment with replay: deferred; this slice pins the existing divergences instead.
- Record-side storage, new public enums, real data, rights work, commit/push/PR/merge: not authorized.

Declared residuals (visible, not silent):

1. **D15 over-downgrade** — replay provision EXACT, selector `UNRESOLVED_AMENDMENT`. Registered as the only allowed
   conservative divergence in the required cases.
2. **Omitted-correction blindness** — a caller that passes operations without the correction operations cannot be
   protected, exactly as the gate itself cannot (the CASE 2 pattern in `test_step02_h1_uncertainty.py`). The guard
   sees only what the selector is given.
3. **`recorded_at=None` corrections** — treated as known at `known_at`; replay can skip them when its own recorded
   time was not explicit. Conservative direction only; no false EXACT.
4. **Unmeasured correction shapes** — retarget-only corrections that introduce no type/date field, corrections of
   corrections where only the later link is known, invalid/cyclic correction operations, malformed payload enum
   values, and multi-provision chains are not in D0–D15. The predicate is presence-based, so it may downgrade
   invalid corrections; replay may classify them differently. The no-false-EXACT claim is over the 16 measured
   cases, not the universe (the research's own verification limit).
5. **Conflict status is gate-only** — correction-introduced conflicts without a gate conflict report
   `UNRESOLVED_AMENDMENT/NONE`, not `CONFLICTING_SOURCES`.
6. **Events remain unguarded** — they carry no recorded time in this slice.

### 4.6 Q6 — line-lock compliance and expected counts

`query.py` needs **no** edit: `commencement_uncertainty` is already imported on line 24 and already called at
line 220 with `self.operations` and `known_at`. Therefore line 24 stays byte-identical, no line is added anywhere,
and `query.py:99` remains exactly where `test_a12_6_exactly_one_exemption_on_real_tree` pins it. The two new symbols
(`AmendmentOperationType`, `COMMENCEMENT_TYPES`) are added in `temporal.py`'s existing import blocks, which the
line-lock does not constrain. If Ember concludes a `query.py` change is needed, the slice is wrong: stop and report;
do not extend line 24 or add any line above 99.

Expected count: 19 new tests → `473`. See §7 for the exact commands.

## 5. RISKS

1. **The guard is a divergence guard, not duplication removal.** The shared-resolver debt remains until the
   pure-refactor slice. If that slice slips, the guard and the resolver can drift further; the differential harness
   is the containment, not a substitute for the refactor.
2. **D15 is an accepted false downgrade.** It must stay the *only* registered conservative case. If a new case shows
   replay EXACT and the selector non-EXACT, the register must not silently grow; that is a stop-and-ask.
3. **Unmeasured shapes.** The predicate is presence-based and target-scoped; retarget-only corrections,
   correction-of-correction chains, invalid corrections and multi-provision chains are not exercised. A future
   report that adds one may reveal a false EXACT or a new conservative downgrade.
4. **`recorded_at=None` fallback** can over-downgrade relative to replay when replay's recorded time was not
   explicit. Conservative only; declared.
5. **Omitted-correction blindness** is inherited from the interface. A selector cannot guard against records the
   caller does not pass.
6. **No events coverage.** `CommencementEvent` still has no recorded time, so known-time filtering for events is
   absent in both doors until the separate slice.
7. **Branch state.** STEP01+STEP02 are uncommitted; the baseline is green but not frozen. If those files change
   semantically before implementation, the pinned values must be re-measured, not assumed.

## 6. EXECUTION CONDITIONS

### 6.1 Exact predicate (the contract for Ember)

Add to `temporal.py`; this is the whole semantic change. `AmendmentOperationType` comes from `.domain`;
`COMMENCEMENT_TYPES` comes from `.commencement`.

```python
def _correction_gate_relevant(
    target_id: str,
    operations: Sequence[AmendmentOperation],
    known_at: datetime | None,
) -> bool:
    """True when a known correction can change the gate's raw verdict for target_id.

    Conservative: any match refuses EXACT; it never proves EXACT.  Callers must
    consult this only while uncertainty is still EXACT (both current call sites do).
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
```

Notes for the implementation:

- `AmendmentOperationType` is a `str, Enum` (`domain.py:101`), so a valid payload string such as
  `"DELAY_COMMENCEMENT"` matches `COMMENCEMENT_TYPES` directly; an invalid string simply does not match.
- Use `ensure_system_time` from `temporal.py` (already local); `recorded_at` is normalized to UTC by
  `AmendmentOperation.__post_init__`, so this only adds defence, never a new failure mode for valid operations.
- Do not raise on malformed corrections. The selector must stay usable over a project's history; skip and stay
  conservative.
- Do not add a public parameter, a new module, a new enum, or a return-type change. The function signature is
  unchanged.

### 6.2 Exact placement inside `commencement_uncertainty`

After the existing gate evaluation and its two bad-status returns, before the final `return None`:

```python
    status, _date, _recorded = commencement_gate(
        target_id, operations, (), known_at=known_at
    )
    if status is CommencementStatus.CONFLICTING:
        return UncertaintyStatus.UNRESOLVED_AMENDMENT, ConflictStatus.CONFLICTING_SOURCES
    if status is not None and status in _BAD_COMMENCEMENT:
        return UncertaintyStatus.UNRESOLVED_AMENDMENT, ConflictStatus.NONE
    if _correction_gate_relevant(target_id, operations, known_at):
        return UncertaintyStatus.UNRESOLVED_AMENDMENT, ConflictStatus.NONE
    return None
```

The gate-first order is mandatory. Running the guard before the gate would erase D11's `CONFLICTING_SOURCES` and
would make the guard responsible for conflict detection, which §2.4 forbids.

### 6.3 Allowed and forbidden changes

Allowed: `temporal.py` (imports + helper + the three lines above), and the new test file
`tests/test_step03_h1s2_correction_parity.py`.

Forbidden: editing any existing test (including `test_task003b_temporal_integrity.py` and
`test_step02_h1_uncertainty.py`); editing `query.py`, `amendments.py`, `commencement.py`, `domain.py` or
`storage.py`; calling or importing `apply_corrections` in either selector; adding a selector call above
`query.py:99`; changing `CommencementEvent`; changing `NOT_READY_BLOCKED` or `OWNER_DATA_AND_EVIDENCE_GATE`;
real data or rights work; commit, push, PR, or merge.

### 6.4 Harness shape

One new file, 19 test methods: `test_d00` … `test_d15` (16, each builds its case, asserts replay provision, both
door uncertainties, and the case's conflict pin), plus `test_door_parity_all_cases`,
`test_no_false_exact_all_cases`, `test_conservative_register_is_exactly_d15`. A shared `_measure(case)` helper is
fine; keep each method's pinned expectation literal so a value change is visible in the diff. The replay call uses
`recorded_at=T3` and `as_of_transaction=transaction_time`; D2/D5 use `transaction_time=T2`, all others T3. The
existing helpers are imported, never copied with edits.

## 7. VALIDATION

Run from `/media/shehab/DATA/Temporal/global-law`:

1. **Full suite after implementation:**
   `PYTHONPATH=temporal-engine/src python3 -m unittest discover -s temporal-engine/tests`
   Expected: `Ran 473 tests` / `OK`. Any other count means the harness shape drifted; report it, do not adjust
   existing tests.
2. **New harness alone:**
   `PYTHONPATH=temporal-engine/src python3 -m unittest discover -s temporal-engine/tests -p 'test_step03_h1s2_correction_parity.py'`
   Expected: `Ran 19 tests` / `OK`.
3. **Line-lock:**
   `PYTHONPATH=temporal-engine/src python3 -m unittest discover -s temporal-engine/tests -k test_a12_6`
   Expected: the pinned-line test passes; `query.py` is unchanged.
4. **Scope review:** `git diff --stat` must show only `temporal.py` and the new untracked test file for this slice;
   no existing test and no other source file may appear. `git diff temporal-engine/src/temporal_engine/query.py`
   must be empty (the file may carry earlier STEP01/STEP02 uncommitted changes; this slice adds nothing to it).
5. **No-resolution review:** `grep -n "apply_corrections" temporal-engine/src/temporal_engine/temporal.py
   temporal-engine/src/temporal_engine/query.py` must return nothing.

Baseline before this decision was re-run and passed: `Ran 454 tests in 1.007s` / `OK`.

## 8. HUMAN APPROVAL

No human approval is sought for this synthetic, test-only slice, and none is implied. The decision authorizes
Ember to implement §6 and produce §7 evidence only. Commit, push, PR, merge, real data, rights review, and any
change to `NOT_READY_BLOCKED` or `OWNER_DATA_AND_EVIDENCE_GATE` remain outside this decision and require separate
explicit human authorization. The lead may reject the decision before implementation; after implementation, the
lead re-runs §7 and reports the exact counts and any drift.

## 9. Erratum addendum — D11 pin (appended by lead after implementation + independent review; no ruling change)

§4.3's table lists D11's direct/engine uncertainty as `UNRESOLVED_AMENDMENT`. Measured reality (research matrix raw column, implementation test, Beam probe, Iceman §1.3 — all agree): both doors report `uncertainty=CONFLICTING_SOURCES` and `conflict_status=CONFLICTING_SOURCES`, because overlapping versions for the same target set `CONFLICTING_SOURCES` in `version_at` selection before `commencement_uncertainty` is consulted (the guard is EXACT-only). Replay provision stays `UNRESOLVED_AMENDMENT`. The §4.2/§6.2 gate-first rationale for D11's survival was therefore mis-attributed: D11 survives via version-conflict detection + EXACT-only guard, not via gate ordering. No hard invariant changes (door parity, no false EXACT, register `{D15}` all hold); the implementation pins the measured values. Recorded as ICM-S03-001 (LOW, documentation).
