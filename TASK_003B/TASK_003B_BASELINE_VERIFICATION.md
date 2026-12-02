# TASK_003B_BASELINE_VERIFICATION.md (Phase 0)

- **Repo:** `https://github.com/Nyx-gif/global-law`, `origin`, owner `Nyx-gif`; `upstream=lexifina/global-law` never modified/pushed; `main=1e665b143583081cd6459a4b6d303bdf6554d246`. 
- **Before changes (Phase 0):** branch `work/temporal-engine-foundation`, HEAD `b4ea23d380db5f4b488eee93fba4a242cbe4982d`. PR #1 (`7b9a1fe...`) & PR #2 (`7945fa9...` + local Workstream-A commits `4bbddf3/2a91620/b4ea23d`) open/not merged; PR #2 base `main`. CI `temporal-engine`+`checks` success @ `7945fa9a997...`; no CI on later local commits. working tree clean on target paths. **Reference IDs (`4bbddf3/2a91620/b4ea23d`; PR#2 `7945fa9`; main `1e665b1`) re-verified, not assumed.** 
- **Roadmap:** `/media/shehab/DATA/Temporal /Temporal.md` readable (path has trailing space + inner space; quoted). Used as primary 13-stage reference; not invented. 
- **No code modified before Phase 0.** No external repo (8Giga/RAG/embeddings/DeepVerifier/OfflineLegalLibrary/AgentRuntime/VibeTrading) mixed. `package/8Giga...` not implementation source. No real data; `SYNTHETIC_NOT_REAL_EGYPTIAN_LAW`. 
- **Baseline tests (exact commands + exit codes):** 
  - `cd temporal-engine && python3 -m compileall -q src tests` → rc=0. 
  - `cd temporal-engine && PYTHONPATH=src python3 -m unittest discover -s tests` → **Ran 349 OK** rc=0 (before TASK_003B). 
  - `git diff --check` → rc=0. 
- **Prior independent Reviewer A (temporal, read-only):** `TASK_003_A/INDEPENDENT_REVIEWER_A_REPORT.md`. Verified C1/C2 + H1-H10 etc. still relevant. Reviewer B `TASK_003_A/INDEPENDENT_REVIEWER_B_REPORT.md`. 
- **TASK_003-A artifacts read:** `AUTHORIZATION_ENTRYPOINT_INVENTORY`, `SECURITY_INVARIANTS`, `REMEDIATION_REPORT`, `FINAL_CLOSURE_REPORT`, tests. 
- **C1 reproducible before change:** `recorded_at==superseded_at`, `known_at` `t<superseded_at`, `_close_and_append_version` `superseded_at=rec`, uniform `recorded_at=rec`, `prev` transaction-closed. 
- **C2 reproducible before change:** replay `apply_corrections(all_input_ops)` not transaction-filtered; `CORRECT_PREVIOUS_AMENDMENT` no version; `correction_of_version_id` not passed; `apply_version_corrections`. 

## Created isolated branch
`fix/task-003b-temporal-integrity` (from `work/temporal-engine-foundation` @ `b4ea23d...`). Not pushed. No merge. 
