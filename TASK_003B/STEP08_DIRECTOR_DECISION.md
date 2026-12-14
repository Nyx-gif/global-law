PROJECT: Temporal Legal Intelligence Engine (global-law / temporal-engine)
AGENT: DeepSeek V4.1 Flash (Executive Director, STEP08-D9 — pure move of the correction closure + golden fixtures)
STATUS: DONE — STEP08-D9 issued. Decision only: no source, test, fixture, or commit change; the only file written is this one.
NEED: Ember executes §3 in the order of §6 and reports the §5 checkpoints; the lead re-runs §7. No owner action; NOT_READY_BLOCKED and OWNER_GATE unchanged.

# STEP08_DIRECTOR_DECISION.md

Read-only decision step. No source, test, or data file of `temporal-engine` was modified, and no
commit/push/PR/stage was made.

Repo: `/media/shehab/DATA/Temporal/global-law`, branch `fix/task-003b-temporal-integrity`, HEAD
`3dbc3ebe9e42`, with STEP01–STEP07 uncommitted and not to be disturbed. Evidence base:
`TASK_003B/STEP08_PUREMOVE_RESEARCH_REPORT.md` and the lead's package. I did not restart the
investigation and did not re-measure any variant. I re-checked only the facts this decision pins:
the baseline suite (`Ran 547 tests in 1.438s / OK`, command in §7.1), the caller-audit call line
(`2157`), the import blocks and `__all__` of the two source modules and the five edited tests, and
the AST free names of both moved symbol sets (used for §3.1 Q1/A1 and §3.3 Q3). The working tree was
otherwise untouched; this report was written beside the existing untracked STEP01–07 files.

## 1. DECISION ID

**STEP08-D9 — pure move of the `apply_corrections` closure (17 symbols / 453 lines) into two
modules, with a recorded golden fixture as the behaviour oracle.**

Question: approve the researcher's **(أ-B)** two-phase pure move — phase 1 six shared helpers to
`temporal.py`, phase 2 `corrections.py` owning the resolver and its result types, no permanent
aliases, golden JSON recorded before any move — or amend it.

**APPROVED — option (أ-B), two phases, with amendments A1–A9.** The symbol partition in §3.1, the
two import statements in §3.1, the golden in §3.2, the no-alias scope in §3.3, the structural tests
in §3.4, the checkpoints in §3.5 and the scope in §3.6 are binding. No option is left open.

## 2. STATUS

**Approved as amended; unconditional for implementation, conditional only on the checkpoint gates
of §3.5.** Nothing in this decision is implemented here.

Amendments to the researcher's plan:

1. **A1 — `corrections.py` imports exactly three names from `temporal`**, not the six in research
   §4.1: `_op_evidence`, `_operation_dedup_key`, `operation_sort_key`. AST free-name analysis of the
   11 moved symbols shows `REPLAY_EPOCH`, `effective_order_date` and `_operation_recorded_at` are
   never named by phase-2 code (they are named only *inside* the phase-1 helpers). Unused imports
   are not added.
2. **A2 — `temporal.py` phase 1 needs two stdlib edits, not one**: `import dataclasses` **and**
   `replace` added to `from dataclasses import dataclass, field`. `_operation_dedup_key` calls
   `replace(...)` (research §3.2 named only `dataclasses`); without it the helper raises `NameError`
   on the duplicate-id path.
3. **A3 — the golden projection is research §5.2 plus two blocks**: `commencement`
   (`[target_id, status, missing_causes]`) and `resolver` (the direct `apply_corrections` output).
   The lead's acceptance names `missing_causes`; §5.2 as written would not prove it. And replay
   consumes only part of what the resolver returns, so §5.2 would not directly record the output of
   the very symbol whose module changes. Projection values are JSON-native (lists, never tuples) so
   the test can compare loaded JSON to the live projection directly.
4. **A4 — Python helper placement**: scenario builders in `tests/step08_scenarios.py`, generator in
   `tests/generate_step08_replay_golden.py`; only the JSON lives in `tests/fixtures/`. Research §5.1
   puts the generator inside `fixtures/`, where running it directly would set `sys.path[0]` to
   `tests/fixtures` and break `import step08_scenarios`.
