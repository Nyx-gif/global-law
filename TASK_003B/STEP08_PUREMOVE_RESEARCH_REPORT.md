PROJECT: Temporal Legal Intelligence Engine
AGENT: SubQ Savant (Research — design evidence, STEP08 pure move)
STATUS: تم — البحث والمحاكاة الكاملة منفذان في /tmp؛ لم يُعدَّل كود أو اختبار في المستودع، والملف الوحيد الجديد هو هذا التقرير
NEED: قرار المدير على مصفوفة §7 — توصيتي (أ-B). لا حاجة لإجراء من المالك

# STEP08_PUREMOVE_RESEARCH_REPORT.md

Research only. No source, test, or data file of `temporal-engine` was modified and no commit was
made. Every simulation lives under `/tmp/step08` on copies of
`/media/shehab/DATA/Temporal/global-law/temporal-engine`; the repository tree was read and its
suite re-run once.

Baseline re-run before researching, with the uncommitted STEP01–07 changes present:

```
cd global-law && PYTHONPATH=temporal-engine/src python3 -m unittest discover -s temporal-engine/tests
Ran 547 tests in 1.103s
OK
```

Branch `fix/task-003b-temporal-integrity` @ `3dbc3ebe9e4`; STEP01–07 uncommitted. The working tree
carries changes I did not make and did not touch (`amendments.py`, `domain.py`, `query.py`,
`temporal.py`, `test_task003b_temporal_integrity.py`, plus the untracked STEP modules/tests and the
TASK_003B reports). This report was written beside them.

---

## 0. Summary

1. **The correction closure is 17 symbols / 453 lines and has not changed content since HEAD.**
   Re-measured from the AST (decorator-aware): `REPLAY_EPOCH`, `Conflict`, `Correction`,
   `CorrectionResolution`, `effective_order_date`, `operation_sort_key`, `_CORRECTION_FIELDS`,
   `_OPERATION_FIELD_NAMES`, `_field_str`, `_correction_sort_key`, `_operation_recorded_at`,
   `_operation_dedup_key`, `_merge_correction`, `apply_corrections`, `resolve_corrections`,
   `correct_operation`, `_op_evidence`. All 17 hash identically to `HEAD`; all 17 hash
   identically after extraction into a new module (byte-identical move, §1.3/§4.2).
2. **STEP03's map is stale by position only.** STEP01–07 moved the map by +9 lines at
   `REPLAY_EPOCH`, +13 at `effective_order_date`, −1 around `_CORRECTION_FIELDS`, and +255 from
   `_operation_dedup_key` onward (the STEP07 ordering/PartialOrder block). Content hashes prove
   the definitions themselves were untouched. Never copy STEP03's line numbers.
3. **Only 6 of the 17 are shared helpers** used by `amendments` outside the correction code:
   `effective_order_date`, `operation_sort_key`, `_op_evidence`, `_operation_dedup_key`,
   `_operation_recorded_at`, `REPLAY_EPOCH`. `Conflict` and `Correction` are shared result types
   (`detect_conflicts`, `ReplayResult`), not helpers. The remaining 9 are correction-only.
4. **Two phases, measured green separately.** Phase 1 (helpers → `temporal.py`): 547 tests OK,
   19/19 golden scenarios identical, caller-audit line 2157→2103. Phase 2 (`corrections.py`):
   547 tests OK, 19/19 golden, caller-audit line →1707. A one-phase variant is also green but
   leaves ordering helpers in `corrections` and STEP07 tests importing them through
   `amendments` (§7, option ب).
5. **Import DAG proven in subprocesses**: `corrections` pulls `domain`+`temporal` (and
   `commencement` transitively) and never `amendments`; `temporal` never pulls `corrections`;
   `amendments` pulls both. No cycle in any variant.
6. **A real golden exists.** The 19 probe scenarios serialized to a full JSON projection
   (versions/applications/provisions/conflicts/uncertainty/renumbered/moved + ordered list +
   spans + unorderable pairs + all pairwise relations + `detect_conflicts`) pass on the current
   code and on every moved variant, fail on two injected deviations (conflict kind → 3 scenario
   failures; ordering key → 2), and regenerate byte-identically across runs and hash seeds.
