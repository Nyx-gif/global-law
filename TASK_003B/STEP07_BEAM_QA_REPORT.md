PROJECT: Temporal Legal Intelligence Engine (global-law / temporal-engine)
AGENT: Beam Contributor (QA & Integration)
STATUS: DONE — STEP07 independent QA PASS (no code/test changes made)
NEED: None (no owner action; recommend close)

# STEP07 (H2) — Independent QA Report

Scope: verify `amendments.py` + 3 `test_step07_*` files + allowlist line against
`TASK_003B/STEP07_DIRECTOR_DECISION.md` (§3.1–§3.6, §7, §8) and the
research acceptance table. No source, test, or other repository file was
modified by this QA pass; only this report was created.

## 1. §7 command results (literal)

Working directory: `/media/shehab/DATA/Temporal/global-law/temporal-engine`.

1. Full suite:
   - Command: `PYTHONPATH=src python3 -m pytest -q`
   - Result: `546 passed, 9189 subtests passed in 5.32s`

2. The 30 new tests:
   - Command: `PYTHONPATH=src python3 -m pytest -q tests/test_step07_ordering_api.py tests/test_step07_ordering_engine.py tests/test_step07_conflicts_v2.py`
   - Result: `30 passed, 42 subtests passed in 0.08s`

3. Existing pins + caller audit:
   - Command: `PYTHONPATH=src python3 -m pytest -q tests/test_task003b_temporal_integrity.py tests/test_owner_decisions.py tests/test_step06_caller_audit.py`
   - Result: `120 passed, 7 subtests passed in 0.53s`

4. Compile:
   - Command: `python3 -m compileall -q src tests`
   - Result: exit code `0`

5. Whitespace check:
   - Command: `git diff --check` (run from git root `/media/shehab/DATA/Temporal/global-law`)
   - Result: exit code `0`

## 2. Differential replay proof (§7.4)

- Baseline copy: `/tmp/step07_baseline` (pre-edit tree). Probe: `/tmp/h2sim/probe.py`.
- Commands:
  - `PYTHONPATH=/tmp/step07_baseline/src python3 /tmp/h2sim/probe.py > /tmp/step07_before.json` (exit 0)
  - `PYTHONPATH=src python3 /tmp/h2sim/probe.py > /tmp/step07_after.json` (exit 0)
- Projection: dropped `order`, `order_error`, `detect_conflicts`, `conflicts` from both JSONs;
  hashed each scenario payload with `sha256(json.dumps(projected, sort_keys=True))`.
- Result: differing scenarios = `['retro_replace']` only; 18/19 digests identical.
  - `retro_replace` before: `60dfbd9c35d3e29b13a452012aaa5ee73038ec696d040843b4899adce6006ebe`
  - `retro_replace` after:  `2cbc374a86a547e349840d1bb37fe0662eb6df2368c918f60809536054d046e8`

### retro_replace behaviour, literal

Before (baseline):
- applications: `replace` = `APPLIED` (NONE), `retro` = `CONFLICT` (CONFLICTING_SOURCES)
- conflicts: `retroactive-old-text-mismatch:p1:retro` / `OLD_TEXT_MISMATCH` (op `retro`)
- provisions: text becomes `... replaced`
- versions: base closes at 2020-06-01; `p1@replace` version appended

After (current):
- applications: `replace` = `CONFLICT`, `retro` = `CONFLICT` (both CONFLICTING_SOURCES)
- conflicts: `same_slot_ambiguous:p1:replace:retro` / `SAME_SLOT_AMBIGUOUS` (ops `replace`, `retro`)
- provisions: text stays `... original`
- versions: only base version remains

This matches the approved cost in §2.9/§3.6: REPLACE no longer silently wins.

## 3. Test audit vs §3.6 / §8 (literal values)

- `test_step07_ordering_api.py` (15): verified `EQUAL` only for identical DAY dates
  (including self); YEAR/DAY and MONTH/DAY overlaps unorderable with
  `OVERLAPPING_RANGE`; MONTH/YEAR coarse spans equal only if same period (not equal
  relation); `legal_order` absent from date relation; non-concrete causes visible
  (UNKNOWN/CONDITIONAL/CONFLICTING/NOT_APPLICABLE/BEFORE_RECORD); cause priority;
  `total()` tiebreak reduces to `operation_sort_key` for DAY; decided pairs
  respected in `ordered`; deterministic and input-order independent; `fully_ordered`;
  wrappers return lists equal to `total()`.
- `test_step07_ordering_engine.py` (5): NOMINAL = `effective_order_date`;
  ADJUSTED retro/commencement/set-effective branches; correction never moves;
  gate cache reused (shared memo key `(target_id, known_at isoformat)`).