5. **A5 — one golden test method with 19 subTests**, plus a scenario-name-set guard, not 19 methods:
   suite 547 → **548** from checkpoint A onward.
6. **A6 — the structural audits are two test methods in one file**: suite 548 → **550** at
   checkpoint C. Neither count is a target to tune; a different number means an unplanned test
   changed.
7. **A7 — phase evidence without commits**: phase separation is proven by `/tmp` checkpoint copies
   and sha256 manifests (§3.5), not by git. Nothing is staged or committed.
8. **A8 — `import dataclasses` is removed from `amendments.py` at phase 2** (its only two uses,
   `_OPERATION_FIELD_NAMES` and `_operation_dedup_key`, leave). No other import pruning, no
   reordering, no formatting.
9. **A9 — the research's two injected deviations stay out of the repository.** Mutant sensitivity is
   already measured; if re-proven, it is done on a `/tmp` copy only.

## 3. DECISION

### 3.1 Q1 — Variant, phases, exact symbol partition

**(أ-B)** is approved. **(أ-A)** is rejected: `Conflict` and `Correction` are the correction
subsystem's output contract, not shared ordering helpers; they are named 13 times inside
`amendments` (12 × `Conflict`, 1 × `Correction` in `ReplayResult`) by the replay that consumes the
resolver's output, so moving them to `temporal` would split the resolver from its own result
contract and add 34 more lines of churn to the bitemporal core for no gain. **(ب-C)** is rejected:
it leaves the two
ordering helpers in `corrections` and keeps the STEP07 tests importing them through `amendments`,
which is exactly the incidental-binding surface the no-alias rule targets. **(ج-D)** is rejected by
the binding condition and was not measured.

Binding partition of the 17 closure symbols (spans are the current tree; never copy them):

| # | Symbol | Span in `amendments.py` | Lines | Phase | Destination |
|---|---|---|---|---|---|
| 1 | `REPLAY_EPOCH` | 147 | 1 | 1 | `temporal.py`, constant block after `MIN_TRANSACTION_TIME` |
| 2 | `effective_order_date` | 375–385 | 11 | 1 | `temporal.py`, appended section |
| 3 | `operation_sort_key` | 393–411 | 19 | 1 | `temporal.py`, appended section |
| 4 | `_operation_recorded_at` | 458–462 | 5 | 1 | `temporal.py`, appended section |
| 5 | `_operation_dedup_key` | 736–749 | 14 | 1 | `temporal.py`, appended section |
| 6 | `_op_evidence` | 1136–1142 | 7 | 1 | `temporal.py`, appended section |
| 7 | `Conflict` | 229–241 | 13 | 2 | `corrections.py` |
| 8 | `Correction` | 244–259 | 16 | 2 | `corrections.py` |
| 9 | `CorrectionResolution` | 262–269 | 8 | 2 | `corrections.py` |
| 10 | `_CORRECTION_FIELDS` | 423–434 | 12 | 2 | `corrections.py` |
| 11 | `_OPERATION_FIELD_NAMES` | 436 | 1 | 2 | `corrections.py` |
| 12 | `_field_str` | 440–447 | 8 | 2 | `corrections.py` |
| 13 | `_correction_sort_key` | 450–455 | 6 | 2 | `corrections.py` |
| 14 | `_merge_correction` | 787–852 | 66 | 2 | `corrections.py` |
| 15 | `apply_corrections` | 855–1097 | 243 | 2 | `corrections.py` |
| 16 | `resolve_corrections` | 1100–1101 | 2 | 2 | `corrections.py` |
| 17 | `correct_operation` | 1104–1124 | 21 | 2 | `corrections.py` |

Phase 1 = 6 symbols / 57 definition lines. Phase 2 = 11 symbols / 396 definition lines. Total 453.
Nothing of the 17 stays in `amendments.py`.

**Symbols that stay in `amendments.py` (not in the closure; do not move, do not edit):**
`_effective_known` (387–390; stays and uses the imported `effective_order_date`);
`_operation_known_at` (465–477; called at 588 in `operation_ordering_date` and five times inside
`replay_amendments` — not in the closure, so it stays); `_corrected_text` (752; called only from
`replay_amendments` at 2833);
`_NON_TEXT` (159); `_CORRECT_EFFECTIVE_FROM` (437, dead). `_CORRECT_EFFECTIVE_FROM` is **left in
place** and recorded as a residual: deleting it is a separate change and would move the orphan
baseline of §3.4.