7. **Recommendation: option (أ-B)** in §7 — two commits: 6 shared helpers to `temporal.py`, then
   `corrections.py` owning the correction resolver and its result types, with
   `amendments → corrections` for `apply_corrections`/`_merge_correction` and tests moved to the
   true homes. Option (أ-A) is the literal alternative if the result dataclasses count as
   "helpers": +34 lines in `temporal.py`, −33 in `corrections.py`, otherwise identical.

---

## 1. Current closure map of `apply_corrections` (after STEP07)

### 1.1 Method

`/tmp/step08/closure.py` parses the current `amendments.py`, walks the transitive `Name`-load
closure from the four resolver roots, and reports spans and every reference outside the closure
definitions. Spans below are decorator-aware (a `@dataclass` line belongs to its class), measured
on the current tree, not copied from STEP03.

### 1.2 Exact spans

| Symbol | Lines | Span length | Role |
|---|---|---|---|
| `REPLAY_EPOCH` | 147 | 1 | deterministic epoch = `MIN_TRANSACTION_TIME` |
| `Conflict` | 229–241 | 13 | conflict record (shared with detect/replay) |
| `Correction` | 244–259 | 16 | correction record (shared with `ReplayResult`) |
| `CorrectionResolution` | 262–269 | 8 | resolver result |
| `effective_order_date` | 375–385 | 11 | ordering date |
| `operation_sort_key` | 393–411 | 19 | total ordering key |
| `_CORRECTION_FIELDS` | 423–434 | 12 | overridable fields |
| `_OPERATION_FIELD_NAMES` | 436 | 1 | field whitelist |
| `_field_str` | 440–447 | 8 | value rendering |
| `_correction_sort_key` | 450–455 | 6 | correction ordering |
| `_operation_recorded_at` | 458–462 | 5 | recorded time |
| `_operation_dedup_key` | 736–749 | 14 | duplicate-id key |
| `_merge_correction` | 787–852 | 66 | merge engine |
| `apply_corrections` | 855–1097 | 243 | resolver |
| `resolve_corrections` | 1100–1101 | 2 | public wrapper |
| `correct_operation` | 1104–1124 | 21 | single-correction wrapper |
| `_op_evidence` | 1136–1142 | 7 | evidence ids |
| **Total** | | **453** | |

`_operation_known_at` (465–477) is **not** in the closure; it is replay-only and stays.

### 1.3 Drift against STEP03 (§1.2 there)

STEP03 reported 454 lines and older spans. Re-measured deltas:

| Symbol | STEP03 | Now | Delta |
|---|---|---|---|
| `REPLAY_EPOCH` | 138 | 147 | +9 |
| `effective_order_date` | 362 | 375 | +13 |
| `_CORRECTION_FIELDS` | 424 | 423 | −1 |
| `_operation_dedup_key` | 481 | 736 | +255 |
| `apply_corrections` | 600–842 | 855–1097 | +255 |
| `_op_evidence` | 881 | 1136 | +255 |

The +255 block is the STEP07 ordering API (`PartialOrder`, `operation_partial_order`, …)
inserted before `_operation_dedup_key`. Content evidence: comparing AST segments against
`git show HEAD:temporal-engine/src/temporal_engine/amendments.py`,
all 17 closure symbols are **UNCHANGED** since HEAD (checked one by one; SHA-256 prefixes
recorded in `/tmp/step08` run output). STEP03's 454 vs today's 453 is a counting difference (blank/trailing
lines and decorators), not a semantic one.

### 1.4 Consumers per symbol

"Outside" = references in `amendments.py` outside the closure definitions. No non-test module
other than `amendments.py` references any of these symbols (`temporal.py` only mentions
"Conflict"/"Correction" in comments; `query.py`/`api.py`/`commencement.py`/`domain.py` none).

