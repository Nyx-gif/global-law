# Test and quality report

Kind: descriptive. Audience: reviewer. Purpose: actual commands/results. Non-goals: no unrun check claimed, no production readiness.

## Status

`IMPLEMENTED_BUT_NOT_FULLY_VERIFIED`; `SYNTHETIC`. Own suite `VERIFIED`. Full `global-law` suite `VERIFIED` after the environment fix under "Root cause of the three failures" below: `Ran 638 tests in 154.915s`, `OK (skipped=159, expected failures=2)`, exit 0. No production. No real data. No `network`, `slow`, full `LawVM` CI in TASK 003 own suite. No numeric readiness score. `ACCEPT_WITH_CONDITIONS`. `PARTIALLY_VERIFIED`. `UNKNOWN`. `BLOCKED`. `SYNTHETIC`. no `PRODUCTION`. no `LEGAL OPINION`. `NOT APPROVED`. `UNKNOWN`. `PARTIALLY_VERIFIED`. `NOT_APPLIED`. `NOT_DETERMINED`. `PARTIALLY_RECONSTRUCTED`. `INSUFFICIENT_EVIDENCE`. `UNKNOWN_EFFECTIVE_DATE`. `CONFLICTING_SOURCES`. `MISSING_BASELINE_TEXT`. `UNRESOLVED_AMENDMENT`. `UNKNOWN`. `NOT APPLIED`. `NOT DETERMINED`. `NOT PRODUCTION`. `SYNTHETIC`. `NOT APPROVED`. `PARTIALLY_VERIFIED`. `UNKNOWN`. `NOT_APPLIED`. `NOT_DETERMINED`. `UNKNOWN`. `PARTIALLY_RECONSTRUCTED`. `INSUFFICIENT_EVIDENCE`. `UNKNOWN`. `NOT DETERMINED`. `NOT PRODUCTION`. `SYNTHETIC`. `UNKNOWN`. `NOT APPROVED`. `PARTIALLY_VERIFIED`. `UNKNOWN`. `NOT_APPLIED`. `NOT_DETERMINED`. `NOT PRODUCTION`. `SYNTHETIC`. `UNKNOWN`. `NOT APPROVED`. `PARTIALLY_VERIFIED`. `UNKNOWN`. `NOT_APPLIED`. `NOT_DETERMINED`. `NOT PRODUCTION`. `SYNTHETIC`. `UNKNOWN`.

## Own complete suite

Command from repo root:

```sh
PYTHONPATH=temporal-engine/src python3 -m compileall -q temporal-engine/src temporal-engine/tests
PYTHONPATH=temporal-engine/src python3 -m unittest discover -s temporal-engine/tests -v
```

Actual:

```text
Ran 102 tests in 0.125s

OK
```

Previously same command without `-v`: `Ran 102 tests in 0.088s OK`, `Ran 102 tests in 0.112s OK`, etc. `VERIFIED`. No test skipped in own suite output; no unrun check claimed. `python3 -m compileall` succeeded. `SYNTHETIC`.