**`REPLAY_EPOCH` home: `temporal.py`, immediately after `MIN_TRANSACTION_TIME`**, with its two `#:`
comment lines. It is a constant about reconstructed system time, not about corrections.

**Phase 1, exact edits.**

`temporal.py`:
- stdlib block: add `import dataclasses` (before `import unicodedata`) and extend
  `from dataclasses import dataclass, field` to `from dataclasses import dataclass, field, replace`.
- after the `MIN_TRANSACTION_TIME` definition:
  ```
  #: Deterministic system time used for reconstructed versions when no explicit
  #: ``recorded_at`` is supplied.  Never "now".
  REPLAY_EPOCH: datetime = MIN_TRANSACTION_TIME
  ```
- append one marked section at end of file with the five function definitions in their current
  relative order — `effective_order_date`, `operation_sort_key`, `_operation_recorded_at`,
  `_operation_dedup_key`, `_op_evidence` — byte-identical, docstrings and attached comments
  included. The section comment says they are ordering/evidence helpers moved verbatim from
  `amendments` in STEP08 and shared by ordering, replay and correction resolution.
- `__all__`: under the constants group add `"REPLAY_EPOCH"` after `"MIN_TRANSACTION_TIME"`; under
  the ordering group add `"effective_order_date"` and `"operation_sort_key"` (alphabetical with the
  existing names). The three underscore helpers are cross-module names, **not** in `__all__`.

`amendments.py`:
- delete the six definitions (with `REPLAY_EPOCH`'s comment lines; no orphan comments, no blank-line
  padding beyond one blank line between surviving blocks).
- final import block, exactly:
  ```
  from .temporal import (
      MIN_TRANSACTION_TIME,
      REPLAY_EPOCH,
      _op_evidence,
      _operation_dedup_key,
      _operation_recorded_at,
      effective_order_date,
      ensure_system_time,
      is_known,
      known_date,
      normalize_text,
      not_applicable_date,
      operation_sort_key,
      unknown_date,
  )
  ```
- `__all__`: remove `"REPLAY_EPOCH"`, `"operation_sort_key"`, `"effective_order_date"`.
- no `ensure_utc` substitution: no moved symbol names `ensure_utc` (AST-verified), and
  `_operation_recorded_at`'s `ensure_system_time` becomes same-module after the move. **Zero
  `ensure_utc` edits anywhere.**

**Phase 2, exact edits.**

New `src/temporal_engine/corrections.py`:
- module docstring: purpose + one provenance line naming `temporal_engine.amendments` (this is why
  the direction test in §3.4 must be AST-based, never text-based).
- header, exactly:
  ```
  from __future__ import annotations

  import dataclasses
  from dataclasses import dataclass, replace
  from enum import Enum
  from typing import Mapping, Sequence

  from .domain import (
      AmendmentOperation,
      AmendmentOperationType,
      ConflictStatus,
      ExecutionStatus,
      LegalDate,
  )
  from .temporal import (
      _op_evidence,
      _operation_dedup_key,
      operation_sort_key,
  )
  ```
- `__all__ = ["Conflict", "Correction", "CorrectionResolution", "apply_corrections",
  "resolve_corrections", "correct_operation"]`. `_merge_correction` stays private and out of
  `__all__` (one existing test imports it; that coupling is accepted to avoid a second semantic
  change).
- body: the 11 definitions in their current relative order — `Conflict`, `Correction`,
  `CorrectionResolution`, `_CORRECTION_FIELDS` (with its full comment block), `_OPERATION_FIELD_NAMES`,
  `_field_str`, `_correction_sort_key`, `_merge_correction`, `apply_corrections`,
  `resolve_corrections`, `correct_operation` — byte-identical. No `from .amendments import ...` in
  any form. `corrections` must be importable without `amendments`.

`amendments.py`:
- delete the 11 definitions; add, exactly:
  ```
  from .corrections import (
      Conflict,
      Correction,
      _merge_correction,
      apply_corrections,
  )
  ```
  (`CorrectionResolution` is not named by anything left in `amendments`; do not import it.)
