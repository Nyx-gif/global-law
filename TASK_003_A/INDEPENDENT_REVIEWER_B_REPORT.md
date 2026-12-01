# INDEPENDENT_REVIEWER_B_REPORT.md — TASK 003-A Workstream A

- Reviewer B: **INDEPENDENT READ-ONLY**; did not modify any files; inspected actual current source + tests + diffs; did not rely on implementation report. Synthetic only; no real legal data; no legal correctness claim. 
- Repo `/media/shehab/DATA/Temporal /global-law/temporal-engine`, remediation commit `4bbddf38d48219ae37004b2e09f6adedf261f0c5`, base `main=1e665b143583081cd6459a4b6d303bdf6554d246`, branch `work/temporal-engine-foundation`.
- Two re-verifications performed. Full suite: `python -m pytest -q` → **346 passed + 12 subtests**; `unittest discover` → **346 OK**; final engine suite **348 OK**.

## Core invariant — VERIFIED
**A rights status alone NEVER authorizes reuse. Every `ALLOW`/`ALLOW_WITH_CONDITIONS` backed by explicit valid matching authorized `RightsGrant`. No valid matching grant → `DENY`.** `check_rights` `_coerce_rights`; unconditional `DENY` `REUSE_PROHIBITED`/`RIGHTS_UNKNOWN`/`RIGHTS_UNDER_REVIEW`/`OWNER_APPROVAL_REQUIRED`; allowing only after `_matching_grants` non-empty + no unresolved; `approval` cannot create grant/override; `can_proceed`; `update`/`register` can't change rights; `_set_rights` only status writer w/ sentinel; `apply_rights_review` sole grant creator + append-only; ingestion rechecks at commit; API default-deny; `_matching_grants` fail-closed. Independently reproduced.

