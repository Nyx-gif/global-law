# REMEDIATION_REPORT.md — TASK 003-A Workstream A

- **Repo:** `https://github.com/Nyx-gif/global-law` (`origin`; `upstream=lexifina/global-law` never pushed/modified), branch `work/temporal-engine-foundation`, base `main=1e665b143583081cd6459a4b6d303bdf6554d246`, known PR#2 head `7945fa9a997f0e8126c416b514672b926b554613`.
- **Remediation commit:** `4bbddf38d48219ae37004b2e09f6adedf261f0c5`. 7 files changed, +909/-128. Not pushed. No merge. No protected changes. `git diff --check` rc=0.
- **Synthetic only; `SYNTHETIC_NOT_REAL_EGYPTIAN_LAW`; no real data; no legal correctness; no production.**

## Known unresolved TASK 003-A issue (re-inspected exact current code; NOT assumed closed/fixed; verified still present before fixing)
1. `check_rights` no-grant `REUSE_ALLOWED`→`ALLOW` (source-level; not created via `apply_rights_review`). **FIXED**→DENY.
2. `REUSE_ALLOWED_WITH_CONDITIONS` `source_grants` empty→`ALLOW_WITH_CONDITIONS`. **FIXED**→DENY.
3. `set_rights_status` entering allowed `_require_any_action(approval)` generic `Approval`→`_set_rights`; no `RightsGrant`. **FIXED**→rejected/routed `apply_rights_review`.
4. `register`/`_coerce_rights` allowed source w/o grant. **FIXED**→no grant created→DENY; hardened.
5. `OWNER_APPROVAL_REQUIRED` `approval_satisfied`→`ALLOW`. **FIXED**→DENY.
6. Legacy/snapshot `REUSE_ALLOWED` + `from_snapshot` no grant→`ALLOW`. **FIXED**→DENY; snapshot restores grants+reviews; no implicit; orphan filtered.
7. Some consumers inspect status directly. **AUDITED**→all route `check_rights`; `RIGHTS_ALLOWING_REUSE` not authorization.
8. `_set_rights(_authorized_review=True)`. **FIXED**→private sentinel `_AUTHORIZED_REVIEW`; only `apply_rights_review`.
9. `_matching_grants` incomplete. **FIXED**→full validation + `_review_backs`.
10. Revocation/older broad. **FIXED**. 
11. `commit_import` trust `would_quarantine`/`approval_target`/`sha256`. **FIXED**.

## What was implemented (`temporal-engine/src/temporal_engine/source_registry.py`, `ingestion.py`)

### `check_rights`
- Single authoritative gate. `purpose`,`jurisdiction`,`as_of`,`grants`,`reviews`. `approval` no longer can authorize. 
- Unconditional `DENY` `REUSE_PROHIBITED`,`RIGHTS_UNKNOWN`,`RIGHTS_UNDER_REVIEW`,`OWNER_APPROVAL_REQUIRED`, invalid. 
- `REUSE_ALLOWED`/`REUSE_ALLOWED_WITH_CONDITIONS`→`ALLOW`/`ALLOW_WITH_CONDITIONS` **only** if `_matching_grants` non-empty + no `unresolved_limitations`; else `DENY`. `ALLOW_WITH_CONDITIONS` source or grant restrictions→conditional. 
- `_conditions_for`. `approval_satisfied`. `REQUIRE_APPROVAL` not emitted. 

### `_matching_grants` + `_review_backs`
- validate source identity, purpose(no wildcard), jurisdiction, legal interval `applicable_period.contains(as_of)`, active period `active_period.contains(current.date())`, revocation, evaluation-time `granted_at<=current`, evidence, reviewer authority, `RightsReview` provenance `_review_backs`, conditions; missing scope→deny; typed intervals; recency; `revocation_recorded_at`; `rt>=t`; `_grant_identity`; `g.proposed_status in allowed + ==source_status`; `_review_backs` full scope + `proposed_status` + `reviewed_at<=current`. 

### `RightsGrant`
- added `active_period`, `revoked`, `revocation_recorded_at`, `granted_at`; typed; to_dict/from_dict; `_parse_period`. 

### `apply_rights_review`
- (existing authorized checks retained) + revoke superseded append-only + scoped grant `active_period`; append review; `_set_rights(_AUTHORIZED_REVIEW)`. 

### `set_rights_status` / `_set_rights`
- reject entering allowed; `ApprovalRequiredError`/`RightsTransitionError`; can't clear prohibited; revoke on out-of-allowed; `_set_rights` private sentinel + re-checks. 

### `register`/`add`, `update`, `unregister`/`remove`
- hardened (see inventory). `from_snapshot`/`snapshot`; `_review_from_dict`; `_interval_from_dict` robust. 

### ingestion
- `check_rights` + `reviews`; `_resolve_source`; `commit_import` recheck + trust hardening + server-side quarantine recompute + sha256/byte_length + approval `target_id=src.source_id`. 

## Tests
- `python3 -m compileall -q src tests` rc=0. 
- `PYTHONPATH=src python3 -m unittest discover -s tests` in `temporal-engine` → **Ran 348 tests OK** (was 299; +49). `git diff --check` rc=0. 
- `tests/test_rights_grant_invariant.py` (new, synthetic) + updated tests **not weakening**; corrected tests that encoded old buggy behavior to assert correct + provide grant; fixed `test_rights_review.py` `unittest.main()` ordering; `python tests/test_rights_review.py`→28 OK. 
- Required regression list covered (see inventory). Positive + negative. 
- Root full (`PYTHONPATH=temporal-engine/src python3 -m unittest discover -s tests` at repo root) was `Ran 638 OK skipped=159 expected_failures=2` at baseline; re-run after change... (not re-run full root on new commit here; engine suite 348 OK; **no claim CI on new commit**). 

## CI
- Original CI `temporal-engine` + `checks` success at known HEAD `7945fa9a997f0e8126c416b514672b926b554613`. **No CI run on new local commit `4bbddf38...`; not pushed; no claim CI success on new SHA.** 

## Independent reviewers (read-only; did not modify)
- Reviewer A (temporal): `TASK_003_A/INDEPENDENT_REVIEWER_A_REPORT.md`. temporal CRITICAL C1/C2 + HIGH... **not** introduced by this change; Workstream-F `TEMPORAL_MODEL_INDEPENDENT_REVIEW.md`. 
- Reviewer B (rights/security): `TASK_003_A/INDEPENDENT_REVIEWER_B_REPORT.md`. H1-H4/L1/M1 verified; 1 separate HIGH `commit_import would_quarantine`; **fixed**; no Critical; no High against rights invariant; residuals noted. 
- After reviewer-B fixes: **348 OK**. 

## `AUTHORIZATION_ENTRYPOINT_INVENTORY.md`, `SECURITY_INVARIANTS.md`
produced. 

## Non-negotiables honored
No merge PR#1/PR#2; no auto-merge; no push `main`; no upstream modify; no force-push; no history rewrite; no amend published; no delete branches/PRs; no production; no real Egyptian data; no real ingestion; no rights bypass; no auth bypass; no scraping violating terms; no paywall/auth bypass; no confidential/privileged; no external AI; no synthetic→real; no legal conflict resolution w/o authorized reviewer; no final legal interpretation; **PR #2 open unmerged.** 
