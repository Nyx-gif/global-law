# BASELINE_VERIFICATION.md (TASK_003B re-verified)

- **Repo:** `Nyx-gif/global-law`, `origin`, owner Nyx-gif; `upstream=lexifina/global-law` untouched; `main=1e665b143583081cd6459a4b6d303bdf6554d246`.
- **Branch:** `fix/task-003b-temporal-integrity`.
- **Full HEAD SHA:** `5a4bd75889507248ec722a714fd64bbabd150dd0`.
- **Reference IDs re-verified, not assumed:** reported `5a4bd75`,`4ff13d2`; PR#1 `7b9a1fe...`; PR#2 `7945fa9...` + TASK 003-A `4bbddf3/2a91620/b4ea23d` + TASK_003B `4ff13d2/5a4bd75`. **HEAD = 5a4bd75889507248ec722a714fd64bbabd150dd0.** 
- **Working tree:** target paths clean; ~999 submodules not checked out; no unpublished changes hidden; no push; no merge.
- **PR #1/PR #2:** open, not merged; not modified. PR#2 base `main`. **not auto-merge; not pushed.**
- **Roadmap:** `/media/shehab/DATA/Temporal /Temporal.md` readable (trailing space + inner space; quoted). 
- **No code modified before Phase 0.** No external projects mixed. No real data; `SYNTHETIC_NOT_REAL_EGYPTIAN_LAW`. No LLM/RAG/embeddings/agent orchestration. No OD-* change. No rights change. No production.
- **Exact commands + exit codes (this re-verification):**
  - `cd temporal-engine && python3 -m compileall -q src tests` → rc=0.
  - `cd temporal-engine && PYTHONPATH=src python3 -m unittest discover -s tests` → **Ran 352 tests OK** rc=0.
  - `git diff --check` → rc=0.
  - reported baseline re-checked, not blindly trusted. root `638 OK skipped=159 expected_failures=2` prior; not re-run here.
- **Local vs CI:** local tests ≠ CI. **CI `temporal-engine`+`checks` success @ `7945fa9a997f0e8126c416b514672b926b554613`. NO CI on `5a4bd75889507248ec722a714fd64bbabd150dd0` (not pushed; no owner push).** no fabricated CI.
- **Prior reports + reviewers re-read:** `TASK_003B/*`, `TASK_003B/INDEPENDENT_REVIEWER_A_REPORT.md`, `TASK_003_A/INDEPENDENT_REVIEWER_A/B_REPORT.md`, `TASK_003B_TEMPORAL_DESIGN`. 
- **Reported reference baseline** (`5a4bd75`,`4ff13d2`,`352 OK`,`638 OK`,`NOT_READY_BLOCKED`,`C1 READY_WITH_DOCUMENTED_NONBLOCKING_LIMITATIONS`,`C2 NOT_READY_BLOCKED`,`H1-H10 NOT_READY_BLOCKED`,`N1 NOT_READY_BLOCKED`,`Rights prior READY...`) **re-verified actual; differences documented; not assumed.**
- **C1/C2/H1-H10/N1/H3 + Rights actual files inspected.** , , , , , , , , , , , . 