- remove `"Conflict"`, `"Correction"`, `"CorrectionResolution"`, `"apply_corrections"`,
  `"resolve_corrections"`, `"correct_operation"` from `__all__`.
- remove `import dataclasses` (A8). Leave `Enum`, `dataclass`, `replace`, `Mapping`, `Sequence`
  imports alone — all still used outside the moved set.

### 3.2 Q2 — Golden fixture

- **Location/name**: `temporal-engine/tests/fixtures/step08_replay_golden.json`, written as
  `json.dumps(fixture, indent=1, sort_keys=True) + "\n"`, UTF-8, LF. New `tests/fixtures/`
  directory; unittest discovery does not recurse into it (no `__init__.py`) and no file there
  matches `test*.py`.
- **Builders**: port `/tmp/h2sim/probe.py` (it exists; verified today) into
  `temporal-engine/tests/step08_scenarios.py`: the `base`/`prov`/`op`/`event` constructors, the
  `UNKNOWN`/`CONDITIONAL` constants, `scenarios()` returning the **19** named replay kwargs, and
  `project(scenario) -> dict` (the probe's `ser_result` plus the `order`, `detect_conflicts`,
  `commencement` and `resolver` blocks, the first two as in `/tmp/step08/golden/gen.py`). The
  builder module imports only public API (`replay_amendments`, `order_operations`,
  `detect_conflicts`, `apply_corrections`); the only line that changes at phase 2 is the
  `apply_corrections` import (§3.3). If `/tmp/h2sim/probe.py` is gone at implementation time,
  **stop and report**; do not invent a substitute scenario set.
- **Projection** (adopt research §5.2, amended by A3; JSON-native lists):
  - `applications`: `[operation_id, status.value, conflict_status.value,
    effective_date.value.isoformat()|None, effective_date.knowledge.value,
    effective_date.precision.value, commencement_status.value|None]` for every application.
  - `conflicts`: `[conflict_id, kind, list(operation_ids)]` from the replay result.
  - `provisions`: `[provision_id, original_text, repealed, partial_repeal]`.
  - `versions`: `[version_id, original_text, legal_interval.start.value.isoformat()|None,
    legal_interval.end.value.isoformat()|None]`.
  - `uncertainty`: `result.uncertainty.value`; `renumbered` / `moved`: plain dicts.
  - `order`: from one `order_operations(scenario["operations"])` call (default `ADJUSTED`):
    `ordered` = ids in order; `spans` = `[id, start.isoformat()|None, end.isoformat()|None,
    cause.value|None]`; `unorderable` = `[first_id, second_id, cause.value]`; `relations` = every
    unordered pair in the canonical identity order (`po.operations`, identical to `spans` order),
    `[a, b, relation.value, cause.value|None]`.
  - `detect_conflicts`: `[conflict_id, kind, list(operation_ids)]` from the public detector.
  - `commencement` (A3): `[target_id, status.value, list(missing_causes)]` for
    `result.commencement`, in result order.
  - `resolver` (A3), from one `apply_corrections(scenario["operations"])` call:
    `effective` = `[operation_id, operation_type.value, status.value,
    validation_status.value]`; `corrections` = `[correction_operation_id,
    corrects_operation_id, list(corrected_fields), dict(previous_values),
    dict(corrected_values), list(chain), status.value]`; `invalid` =
    `[correction_operation_id, corrects_operation_id, status.value]`; `conflicts` =
    `[conflict_id, kind, list(operation_ids)]`. All four in result order.
  - Not projected and declared as limits: `scope_changes`, `instruments_repealed`, `repeals`,
    `transitional`, `evidence`, `missing_evidence`, `as_of_*`, `recorded_at`.
- **Determinism**: `sort_keys=True`, `indent=1`; replay uses `REPLAY_EPOCH` (constant, never
  `utc_now`); every id/date is a literal from the scenario; two generations under
  `PYTHONHASHSEED=0` and `PYTHONHASHSEED=12345` must be byte-identical (`sha256sum -c`). The
  fixture sha256 is recorded in the closure.