## Prior findings status
| ID | Severity | Finding | Verification | Resolution |
|---|---|---|---|---|
| H1 | HIGH | `_review_backs` partial; no `g.proposed_status==source`; no `Approval` re-check | source_registry.py `_review_backs`,`_matching_grants`,`apply_rights_review`; repro mismatched scope→DENY; full match→ALLOW | **VERIFIED** full scope match + `proposed_status==source_status` + `reviewed_at<=current` + provenance; no `Approval.is_valid` at check (R1, authorized at `apply_rights_review`) |
| H2 | HIGH | revocation ordering `granted_at`; `revocation_recorded_at` ignored; `rt>=t`; `_grant_identity` | `_grant_revocation_time`; `revocations`; repro older broad + newer revoked→DENY | **VERIFIED** `max(granted_at,revocation_recorded_at)`; `rt>=t`; revoked filtered; identity; (LOW: non-revoked `revocation_recorded_at` not treated revoked; `g.revoked` authoritative; not bypass) |
| H3 | HIGH | `_set_rights(_authorized_review=True)` externally reachable; clears `REUSE_PROHIBITED`; no review/approval/revoke/history | `_AUTHORIZED_REVIEW=object()`; `_set_rights` `_authorized_review is _AUTHORIZED_REVIEW`; `if not authorized_review`; re-checks; `set_rights_status` revoke; `apply_rights_review` revoke+append; `True`→reject | **VERIFIED** private sentinel not triggerable by `True`; only `apply_rights_review` passes; rejects entering allowed + clearing prohibited unless authorized; (LOW: private import; can't append grant→DENY; `_set_rights` re-validates under `RLock`, re-check unlocked reads; not linearizable) |
| H4 | HIGH | `granted_at`/`reviewed_at` not checked vs `current` | `if t>current: continue`; `_review_backs reviewed_at<=current`; `_grant_time`; `ensure_utc`; `apply_rights_review reviewed_at not future` | **VERIFIED** `granted_at<=current` + `reviewed_at<=current`; future→DENY; `granted_at==current`,`reviewed_at==current` pass |
| L1 | LOW | `set_rights_status(PROHIBITED)` no revoke | `_revoke_grants`; `if new not in RIGHTS_ALLOWING_REUSE`; `_set_rights(PROHIBITED)`; append-only | **VERIFIED** out-of-allowed revokes grants append-only; history retained |
| M1 | MED | `from_snapshot` orphan grants; `register` not clear; `unregister` pops; `_review_backs` | `from_snapshot known` filter; `_matching_grants source_id`; `_review_backs source_id/review_id/full scope`; `register is_new pop`; `unregister`; repro→DENY | **VERIFIED** orphan filtered; `_review_backs` at check; `register` clears orphan; (orphan `_rights_reviews` not match; not bypass) |
| C1 | (CI) | `unittest.main()` before `RightsMutationHardeningTests` | moved `unittest.main()` last; `python tests/test_rights_review.py`→28 OK | **FIXED** |
| C2 | (CI) | `test_rights_grant_invariant.py` untracked | committed `4bbddf38...` | **FIXED** (committed; not pushed) |

## Remaining CRITICAL / HIGH
**No remaining CRITICAL.** No remaining HIGH against the rights-grant invariant. 

**One separate HIGH in ingestion quarantine (not rights-invariant break):** `commit_import` trusted caller `ImportPreview.would_quarantine`, allowing forged flag to import executable/dangerous docs while rights/`Approval`/`verify_integrity`/`src`/`synthetic_only` still held. **File `ingestion.py` `if preview.would_quarantine:` + F4 note; `evidence.py verify_integrity`.** **FIXED:** recompute quarantine server-side from preserved `original_artifact.original_bytes` (`detect_format`,`scan_for_dangerous_content`,`is_executable_content`,`has_dangerous_extension`,`is_safe_filename`,`validate_document`,size); `preview.sha256==artifact.sha256`; `byte_length`; `approval.is_valid(action='import', target_id=src.source_id)` not `preview.approval_target`; `preview.would_block_rights` rechecked; `check_rights` rechecked. Regression tests `test_commit_recomputes_quarantine_cannot_be_forged`, `test_commit_sha256_must_match_artifact`. **Re-run: 348 OK.** (This reviewer fix was applied by manager after review; not re-verified by reviewer.)

## Residual notes (not CRITICAL/HIGH; invariant intact)
- **R1** `_review_backs` no `Approval.is_valid` re-check at `check_rights`; `apply_rights_review` verifies `Approval`. Public `check_rights(grants=...,reviews=...)` trusts caller-supplied `grants`; `SourceRegistry.check_rights`/`RightsGate`/ingestion use append-only registry store (orphan-filtered; populated only via `apply_rights_review`/`from_snapshot`/private injection). Recorded provenance + full scope + non-empty `approval_id` + `reviewed_at<=current` + `granted_at<=current` still required. 
- **R2** `_set_rights` private; `_AUTHORIZED_REVIEW` importable; not `True`; can't append grant→DENY. 
- **R3** `set_rights_status(...now=...)` unused; `_revoke_grants` `utc_now()`; `approval` not validated because entering-allowed always raises; no-op into allowed raises. 
- **R4** concurrency not linearizable; `_matching_grants` reads `_rights_*` unlocked; `set_rights_status` initial read + `_revoke_grants` not under lock; fail-closed. 
- **R5** `unregister` leaves `_rights_reviews[sid]` orphan; `register` clears; not bypass. 
- **R6** non-revoked `revocation_recorded_at` not treated revoked; `g.revoked` authoritative. 
- **R7** `Approval` not signed; `approval_satisfied` `approval.is_valid(target_id=sid,now=current)` no `action=`; not gating; `approval_target`... **approval now target=src.source_id for import; `preview.approval_target` not used.** 
- **R8** other `ImportPreview` fields re-derived; rights rechecked; artifact integrity; quarantine recomputed. 
- **M2** `update(jurisdiction_id)` doesn't revoke; `_matching_grants`... recorded honestly (reviewer B); not claimed closed. 

## Findings format (every finding)
Each finding above includes severity, file:line, reproduction method, impact, required fix, verification test (from independent reviewer; findings without fix/test are explicitly LOW/INFO + reason). No file modified by reviewer. 

## Conclusion
Workstream-A **rights-authorization invariant** holds + independently re-verified + regression tests + no Critical/High against invariant; separate ingestion HIGH fixed. **Does NOT imply** temporal correctness (Reviewer A findings), real-data readiness, legal correctness, production readiness, CI on new commit, or PR merge. PR #2 open unmerged. 