| Symbol | Consumers in amendments (outside) | Tests importing it |
|---|---|---|
| `REPLAY_EPOCH` | `replay_amendments`:1985, `apply_operation`:3820 | — |
| `Conflict` | `ReplayResult`:340; `_same_slot_conflict`:1294,1296; `detect_conflicts`:1314,1324,1375; `resolve_conflict_as_authorized_reviewer`:1392,1402; `replay_amendments`:2144; `_apply_operation`:3557,3617,3649 | `test_final_closure_regressions.py:14`, `test_owner_decisions.py:10` |
| `Correction` | `ReplayResult`:341 | — |
| `CorrectionResolution` | — (return type of `apply_corrections`, used by `correct_operation`) | — |
| `effective_order_date` | `_effective_known`:389; `operation_ordering_date`:575; `replay_amendments`:2240; `apply_operation`:3908 | `test_step07_ordering_engine.py:19` (+7 uses) |
| `operation_sort_key` | `operation_partial_order`:698; `replay_amendments`:2485,2638 | `test_step07_ordering_api.py:23` (+1 use) |
| `_CORRECTION_FIELDS` | — | — |
| `_OPERATION_FIELD_NAMES` | — | — |
| `_field_str` | — | — |
| `_correction_sort_key` | — | — |
| `_operation_recorded_at` | `replay_amendments`:2485,2637 | — |
| `_operation_dedup_key` | `replay_amendments`:2112 | — |
| `_merge_correction` | `replay_amendments`:2723,2772 | `test_final_closure_regressions.py:16,173` |
| `apply_corrections` | `resolve_corrections`:1101, `correct_operation`:1110, `replay_amendments`:2119 | — (docstring only in `test_step03_h1s2_correction_parity.py`) |
| `resolve_corrections` | — (public wrapper) | — |
| `correct_operation` | — (public wrapper) | — |
| `_op_evidence` | 13 calls / 8 owners: `validate_operation`:1222; `_same_slot_conflict`:1303×2; `detect_conflicts`:1385×2; `commencement_of`:1560; `_close_and_append_version`:1924; `replay_amendments`:2229,2560; `_apply_operation`:3564,3624,3656; `apply_operation`:3850 | — |

`amendments.__all__` currently advertises `Conflict`, `Correction`, `CorrectionResolution`,
`REPLAY_EPOCH`, `apply_corrections`, `resolve_corrections`, `correct_operation`,
`operation_sort_key`, `effective_order_date` (lines 109–129). No test depends on
`amendments.__all__`; the only star-import is a synthetic source string in
`test_step06_caller_audit.py:219`.

---

## 2. What `corrections` needs from `temporal`, and what `amendments` needs from `corrections`

### 2.1 Already in `temporal.py` (nothing to move for these)

| Helper | Defined | Imported today by |
|---|---|---|
| `MIN_TRANSACTION_TIME` | `temporal.py:172` | `amendments.py:87` |
| `ensure_system_time` | `temporal.py:291` | `amendments.py:88`, `query.py:24` |
| `is_known` | `temporal.py:343` | `amendments.py:89`, `query.py:24`, `test_date_precision_roundtrip.py:26` |

`corrections` reaches them transitively through `REPLAY_EPOCH` (`MIN_TRANSACTION_TIME`),
`_operation_recorded_at` (`ensure_system_time`) and `effective_order_date`/`operation_sort_key`
(`is_known`) in variants A/B; only the one-phase variant C imports them directly.

### 2.2 What `amendments` needs from `corrections` after the move

- `apply_corrections` — `replay_amendments:2119` (and its own wrappers move with it).
- `_merge_correction` — `replay_amendments:2723,2772`.
- In variant B only, also `Conflict` (12 references) and `Correction` (`ReplayResult:341`).

This is a normal internal import, not a public alias: both names leave `amendments.__all__`, and
no assignment `apply_corrections = corrections.apply_corrections` exists.

---

## 3. Phase 1: shared helpers to `temporal.py`

### 3.1 Which symbols are shared

Six pure helpers are used by `amendments` outside the correction code (table §1.4):
`effective_order_date`, `operation_sort_key`, `_op_evidence`, `_operation_dedup_key`,
`_operation_recorded_at`, `REPLAY_EPOCH` (57 definition lines). `Conflict`/`Correction` are
shared result types; `CorrectionResolution` is correction-only.

### 3.2 Measured (phase 1 alone, no `corrections.py`)

`/tmp/step08/phase1.py` copies the engine, moves the symbols with AST spans, rewires imports,
prunes `__all__`, updates the STEP07 test imports and the caller-audit allowlist line, and runs
the full suite.

| Variant | Moved to temporal | `amendments.py` | `temporal.py` | Suite | Golden 19 | Caller line |
|---|---|---|---|---|---|---|
| B1 (helpers only) | 6 helpers, 57 lines | 3951→3897 (−54) | 1582→1655 (+73) | 547 OK | 19/19 | 2157→**2103** |
| A1 (helpers + types) | + `Conflict`/`Correction`, 84 lines | 3951→3868 (−83) | 1582→1689 (+107) | 547 OK | 19/19 | 2157→**2074** |