- **Generator disposition**: kept as `tests/generate_step08_replay_golden.py`, runnable by hand as
  `PYTHONPATH=src python3 tests/generate_step08_replay_golden.py` from `temporal-engine`; it is
  never imported by any test, is not collected (name does not match `test*.py`), and only the JSON
  is the source of truth. **The test never regenerates and opens the fixture read-only.** If the
  fixture changes, that is a reviewable diff, never a silent rewrite.
- **Test**: `tests/test_step08_replay_golden.py`, **exactly one** method
  `test_replay_projection_matches_golden`: load the JSON, assert `set(expected) == set(SCENARIOS)`
  (19 names, no silent drop), then one `assertEqual(expected[name], project(scen))` per scenario in
  a `subTest`. No 19-method variant. Suite from checkpoint A through CP2: **548**. Final: **550**
  with §3.4.
- **Coverage gap, declared**: `renumbered`, `moved` (and the unprojected `scope_changes`) are empty
  in all 19 scenarios — the probe set has no `RENUMBER_PROVISION`/`MOVE_PROVISION`/`MODIFY_SCOPE`
  operation. **Do not add scenarios in this slice**: the point is to record the same 19 scenario
  set that produced the research evidence (547 OK, 19/19) before any move. Additive scenarios are a
  later change.
- Mutants: A9. The two injected deviations are cited from the research, not re-applied in-repo.

### 3.3 Q3 — No-alias rule, exact scope

**Rule**: no permanent alias, no shim, no duplicate definition, no `__getattr__` forwarding, no
deprecation window (no external consumer exists). A plain `from .temporal import X` in
`amendments.py` for `amendments`' own use is a **module binding, not an alias and not a
re-export**: it is required for `amendments` to work and is allowed, but the name must leave
`__all__` and no test may import it through `amendments`. No module-level assignment
(`X = temporal.X` / `X = corrections.X`) anywhere.

Files whose imports change, with the exact end state:

| File | Phase | Change |
|---|---|---|
| `src/temporal_engine/temporal.py` | 1 | `import dataclasses`; `replace` in the dataclasses import; `REPLAY_EPOCH` + 5 defs appended; `__all__` +3 |
| `src/temporal_engine/amendments.py` | 1 | temporal import block as in §3.1 (6 names added); 6 defs deleted; `__all__` −3 |
| `tests/test_step07_ordering_engine.py` | 1 | `effective_order_date` leaves the `amendments` block; add `from temporal_engine.temporal import effective_order_date` |
| `tests/test_step07_ordering_api.py` | 1 | `operation_sort_key` leaves the `amendments` block; add `from temporal_engine.temporal import operation_sort_key` |
| `tests/test_step06_caller_audit.py` | 1, 2 | allowlist integer only: 2157 → 2103 → 1707 (§3.5) |
| `src/temporal_engine/corrections.py` | 2 | new module (§3.1) |
| `src/temporal_engine/amendments.py` | 2 | corrections import block (4 names); 11 defs deleted; `import dataclasses` removed; `__all__` −6 |
| `tests/test_final_closure_regressions.py` | 2 | `Conflict`, `_merge_correction` leave `temporal_engine.amendments`; add `from temporal_engine.corrections import Conflict, _merge_correction`; `replay_amendments`/`resolve_conflict_as_authorized_reviewer` stay |
| `tests/test_owner_decisions.py` | 2 | `Conflict` leaves the `amendments` block; add `from temporal_engine.corrections import Conflict`; `detect_conflicts`/`replay_amendments`/`resolve_conflict_as_authorized_reviewer` stay |
| `tests/step08_scenarios.py` | 2 | one line: `apply_corrections` import moves from `temporal_engine.amendments` to `temporal_engine.corrections` (new file, mandated by A3) |

No other src module imports a moved name today. `domain.py:672`'s only mention is a docstring
cross-reference to `resolve_conflict_as_authorized_reviewer`, which stays in `amendments`;
`query.py`, `api.py`, `commencement.py`, `security.py`, `storage.py`, `ingestion.py`,
`source_registry.py`, `golden.py` and `src/temporal_engine/__init__.py` name none of the 17. No
`src` test, doc, or package re-export changes.

`__all__` end state: `temporal.py` gains `REPLAY_EPOCH`, `effective_order_date`,
`operation_sort_key`; `amendments.py` loses the nine names above (3 + 6); `corrections.py` has the
six public names only.

