---
PROJECT: Temporal Legal Intelligence Engine
AGENT: Beam Contributor (QA & Integration)
STATUS: DONE — STEP10-D11 independent QA complete; no code or test changes made
NEED: لا شيء من المالك

# STEP10-D11 commencement storage wiring — independent QA report

Scope: independent verification only. No repository files were modified; all probes and the mutant were written under `/tmp`. The implementation was checked against `TASK_003B/STEP10_DIRECTOR_DECISION.md` and `TASK_003B/STEP10_WIRING_RESEARCH_REPORT.md`.

## 1. Commands run and literal results

```text
$ PYTHONPATH=src python3 -m pytest -q
582 passed, 9236 subtests passed in 3.44s

$ PYTHONPATH=src python3 -m pytest -q tests/test_step10_wiring.py
11 passed in 0.07s

$ PYTHONPATH=src python3 -m pytest -q tests/test_task003b_temporal_integrity.py -k a12
7 passed, 76 deselected in 0.26s

$ PYTHONPATH=src python3 -m pytest -q tests/test_step06_caller_audit.py
7 passed, 7 subtests passed in 0.14s

$ PYTHONPATH=src python3 -m pytest -q tests/test_step08_replay_golden.py tests/test_step08_module_boundaries.py
3 passed, 43 subtests passed in 0.19s

$ python3 -m compileall -q src tests
compileall: OK

$ grep -n "selection = provision_at" src/temporal_engine/query.py
99:        selection = provision_at(self.versions, provision_id, _coerce_date(legal_date), transaction_time)

$ grep -n "res = commencement_of(" src/temporal_engine/amendments.py
1668:        res = commencement_of(

$ git diff --check
(no output; exit 0)

$ python3 /tmp/step10_oracle_real.py
TOTAL {'replay': 19, 'engine': 900, 'version_at': 900}
FAILURES {}
```

Oracle per-scenario digests matched the lead's recorded output exactly, including `retro_replace ... sha256=02b4297bb3f31020`. All 19 scenarios had 0 mismatches and `replay_golden_match: true`; all scenario `storage_sha256_equals_memory: true`.

## 2. Judgment by group

- **Full suite (§7.1): PASS.** `582 passed, 9236 subtests`, matching the decision's expected count after adding 11 tests.
- **New wiring tests (§7.2): PASS.** `tests/test_step10_wiring.py`: 11/11.
- **Pin and A12 (§7.3): PASS.** `query.py` line 99 is unchanged as the pin requires; A12 tests are unedited and pass 7/76. Caller-audit pin is exactly `1668`, matching `grep`.
- **Golden and boundaries (§7.4): PASS.** 3 passed, 43 subtests; golden fixture untouched by hash.
- **Replay oracle (§7.5): PASS.** 19 replay projections, 900 engine comparisons, 900 selector comparisons, zero mismatches, zero failures, memory digest equals storage digest for every scenario.
- **Hash and diff proof (§7.6): PASS.** `git diff --check` is silent; compileall passes. The six protected hashes are:
  - `commencement.py`: `6b85db1e...`
  - `domain.py`: `3256b6e2...`
  - `001_initial.sql`: `1b999ed1...`
  - `001_initial.rollback.sql`: `869c446e...`
  - `test_step08_replay_golden.py`: `79eb7578...`
  - `step08_replay_golden.json`: `5354c8c1...`
- **Module-level storage import discipline: PASS.** `query.py` has no module-level `storage` import; the only storage import is the local `from .storage import commencement_events_for` inside `_from_selection`.

## 3. Guards

Independent probe results:

- `storage` plus non-empty `commencements`: raises `ValueError` at both engine construction and replay entry; message contains both `storage` and `commencements`, the storage type name, and the explicit event count.
- `storage` plus `commencements=()`: accepted at both doors; engine retains `storage` and empty commencements.
- `commencements=None`: rejected by the pre-existing `_require_commencements` guard with the original message containing `None` and `commencements=()`. This is intended: `None` is not accepted as a second authority, and the guard runs before `_require_commencement_sources`.
- `storage=None`: behavior unchanged from commencements-only. Engine uncertainty remained `EXACT` in the probe and replay follows the explicit sequence path.
- Replay guard also runs before explicit system-time handling, so a conflict cannot half-run a replay.

## 4. Undated pair and mutant

Normal `(a)` case (known + undated) and `(b)` case (known only) were reproduced independently:

- Normal `(a)`: engine `UNRESOLVED_AMENDMENT`, selector `UNRESOLVED_AMENDMENT`, analysis `KNOWN_WITH_UNKNOWN_COMMENCEMENT`, replay `UNRESOLVED`.
- Known-only `(b)`: engine `EXACT`, selector `EXACT`, analysis `KNOWN_COMMENCED`, replay `APPLIED`.

Independent mutant in `/tmp/step10_mutant_probe.py`: a modified helper returning only `storage.list_commencement_events().known` was substituted without changing repository files. The three storage-wired doors reverted from the `(a)` outcomes to the `(b)` outcomes:

- engine: `UNRESOLVED_AMENDMENT` → `EXACT`
- selector: `UNRESOLVED_AMENDMENT` → `EXACT`
- analysis: `KNOWN_WITH_UNKNOWN_COMMENCEMENT` → `KNOWN_COMMENCED`
- replay: `UNRESOLVED` → `APPLIED`

This confirms the mutant is real and that dropping the undated bucket manufactures certainty.

## 5. Fetch semantics

Independent probes:

- Engine at `transaction_time=T2`: exactly two `commencement_events` SELECTs. One has `recorded_at <= '<T2>'` and `target_id = 'p1'`; the other is the undated bucket with `recorded_at IS NULL`. No banned semantic columns (`condition`, `commencement_knowledge`, `unknown_date`, `precision_kind`, `commencement_lower`, `commencement_upper`, `commencement_date_json`) appear in either SQL.
- Replay: exactly two SELECTs, both open (`recorded_at IS NOT NULL` and `recorded_at IS NULL`), with no `recorded_at <=` cutoff. The helper's single open fetch is therefore preserved.
- Order: swapping `known` and `undated` in the list passed to the gate and `commencement_of` did not change the verdict; the gate still returns `UNRESOLVED_AMENDMENT`.

## 6. Scope and defects

Files changed by STEP10 as required:

- `src/temporal_engine/storage.py` — helper only
- `src/temporal_engine/temporal.py` — guard only
- `src/temporal_engine/query.py` — constructor storage state, guard, per-query fetch; lines 24/91/93 extended in place
- `src/temporal_engine/amendments.py` — replay `storage` parameter, docstring lines, entry guard, open fetch
- `tests/test_step06_caller_audit.py` — caller-audit integer only (`1659` → `1668`)
- `tests/test_step10_wiring.py` — 11 tests (new)

Git status also shows the pre-existing STEP01–STEP09 uncommitted modifications and untracked files; those are context, not STEP10 changes. `git diff --check` is silent.

Defect log: **no defects found.** The only observation is that `commencements=None` is rejected by the pre-existing guard before the new guard, so its message intentionally does not name `storage`; this matches Q2 and the pinned test 4.

## 7. Recommendation

Recommend closing STEP10-D11: all required commands pass, the independent oracle reproduces 19/900/900 with zero mismatches and matching digests, both guards behave as specified, the undated mutant is reproducible, fetch semantics are correct, and all protected hashes and pins are preserved. No commit, stage, push, PR, merge, or tag was performed.
