# 00 Repository baseline — TASK 003-A Phase 01

Kind: descriptive. Audience: owner, reviewers. Purpose: exact pre-modification baseline for TASK 003-A. Non-goals: no changes in this phase.

Captured: `2026-12-01T07:18:55Z` (T0) to `2026-12-01T07:18:58Z` (T1), after `git fetch origin` (`fetch-rc=0`).

## Identity

- Repository `https://github.com/Nyx-gif/global-law`, owner `Nyx-gif`, public. `VERIFIED` via `gh api repos/Nyx-gif/global-law`.
- `origin` = `https://github.com/Nyx-gif/global-law.git` (fetch+push). `upstream` = `https://github.com/lexifina/global-law.git` (never pushed). `VERIFIED`.
- Working branch `work/temporal-engine-foundation`, status `ahead 7` of `origin/main`, working tree clean, nothing staged. `VERIFIED`.

## SHAs (local == remote, verified with `git ls-remote --heads origin`)

| Ref | SHA |
|---|---|
| `main` (local == remote) | `1e665b143583081cd6459a4b6d303bdf6554d246` |
| `docs/task-002-data-first-engine-benchmark` (PR #1 head) | `7b9a1fe86fbec2d6caaf2032a86bb047737928bd` |
| `work/temporal-engine-foundation` (PR #2 head, this branch) | `ea596b99f509dd281cbbda6140ca35c615cafee3` |

## Pull requests (via `gh api`)

- PR #1: `state=open`, `merged=false`, `base=main`, `head=7b9a1fe86f…`, `commits=2`, `updated=2026-11-30T20:16:54Z`. Untouched by this task. `VERIFIED`.
- PR #2: `state=open`, `merged=false`, `base=main`, `head=ea596b99f50…`, `commits=7`, `updated=2026-12-01T06:52:06Z`. Primary remediation target. `VERIFIED`.

## Ancestry and scope

- `merge-base(work/temporal-engine-foundation, main)` = `1e665b143583081cd6459a4b6d303bdf6554d246`.
- `merge-base(docs/task-002-…, main)` = `1e665b143583081cd6459a4b6d303bdf6554d246`.
- PR #2 does **not** depend on PR #1 (`git merge-base --is-ancestor` → NO): independent, file-disjoint. `VERIFIED`.
- PR #2 changed files vs `main`: **58, all `A` (additions), zero modifications of pre-existing files**; top-level split `30 TASK_003/` + `28 temporal-engine/`. `VERIFIED`.
- All PR #2 files are text (`.md`, `.py`, `.json`, `.sql`); no binaries, no generated artifacts, no `.pyc` tracked (`git diff --name-only` filter). `VERIFIED`.
- No staged changes at baseline. `main` == `origin/main`. `VERIFIED`.

## Safety constraints carried forward

Only `work/temporal-engine-foundation` may be modified. No force-push, no history rewrite, no amending published commits, no push to `main`, no modification of PR #1, no merge of PR #2, no deployment, no real Egyptian legal data, no scraping, no upstream push.

## Baseline test state (recorded before any change)

Full suite at `8740adf3622`-era tree: `Ran 638 tests in 171.104s`, `OK (skipped=159, expected failures=2)`, exit 0; engine suite `Ran 102 tests in 0.110s`, `OK`, exit 0; fixtures `Ran 123 tests in 83.798s`, `OK`. Evidence files `/tmp/opencode/final_full_suite.txt`, `/tmp/opencode/final_engine_suite.txt`. Re-run against the exact final HEAD in Phase 13.