### 3.4 Q4 — Structural tests

One new file, `temporal-engine/tests/test_step08_module_boundaries.py`, **two methods**, AST-based:

1. `test_import_direction_is_acyclic` — parse `corrections.py` and reject every literal form:
   `ImportFrom` whose `module` or any alias name ends with `amendments`; `Import` of such a name;
   `Attribute` with `attr == "amendments"`; `getattr(<name>, "amendments")`; literal
   `importlib.import_module("…amendments")` / `__import__("…amendments")`. The same scan on
   `temporal.py` rejects `corrections` and `amendments`. Hard error: `import *` from any of them.
2. `test_moved_symbols_are_not_orphaned` — with the 17 moved names frozen as a tuple:
   - none of them is a module-level `def`/`class`/assignment in `amendments.py` (this is the
     `apply_corrections`/`_merge_correction` definition ban; `def`, not a call);
   - `corrections.py` does not define `is_known`, `MIN_TRANSACTION_TIME`, `ensure_system_time`,
     `known_date`, `unknown_date`, `not_applicable_date`, `normalize_text` (they stay in
     `temporal`);
   - orphan scan over `amendments.py` module-level `def`/`class` nodes: a node with zero
     `Name`-load references outside its own span and not listed in `__all__` is an orphan; the
     non-public orphan set must be exactly `{"_NON_TEXT", "_CORRECT_EFFECTIVE_FROM"}`.
   - declared static limits (in the docstring): dynamic imports with computed names, `exec`/`eval`,
     monkeypatching, variable module aliasing, string-keyed registries, and module `getattr` are
     invisible; `__all__` is treated as public API, not as a reference. No overclaim.

Placement is `tests/` so discovery's top-level import works as it already does for
`test_task003b_temporal_integrity` / `test_step04_events_recorded_at`. Source paths resolve from
`Path(__file__).resolve().parents[1] / "src" / "temporal_engine"`.

### 3.5 Q5 — Sequencing evidence in one uncommitted tree

No git write. Phase separation is evidenced by ordered checkpoints plus `/tmp` images and sha256
manifests. Ember reports each checkpoint in the closure; a mismatch with the expected values below
**stops the slice** — the pin is always the grepped value, but 2103/1707 are the churn checks.

| CP | Tree state | Full suite (from `global-law`) | Golden module | `grep -n "res = commencement_of("` | Evidence captured |
|---|---|---|---|---|---|
| CP0 | untouched | **Ran 547 tests … OK** (baseline re-verified today) | absent | **2157** | `cp -a src tests /tmp/step08_cp0_tree/`; `sha256sum` of all `src/temporal_engine/*.py` + `tests/*.py` → `/tmp/step08_cp0_sha256.txt` |
| CP1 | + 4 golden files (A) | **Ran 548 tests … OK** | Ran 1 test … OK (19 subTests) | 2157 | fixture sha256; two-seed byte-identity |
| CP2 | phase 1 edits | **Ran 548 tests … OK** | OK | **2103** (pin updated in the same phase-1 edit) | `cp -a src tests /tmp/step08_cp2_phase1/` + sha manifest |
| CP3 | phase 2 edits + §3.4 test | **Ran 550 tests … OK** | OK | **1707** (pin updated in the same phase-2 edit) | final sha manifest |

Checkpoint C must additionally prove phase separation and zero collateral:

```
diff -rq --exclude=__pycache__ /tmp/step08_cp2_phase1/src <repo>/temporal-engine/src
# expected exactly: amendments.py differs; corrections.py only in the final tree
diff -rq --exclude=__pycache__ /tmp/step08_cp2_phase1/tests <repo>/temporal-engine/tests
# expected exactly: test_final_closure_regressions.py, test_owner_decisions.py,
# test_step06_caller_audit.py, step08_scenarios.py differ;
# test_step08_module_boundaries.py only in the final tree
diff -rq --exclude=__pycache__ /tmp/step08_cp0_tree/src <repo>/temporal-engine/src
# expected exactly: amendments.py, temporal.py differ; corrections.py only in the final tree
```

