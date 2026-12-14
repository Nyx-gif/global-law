PROJECT: Temporal Legal Intelligence Engine (global-law / temporal-engine)
AGENT: DeepSeek V4.1 Flash (Executive Director, STEP06-D7 — R1 instrument-unknown)
STATUS: تم — STEP06-D7 issued; decision only, no source/test/commit change
NEED: Ember executes §6 exactly; the lead re-runs §7. No owner action; NOT_READY_BLOCKED and OWNER_GATE unchanged.

# STEP06_DIRECTOR_DECISION.md

Read-only decision step. No source, test, or other repository file was modified; no commit/push/PR/merge was made.
The only file created is this one.

Repo: `/media/shehab/DATA/Temporal/global-law`, branch `fix/task-003b-temporal-integrity`, HEAD `3dbc3ebe9e42`
plus the uncommitted STEP01–STEP05 changes. Evidence base: `TASK_003B/STEP06_R1_RESEARCH_REPORT.md` and the lead's
package; I did not restart the investigation. The baseline `Ran 496 tests ... OK` is the researcher's measured
result and was not re-run for this decision-only step. I re-checked the line references in the current tree
(`commencement_of` def `amendments.py:1180`, sole caller `:1836`, seven `CommencementResult(` returns at
`1328/1350/1370/1384/1397/1411/1424`, replay dedup at `:2949`) and ran the exact §3.1 loop on a throwaway `/tmp`
copy over 12 targeted shapes; the statuses matched the research table. No other variant was re-measured.

## 1. DECISION ID

**STEP06-D7 — close R1: instrument-unknown in `commencement_of` and the caller audit.**

Question: approve the researcher's (ج) — `sym_uo` instrument examination, `missing_causes` field, and the
symmetry/property/caller-audit tests — or amend it (`sym` full-symmetric, `min`, reason-code variants,
`missing_sources` scope, audit strictness). **Approved — option (ج), with five amendments:** the exact `sym_uo`
loop, all-seven-site population, dedup-key inclusion, N = 20, and a stricter AST audit.

## 2. STATUS

**Approved — option (ج), amended as follows.**

1. **Q1 — `sym_uo` only.** Remove `break`; the first known field supplies the date (same `commencement_date`-first
   preference); `UNKNOWN_COMMENCEMENT` in either field sets `missing_flag`; NPA/CONFLICTING/CONDITIONAL on the
   trailing field are ignored once a known date is chosen. `min` is rejected (320 residual violations measured);
   `sym` is rejected (widens `(known, conflicting)` to `CONFLICTING`, outside R1).
2. **Q2 — new field, reasons unchanged (M0).** `missing_causes: tuple[str, ...] = ()` on `CommencementResult`;
   four codes `EVENT_UNKNOWN`, `OPERATION_UNKNOWN`, `INSTRUMENT_UNKNOWN`, `MISSING_AMENDMENT`, sorted and
   deduplicated, populated at **all seven construction sites**; replay dedup key includes it. M1 (unified reason
   with codes) is rejected on six measured STEP05 pin breaks; M2 (instrument reason suffix) is rejected on the AC4
   break under `sym`/`sym_uo`.
3. **Q3 — honest symmetry table adopted.** Status/date/`event_ids`/condition equal; exact cause tuples asserted per
   side (they are not claimed equal when the source differs). The two instrument-only orders are separate pins.
4. **Q4 — 9072-combination property adopted.** Statement: unknown present under the cutoff ⇒ status is neither
   `KNOWN_COMMENCED` nor `NOT_YET_COMMENCED`. Accepted set: `NOT_APPLICABLE`, `CONDITIONAL`, `CONFLICTING`,
   `MISSING_COMMENCEMENT`, `KNOWN_WITH_UNKNOWN_COMMENCEMENT`. `BEFORE_RECORD` is excluded and declared.