Zero breakage as expected: `temporal` already imports `AmendmentOperation`, `LegalDate`,
`Mapping`, `dataclass`; the move needs `import dataclasses` (for `_operation_dedup_key`) and
`ExecutionStatus` in the domain import list only when `Correction` moves there (A1). Both commits
are independently reviewable and green.

### 3.3 STEP07 test imports and the "no aliases" rule

`test_step07_ordering_engine.py:19` and `test_step07_ordering_api.py:23` import
`effective_order_date`/`operation_sort_key` from `temporal_engine.amendments`. If `amendments`
plain-imports them from `temporal` for its own use, those imports **keep working** (a module
attribute is a binding, not a re-export declaration). That is exactly the hidden compatibility
surface Instinct's rule targets, even though it is not an alias assignment.

Precise analysis:

- Instinct rejected aliases for `apply_corrections`/`_merge_correction` specifically. A plain
  `from .temporal import effective_order_date` in `amendments` is not an alias; it is the same
  import form `amendments` already uses for `is_known`, `known_date`, `normalize_text`, etc.
- Keeping the STEP07 tests on `amendments` would make the tests depend on an incidental binding.
  Recommendation: edit the two imports to `temporal_engine.temporal` (2 lines), and remove the
  moved names from `amendments.__all__`. Then nothing advertises the old location.
- Under variant B, `Conflict`/`Correction` move to `corrections`, so
  `test_final_closure_regressions.py` and `test_owner_decisions.py` must import them from
  `corrections` (under A from `temporal`), and `_merge_correction` from `corrections` (1 test).

---

## 4. Phase 2: `corrections.py`

### 4.1 Proposed module (variant B, recommended)

- Path: `temporal-engine/src/temporal_engine/corrections.py`.
- Contents: `Conflict`, `Correction`, `CorrectionResolution`, `_CORRECTION_FIELDS`,
  `_OPERATION_FIELD_NAMES`, `_field_str`, `_correction_sort_key`, `_merge_correction`,
  `apply_corrections`, `resolve_corrections`, `correct_operation` (396 definition lines).
- Imports: `domain` (`AmendmentOperation`, `AmendmentOperationType`, `ConflictStatus`,
  `ExecutionStatus`, `LegalDate`), `temporal` (`REPLAY_EPOCH`, `_op_evidence`,
  `_operation_dedup_key`, `_operation_recorded_at`, `effective_order_date`,
  `operation_sort_key`), stdlib (`dataclasses`, `replace`, `Enum`, `Mapping`, `Sequence`).
- `__all__ = ["Conflict", "Correction", "CorrectionResolution", "apply_corrections",
  "resolve_corrections", "correct_operation"]`. `_merge_correction` stays private (the existing
  regression test imports it directly; that is a test coupling to a private name, kept as-is to
  avoid a second semantic change).
- `temporal.__all__` additions (A/B): `REPLAY_EPOCH`, `effective_order_date`,
  `operation_sort_key`; under A also `Conflict`, `Correction`. The three underscore helpers are
  imported cross-module but stay out of `__all__`.

### 4.2 Measured full result

| Variant | Shape | `temporal.py` | `corrections.py` | `amendments.py` | Suite | Golden 19 | Caller line | Test files edited |
|---|---|---|---|---|---|---|---|---|
| A | 2 phases, types→temporal | 1582→1691 (+109) | 424 (new) | 3951→3501 (−450) | 547 OK | 19/19 | 1707 | 5 |
| B | 2 phases, types→corrections | 1582→1657 (+75) | 457 (new) | 3951→3501 (−450) | 547 OK | 19/19 | 1707 | 5 |
| C | 1 phase→corrections | 1582 (0) | 526 (new) | 3951→3501 (−450) | 547 OK | 19/19 | 1707 | 3 |

All three also pass with the golden fixture (§5). The moved definitions are byte-identical:
SHA-256 of each of the 17 AST segments before and after the move matches
(`/tmp/step08` run; e.g. `apply_corrections` `d9ff4b143613…`, `_merge_correction`
`6969eb946a45…`).