`temporal.py` must be byte-identical between CP2 and CP3. The fixture JSON, the generator and the
golden test must be byte-identical between CP1 and CP3; the two STEP07 test files must be
byte-identical between CP2 and CP3; `step08_scenarios.py` differs between CP1 and CP3 only in the
`apply_corrections` import line.

**Hash proofs (CP3, recorded as a table in the closure):** for each of the 17 symbols, sha256 of
the AST segment in `/tmp/step08_cp0_tree/src/temporal_engine/amendments.py` equals the sha256 of
the same segment in its final home; `_merge_correction`'s full hash is quoted explicitly (research
prefix `6969eb946a45…`). Every file in the CP0 manifest must match its final sha256 except the 7
edited files and the 6 new files of §3.6.

### 3.6 Q6 — Scope, files, residuals, counts

Files written by the implementation (13): modified 7 —
`src/temporal_engine/amendments.py`, `src/temporal_engine/temporal.py`,
`tests/test_step07_ordering_engine.py`, `tests/test_step07_ordering_api.py`,
`tests/test_final_closure_regressions.py`, `tests/test_owner_decisions.py`,
`tests/test_step06_caller_audit.py`; new 6 —
`src/temporal_engine/corrections.py`, `tests/fixtures/step08_replay_golden.json`,
`tests/step08_scenarios.py`, `tests/generate_step08_replay_golden.py`,
`tests/test_step08_replay_golden.py`, `tests/test_step08_module_boundaries.py`.

**Out of scope, do not touch**: any behaviour change; `query.py:99`; the D2–D8 guards, H1 guards,
events channel, mixed-status semantics and `PartialOrder` API; the two STEP07 tests beyond their
one import line each; any other test or doc; `_CORRECT_EFFECTIVE_FROM` and `_NON_TEXT`;
publicizing `_merge_correction`; new RENUMBER/MOVE scenarios; `__init__.py`; the TASK_003B reports;
commits, staging, push, PR. A bug surfaced by the move is recorded as `STEP08-FIND-n` in the
closure and fixed in a later slice — **never inside this slice**.

**Residuals, declared**: `Conflict.__module__`, `Correction.__module__`,
`CorrectionResolution.__module__` and `_merge_correction.__module__` change to
`temporal_engine.corrections` (repr/pickle payloads; no in-repo storage path pickles or stores
them); the golden's empty `renumbered`/`moved` and unprojected fields (§3.2); malformed-input
branches are not exhaustive; `_merge_correction` stays private; `_CORRECT_EFFECTIVE_FROM` stays
dead; the structural tests are static and limited as declared.

**Counts**: 547 (CP0) → 548 (CP1, CP2) → 550 (CP3). The three new test methods are: one
golden method and two structural methods. `/tmp` research runs skip one docs test because
`TASK_003_A` is outside the copy; the in-repo run has no skip.

## 4. RATIONALE

The move is worth doing only if it is provably behaviour-free, and the current tree makes that
provable because the closure has not changed since HEAD and the replay output is fully
deterministic. (أ-B) puts each symbol where its consumers already look: the six pure helpers are
shared by replay, ordering and the resolver, so they belong in the bitemporal core; the resolver and
its result types are one subsystem, so they belong together. That ordering of the two phases is also
the only sequence that cannot produce an inverted dependency: phase 1 has no new module, and phase 2
adds a module that imports only `domain` and `temporal`. Recording the golden before any source
change is the difference between an oracle and a rationalization — a fixture generated after the move
would encode the moved code's behaviour as truth. The no-alias rule is enforced by moving the four
test imports to the true homes and by dropping the names from `__all__`, because a binding that
stays importable through `amendments` is the permanent second path the rule forbids, even when it is
not an assignment.

## 5. RISKS

1. **A line-level slip during extraction.** Mitigated by the 17 segment hashes, the golden, and the
   full suite at every checkpoint; a hash mismatch is a stop, not a fix-forward.
2. **Golden recoded after the move.** Forbidden: CP1 must be green before CP2 starts; the
   checkpoint copy proves the intermediate state existed.
3. **Golden too narrow.** The projection carries conflicts, ordered list, spans, unorderable pairs,
   all pairwise relations, `detect_conflicts` and `missing_causes`; the research already proved
   sensitivity to two injected deviations. The declared gaps (renumbered/moved, malformed input)
   remain.