5. **Q5 — AST audit adopted and tightened.** One explicit allowlist entry (file, line, callee, reason); recursive
   `src/temporal_engine/**/*.py` scan; unknown caller fails; stale or duplicated entry fails; empty reason fails;
   `import *` from an amendments module is a hard error. Assignment alias, variable `getattr`, and wrapper
   indirection stay documented limits. The line integer is recomputed after every edit above the call and updated
   in the same commit.
6. **Q6 — scope and counts.** Writes: `amendments.py` only, plus four new test files and this decision.
   `commencement.py` untouched (enum and gate unchanged). **N = 20**, suite **496 → 516**. No existing test is
   edited in meaning; zero breakage is measured — any breakage Ember hits is stop-and-report.
7. **(د) rejected; `missing_sources` stays deferred.** A separate `INSTRUMENT_UNKNOWN` status violates Instinct 1
   (status is composition, not source identity). This field is `missing_causes` (cause codes), not the STEP05
   `missing_sources` design (source ids); the two may coexist later without collision.

## 3. DECISION (Q1–Q6)

### 3.1 Q1 — exact instrument loop (`sym_uo`)

Replace the instrument block (`amendments.py:1277-1294` today — the whole `if inst is not None:` section) with
exactly:

```python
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
```

Semantics fixed by this decision:

- **No second known date is appended.** `commencement_date`-first selection and the downstream earliest-known sort
  are unchanged; `(known, known)` still yields one date.
- **Both orders of one-known/one-unknown set `missing_flag`.** This is the entire R1 fix; it is what `min` misses
  for `(known, unknown)`.
- **The trailing field is examined for `UNKNOWN_COMMENCEMENT` only.** `(known, conflicting)`, `(known, NPA)`, and
  `(known, conditional)` stay `KNOWN_COMMENCED` (and `NOT_YET_COMMENCED` with `as_of_legal`); `(conflicting,
  unknown)`, `(NPA, unknown)`, `(conditional, unknown)` keep `CONFLICTING`/`NOT_APPLICABLE`/`CONDITIONAL`.
- **Precedence is untouched.** `missing_flag` is still only re-interpreted inside `if known_dates:`; with no known
  date it feeds the existing MISSING branch and still loses to CONFLICTING, NPA, and CONDITIONAL as today.
- `BEFORE_RECORD` is not touched (see residual RES-3); the existing `assert chosen.value is not None` stays.

### 3.2 Q2 — cause field, exact codes, population, dedup

**Field**, added after `reason` in `CommencementResult` (`amendments.py:265`):

```python
    # Structural cause codes, sorted and deduplicated: EVENT_UNKNOWN,
    # OPERATION_UNKNOWN, INSTRUMENT_UNKNOWN, MISSING_AMENDMENT.
    missing_causes: tuple[str, ...] = ()
```

- **Name and type.** `missing_causes: tuple[str, ...]`, default `()`. Not `missing_sources`: STEP05 reserved that
  name for source ids (`event:<id>`, `operation:<id>`); these are cause codes, and a future `missing_sources` can
  coexist.
- **One code per source section.** `recorded_at is None`, `unknown_date=True`, and an unknown-kind event all map to
  `EVENT_UNKNOWN`; `new_effective_date is None` and an unknown-kind date both map to `OPERATION_UNKNOWN`. The input
  already carries the finer distinction; splitting codes would enlarge the result surface without changing any
  acceptance criterion.
- **Sorted and deduplicated once.** Collect into a set, materialise `causes = tuple(sorted(missing_causes))` before
  the conflicting check, and pass `missing_causes=causes` at **all seven** returns. The no-information branch
  legitimately gets `()`: it is the one MISSING result with no unknown source, and its reason already says so.
- **Invariant.** `missing_flag` ⇔ `causes != ()`. A MISSING result with empty causes is exactly the
  no-information branch; there is no other silent-empty case.
- `CommencementResult.missing` is unchanged (`KNOWN_WITH_UNKNOWN_COMMENCEMENT` has a date); the field does not
  affect it.

**Exact collection points** (all currently `missing_flag = True` sites, plus the instrument block):