### 4.3 Import DAG proof (subprocess)

```
PYTHONPATH=<variant>/src python3 -c "import sys; import temporal_engine.corrections; \
  print(sorted(m for m in sys.modules if m.startswith('temporal_engine'))); \
  assert 'temporal_engine.amendments' not in sys.modules"
```

Output (identical for A, B, C):

```
['temporal_engine', 'temporal_engine.commencement', 'temporal_engine.corrections',
 'temporal_engine.domain', 'temporal_engine.temporal']
```

and importing `temporal_engine.temporal` yields only
`['temporal_engine', 'temporal_engine.commencement', 'temporal_engine.domain',
'temporal_engine.temporal']` (no `corrections`, no `amendments`); importing
`temporal_engine.amendments` pulls both. Final direction:

- `domain.py`: leaf.
- `commencement.py`: imports `domain`.
- `temporal.py`: imports `domain`, `commencement`.
- `corrections.py`: imports `domain`, `temporal` (→ `commencement`).
- `amendments.py`: imports `domain`, `commencement`, `temporal`, `corrections`, `security`.
- `query.py`: imports `domain`, `temporal`; `api.py`: imports `domain`, `query`, `security`.

`domain ← commencement ← temporal ← corrections ← amendments`, `query → temporal`,
`api → query`. No cycle.

### 4.4 Test changes

| File | Change |
|---|---|
| `test_step07_ordering_engine.py:19` | `effective_order_date` → `temporal_engine.temporal` |
| `test_step07_ordering_api.py:23` | `operation_sort_key` → `temporal_engine.temporal` |
| `test_final_closure_regressions.py:14–19` | `Conflict` → `corrections` (A: `temporal`), `_merge_correction` → `corrections`, rest stays |
| `test_owner_decisions.py:10` | `Conflict` → `corrections` (A: `temporal`) |
| `test_step06_caller_audit.py` | allowlist line 2157 → 1707 (phase 1 alone: 2103) |

No other test is affected. `test_a12_6`'s `query.py:99` exemption is unchanged; the selector
audit scans the new module and finds no selector call.

---

## 5. The golden fixture

### 5.1 Location, format, generator

- Fixture: `temporal-engine/tests/fixtures/step08_replay_golden.json` (new `tests/fixtures/`
  directory; unittest discovery ignores non-`test_*.py` data files).
- Test: `temporal-engine/tests/test_step08_replay_golden.py`.
- Generator: `temporal-engine/tests/fixtures/generate_step08_replay_golden.py`, run by hand;
  the test **never** regenerates. The JSON is the source of truth.
- Format: `{scenario_name: full_projection}` for the 19 scenarios, `json.dumps(indent=1,
  sort_keys=True)`. Scenario inputs stay in the test as Python constructors (the probe's
  `base/op/event/scenarios` helpers, synthetic only): the domain objects are type-checked by
  construction, whereas a JSON input decoder would be new untested code inside the oracle. If
  the director wants inputs recorded too, add a `"spec"` section later; the output half is
  already complete.

### 5.2 Exact projection fields

Per scenario, from `replay_amendments` + `order_operations` + `detect_conflicts`:

- `applications`: `[operation_id, status, conflict_status, effective_date.value, knowledge,
  precision, commencement_status]` for every application.
- `conflicts`: `[conflict_id, kind, operation_ids]` from the replay result.
- `provisions`: `[provision_id, original_text, repealed, partial_repeal]`.
- `versions`: `[version_id, original_text, legal_interval.start.value,
  legal_interval.end.value]`.
- `uncertainty`, `renumbered`, `moved`.
- `order`: `ordered` ids, `spans` (`[id, start, end_exclusive, cause]`), `unorderable`
  (`[first, second, cause]`), and `relations` (every pairwise `[a, b, relation, cause]`).
- `detect_conflicts`: `[conflict_id, kind, operation_ids]` from the public detector.

This is deliberately not a behavioural-only projection: ordering (including the unorderable
set) and conflicts are part of the recorded output.

### 5.3 Proof

Generated from the current tree (`/tmp/step08/golden/fixture.json`, 21 156 bytes, 19 scenarios):

