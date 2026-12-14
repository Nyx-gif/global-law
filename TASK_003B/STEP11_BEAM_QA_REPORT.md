PROJECT: Temporal Legal Intelligence Engine (global-law / temporal-engine)
AGENT: Beam Contributor (QA & Integration, STEP11-D12 independent re-verification)
STATUS: DONE — no code or test changes made; report only
NEED: None from owner; lead review of this report and the working tree before any commit

# STEP11 (D12) independent QA report

Re-verified from scratch on the current working tree. No repository file was modified except this report; `/tmp` probes and `/tmp/step11_mutant_ocr.py` were used for mutant reproduction. Baselines used: `/tmp/step10/temporal-engine` (STEP10-era tree) and `/tmp/step08_replay_golden.old.json`.

## 1. Validation commands (literal)

Working directory for pytest/compileall: `global-law/temporal-engine`.

```text
$ PYTHONPATH=src python3 -m pytest -q
595 passed, 9236 subtests passed in 7.40s
```

```text
$ PYTHONPATH=src python3 -m pytest -q tests/test_step07_conflicts_v2.py tests/test_step11_slot_address.py tests/test_step08_replay_golden.py tests/test_step06_caller_audit.py
32 passed, 36 subtests passed in 1.69s
```

```text
$ PYTHONPATH=src python3 -m pytest -q -k a12
7 passed, 588 deselected in 3.27s
```

```text
$ python3 -m compileall -q src tests
exit 0
```

```text
$ git diff --check
exit 0
```

```text
$ python3 -m unittest discover -s tests   # run in global-law/
Ran 638 tests in 425.940s
OK (skipped=159, expected failures=2)
```

Caller-audit pin:

```text
$ grep -n "res = commencement_of(" src/temporal_engine/amendments.py
1727:        res = commencement_of(
```

Observed pin value in `tests/test_step06_caller_audit.py`: `ALLOWED ... 1727` (matches grep). `query.py:99` is `retrieve_provision_as_of(...)` and is unchanged relative to `/tmp/step10` (identical file). `_position_slot`, `_positions_overlap`, and `_METADATA_SLOT_LABELS` are absent from `src/` and `tests/` (grep returned no matches). `api.py` is byte-identical to `/tmp/step10/temporal-engine/src/temporal_engine/api.py`.

## 2. Verdict by group

### 2.1 Model (Q1) — PASS
- `domain.py` adds `import unicodedata`, `_SLOT_LEVELS = ("article","paragraph","item","letter")`, `_normalize_slot_label` (NFKC → Arabic-Indic U+0660–U+0669 → ASCII → strip → casefold), `AddressSource(EXPLICIT, DERIVED)`, `SlotRelation`, frozen `SlotAddress` with ascending/unique level validation and empty-label/unknown-level rejection, and `WHOLE_TARGET = SlotAddress(())`.
- `AmendmentOperation` appends `slot_address`/`address_source` at class end with pairing, type, repeal/whole-target, and metadata-operation validation exactly as Q1.2.
- Tests 1–6 in `test_step11_slot_address.py` exercise rejection, normalization, pairing, repeal/metadata rules, and the Q2.1 matrix; all pass.

### 2.2 Rule v3 (Q2) — PASS
- `_slot_relation` implements absorption: repeal or `SlotAddress(())` contains any address on the same target; two wholes are `EQUAL`; unaddressed non-repeal is `UNKNOWN`; metadata is field-level (`DISJOINT` except against repeal/whole target). Gap/missing leading level returns `UNKNOWN`, never wildcard.
- `detect_conflicts` v3 control flow matches Q2.3, including identical-effect exemption before the slot judgment and `OrderingCause.UNKNOWN` pass-through.
- OCR-variant mutant reproduction in `/tmp/step11_mutant_ocr.py` confirms the textual-identity mutant misses the pair (`[]`), while the structural engine returns `SAME_SLOT_AMBIGUOUS` (test 7). Reverse pair (different paragraphs, identical `old_text`) returns no conflict and no H6 under structure, whereas the textual mutant returns `CONFLICTING_EFFECTIVE_DATES` (verified in `/tmp`). Containment (whole article vs paragraph) returns `SAME_SLOT_AMBIGUOUS` (test 9).

### 2.3 Third state / gate (Q3) — PASS
- Conflict constructors and provisional suffix logic match Q3.1; `_slot_unknown_conflict` always `POSSIBLE_CONFLICT`.
- Single gate branch and `conflicted_op_ids`/`decided_op_ids`/`possible_op_ids` split match Q3.2; an op in both decided and possible conflicts resolves to `CONFLICT`.
- Aggregate splits decided vs possible and reports `UNRESOLVED_AMENDMENT` for hold-only replays.
- Test 10 (`same_slot` unaddressed) asserts `SLOT_UNKNOWN`, both applications `UNRESOLVED`/`POSSIBLE_CONFLICT`, no new version, original text intact, aggregate `UNRESOLVED_AMENDMENT`. Test 11 asserts `SAME_SLOT_AMBIGUOUS_PROVISIONAL` for a DERIVED participant. Both pass.
- `query.py` and `api.py` unchanged; no API shape change.