- `test_step07_conflicts_v2.py` (10): rows (a) `SAME_SLOT_AMBIGUOUS`, (a') no conflict,
  (b) no conflict, (b') `SAME_SLOT_UNORDERABLE`, (c)/(c') `SAME_SLOT_UNORDERABLE`,
  (d) `CONFLICTING_EFFECTIVE_DATES` (H6), identical-effect exemption `[]`,
  repeal-before-text `SAME_SLOT_INCOMPATIBLE`, repeal+replace same date
  `SAME_SLOT_AMBIGUOUS`, different baseline no conflict, UNKNOWN not a conflict,
  other causes conflicts, retro_replace replay cost.
- Acceptance table rows (retro/delay/year_day/year_year/unknown/conditional) all
  pinned with literal ids and causes; pair ids lexicographic; `relation()` inverse
  verified (BEFORE↔AFTER, same cause; UNORDERABLE same cause).
- N = 30 (15+5+10) matches §3.6.

## 4. Independent probes (/tmp)

- MONTH spans are end-exclusive: Jan `[2023-01-01, 2023-02-01)`,
  Jun `[2023-06-01, 2023-07-01)`, Dec `[2023-12-01, 2024-01-01)`; YEAR
  `[2023-01-01, 2024-01-01)`; DAY `[v, v+1d)`.
- `relation()` antisymmetric on decided and unorderable pairs (same cause).
- `total(TIEBREAK)` on mixed known/unknown/overlapping keeps decided pairs
  ordered before unorderable unknowns; unorderable known overlaps sort by span.
- `detect_conflicts` on two same-slot ops with different `legal_order` and equal
  adjusted date → `()` (modification, not conflict).
- UNKNOWN pair → unorderable only, never a conflict; other non-concrete causes
  produce `SAME_SLOT_UNORDERABLE`.
- Public wrappers: `order_operations`/`sort_operations`/`ordered_operations` all
  default to ADJUSTED and agree with `operation_partial_order(...).total()`.
- Replay and public door share one engine: replay calls
  `operation_partial_order(... ADJUSTED ...).total(TIEBREAK)` and
  `operation_ordering_date(... ADJUSTED ...)`; no `_adjusted_sort_key` remains.

## 5. Scope-claim verification (§7.5–§7.8)

- Untouched modules identical to baseline:
  `commencement.py`, `temporal.py`, `query.py`, `domain.py` → no diff.
- No gate / no merge-correction diff: grep over the amendments diff for
  `def commencement_gate`, `_merge_correction`, `KNOWN_WITH_UNKNOWN_COMMENCEMENT`,
  `COMMENCEMENT_TYPES *=` → no output.
- `KNOWN_WITH_UNKNOWN_COMMENCEMENT` hits: 4
  (`amendments.py:1494`, `amendments.py:1667`, `commencement.py:42`,
  `commencement.py:85`).
- `grep -n "res = commencement_of("` → `2157` (definition at `1472`);
  allowlist in `test_step06_caller_audit.py` = `2157` (was `1863`), test passes.
- `_merge_correction` sha256 = `67011eec05231f1e8545e3cb538854814a67633ba9120e4d5cb4c9bcd622f6a6`
  (unchanged vs baseline and vs the STEP06 declared value).
- Tracked tests: all 26 other test files byte-identical to baseline; only
  `test_step06_caller_audit.py` changed, and only the allowlist integer line
  (`1863` → `2157`).
- `diff -rq` (baseline vs current, ignoring bytecode):
  - `src`: only `src/temporal_engine/amendments.py` differs.
  - `tests`: only `test_step06_caller_audit.py` plus the three new
    `test_step07_*.py`.
- `__all__` includes all 8 new names; nothing removed (46 entries).

## 6. Verdict by group

- API / `PartialOrder`: PASS — shape, enums, `relation()`, `total()`, `fully_ordered`,
  wrappers and canonical identity order all pinned and passing.
- Engine (`operation_ordering_date`): PASS — one shared ADJUSTED engine, NOMINAL opt-out,
  gate cache reused, corrections never move.
- Conflicts v2: PASS — all rows, H6 retained, identical-effect exemption, repeal-first,
  UNKNOWN unorderable-only, H6 on adjusted dates.
- Differential replay: PASS — 18/19 identical; only approved `retro_replace` change.
- Scope: PASS — only amendments.py + 3 new tests + allowlist integer; four frozen
  modules untouched; gate/merge-correction untouched.

## 7. Defect log

No defects found. All §7 commands pass, all 30 new tests pass, differential proof
matches the approved set (18/19), and scope claims hold exactly.

## 8. Recommendation

Close STEP07 (H2). No blockers, no follow-up edits required; no owner decision
needed (`OWNER_DECISIONS_REQUIRED.md` unchanged).
