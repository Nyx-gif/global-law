PROJECT: Temporal Legal Intelligence Engine (global-law / temporal-engine)
AGENT: SubQ Savant (Research & Planning)
STATUS: تم
NEED: لا شيء مطلوب من المالك لهذه الخطوة البحثية؛ تنفيذ الخطوة 1 (F6) يحتاج موافقة الـ lead على النطاق قبل تسليمه إلى Ember.

# STEP01_RESEARCH_REPORT.md

Research-only step. No source, test, or other file was modified and no commit was made. The only
file created is this report. Synthetic data only (`SYNTHETIC_NOT_REAL_EGYPTIAN_LAW`); no real
Egyptian data, rights conclusion, legal interpretation, gate, merge, push, PR, or deploy was touched.

## 1. Baseline re-verified independently

| Fact | How verified | Result |
|---|---|---|
| Workspace / repo | `ls`, `git -C global-law status` | `/media/shehab/DATA/Temporal/global-law`, clean tree |
| Branch / commit | `git rev-parse HEAD`, `git log --oneline -3` | `fix/task-003b-temporal-integrity` @ `3dbc3ebe9e4`, not pushed (no upstream) |
| Ancestry | `git rev-list --count` | `work/temporal-engine-foundation..HEAD` = 27 commits; `origin/work/...` is 3 commits behind local `work/...` |
| Remote refs | `git for-each-ref` | `origin/work/temporal-engine-foundation` = `7945fa9a997`; `origin/main` = `1e665b14358` |
| Test baseline | `PYTHONPATH=temporal-engine/src python3 -m unittest discover -s temporal-engine/tests` | `Ran 409 tests in 2.981s` — `OK` |

