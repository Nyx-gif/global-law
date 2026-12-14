PROJECT: Temporal Legal Intelligence Engine (global-law / temporal-engine)
AGENT: DeepSeek V4.1 Flash (Executive Director, STEP05 / mixed known+unknown commencement)
STATUS: تم — STEP05-D6 issued; decision only, no source/test/commit change
NEED: Ember executes §6 exactly; the lead re-runs §7. No owner action; NOT_READY_BLOCKED and OWNER_DATA_AND_EVIDENCE_GATE unchanged.

# STEP05_DIRECTOR_DECISION.md

Read-only decision step. No source, test, or other repository file was modified, and no commit/push/PR/merge was made.
The only file created is this one.

Repo: `/media/shehab/DATA/Temporal/global-law`, branch `fix/task-003b-temporal-integrity`, HEAD `3dbc3ebe9e4`
plus the uncommitted STEP01–STEP04 changes. Evidence base: `TASK_003B/STEP05_MIXED_RESEARCH_REPORT.md` and the
lead's package. I did not restart the investigation. Baseline `Ran 485 tests ... OK` is the researcher's measured
/tmp result; I did not re-run it for this decision-only step, but I confirmed by `diff -q` that
`commencement.py` and `amendments.py` in the working tree are byte-identical to the simulation base, so the measured
line references and values still apply.

## 1. DECISION ID

STEP05-D6 — mixed known+unknown commencement status: what `commencement_of` returns when a known date and a
`missing_flag` coexist, and the boundaries of that trigger.

Question answered: approve the researcher's single new enum value `KNOWN_WITH_UNKNOWN_COMMENCEMENT`, or amend it
(two values including `NOT_YET`, `missing_sources` now, instrument/INVALID side cases). **Approved — option (أ),
single value, with one added acceptance case (AC11) and explicit rulings below.**

## 2. STATUS

**Approved — option (أ), one enum value, `missing_sources` deferred.** Rulings:

1. **Q1 — one value.** `KNOWN_WITH_UNKNOWN_COMMENCEMENT = "KNOWN_WITH_UNKNOWN_COMMENCEMENT"`, placed in
   `CommencementStatus` immediately after the `COMMENCED` alias. The two-value
   `NOT_YET_WITH_UNKNOWN_COMMENCEMENT` variant is rejected (Instinct 4 and §4.3).
2. **Q2 — trigger is today's `missing_flag`, unchanged in what sets it.** The new branch only re-interprets that
   flag when `known_dates` is non-empty. Events/ops/amendment may set it; the instrument section may not (declared
   residual R1); events recorded after `known_at` are filtered before the flag and never set it.
3. **Q3 — keep the date, keep `event_ids` behaviour, defer `missing_sources`.** Earliest known date retained;
   `recorded_at=None` events remain absent from `event_ids` (continue-before-append); reason strings fixed in §3.3;
   no `CommencementResult` field and no change at `amendments.py:2924` in this slice.
4. **Q4 — precedence unchanged.** `CONFLICTING` first; the new branch sits inside `if known_dates` before the
   `as_of_legal` branch; NPA/conditional positions when no known date are untouched; `NOT_YET` leaving the status in
   the mixed case is accepted because date + reason retain it.
5. **INVALID/non-pending commencement ops keep counting.** Explicitly accepted conservative divergence from the
   gate; no gate-parity filter is added, and AC11 pins it so it cannot drift silently.
6. **Q5 — AC1–AC10 adopted literally, AC11 added.** 11 new tests, suite 485 → 496.
7. **Q6 — two source files, one new test file, no existing test edit.** Gate logic and `_merge_correction` untouched;
   co-change rules not triggered (§6.4).

## 3. DECISION (Q1–Q6)

### 3.1 Q1 — enum: name, value, placement, single vs two

```python
class CommencementStatus(str, Enum):
    ...
    KNOWN_COMMENCED = "KNOWN_COMMENCED"
    COMMENCED = "KNOWN_COMMENCED"
    KNOWN_WITH_UNKNOWN_COMMENCEMENT = "KNOWN_WITH_UNKNOWN_COMMENCEMENT"
    NOT_YET_COMMENCED = "NOT_YET_COMMENCED"
    ...
```

- Exact name and value: `KNOWN_WITH_UNKNOWN_COMMENCEMENT = "KNOWN_WITH_UNKNOWN_COMMENCEMENT"`.
- Exact placement: after `COMMENCED = "KNOWN_COMMENCED"` (alias) and before `NOT_YET_COMMENCED`, matching the
  measured `/tmp/temporal_step05/after` tree. No other enum member moves.