4. **Structural tests give false comfort.** They are AST-literal and static; the docstring must
   state what they cannot see. A text-based variant would false-positive on the provenance
   docstring, so it is not allowed.
5. **Orphan baseline brittleness.** Adding a legitimately dead helper in `amendments` will fail the
   exact-set assertion. That is intended: it forces an explicit baseline update.
6. **Concurrent edits by another agent.** If another slice changes `amendments.py` above the call
   site while this runs, the grepped pin will differ from 2103/1707. Then: stop, report, re-derive
   the integer; never write a pin that does not match the grep.
7. **Import minimalism (A1) deviating from the measured variant.** It is three fewer unused names in
   a new file, verified by AST free names; it cannot change behaviour. If Ember nevertheless prefers
   the research's six, it may — but must report the deviation.

## 6. EXECUTION CONDITIONS

Order is binding; each gate must be green before the next edit.

1. **CP0**: run §7.1; capture the tree image and sha256 manifest; record the 2157 grep.
2. **CP1**: add the four golden files only (fixture, scenarios, generator, golden test); generate
   the fixture from the **current** code; two-seed byte-identity; run §7.1 (548) and §7.2 (golden
   only). No source or existing test touched.
3. **CP2**: phase 1 edits of §3.1, the two STEP07 import lines, and the caller pin 2157 → the
   grepped value (expect 2103). Run §7.1 (548), §7.2, §7.3. Capture the phase-1 image and manifest.
4. **CP3**: phase 2 edits of §3.1, the three remaining test import edits, the caller pin → the
   grepped value (expect 1707), and the two structural tests. Run §7.1 (550), §7.2, §7.3, §7.4,
   §7.5.
5. Write the closure with the checkpoint table, the 17 hash pairs, the fixture sha256, the two
   `diff -rq` outputs, and any `STEP08-FIND-n`. No commit, no stage, no push.

The only permitted test-file edits are the five in §3.3 plus the two new test modules. Any other
test diff — including formatting — is a stop.

## 7. VALIDATION

Commands are from `/media/shehab/DATA/Temporal/global-law` unless noted.

7.1 Full suite (exact):
```
PYTHONPATH=temporal-engine/src python3 -m unittest discover -s temporal-engine/tests
```
Expected: `Ran 547 tests … OK` (CP0), `Ran 548 tests … OK` (CP1, CP2), `Ran 550 tests … OK` (CP3).

7.2 Golden alone:
```
PYTHONPATH=temporal-engine/src python3 -m unittest discover -s temporal-engine/tests -p 'test_step08_replay_golden.py' -v
```
Expected: `Ran 1 test … OK`, 19 subTests.

7.3 Caller pin (must equal `ALLOWED` in `tests/test_step06_caller_audit.py`):
```
grep -n "res = commencement_of(" temporal-engine/src/temporal_engine/amendments.py
```
Expected: 2157 at CP0/CP1, 2103 at CP2, 1707 at CP3.

7.4 Boundary tests:
```
PYTHONPATH=temporal-engine/src python3 -m unittest discover -s temporal-engine/tests -p 'test_step08_module_boundaries.py' -v
```
Expected: `Ran 2 tests … OK` (CP3 only).

7.5 Determinism and collateral:
```
cd temporal-engine
PYTHONPATH=src python3 tests/generate_step08_replay_golden.py
sha256sum tests/fixtures/step08_replay_golden.json > /tmp/step08_fixture_seed0.sha
PYTHONHASHSEED=12345 PYTHONPATH=src python3 tests/generate_step08_replay_golden.py
sha256sum -c /tmp/step08_fixture_seed0.sha
```
plus the three `diff -rq` commands of §3.5. Every command's actual output goes into the closure;
"the tool returned" is not evidence.

## 8. HUMAN APPROVAL

None required for this decision or for the implementation: it is an internal pure move on synthetic
data, with `NOT_READY_BLOCKED` and `OWNER_GATE` unchanged. The slice stays uncommitted, exactly like
STEP01–07; **this decision authorizes no commit, stage, push, PR, merge or tag.** Whoever commits
later needs a separate authorization, at which point the intended shape is checkpoint A (golden),
then phase 1, then phase 2 — three separately reviewable commits for one logical change, with the
phase-1 commit green on its own.