- (a) **Passes on current code**: `Ran 2 tests ... OK`.
- **Passes on every moved variant** A1, B1, A, B, C: `OK` each (the pure-move acceptance).
- (b) **Fails on injected deviations** in a copy of the moved tree:
  - rename `SAME_SLOT_AMBIGUOUS` → `SAME_SLOT_AMBIGUOUS_MUT`: 3 scenario failures
    (`recorded_order`, `retro_replace`, `same_slot`);
  - negate `legal_order` in `_order_total_key`: 2 scenario failures (`legal_order_tie`,
    `same_slot_legal_order`).
- (c) **Deterministic**: two generations, one with `PYTHONHASHSEED=12345`, are byte-identical;
  `json.dumps` uses `sort_keys=True`; replay uses `REPLAY_EPOCH` (a constant), never `utc_now`;
  every id/date in the fixture is a literal from the scenario.

### 5.4 Coverage limits

The 19 scenarios cover uncertainty values `EXACT`, `CONFLICTING_SOURCES`,
`UNRESOLVED_AMENDMENT`, `UNKNOWN_EFFECTIVE_DATE`; application statuses `APPLIED`, `CONFLICT`,
`NOT_APPLIED_UNKNOWN_DATE`, `PENDING`, `UNRESOLVED`; 9 scenarios with replay conflicts and 1
with unorderable pairs. `renumbered` and `moved` are present in the projection but **empty in
all 19** (no RENUMBER/MOVE operations in the probe set) — a declared gap, not a claim of
coverage. Adding scenarios for those paths is a separate, additive step.

---

## 6. Import-direction and orphan tests

### 6.1 Design (AST, not text)

- **Direction**: parse `corrections.py` and reject every literal form:
  `ImportFrom` whose module or alias name ends with `amendments`; `Import` of the same;
  `Attribute` with `attr == "amendments"`; `getattr(<name>, "amendments")`. Optionally extend
  to `importlib.import_module("…amendments")`/`__import__` with a literal constant.
- **Definitions**: in `amendments.py`, assert there is no module-level `FunctionDef` named
  `apply_corrections` or `_merge_correction` (check `def`, not the name appearing in a call).
- **No helper duplication**: assert `corrections.py` does not define
  `is_known`/`MIN_TRANSACTION_TIME`/`ensure_system_time` (they stay in `temporal`).
- **Orphans**: record the moved set as a frozen list in the test. For each moved name, assert it
  is absent from `amendments`'s module-level definitions. Additionally classify a module-level
  definition as an orphan when it has zero `Name`-load references outside its own span and is
  not listed in `__all__`; assert the non-public orphan set of `amendments` is exactly the
  recorded baseline `{_NON_TEXT, _CORRECT_EFFECTIVE_FROM}` (both pre-existing dead constants).

### 6.2 Prototype result (`/tmp/step08/audit_test.py`)

- Current tree: **20 failures** (corrections.py absent; `amendments` still defines
  `apply_corrections`/`_merge_correction` and all 17 moved names).
- Variants A, B, C: **0 failures**, no moved symbol left in `amendments`.
- Zero-reference definitions in `amendments`: 14 before, 12 after. The two that disappear are
  the moved public wrappers `resolve_corrections`/`correct_operation`. The remaining non-public
  ones are `_NON_TEXT` and `_CORRECT_EFFECTIVE_FROM` (pre-existing, not part of the closure);
  the rest are public API wrappers listed in `__all__`.

### 6.3 Static-analysis limits (declare, do not overclaim)

- Dynamic imports (`importlib.import_module(variable)`, `__import__` with a computed name),
  `exec`/`eval`, monkeypatching, and module aliasing through a variable are not detected.
- The orphan scan is `Name`-based: `getattr(amendments, "x")`, string-keyed registries and
  external consumers are invisible; `__all__` is treated as public API, not a reference.
- A text-based direction test would false-positive today: a moved `corrections` docstring
  naturally names `temporal_engine.amendments` and `replay_amendments`. The test must be AST-
  based (or the module must not name the old module anywhere).

---

## 7. Options matrix and recommendation

All rows measured on `/tmp/step08` copies; all are 547 tests OK and 19/19 golden identical.