- Single value. A second `NOT_YET_WITH_UNKNOWN_COMMENCEMENT` would encode two orthogonal axes (completeness and
  temporal position) in one enum, double the branch matrix, and imply a guarantee the data does not give: the
  unknown source could supply an earlier date, so "not yet in force" is not guaranteed (Instinct 4). The not-yet
  information stays in `commencement_date` and `reason`.

The gate can never emit it, proved three ways:

1. **Static.** `commencement_gate` returns only `bad_status` (assigned in `_consider` from `legal_date_kind`, whose
   branches return `KNOWN_COMMENCED`, `UNKNOWN_COMMENCEMENT`, `NOT_APPLICABLE`, `CONFLICTING`, `CONDITIONAL`, or the
   final `UNKNOWN_COMMENCEMENT` — never the new member) or its own `KNOWN_COMMENCED`/`None` returns.
2. **Grep.** The only construction site in `src` is the one new branch in `amendments.py`; the gate file contains
   the enum definition and one docstring mention only. `temporal.py` and `query.py` contain no reference.
3. **Behavioural (AC10).** Every gate fixture asserts membership in
   `{None, KNOWN_COMMENCED, UNKNOWN_COMMENCEMENT, CONDITIONAL, CONFLICTING}`.

Do **not** add the new member to the gate's `rank` dict or to `_BAD_COMMENCEMENT` (`temporal.py:699-703`). Those are
dead code for a value the gate cannot produce; AC10 is the guard.

### 3.2 Q2 — trigger scope, section by section

The implementation rule is exactly one predicate: **inside `if known_dates:`, `if missing_flag:` selects the new
status.** No new flag, no new source, no filtering added. What sets `missing_flag` today, and therefore triggers it:

1. **Events (section 1).** After the `target_id` filter: `recorded_at is None` sets it (unknown system time cannot
   be positioned against the cutoff); otherwise an event with `recorded_at > known_at` is skipped entirely and never
   sets it (strict `>`, so equality is known); a surviving event with `unknown_date=True`, an unknown
   `commencement_date` kind, or the `_legal_date_kind` fall-through sets it.
2. **Operations (section 2).** Any commencement-type (`DELAY_COMMENCEMENT`/`SET_EFFECTIVE_DATE`) op for the target
   with `new_effective_date is None` sets it, **regardless of execution/validation/conflict status**; an op with a
   present but unknown-kind date also sets it through the existing `else`. This is the accepted INVALID/non-pending
   divergence (see §4.4).
3. **Instrument / amendment (section 3).** The amendment's unknown date kind sets it (existing `else`). The
   instrument's unknown dates do **not** set it — the comment "missing only if nothing else known" has no code —
   and this slice does not add it (residual R1). An instrument-only unknown therefore stays `KNOWN_COMMENCED` when a
   known date exists.

Explicit non-triggers: a conditional-only source (no missing flag), NPA, known dates, and events recorded after
`known_at` (known or `unknown_date`). The instrument source is excluded this slice; widening to it would be a
second semantic change needing its own cases.

### 3.3 Q3 — result shape

- **Date.** `chosen` exactly as today: sort `known_dates` by `(value is None, value or date.max)` and take
  `known_dates[0]`; `assert chosen.value is not None` stays. The known date remains visible (status says
  incomplete, not unknown — Instinct 3).
- **Reason, literal.**
  - commenced branch: `"known commencement date; unknown commencement sources present"`
  - not-yet branch (`chosen.value > as_of_legal`): `"commencement after as_of_legal; unknown commencement sources present"`
- **Other fields.** `condition`, `event_ids`, `evidence_ids`, `source_amendment_ids`, `delayed`, `retroactive` are
  copied exactly as the existing `known_dates` return, from the same locals.
- **`event_ids` for `recorded_at=None` events: keep today's continue-before-append.** Such an event is not listed;
  an `unknown_date` event is listed because it is appended before the flag. Changing this is an unmeasured contract
  change, and `missing_sources` (when/if adopted) is the correct home for source-level diagnostics, not `event_ids`.