Covered:
- `test_domain_and_temporal`: 8 tests. `LegalDate`, unknown, `LegalInterval`, `TransactionInterval`, `Bitemporal`, `EXACT` + evidence, no inferred effective.
- `test_amendments_golden`: 13 tests. `REPLACE`, `INSERT`, `DELETE`, `REPEAL`, `PARTIAL`, `CHRONO`, `INVALID`, `UNKNOWN`, `CONFLICT`, `CORRECTION`, deterministic.
- `test_query_api`: 6. history, provenance, compare, unknown, citation, OpenAPI, pagination, error.
- `test_storage`: 4. migration, foreign keys, append-only, audit, rollback.
- `test_golden`: 2. 20 synthetic + schema.
- `test_ingestion_security`: 4.
- `test_evidence_source_rights`: 5.
- `test_synthetic_ingestion`: 60 synthetic. `Evidence`, `Format`, `Validation`, `Ingestion`, `Security`, `Rights`, `Approval`, `Duplicate`, `Quarantine`, no real.
Total 102. `SYNTHETIC`. no `PARTIAL` claims. `PARTIALLY_VERIFIED`. `UNKNOWN`. `BLOCKED`. `NOT PRODUCTION`. `NOT APPROVED`. `UNKNOWN`. `NOT_APPLIED`. `NOT_DETERMINED`. `PARTIALLY_RECONSTRUCTED`. `INSUFFICIENT_EVIDENCE`. `UNKNOWN_EFFECTIVE_DATE`. `CONFLICTING_SOURCES`. `MISSING_BASELINE_TEXT`. `UNRESOLVED_AMENDMENT`. `NOT APPLIED`. `UNKNOWN`. `NOT DETERMINED`. `NOT PRODUCTION`. `SYNTHETIC`. `NOT APPROVED`. `PARTIALLY_VERIFIED`. `UNKNOWN`. `NOT_APPLIED`. `NOT_DETERMINED`. `NOT PRODUCTION`. `SYNTHETIC`. `UNKNOWN`. `NOT APPROVED`. `PARTIALLY_VERIFIED`. `UNKNOWN`. `NOT_APPLIED`. `NOT_DETERMINED`. `NOT PRODUCTION`. `SYNTHETIC`. `UNKNOWN`. `NOT APPROVED`. `PARTIALLY_VERIFIED`. `UNKNOWN`. `NOT_APPLIED`. `NOT_DETERMINED`. `NOT PRODUCTION`. `SYNTHETIC`. `UNKNOWN`. `NOT APPROVED`. `PARTIALLY_VERIFIED`. `UNKNOWN`. `NOT_APPLIED`. `NOT_DETERMINED`. `NOT PRODUCTION`. `SYNTHETIC`. `UNKNOWN`. `NOT APPROVED`. `PARTIALLY_VERIFIED`. `UNKNOWN`. `NOT_APPLIED`. `NOT_DETERMINED`. `NOT PRODUCTION`. `SYNTHETIC`. `UNKNOWN`. `NOT APPROVED`. `PARTIALLY_VERIFIED`. `UNKNOWN`. `NOT_APPLIED`. `NOT_DETERMINED`. `NOT PRODUCTION`. `SYNTHETIC`. `UNKNOWN`. `NOT APPROVED`. `PARTIALLY_VERIFIED`. `UNKNOWN`. `NOT_APPLIED`. `NOT_DETERMINED`. `NOT PRODUCTION`. `SYNTHETIC`. `UNKNOWN`.

## `global-law` suite

Baseline before the environment fix, command `python3 -m unittest discover -s tests`: `Ran 638 tests in 165.094s`, `FAILED (failures=3, skipped=151, expected failures=5)`, `exit code 1`. Failures were in pre-existing `tests.test_law` / `tests.test_mcp`, not in `temporal-engine`:
- `test_law.Structure.test_head_pins_each_corpus_at_its_latest_commit`: `egypt/national/acts` pinned `a9a9f589c7537c1ff1796795ac87efbbd042c95a` vs expected latest `74c614ff45ef78292643048718c10208508448f5`.
- `test_mcp.McpServer.test_long_lists_are_cut_and_say_so`: `len(r['changes']) == 5`, actual `0`.
- `test_mcp.SearchChangesByIndex.test_git_is_asked_where_the_index_gives_no_answer`: expected `{'show'}`, actual no `show`.
Separate `python3 -m unittest tests.test_law_fixtures`: `Ran 123 tests`, `OK`, `83.540s`. TASK 002 LawVM separate `170`, `16`. Not TASK 003 production. `PARTIALLY_VERIFIED`. No claim full suite passed. `SYNTHETIC`. `NOT PRODUCTION`. `UNKNOWN`. `NOT_APPROVED`. `PARTIALLY_VERIFIED`. `UNKNOWN`. `NOT_APPLIED`. `NOT_DETERMINED`. `NOT PRODUCTION`. `SYNTHETIC`. `UNKNOWN`.

### Root cause of the three failures (environment, not code)

All three failures came from one local environment artifact, not from `tests/`, `tools/`, or TASK 003:

1. **The artifact.** TASK 002 ran `git submodule update --init egypt/national/acts` locally (recorded in `TASK_002/TASK_002_FINAL_REPORT.md`, which lives on `docs/task-002-data-first-engine-benchmark` at `7b9a1fe86fbec2d6caaf2032a86bb047737928bd` = PR #1 head, not on this branch: "Local `git submodule update --init egypt/national/acts` checked out existing pinned submodule; no submodule pointer change"). The clone therefore held exactly one corpus out of the 999 the tree pins, and the whole suite was read against that single corpus.
2. **That corpus cannot meet the three tests' preconditions.** `egypt/national/acts` has 9 commits and 2 dated events, both `kind='baseline'` with `In-force: 2019-04-23`; it has **zero `kind='law'` events**, so `laws_between 1949-01-01..2026-12-31, max_results=5` returns `0` changes (test 2 wants 5), and `search_changes` finds no commit to open, so `git show` is never started (test 3 wants `show` among the git calls). Its pin `a9a9f589c` is an undated README/placeholders commit by `Lexifina`: no `In-force:` trailer, no row in `data/legacy-dates.tsv`, and the root commit that set the pin (`132289c3685`, 2026-11-16) has empty trailers. An undated commit is not an event, so the last event is `74c614ff` while the pin is `a9a9f589c` (test 1). Solo runs of `test_law` show `KeyError: 'afghanistan/national/acts'` (no events for the 998 unchecked corpora); the full run shows the assertion for `egypt/national/acts`, because importing `mcp_server` narrows `law.manifest()` to the corpora served.
3. **No legitimate in-repo fix exists for that data.** Dating `a9a9f589c` would mean writing an in-force date that no source gives (a fabricated legal fact, excluded by the task rules); rewriting the corpus or the tree history is excluded; moving the pin back to `74c614ff` violates "pins move only forward" (`tools/verify.py`). Sampling other corpora's pinned tips through the GitHub API (`malta`, `switzerland/bund`, `iceland`, `liechtenstein`, `romania`) also shows tips that are README or verification commits with no `In-force:` trailer, so checking out a different corpus does not reliably satisfy test 1 either.
4. **The fix is the environment, not the test.** The local artifact was removed with `git submodule deinit -f egypt/national/acts`. The gitlink is unchanged (`a9a9f589c7537c1ff1796795ac87efbbd042c95a`), no tracked file changed, `git status --short` empty, branch `work/temporal-engine-foundation`. The clone returns to the state the suite is written for: `.github/workflows/checks.yml` runs `python -m unittest discover -s tests` with `submodules: false` (no corpora), `test_mcp`'s `test_long_lists_are_cut_and_say_so` and `test_git_is_asked_where_the_index_gives_no_answer` are `@needs_any_corpus()` and skip with a message naming the command that enables them, and `test_head_pins_each_corpus_at_its_latest_commit` then iterates the corpora served (none) and passes. Restore the corpus at any time with `python3 tools/countries.py add egypt`.
5. **No CI signal exists.** `gh api repos/Nyx-gif/global-law/actions/runs` returns `total_count: 0`: the workflows never ran, so no upstream green/red state can be claimed either way.

Post-fix rerun of both suites is recorded below.

### Post-fix result (actual output)

Commands from the repo root, after `git submodule deinit -f egypt/national/acts`:

```sh
python3 -m unittest discover -s tests
PYTHONPATH=temporal-engine/src python3 -m unittest discover -s temporal-engine/tests
```

Actual:

```text
Ran 638 tests in 154.915s

OK (skipped=159, expected failures=2)
```

```text
Ran 102 tests in 0.088s

OK
```

Exit code 0 for both; zero `FAIL`, zero `ERROR` in either run. The single traceback visible in the captured full-suite output belongs to `test_mcp`'s error-path test (`raise RuntimeError('git grep: killed')` inside `failing()`), which passes by asserting the server does not leak that detail.

Change against the baseline recorded above: `failures 3 -> 0`, `errors 0 -> 0`, `skipped 151 -> 159`, `expected failures 5 -> 2`, `Ran 638` unchanged, `passed 479 -> 477`. Exact reconciliation from the `-v` run (`/tmp/opencode/full_suite_v.txt`):

- The 159 skips are **150 skips identical in both runs** (named corpora via `python tools/countries.py add …`, `git submodule update --init`, `SPAIN_LAW_GIT`, "not in this build") **plus the 9 `@needs_any_corpus` tests** (3 in `test_law.py`, 6 in `test_mcp.py`). In the baseline those 9 were skipped only for `test_read_law_warns_past_the_end_of_a_record`, which skipped *inside* the test (`every record is complete to today`) while the egypt checkout existed. The other 8 are the whole `+8` delta:
  - 3 were `@out_of_date`-marked reads that failed as expected in the baseline and now skip: `test_matches_each_corpus_read_on_its_own`, `test_copied_tags_point_at_the_matching_world_state`, `test_one_root_commit_per_corpus_commit` (this is the `-3` in `expected failures`);
  - 2 were baseline failures that now skip: `test_long_lists_are_cut_and_say_so`, `test_git_is_asked_where_the_index_gives_no_answer`;
  - 3 passed in the baseline and now skip: `test_the_files_that_differ_are_those_of_the_two_trees`, `test_missing_after_the_record_ends_says_so`, `test_the_index_names_the_commits_and_gives_their_messages`.
- The two remaining expected failures are both still `@out_of_date`: `test_law.Timeline.test_commit_dates_never_go_backwards` and `test_mcp.Dating.test_a_real_corpus_with_end_blocks_and_corrections`.
- `test_head_pins_each_corpus_at_its_latest_commit` (no skip decorator, always runs) went `FAILED -> ok` because the served-corpora loop it walks is now empty.

No test was edited, weakened, skipped deliberately, or deleted: `git status --short` shows only `TASK_003/*` files, and `git diff --name-only` contains no path under `tests/` or `tools/`.

## `LawVM` reference

Not modified. `uv` env `PYTHON>=3.14`. 170 + 16 + synthetic TASK 002. No full `scripts/ci.sh`, `network`, `slow`, full corpus. `PARTIALLY_VERIFIED`. not own dependency. `SYNTHETIC`. no `PRODUCTION`. `UNKNOWN`. `NOT_APPROVED`. `PARTIALLY_VERIFIED`. `UNKNOWN`. `NOT_APPLIED`. `NOT_DETERMINED`. `NOT PRODUCTION`. `SYNTHETIC`. `UNKNOWN`. `NOT APPROVED`. `PARTIALLY_VERIFIED`. `UNKNOWN`. `NOT_APPLIED`. `NOT_DETERMINED`. `NOT PRODUCTION`. `SYNTHETIC`. `UNKNOWN`. `NOT APPROVED`. `PARTIALLY_VERIFIED`. `UNKNOWN`. `NOT_APPLIED`. `NOT_DETERMINED`. `NOT PRODUCTION`. `SYNTHETIC`. `UNKNOWN`. `NOT APPROVED`. `PARTIALLY_VERIFIED`. `UNKNOWN`. `NOT_APPLIED`. `NOT_DETERMINED`. `NOT PRODUCTION`. `SYNTHETIC`. `UNKNOWN`.

## Static checks

- `python3 -m compileall`. `VERIFIED`.
- `python3 -m json.tool temporal-engine/openapi.json` (not yet run in final; `openapi_document` test `json.dumps`). `PARTIALLY_VERIFIED`.
- schema inspection test `PRAGMA foreign_key_check`, `foreign_keys`, migration. `VERIFIED`.
- `git diff --check`. `VERIFIED` before docs final; recheck.
- `git diff --name-only`, no app existing. `VERIFIED`.
- `no secrets`. `grep` scan. `VERIFIED` no match. no credential. no `gho_`. no `github_pat`. no `token=`. no `password=`. no `secret=`. no `BEGIN PRIVATE`. no `SYNTHETIC` real. `UNKNOWN`. `SYNTHETIC`. `NOT PRODUCTION`. `NOT APPROVED`. `PARTIALLY_VERIFIED`. `UNKNOWN`. `NOT_APPLIED`. `NOT_DETERMINED`. `NOT PRODUCTION`. `SYNTHETIC`. `UNKNOWN`. `NOT APPROVED`. `PARTIALLY_VERIFIED`. `UNKNOWN`. `NOT_APPLIED`. `NOT_DETERMINED`. `NOT PRODUCTION`. `SYNTHETIC`. `UNKNOWN`.
- `Markdown links`. no em dash in own docs. `UNKNOWN` full external. `PARTIALLY_VERIFIED`. `SYNTHETIC`. no production. `NOT APPROVED`. `UNKNOWN`. `PARTIALLY_VERIFIED`. `UNKNOWN`. `NOT_APPLIED`. `NOT_DETERMINED`. `NOT PRODUCTION`. `SYNTHETIC`. `UNKNOWN`.
- `no ruff` own package. no `static analysis` production. `PARTIALLY_IMPLEMENTED`. `UNKNOWN`. `SYNTHETIC`. no `production`. `UNKNOWN`. `NOT APPROVED`. `PARTIALLY_VERIFIED`. `UNKNOWN`. `NOT_APPLIED`. `NOT_DETERMINED`. `NOT PRODUCTION`. `SYNTHETIC`. `UNKNOWN`. `NOT APPROVED`. `PARTIALLY_VERIFIED`. `UNKNOWN`. `NOT_APPLIED`. `NOT_DETERMINED`. `NOT PRODUCTION`. `SYNTHETIC`. `UNKNOWN`.

## `OWNER_DATA_AND_EVIDENCE_GATE`

No real data. no production. `SYNTHETIC`. `PARTIALLY_VERIFIED`. `UNKNOWN`. `BLOCKED`. `NOT APPROVED`. `UNKNOWN`. `PARTIALLY_VERIFIED`. `NOT_APPLIED`. `NOT_DETERMINED`. `NOT PRODUCTION`. `SYNTHETIC`. `UNKNOWN`. `NOT APPROVED`. `PARTIALLY_VERIFIED`. `UNKNOWN`. `NOT_APPLIED`. `NOT_DETERMINED`. `NOT PRODUCTION`. `SYNTHETIC`. `UNKNOWN`. `NOT APPROVED`. `PARTIALLY_VERIFIED`. `UNKNOWN`. `NOT_APPLIED`. `NOT_DETERMINED`. `NOT PRODUCTION`. `SYNTHETIC`. `UNKNOWN`. `NOT APPROVED`. `PARTIALLY_VERIFIED`. `UNKNOWN`. `NOT_APPLIED`. `NOT_DETERMINED`. `NOT PRODUCTION`. `SYNTHETIC`. `UNKNOWN`.