```python
    missing_flag = False
    missing_causes: set[str] = set()

    # events — three doors, one code
    #   if ev.recorded_at is None:      missing_causes.add("EVENT_UNKNOWN")
    #   if ev.unknown_date:             missing_causes.add("EVENT_UNKNOWN")
    #   else (unknown kind):            missing_causes.add("EVENT_UNKNOWN")

    # operations — two doors, one code
    #   if nd is None:                  missing_causes.add("OPERATION_UNKNOWN")
    #   else (unknown kind):            missing_causes.add("OPERATION_UNKNOWN")

    # instrument — both fields, unknown only
    #   UNKNOWN_COMMENCEMENT branch:    missing_causes.add("INSTRUMENT_UNKNOWN")

    # amendment — existing else
    #   unknown effective_date:         missing_causes.add("MISSING_AMENDMENT")
```

**Dedup key** (`amendments.py:2949`, the `commencement_sorted` set literal; the lead's `~2924` is the pre-STEP05
offset): add `c.missing_causes` as the last key element.

```python
        sorted({(c.target_id, c.status.value, c.commencement_date, c.condition, c.event_ids, c.evidence_ids, c.source_amendment_ids, c.delayed, c.retroactive, c.reason, c.missing_causes): c for c in commencement_results}.values(), key=lambda c: c.target_id)
```

Reason strings are unchanged (M0), including both mixed texts, `"commencement date unknown"`, the no-information
text, and `"conflicting commencement information"`. The measured alternatives fail: M1 breaks AC1–AC5 and AC11;
M2 breaks AC4 because a known-commencement instrument's default `effective_date` is unknown, so the suffix fires on
an existing pinned reason. If Instinct's "reason naming instrument" is read as free text rather than as the
structured code, that is M2 and a separate decision that updates AC4's expectation; it is not approved here.

### 3.3 Q3 — symmetry test (`tests/test_step06_symmetry.py`, 2 tests)

Adopt the honest table. Instrument side `_inst(commencement, effective)`, amendment side `_am(effective)`; all
events are target `p1`, recorded `T1` unless stated.

| # | amendment | instrument | events | expected status | causes L / R |
|---|---|---|---|---|---|
| 1 | unknown | `(unknown, unknown)` | — | `MISSING_COMMENCEMENT` | `("MISSING_AMENDMENT",)` / `("INSTRUMENT_UNKNOWN",)` |
| 2 | known 2023-01-01 | `(known, known)` | — | `KNOWN_COMMENCED` | `()` / `()` |
| 3 | unknown | `(unknown, unknown)` | `e1` known 2023-01-01 | `KNOWN_WITH_UNKNOWN_COMMENCEMENT` | `("MISSING_AMENDMENT",)` / `("INSTRUMENT_UNKNOWN",)` |
| 4 | known 2023-01-01 | `(known, known)` | `e1` recorded `None` | `KNOWN_WITH_UNKNOWN_COMMENCEMENT` | `("EVENT_UNKNOWN",)` / `("EVENT_UNKNOWN",)` |
| 5 | NPA | `(NPA, unknown)` | — | `NOT_APPLICABLE` | `()` / `("INSTRUMENT_UNKNOWN",)` |
| 6 | conditional | `(conditional, unknown)` | — | `CONDITIONAL` | `()` / `("INSTRUMENT_UNKNOWN",)` |

Per row assert `status`, `commencement_date`, `event_ids`, and `condition` equal, and assert each side's
`missing_causes` equals the exact tuple in the table (not merely "the causes differ"). Test 2 (same file) pins the
instrument-only orders as subTests: `(unknown, known)` and `(known, unknown)` →
`KNOWN_WITH_UNKNOWN_COMMENCEMENT`, date `2023-01-01`, `event_ids == ()`, causes `("INSTRUMENT_UNKNOWN",)`, status
neither `KNOWN_COMMENCED` nor `NOT_YET_COMMENCED`. Do not claim symmetry for the two-orders shape: the amendment
has one date and cannot produce it.