- **`missing_sources`: deferred.** The new status + date + reason already answer "is this certain? no"; there are
  zero consumers and no API/storage surface. The measured cost is 18 added + 1 changed line, seven construction
  sites, and a dedup-key edit at `amendments.py:2924`; none of that is needed for option (أ). The `ReplayResult`
  dedup key already includes `c.status.value`, so the new value needs no key change; only adopting the field would.
  If adopted later, values are `event:<id>`, `operation:<id>`, `amendment:<id>`, deduplicated and sorted, and the
  key at 2924 must include the field.

### 3.4 Q4 — precedence and `as_of_legal`

Order today, unchanged except the new branch:

```
CONFLICTING → known_dates{ missing_flag ? NEW : (chosen > as_of ? NOT_YET : KNOWN) }
            → NOT_APPLICABLE → CONDITIONAL → MISSING → MISSING (no information)
```

- **`CONFLICTING` first.** Mixed conflict + missing remains `CONFLICTING` with no date (scenario و, AC6). The new
  branch is below the conflicting return.
- **New branch before `as_of_legal`.** Mixed + not-yet returns the new status with the not-yet reason, so the gap is
  never lost to `NOT_YET_COMMENCED` (scenario هـ, AC5).
- **No known date: positions unchanged.** NPA then conditional then missing keep their order; mixed NPA + None
  event stays `NOT_APPLICABLE` (residual R2, declared, not this slice), mixed conditional-only without missing stays
  `CONDITIONAL`/`KNOWN_COMMENCED` as today (scenarios ز/ح, AC7/AC8).
- **`NOT_YET` leaving the status is accepted.** In the mixed case the unknown source could be earlier, so "not yet"
  is not guaranteed; the date is retained and the reason records the `as_of_legal` relation (Instinct 4).

### 3.5 Q5 — acceptance

Adopt AC1–AC10 from research §8 literally, with the exact values there, and add **AC11** (the accepted INVALID-op
divergence, measured in research §5): known delay op `new_effective_date=2023-01-01` plus a commencement op with
`new_effective_date=None` and `validation_status=INVALID` →
`commencement_of` returns `KNOWN_WITH_UNKNOWN_COMMENCEMENT`, date `2023-01-01`,
reason `"known commencement date; unknown commencement sources present"`; `commencement_gate` on the same inputs
returns `KNOWN_COMMENCED` with `2023-01-01`.

New file: `temporal-engine/tests/test_step05_mixed_commencement.py` (synthetic only; reuse the STEP04 import
pattern from `test_task003b_temporal_integrity`). **N = 11**, suite **485 → 496**. No existing test is edited.

Eleven methods:

1. `test_ac1_none_recorded_event_with_known_event`
2. `test_ac2_unknown_date_event_with_known_event`
3. `test_ac3_operation_without_new_effective_date`
4. `test_ac4_instrument_known_date_with_none_event`
5. `test_ac5_not_yet_with_missing`
6. `test_ac6_conflicting_beats_missing`
7. `test_ac7_known_with_conditional_only`
8. `test_ac8_known_with_npa`
9. `test_ac9_event_after_cutoff_not_unknown`
10. `test_ac10_gate_never_emits_new_status`
11. `test_ac11_invalid_operation_divergence_pinned`

AC10 loops the AC1–AC9 fixtures plus empty, conflicting, conditional, and NPA inputs through
`commencement_gate(..., known_at=T3)` and asserts the returned status is in
`{None, KNOWN_COMMENCED, UNKNOWN_COMMENCEMENT, CONDITIONAL, CONFLICTING}` and is never the new member.

Exact docstring sentences to insert:

- `commencement_gate` (append to its docstring):

```
    The gate never returns ``KNOWN_WITH_UNKNOWN_COMMENCEMENT``: partial
    commencement knowledge is a safe-ordering failure, so it stays
    ``UNKNOWN_COMMENCEMENT`` with no date.
```

- `commencement_of` (append to its docstring):

```
    ``KNOWN_WITH_UNKNOWN_COMMENCEMENT`` means a concrete date is known while at
    least one source is unknown; the date is the earliest known date and the
    status is analysis, not a safety gate.  The gate's
    ``UNKNOWN_COMMENCEMENT`` is a fail-closed verdict with no date and is never
    returned here.
```

### 3.6 Q6 — scope, files, residuals

Allowed writes: `temporal-engine/src/temporal_engine/commencement.py` (one enum line + the gate docstring
sentence), `temporal-engine/src/temporal_engine/amendments.py` (the new branch + the `commencement_of` docstring
sentence), `temporal-engine/tests/test_step05_mixed_commencement.py` (new), this decision. **Untouched:**
`temporal.py`, `query.py`, `domain.py`, `api.py`, `storage.py`, `openapi.json`, migrations, ingestion/connectors,
all existing tests. No commit/push/PR/merge.