### 2.4 H6 hybrid (Q4.2) — PASS
- `_h6_group` uses `("address", slot_address)` when present else `("text", old_text)`; mixed tags never group.
- Sort key is `(target, legal_order, tag, repr(value))`, avoiding unorderable `SlotAddress`.
- `test_h6_retained_on_adjusted_dates` remains intended: `NOMINAL -> SAME_SLOT_AMBIGUOUS`, default/adjusted -> `CONFLICTING_EFFECTIVE_DATES`. H6 tests pass.

### 2.5 Test migration (Q4.3) — PASS
- `tests/test_step07_conflicts_v2.py`: only the seven named methods plus `test_h6_retained_on_adjusted_dates` gained explicit addresses; `_replace`/`op` gained `slot_address=`/`address_source=` passthrough. Assertions, kinds, ids, descriptions, and subtest counts are unchanged (diff against `/tmp/step10` shows only address additions and helper passthrough).
- Caller-audit pin recomputed to `1727` and written; no other edit in that file.
- Four golden scenario builders in `tests/step08_scenarios.py` remain unaddressed (end-to-end hold cohort).

### 2.6 Golden regeneration (Q4.4) — PASS
- Exactly four scenarios differ: `retro_replace`, `year_precision`, `same_slot`, `recorded_order`. All other 15 scenarios are byte-identical.
- In each of the four, only the five approved paths changed: `applications[*][1]` CONFLICT→UNRESOLVED, `applications[*][2]` CONFLICTING_SOURCES→POSSIBLE_CONFLICT, `conflicts[0]` and `detect_conflicts[0]` renamed to `slot_unknown:...`/`SLOT_UNKNOWN`, and `uncertainty` CONFLICTING_SOURCES→UNRESOLVED_AMENDMENT.
- Legal-projection check (Q4.4) returned: `legal projection identical for 19 scenarios`. No change to `provisions`, `versions`, `order`, `renumbered`, `moved`, `commencement`, `resolver`, `applications[*][0]`, or `applications[*][3:]`.

### 2.7 Storage (Q5) — PASS
- `migrations/001_initial.sql` adds nullable `slot_address TEXT`, `address_source TEXT` after `recorded_at`; rollback unchanged (drops the table).
- `storage.py` adds codec `_encode_slot_address`/`_decode_slot_address`, writer columns (35→37, both appended), reader fields with `AddressSource(text)`, and two `ALTER TABLE ... ADD COLUMN` blocks on old-DB open following the `recorded_at` pattern.
- Independent probe confirmed: NULL round-trips to `None`; `SlotAddress(())` round-trips to `"[]"` and back to `SlotAddress(())`; addressed pairs round-trip normalized; old schema opens, gains both columns, and reads `None/None`. Tests 12–13 pass.

## 3. Scope and hashes (Q6.1) — PASS
STEP11 delta versus `/tmp/step10/temporal-engine` is exactly the eight Q6.1 files plus the new test file:
- `src/temporal_engine/domain.py`
- `src/temporal_engine/amendments.py`
- `src/temporal_engine/storage.py`
- `migrations/001_initial.sql`
- `tests/test_step06_caller_audit.py`
- `tests/test_step07_conflicts_v2.py`
- `tests/test_step11_slot_address.py` (new)
- `tests/fixtures/step08_replay_golden.json`

`migrations/001_initial.rollback.sql`, `query.py` (incl. line 99), `api.py`, `openapi.json`, `tests/step08_scenarios.py`, and `tests/generate_step08_replay_golden.py` are unchanged by this slice. The broader `git diff --name-only` lists additional files, but those are pre-existing uncommitted changes from STEP01–10 (identical to `/tmp/step10` for `query.py`, `api.py`, and `rollback.sql`).

## 4. Defect log

No defects found in the STEP11 implementation against Q1–Q6.

Observation (not a code defect): decision §6.3 anticipated `594 passed + 1 skipped`, but the actual suite is `595 passed + 0 skipped` with 9236 subtests. This matches the task claim (`595 passed/9236`) and the decision's own baseline arithmetic is simply off by one skip; no test carries a skip marker, and no assertion was changed to obtain the count.

## 5. Recommendation

Close STEP11-D12 as implemented: all §7 commands pass, golden diff is exactly the approved four-scenario/five-path change, legal projection is identical for all 19 scenarios, storage NULL/`()`/full round-trips and old-DB open work, scope is confined to Q6.1, and no `query.py`/`api.py`/rollback change occurred. Leave the working tree uncommitted for lead review; no commit, push, or PR was performed.