### 3.4 Q4 — property test (`tests/test_step06_property.py`, 1 test, 9072 subTests)

**Statement:** for every generated input, if an unknown source is present under the cutoff, then `status` is not
`KNOWN_COMMENCED` and not `NOT_YET_COMMENCED`. `NOT_YET` is included because an unknown source could supply an
earlier date, so "not yet in force" is not guaranteed; STEP05 already suppresses it for the mixed case.

**Generator axes** (exact product 9×6×6×7×2×2 = 9072, the researcher's measured labels):

- instrument: `none`; `known` = `(known, unknown)` (unknown is the default `effective_date`); `both_known` =
  `(known, known)`; `unknown` = `(unknown, unknown)`; `unk_then_known` = `(unknown, known)`;
  `known_then_unk` = `(known, unknown)` constructed explicitly; `npa` = `(NPA, unknown)`; `cond` =
  `(conditional, unknown)`; `conf` = `(conflicting, unknown)`. Keep all nine: `known` and `known_then_unk` are
  construction-distinct (default vs explicit trailing unknown) and preserve the measured 9072 count.
- amendment: `none`, `known`, `unknown`, `npa`, `cond`, `conf`.
- event: `none`, `known`, `unknown_date`, `recorded_none`, `unknown_kind`, `after_cutoff_unknown`.
- operation (`DELAY_COMMENCEMENT`): `none`, `known`, `missing_date`, `unknown_kind`, `npa`, `cond`, `conf`.
- `known_at ∈ {None, T3}`; `as_of_legal ∈ {None, 2024-06-01}`.

**Unknown-present classifier** (independent of the implementation):

- instrument: either date has `knowledge == UNKNOWN`;
- amendment: `effective_date.knowledge == UNKNOWN`;
- event: `recorded_at is None`, or it is not filtered by `known_at` and (`unknown_date` is true or the date's
  `knowledge == UNKNOWN`);
- operation: `new_effective_date is None` or its `knowledge == UNKNOWN`.

When unknown present, assert `status` is in `{NOT_APPLICABLE, CONDITIONAL, CONFLICTING, MISSING_COMMENCEMENT,
KNOWN_WITH_UNKNOWN_COMMENCEMENT}`; `KNOWN` and `UNKNOWN_COMMENCEMENT` are impossible returns and must not appear.
Also assert `KNOWN_WITH_UNKNOWN_COMMENCEMENT ⇒ missing_causes != ()`, and `MISSING` with empty causes ⇒ reason is
the no-information text.

**Declared exclusions:** `BEFORE_RECORD` is not generated, and invalid textual injection is not generated.
`_legal_date_kind` maps `BEFORE_RECORD` to `KNOWN_COMMENCED` even when `value is None`, so the existing
`assert chosen.value is not None` can trip; pre-existing, outside R1, recorded as residual RES-3. **Runtime:** 9072
raw `commencement_of` calls measured ~0.03 s on this tree; the unittest form with fixture construction and subTests
is expected under 3 s, with a 10 s hard budget. If it exceeds the budget, profile the fixture construction; do not
shrink the generator silently.

### 3.5 Q5 — caller audit (`tests/test_step06_caller_audit.py`, 7 tests)

Allowlist shape and the only current entry:

```python
ALLOWED: tuple[tuple[str, int, str, str], ...] = (
    (
        "amendments.py",
        <N>,  # exact line of `res = commencement_of(` after this slice's edits
        "commencement_of",
        "replay wiring: the only production call site; the gate does not cover new callers",
    ),
)
```

Rules:

- Scan `src/temporal_engine/**/*.py` recursively; report paths relative to the package root. Today the package is
  flat, so this is identical to the prototype, but it removes a future blind spot at zero cost.
- Covered forms: bare `Name`, alias (`from .amendments import commencement_of as _co`; match the module with
  `module.endswith("amendments")` so the absolute form is covered too), `Attribute` (`am.commencement_of`), and
  literal `getattr(am, "commencement_of")`.
- `import *` from an amendments module is a **hard error**: the binding cannot be audited. Remaining documented
  limits: assignment alias (`f = commencement_of`), variable `getattr`, and wrapper indirection in another module.
  A test asserts non-detection for those, so the limits are pinned rather than implied.
- Any call site not in `ALLOWED` fails with `file:line: call to commencement_of is not allowlisted`.
- Any entry with no matching call fails as stale; duplicate entries fail; an empty reason fails.
- **Line-pin rule.** The integer must equal the post-edit call line. This slice adds roughly 20 lines above 1836,
  so Ember must, after the edits, run
  `grep -n "res = commencement_of(" temporal-engine/src/temporal_engine/amendments.py` and write that integer in
  the same change. Never copy an integer from this document. The stale failure message must name the entry and say
  the line moved and must be updated in the same commit. This fragility is deliberate; it is the price of pinning
  an exact site.
- New test file only; no existing test is edited. The repository test asserts `_audit(repo_sources(), ALLOWED) ==
  []`; the other six tests feed synthetic sources to the scanner (unknown, alias, attribute, literal `getattr`,
  stale entry, star import + documented limits).

### 3.6 Q6 — scope, counts, residuals

**Writes:** `temporal-engine/src/temporal_engine/amendments.py` (Q1 block, field, cause additions, seven
`missing_causes=causes` kwargs, dedup key); the four new test files below; this decision. **Untouched:**
`commencement.py` (enum and gate unchanged), `query.py`, `temporal.py`, `domain.py`, `api.py`, `storage.py`,
`openapi.json`, migrations, `_merge_correction`. No commit/push/PR/merge.

**N = 20, suite 496 → 516.** Exact pins for `test_step06_instrument_unknown.py`
(`UNKNOWN = LegalDate.unknown()`; known dates via `LegalDate.known`; `known_at=T3` where an event exists):

| test | instrument (`commencement`, `effective`) or input | status | date | event_ids | causes |
|---|---|---|---|---|---|
| `test_instrument_unknown_then_known` | `(UNKNOWN, known 2023-01-01)` | `KNOWN_WITH_UNKNOWN_COMMENCEMENT` | 2023-01-01 | `()` | `("INSTRUMENT_UNKNOWN",)` |
| `test_instrument_known_then_unknown` | `(known 2023-01-01, UNKNOWN)` | `KNOWN_WITH_UNKNOWN_COMMENCEMENT` | 2023-01-01 | `()` | `("INSTRUMENT_UNKNOWN",)` |
| `test_instrument_both_unknown_is_missing` | `(UNKNOWN, UNKNOWN)` | `MISSING_COMMENCEMENT` | `None` | `()` | `("INSTRUMENT_UNKNOWN",)` |
| `test_instrument_both_unknown_with_unknown_event` | `(UNKNOWN, UNKNOWN)` + event `e1` recorded `None` | `MISSING_COMMENCEMENT` | `None` | `()` | `("EVENT_UNKNOWN", "INSTRUMENT_UNKNOWN")` |
| `test_instrument_second_unknown_preserves_not_yet_date` | `(known 2025-01-01, UNKNOWN)` + event `e1` known 2025-01-01 + `as_of_legal=2024-06-01` | `KNOWN_WITH_UNKNOWN_COMMENCEMENT` | 2025-01-01 | `("e1",)` | `("INSTRUMENT_UNKNOWN",)` |
| `test_known_conflicting_second_date_unchanged` | `(known 2023-01-01, conflicting)` | `KNOWN_COMMENCED`; with `as_of_legal=2022-01-01` → `NOT_YET_COMMENCED` | 2023-01-01 | `()` | `()` |
| `test_known_npa_second_date_unchanged` | `(known 2023-01-01, NPA)` | `KNOWN_COMMENCED` | 2023-01-01 | `()` | `()` |
| `test_known_conditional_second_date_unchanged` | `(known 2023-01-01, conditional)` | `KNOWN_COMMENCED` | 2023-01-01 | `()` | `()` |
| `test_no_information_missing_has_empty_causes` | `commencement_of("p1")` | `MISSING_COMMENCEMENT` | `None` | `()` | `()`; reason is the no-information text |
| `test_instrument_conflicting_first_keeps_unknown_cause` | `(conflicting, UNKNOWN)` | `CONFLICTING` | `None` | `()` | `("INSTRUMENT_UNKNOWN",)` |

The mixed rows pin the exact M0 reason (`"known commencement date; unknown commencement sources present"` or the
`as_of_legal` variant); the MISSING rows pin `"commencement date unknown"`; the known rows pin
`"known commencement date"`; test 10 pins `"conflicting commencement information"`.

**Inventory:**

- `tests/test_step06_instrument_unknown.py` (10): `test_instrument_unknown_then_known`,
  `test_instrument_known_then_unknown`, `test_instrument_both_unknown_is_missing`,
  `test_instrument_both_unknown_with_unknown_event`, `test_instrument_second_unknown_preserves_not_yet_date`,
  `test_known_conflicting_second_date_unchanged`, `test_known_npa_second_date_unchanged`,
  `test_known_conditional_second_date_unchanged`, `test_no_information_missing_has_empty_causes`,
  `test_instrument_conflicting_first_keeps_unknown_cause`.
- `tests/test_step06_symmetry.py` (2): `test_amendment_instrument_symmetry`,
  `test_instrument_only_order_cases`.
- `tests/test_step06_property.py` (1): `test_no_known_or_not_yet_when_unknown_present`.
- `tests/test_step06_caller_audit.py` (7): `test_repo_call_sites_match_allowlist`,
  `test_unlisted_name_call_is_reported`, `test_aliased_import_call_is_reported`,
  `test_attribute_call_is_reported`, `test_literal_getattr_call_is_reported`,
  `test_stale_allowlist_entry_fails`, `test_star_import_is_a_hard_error_and_limits_are_pinned`.

**Residuals declared this slice (no widening):**

- **RES-1 — instrument NPA/conditional/conflicting precedence unchanged.** `(NPA, unknown)` stays
  `NOT_APPLICABLE`; the cause code is recorded but does not change the status.
- **RES-2 — the gate still ignores instrument fields.** `commencement_gate` is untouched; its condition/knownness
  behaviour is not statically testable, so the AST audit is the only guard against a new production caller.
- **RES-3 — `BEFORE_RECORD` assert risk.** `_legal_date_kind` returns `KNOWN_COMMENCED` for `BEFORE_RECORD` even
  with `value is None`; `assert chosen.value is not None` can fail. Pre-existing; excluded from the generator; not
  fixed here.
- **RES-4 — cutoff semantics.** A source recorded after `known_at` contributes nothing and therefore no cause code;
  that matches "not known yet" and is pinned by the generator's after-cutoff axis.
- **RES-5 — causes on CONFLICTING/NPA/CONDITIONAL.** All seven sites record codes even when the status was decided by
  precedence; the field describes source state, not the deciding reason. Truthful but new observable surface; no
  current consumer.
- **RES-6 — no-information MISSING has empty causes.** Adding a `NO_COMMENCEMENT_INFORMATION` code is rejected: it
  would turn the field into "why missing" and is not needed for the instrument/amendment distinction.
- **RES-7 — dedup inclusion is defensive.** No measured input makes two same-target results differ only by causes,
  so no behavioural test can construct the collision; inclusion is per the lead's decision, one line, measured
  green.
- **RES-8 — M2/free-text reading.** The approved design satisfies "reason naming instrument" structurally
  (`missing_causes` contains `INSTRUMENT_UNKNOWN`), not in the free-text `reason`. A free-text mandate is a
  separate decision with an AC4 pin update.

## 4. RATIONALE

1. **`sym_uo` is the only measured variant that closes R1 without widening.** `min` leaves 320 `(known, unknown)`
   violations; `sym` fixes them but turns `(known, conflicting)` into `CONFLICTING`; `sym_uo` reaches 0/9072 while
   all pinned cases keep `KNOWN_COMMENCED`.
2. **A field is measurable; free text is not.** `res.missing_causes == ("INSTRUMENT_UNKNOWN",)` is structural
   equality, survives wording changes, and breaks nothing. M1 breaks six existing STEP05 pins; M2 breaks AC4 under
   both symmetric variants.
3. **All seven sites make "never silently empty" testable.** With the field populated at every return, the
   invariant `missing_flag ⇔ causes != ()` holds, and the only empty MISSING is the no-information branch, which
   is named by its reason. Mixed-only population would leave a CONFLICTING/NPA/CONDITIONAL result with an unknown
   source and an empty field.
4. **The dedup key is cheap and prevents a silent merge.** Even if not reachable today, results differing only by
   cause codes must not collapse; one key element is the whole cost.
5. **The audit is the governance mechanism, not the gate.** The expert's criterion is an explicit allowlist line
   in the same commit; the gate cannot express "a new caller exists", so the AST scan plus stale-entry failure is
   the only testable form. Tightening star imports closes a detectable hole; the remaining limits are pinned.
6. **(د) would encode source identity in the status.** It needs a new enum member, precedence rules, and loses
   composition (instrument + event in one result); the cause tuple already carries the identity at lower cost.

## 5. RISKS

- **Intended behaviour change.** Any instrument with a known commencement and the default unknown `effective_date`
  moves from `KNOWN_COMMENCED` to `KNOWN_WITH_UNKNOWN_COMMENCEMENT` in replay. This is R1's point, measured at
  zero test breakage; any breakage Ember sees is stop-and-report, never a test edit.
- **Line-pin fragility.** Every future edit above the caller fails CI until the integer is updated. The failure
  message must make the fix obvious; the fragility is accepted deliberately.
- **Audit blind spots.** Assignment alias, variable `getattr`, wrapper indirection, and dynamic imports are not
  caught. The star-import hard error is added, but the others remain documented limits (CASE12 parity).
- **New observable field.** `missing_causes` has no consumer today; if one appears, it must treat the tuple as
  unordered-by-source and sorted lexicographically.
- **All-site population.** CONFLICTING/NPA/CONDITIONAL results can carry cause codes that did not decide the
  status; this is intentional (source state vs status), but a consumer must not infer status from causes.
- **Gate divergence.** The gate remains blind to instrument fields; a future gate change that starts reading them
  must re-open the STEP04/05 co-change rule. The audit only covers callers of `commencement_of`.
- **Property is finite.** 9072 combinations are not a proof over all `LegalDate` values; `BEFORE_RECORD` and
  invalid inputs are excluded and declared.

## 6. EXECUTION CONDITIONS

### 6.1 Source hunks

1. Add the field and comment to `CommencementResult` exactly as §3.2.
2. Declare `missing_causes: set[str] = set()` next to `missing_flag`.
3. Add one `.add(...)` at each existing `missing_flag = True` site with the code from §3.2, and in the Q1
   instrument block for `INSTRUMENT_UNKNOWN`.
4. Replace the instrument block with §3.1 verbatim.
5. Insert `causes = tuple(sorted(missing_causes))` before the conflicting check and `missing_causes=causes` in all
   seven `CommencementResult(...)` returns.
6. Add `c.missing_causes` to the dedup key at `:2949` exactly as §3.2.
7. Do not touch any reason string, the sort, `chosen`, the gate, or `_merge_correction`.

### 6.2 Tests

Create the four files with the exact inventory in §3.6, the table and assertions in §3.3, the generator and
statement in §3.4, and the scanner/allowlist in §3.5. Update the allowlist integer after the source edits, in the
same change, from the `grep` output. Existing tests are not edited.

### 6.3 Co-change rules — confirmed not triggered

- `_merge_correction` untouched: STEP03 guard not triggered; no merge-route change.
- Gate logic untouched: `commencement.py` is byte-identical; the STEP04/05 gate↔`commencement_of` rule is
  satisfied by the full suite (including AC10) plus the property test in this slice.
- `query.py:99` untouched and `query.py` untouched; this slice does not need `query.py` at all.
- No existing test edited in meaning; zero breakage measured. New callers are governed by the audit only.

### 6.4 Do-not list

No `sym`, no `min`, no `missing_flag` on NPA/CONFLICTING/CONDITIONAL trailing kinds, no new status, no reason-text
change, no `missing_sources`, no gate/rank/`_BAD_COMMENCEMENT` change, no `_merge_correction`,
`query.py`/`temporal.py`/`domain.py`/`api.py`/`storage.py`/`openapi.json`/migrations/connectors, no real
data/rights/evidence, no existing test edits, no commit/push/PR/merge. `NOT_READY_BLOCKED` and `OWNER_GATE` stay as
they are.

## 7. VALIDATION

Run from `/media/shehab/DATA/Temporal/global-law`.

**Before the first edit**, record the pre-slice hashes (the tree already has STEP01–STEP05 changes; equality, not
these particular values, is the proof):

```bash
git hash-object \
  temporal-engine/src/temporal_engine/commencement.py \
  temporal-engine/src/temporal_engine/query.py \
  temporal-engine/src/temporal_engine/temporal.py \
  temporal-engine/src/temporal_engine/domain.py \
  temporal-engine/src/temporal_engine/api.py \
  temporal-engine/src/temporal_engine/storage.py \
  temporal-engine/openapi.json

python3 - <<'PY'
import hashlib, inspect, sys
sys.path.insert(0, "temporal-engine/src")
from temporal_engine import amendments
print(hashlib.sha256(inspect.getsource(amendments._merge_correction).encode()).hexdigest())
PY

for f in $(git ls-files temporal-engine/tests | grep '\.py$'); do git hash-object "$f"; done | sha256sum
```

**After the edits**, the same commands must return identical values (do not stage the new test files; the tracked
test digest covers existing tests only). Then:

```bash
PYTHONPATH=temporal-engine/src python3 -m unittest discover -s temporal-engine/tests
# expected: Ran 516 tests ... OK  (baseline: Ran 496 ... OK)

PYTHONPATH=temporal-engine/src:temporal-engine/tests python3 -m unittest -v \
  test_step06_instrument_unknown test_step06_symmetry test_step06_property test_step06_caller_audit
# expected: Ran 20 tests ... OK (the property test reports 9072 subtests internally)

python3 -m compileall -q temporal-engine/src

grep -rn "commencement_of(" temporal-engine/src/temporal_engine --include='*.py'
# expected exactly 2 lines: amendments.py:1180 (def) and amendments.py:<N> (the allowlisted call)

grep -n "commencement_of" temporal-engine/src/temporal_engine/query.py
# expected: no output

grep -n "KNOWN_WITH_UNKNOWN_COMMENCEMENT" temporal-engine/src/temporal_engine/commencement.py
# expected: the enum member and the gate docstring sentence only (unchanged file hash is the real proof)

git diff --check
git status --short
```

Acceptance gates: (1) `Ran 516 tests ... OK` with exactly 20 new; (2) symmetry rows and exact cause tuples from
§3.3; (3) property 0 violations over 9072 with the accepted set and invariants; (4) audit green with exactly the
single allowlisted site, plus a green stale-entry unit test; (5) pre/post hashes equal for the untouched files and
`_merge_correction`; (6) no commit/push/PR/merge.

## 8. HUMAN APPROVAL

No owner action is required for this synthetic-only slice. `NOT_READY_BLOCKED` and `OWNER_GATE` are unchanged; no
real data, rights, or evidence is used. Two decisions remain reserved to the owner/lead: (a) if Instinct's "reason
naming instrument" must be free text, that is M2, breaks the AC4 pin, and requires an explicit expectation update —
not authorized here; (b) relaxing the allowlist line pin. Commit, push, PR, and merge remain unauthorized.