Residuals declared this slice (no widening):

- **R1 — instrument unknown never triggers.** Unknown instrument dates set neither `missing_flag` nor a reason of
  their own; instrument-unknown + known event stays `KNOWN_COMMENCED`. Pre-existing; would be a second change.
- **R2 — NPA beats missing with no known date.** None-event + NPA stays `NOT_APPLICABLE`; pre-existing.
- **R3 — op-status filtering divergence.** `commencement_of` counts non-pending/invalid/conflicted commencement ops
  that the gate drops. For a missing date the new status is the conservative direction and AC11 pins it; for a
  present date it is pre-existing and out of scope.
- **R4 — conditional knowledge + known date.** Still `KNOWN_COMMENCED`/`NOT_YET_COMMENCED`, not `CONDITIONAL`
  (gate is more conservative); `condition` is preserved in the field.
- **R5 — different date semantics by design.** Gate uses the latest known safe date; `commencement_of` uses the
  earliest known date. Documented in the docstrings; not a contradiction.
- **R6 — `CommencementResult.missing`** does not include the new status (it has a date); no callers exist; leave it.

## 4. RATIONALE

### 4.1 Why (أ) and not reuse of `UNKNOWN_COMMENCEMENT`

`UNKNOWN_COMMENCEMENT` in the gate means "knows nothing, no date, fail closed". Reusing it here would either hide
the known date (Instinct 3) or produce "unknown with a known date", mixing the gate's safety verdict with an
analysis result. It would also collapse "knows nothing" and "knows something with a gap" into one caller-visible
value — the same mistake as merging `NO_VERSION`/`UNVERIFIED_VERSION` (Instinct 1). The new value is the only one
that satisfies all four binding criteria simultaneously.

### 4.2 Why the trigger is `missing_flag`, not events only

Instinct 2 requires any missing source to trigger it, and the flag already aggregates events, operations, and the
amendment section. Restricting the branch to event misses would leave the measured op and amendment cases falsely
certain. The instrument section is the one source the flag does not cover; adding it is a deliberate residual, not
an oversight (R1).

### 4.3 Why one value, not two

Two values would make `NOT_YET` a property of the completeness enum and imply that "not yet in force" survives an
unknown source. It does not: the unknown source may carry an earlier date, so the only safe statement is "a known
date exists, and the determination is incomplete". The date and the not-yet reason keep the information; the status
stays one value. The researcher did not measure the two-value variant, and the question asks for a single new value.

### 4.4 Why the INVALID/non-pending divergence is accepted, not filtered to gate parity

1. **Fail-safe direction for the measured case.** With a missing date, `commencement_of` becomes stricter (new
   status) while the gate keeps its safety verdict; no consumer is told text commences earlier than the gate allows.
2. **Gate parity is a second semantic change.** It would add execution/validation/conflict filtering to
   `commencement_of`'s op section — H1/D2-adjacent gate semantics — and needs its own case matrix (pending/valid,
   invalid, conflicting, rejected; with and without dates). Only one case was measured.
3. **Scope discipline.** This slice changes no gate logic and no merge logic; importing gate filters into the
   summary function would expand the blast radius for no measured safety gain.
4. **Pinned, not silent.** AC11 fixes the measured case, so a later change to gate parity must be deliberate.

### 4.5 Why `missing_sources` is deferred

It is diagnostic luxury, not a distinction: the status already says the determination is incomplete, and the date
is visible. It has zero consumers, no serialization, and its measured cost includes touching the `ReplayResult`
dedup key at `amendments.py:2924`. Instinct 2 allows it conditionally ("if needed"); it is not needed to answer the
question. The design is costed and ready if a later step wants source-level diagnostics.

## 5. RISKS

- **Enum surface.** A future exhaustive consumer could branch on `CommencementStatus` without the new member. Current
  `src` has one construction site and no exhaustive match; the full suite is the regression net.
- **`missing` property.** It excludes the new status. Correct by name (the date is not missing), but a caller wanting
  "incomplete" must read the status. No current caller.
- **Early return duplication.** The branch repeats the known-dates constructor fields; a future field added to
  `CommencementResult` must be added in both places. AC1–AC5 construct the result, so a missing field fails tests.