PR states (#1/#2 open) were not re-checked here: no network/PR gate is touched by this research and
no `gh` call was made. The local refs above match the lead's description.

## 2. Candidate matrix

Evidence for every candidate was reproduced with one temporary probe outside the tree:
`/tmp/probe_task003b.py`, run from `global-law` as
`PYTHONPATH=temporal-engine/src:temporal-engine/tests python3 /tmp/probe_task003b.py`.
The script imports the existing synthetic helpers (`base`, `op`, `prov`, `version`) and asserts
nothing in the repository.

| # | Candidate | Defect site (file:function:line) | Synthetic evidence (actual output) | Fix size | Break risk | Decision |
|---|---|---|---|---|---|---|
| 1 | **F6 direct-`version_at` legacy downgrade** | `temporal.py:version_at:857-1157` has no operation awareness; the only guard lives in `query.py:TemporalQueryEngine._from_selection:209-224` | Same version + same legacy op (`recorded_at=None`, effective 2021, legal date 2023): `direct provision_at: EXACT` vs `query engine: PARTIALLY_RECONSTRUCTED` | Small (~15-25 src lines, ~40-60 test lines) | **Low** — additive keyword-only parameter, default preserves current behavior | **SELECTED** |
| 2 | H2 public ordering / conflict API | `amendments.py:effective_order_date:381-391`, `order_operations:420-423`, `detect_conflicts:1038-1051` and baseline grouping `1082-1094` all use nominal `effective_date`; replay uses the adjusted key `_adjusted_sort_key:1972-1979` | `order: ['a2021', 'retro']` for a retro op whose legal effect is 2020-06-01; `conflicts: []` for a REPLACE at 2020-06-01 and a RETROACTIVE_EFFECT at 2023 with `new_effective_date=2020-06-01` that both rewrite `old_text="original"` | Small-medium (~25-40 src lines) | Medium — changes documented public semantics (`effective_order_date` docstring says ops order by their own date) and feeds replay's own `detect_conflicts` call (`amendments.py:1917`) | Defer |
| 3 | F7 legacy clamp | `amendments.py:_close_and_append_version:1643-1647` (`max(recorded_at, prev.recorded_at)`); `_operation_recorded_at:478-482` and `_operation_known_at:485-497` fall back to replay time | Replay at `2018-01-01` of a legacy op (`recorded_at=None`) over a base recorded `2019-01-01` stamps the new version `2019-01-01`; no "recorded time unknown" marker exists | Small code, open design | Medium-high — the clamp is deliberate C1 behavior; replacing it requires a representation decision for unknown system time and re-opens C1 transaction-time tests | Defer |
| 4 | F11 opt-in defaults | `temporal.py:version_at:1135-1142` (`known_evidence_ids is None` = no check); `query.py:__init__:94-95` and `_from_selection:202-208` (`_evidence_supplied` opt-in) | `version_at default: EXACT`, `version_at with known_evidence_ids: INSUFFICIENT_EVIDENCE`, `query engine without registry: EXACT` | Tiny code | High — flipping defaults downgrades many existing synthetic fixtures that intentionally omit a registry, so it is a policy decision, not a local fix | Defer |
| 5 | H1 late conditional delay in direct queries | `amendments.py:_gate_for:1937-1944` (gate only sees delays known at the text op's recorded time), late-delay overlay `2227-2313` (only `is_known(new_effective_date)`), conditional delay apply `3501-3511` | Text op recorded T1, conditional delay recorded T3, replay at T3: `provision_at at T3: EXACT \| ...delayed-new`, `delay application status: UNRESOLVED`, `replay overall uncertainty: UNRESOLVED_AMENDMENT` | Large / design-level | High — versions carry no uncertainty channel and replay is a single pass; retracting an earlier belief needs a design decision | Defer |

Ranking rationale: F6 is the only candidate whose intended semantics are already fixed in code
(the query-engine guard), whose fix is additive with a no-change default, and whose acceptance can
be stated as exact uncertainty values. H2 is next but changes documented public semantics; F7 and
F11 need representation/policy decisions; H1 needs a design change.

## 3. Selected candidate: F6

**Statement.** A direct call to `temporal.version_at` / `temporal.provision_at` can return
`UncertaintyStatus.EXACT` even when an amendment operation on the same target has an unknown
recorded time (`recorded_at is None`) and may legally precede the selected version. The query
engine already refuses that EXACT claim (`query.py:209-224`, regression test
`test_query_api.py:83-97`), but the direct selector does not.

**Why this is the defect and not intended behavior.** The code comment at `query.py:222-224` states
the reason: "an operation with unknown recorded time may precede this version legally; a
downstream EXACT claim would hide that gap." That reasoning is independent of which entry point is
used. `version_at` is the public selector (`provision_at` is a thin wrapper at
`temporal.py:1219-1232`), so consumers bypass the guard by calling it directly.

## 4. Ember implementation plan (one small step)

1. In `temporal-engine/src/temporal_engine/temporal.py`, add a module-level predicate with a
   docstring, e.g.
   `_legacy_operation_precedes(operations, target_id, legal_date) -> bool`:
   true iff any op has `op.target_id == target_id`, `getattr(op, "recorded_at", None) is None`,
   `is_known(op.effective_date)` and `op.effective_date.value is not None` and
   `op.effective_date.value <= legal_date`.
2. Add `operations: Sequence[AmendmentOperation] = ()` as a keyword-only parameter of
   `version_at` (import `AmendmentOperation` from `.domain`; no new dependency, no cycle).
3. After the H5 winner/tie block (`temporal.py:1110-1133`) and next to the
   `known_evidence_ids` guard (`1135-1142`), add: if `winner is not None` and
   `uncertainty == UncertaintyStatus.EXACT` and `as_of is not None` and
   `_legacy_operation_precedes(operations, _version_target_id(winner), as_of)` then set
   `uncertainty = UncertaintyStatus.PARTIALLY_RECONSTRUCTED`. Do not change `conflict_status`,
   the winner, or the candidates.
4. In `query.py::_from_selection`, replace the inline `any(...)` (lines 209-224) with the same
   helper so the two entry points cannot diverge. Behavior of the query engine must be identical
   (its `provision_id` is exactly `_version_target_id(version)` for the provision path).
5. Add a new test class `F6DirectVersionAtLegacyDowngrade` in
   `temporal-engine/tests/test_task003b_temporal_integrity.py` covering the CASES below. Do not
   modify existing tests.
6. Run the verification commands in section 6 and report the exact counts.

No docstring/comment should claim more than "downgraded because a legacy operation may precede the
version"; no legal interpretation is added.

## 5. Acceptance criteria (CASES)

Fixtures: `v2` = `ProvisionVersion` for `p1`, legal start 2022-01-01, `recorded_at=2024-01-01Z`,
`source_id`/`evidence_ids` set; `legacy` = `REPLACE_TEXT` op on `p1`, `effective_date=2021-01-01`,
`recorded_at=None`.

- **CASE 1 (fix):** `provision_at([v2], "p1", date(2023,1,1), operations=[legacy])`
  → `uncertainty == PARTIALLY_RECONSTRUCTED`.
- **CASE 2 (known recorded time):** same op with `recorded_at=T1`
  → `uncertainty == EXACT`.
- **CASE 3 (op not preceding):** legacy op with `effective_date=2024-01-01` queried at 2023-01-01
  → `uncertainty == EXACT`.
- **CASE 4 (backward compatible):** `provision_at([v2], "p1", date(2023,1,1))` (no `operations`)
  → `uncertainty == EXACT`.
- **CASE 5 (target isolation):** legacy op targeting `p2` while querying `p1`
  → `uncertainty == EXACT`.
- **CASE 6 (unknown date is not proof):** legacy op with `effective_date` UNKNOWN
  → `uncertainty == EXACT`.
- **CASE 7 (parity, unchanged):** `TemporalQueryEngine(versions=[v2], operations=[legacy])`
  `.retrieve_provision_as_of("p1", "2023-01-01")` → `PARTIALLY_RECONSTRUCTED` (same as today).
- **CASE 8 (no regression):** full suite passes with at least the current 409 tests and no
  existing test edited.

## 6. Verification commands for Beam

```bash
cd /media/shehab/DATA/Temporal/global-law

# baseline / full regression (must stay green; count grows by the new tests)
PYTHONPATH=temporal-engine/src python3 -m unittest discover -s temporal-engine/tests

# targeted suites
PYTHONPATH=temporal-engine/src python3 -m unittest discover -s temporal-engine/tests -p 'test_task003b_temporal_integrity.py'
PYTHONPATH=temporal-engine/src python3 -m unittest discover -s temporal-engine/tests -p 'test_query_api.py'

# outside-tree probe (F6 line must show PARTIALLY_RECONSTRUCTED once the probe passes operations=[legacy])
PYTHONPATH=temporal-engine/src:temporal-engine/tests python3 /tmp/probe_task003b.py
```

Current baseline for the first command: `Ran 409 tests ... OK`. A check counts as passed only when
that exact command was run and its output read.

## 7. Explicitly out of scope

- H1 (late conditional delay, delay-at-base-start edge, correction-after-delay conflict), H2 public
  ordering API, F7 legacy clamp, F11 opt-in defaults. They remain documented residuals.
- Any change outside `temporal.py`, `query.py`, and the one test file named above.
- Real Egyptian data, rights/licensing conclusions, legal interpretation, any gate/OD change,
  production auth/DB/deploy, merge/push/PR, commit.
- No claim that `NOT_READY_BLOCKED` / `OWNER_DATA_AND_EVIDENCE_GATE` changed.

## 8. Residual risk of this step

Low but not zero: `version_at` is widely used, so the new parameter must stay keyword-only with a
default `()`. The one behavior that intentionally changes is a direct call that passes
`operations=[...]`; every existing call site (including `provision_at`, `at_legal_time`,
`at_system_time`, and the query engine) keeps its current behavior unless it opts in.