| | (أ-A) two phases, 8 shared symbols→temporal | (أ-B) two phases, 6 helpers→temporal + types→corrections | (ب-C) one phase→corrections, importing existing temporal helpers | (ج-D) helpers→domain |
|---|---|---|---|---|
| Instinct "helpers→temporal" | literal (dataclasses included) | helpers yes; result types in corrections | no: ordering helpers live in corrections | no (explicitly rejected) |
| `corrections` imports `amendments` | no | no | no | no |
| Commits | 2 | 2 | 1 | 2 |
| `temporal.py` churn | +109 | +75 | 0 | not simulated |
| `corrections.py` | 424 | 457 | 526 | not simulated |
| `amendments.py` churn | −450 | −450 | −450 | not simulated |
| Test files edited | 5 | 5 | 3 | not simulated |
| STEP07 tests stay on `amendments` | no | no | yes (incidental re-export) | no |
| Measured | 547 OK, 19/19 | 547 OK, 19/19 | 547 OK, 19/19 | not simulated (binding rejection) |

**Recommendation: (أ-B).** It satisfies the binding conditions as written for helpers
(`effective_order_date`, `operation_sort_key`, `_op_evidence`, `_operation_dedup_key`,
`_operation_recorded_at`, `REPLAY_EPOCH` go to `temporal` in commit 1), keeps the correction
subsystem cohesive (its result types travel with the resolver in commit 2), introduces no
reversed import and no domain scatter, and needs no permanent alias: `amendments` imports
`apply_corrections`/`_merge_correction` internally and both leave `__all__`; tests move to the
true homes.

If the director (or Instinct) classifies `Conflict`/`Correction` as "helpers" too, **(أ-A)** is
the same plan with those two dataclasses in `temporal.py`: +34 lines there, −33 in
`corrections.py`, same tests and same proof. Option (ب-C) is measured green but leaves the
ordering helpers in `corrections` and STEP07 tests importing them through `amendments`, which is
the surface Instinct's no-alias condition is aimed at; it is the fallback only if a single
commit is required. Option (ج-D) is rejected by the binding condition and was not simulated.

### Commit sequence (recommended)

1. **Commit 0** (before any move): golden fixture + test, generated from the current code,
   green. `amendments.__all__` untouched.
2. **Commit 1**: 6 helpers → `temporal.py`; `amendments` imports them normally and drops them
   from `__all__`; STEP07 test imports move to `temporal`; caller-audit line 2157→2103.
   547 tests OK, golden 19/19.
3. **Commit 2**: `corrections.py`; `amendments` drops the 11 moved symbols and imports
   `apply_corrections`/`_merge_correction` (and `Conflict`/`Correction` in B) from it;
   `Conflict`/`Correction` test imports move; caller-audit line →1707. 547 tests OK, golden
   19/19.

---

## 8. Residuals and verification limits

- All simulation is synthetic (`SYNTHETIC_NOT_REAL_EGYPTIAN_LAW`) and lives in `/tmp/step08`;
  no real data was used.
- The /tmp copies of the engine skip one docs test (`test_phase_docs_make_no_performance_claims`
  skips because `TASK_003_A` is outside the copied engine), so the /tmp runs report
  `547 tests, OK (skipped=1)`; the repository run is `547 tests, OK` with no skip.
- `Correction.__module__`/`Conflict.__module__` change with the move (repr/pickle payloads);
  no in-repo storage path pickles or stores these objects.
- `_merge_correction` stays a private name imported by `test_final_closure_regressions.py`; a
  later cleanup could make it public or move the test.
- `_CORRECT_EFFECTIVE_FROM` (`amendments.py:437`, post-move 359) is dead code in the correction area but
  is not in the closure and was left alone; deleting it is a separate change.
- The golden does not cover `renumbered`/`moved` paths (§5.4) and is not exhaustive over
  malformed-input branches.
- Line numbers are from the current uncommitted tree and will move if STEP01–07 are amended.

## 9. Verification commands

```
# baseline
cd global-law && PYTHONPATH=temporal-engine/src python3 -m unittest discover -s temporal-engine/tests

# closure map
python3 /tmp/step08/closure.py

# phase 1 / full move simulations (A1, B1, A, B, C)
python3 /tmp/step08/phase1.py B1
python3 /tmp/step08/move.py B        # A / C via move_c.py

# golden
cd /tmp/step08/golden && PYTHONPATH=<tree>/src python3 -m unittest test_golden

# structural audits
python3 /tmp/step08/audit_test.py /tmp/step08/sim_B/src/temporal_engine
```