- **Residual boundaries.** R1–R3 mean the new status is not universal: instrument-unknown stays certain, NPA stays
  NPA, and invalid ops can be stricter than the gate. Each is declared and outside this slice.
- **No existing test pins the mixed case.** The change is unpinned before the new file, and zero existing tests
  break by measurement; any breakage Ember sees is a stop-and-report, not a test to edit.

## 6. EXECUTION CONDITIONS

### 6.1 Exact enum hunk

`temporal-engine/src/temporal_engine/commencement.py`, in `CommencementStatus`:

```python
    KNOWN_COMMENCED = "KNOWN_COMMENCED"
    COMMENCED = "KNOWN_COMMENCED"
    KNOWN_WITH_UNKNOWN_COMMENCEMENT = "KNOWN_WITH_UNKNOWN_COMMENCEMENT"
    NOT_YET_COMMENCED = "NOT_YET_COMMENCED"
```

### 6.2 Exact branch hunk

`temporal-engine/src/temporal_engine/amendments.py`, inside `if known_dates:` after `chosen` is asserted and
**before** the `as_of_legal` branch:

```python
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
            )
        if as_of_legal is not None and chosen.value > as_of_legal:
            ...
```

This is the exact measured design. Do not change the conflicting return, the `known_dates` sort, the `chosen`
selection, the `missing_sources` surface, or the dedup key.

### 6.3 Co-change rules — confirmed not triggered

- `_merge_correction` is untouched: STEP03 guard re-verification not triggered; no merge-route change.
- `commencement_gate` logic is byte-identical; the only edit in that function's vicinity is a docstring sentence.
  The gate→`commencement_of` co-change remedy is satisfied anyway because `commencement_of` re-verification
  (AC1–AC11 plus the full suite) is this slice.
- `query.py:99` untouched; `temporal.py`, `domain.py` untouched.
- No existing test edited in meaning. Zero breakage is measured; breakage Ember hits is stop-and-report.

### 6.4 Do-not list

No `_merge_correction`, no gate logic/rank/`_BAD_COMMENCEMENT`, no `temporal.py`/`query.py`/`domain.py`, no
migrations/storage/API/OpenAPI/ingestion/connectors, no real data/rights/evidence, no existing test edits, no
commit/push/PR/merge. `NOT_READY_BLOCKED` and `OWNER_DATA_AND_EVIDENCE_GATE` stay as they are.

## 7. VALIDATION

Run from `/media/shehab/DATA/Temporal/global-law`:

```bash
PYTHONPATH=temporal-engine/src python3 -m unittest discover -s temporal-engine/tests
# expected: Ran 496 tests ... OK  (baseline: Ran 485 ... OK)

PYTHONPATH=temporal-engine/src:temporal-engine/tests python3 -m unittest -v test_step05_mixed_commencement
# expected: Ran 11 tests ... OK

PYTHONPATH=temporal-engine/src:temporal-engine/tests python3 -m unittest -v \
  test_task003b_temporal_integrity.F6Case12AuditV2 \
  test_task003b_temporal_integrity.F6DirectVersionAtLegacyDowngrade.test_case12_production_selector_calls_must_pass_operations
# expected: OK; query.py:99 remains byte-identical

python3 -m compileall -q temporal-engine/src

grep -rn "CommencementStatus.KNOWN_WITH_UNKNOWN_COMMENCEMENT" temporal-engine/src
# expected: exactly one line — the amendments.py construction site

grep -n "KNOWN_WITH_UNKNOWN_COMMENCEMENT" temporal-engine/src/temporal_engine/temporal.py \
  temporal-engine/src/temporal_engine/query.py
# expected: no output

git diff --check
git diff --stat
git status --short
```

Acceptance gates: (1) 496 tests green with exactly 11 new; (2) AC1–AC11 values exactly as §3.5; (3) only
`commencement.py`, `amendments.py`, the new test file, and this decision added on top of the pre-existing
uncommitted STEP01–STEP04 inputs; (4) the single construction-site grep holds and AC10 shows the gate's output set
contains no new value; (5) no commit/push/PR/merge.

## 8. HUMAN APPROVAL

No owner action is required for this synthetic-only slice. `NOT_READY_BLOCKED` and
`OWNER_DATA_AND_EVIDENCE_GATE` are unchanged; no real data, rights, or evidence is used. The lead's recommendation
is adopted with one addition (AC11, which pins the accepted INVALID-op divergence). Commit, push, PR, and merge
remain unauthorized.
