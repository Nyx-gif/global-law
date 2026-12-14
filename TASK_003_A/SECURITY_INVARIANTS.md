# SECURITY_INVARIANTS.md — TASK 003-A Workstream A

- Repo `Nyx-gif/global-law`, branch `work/temporal-engine-foundation`, remediation commit `4bbddf38d48219ae37004b2e09f6adedf261f0c5`, base `main=1e665b143583081cd6459a4b6d303bdf6554d246`.
- **Synthetic only. No real Egyptian/any legal data. No production. No legal correctness claim. No owner attestation = license. No public availability = unrestricted commercial reuse. No `REUSE_PROHIBITED` bypass. No fabricated dates/facts. Append-only history.**
- Authoritative gate: `check_rights`. See `AUTHORIZATION_ENTRYPOINT_INVENTORY.md`.

## CORE INVARIANT (required security invariant)
**A rights status alone NEVER authorizes reuse.** Every `ALLOW` / `ALLOW_WITH_CONDITIONS` decision is backed by an explicit, valid, matching, authorized `RightsGrant`. **No valid grant → `DENY`.** Applies to: direct registration; legacy snapshot; administrator; generic `Approval`; external registry; direct `check_rights`; restored snapshot; historical allowed status. `REUSE_ALLOWED` no grant→DENY. `REUSE_ALLOWED_WITH_CONDITIONS` no grant→DENY. `REUSE_PROHIBITED`→DENY. `OWNER_APPROVAL_REQUIRED`→DENY until authorized `RightsReview`. `RIGHTS_UNKNOWN`/`RIGHTS_UNDER_REVIEW`→DENY. Invalid status→`SourceValidationError`. `set_rights_status` to allowed rejected or routed through `apply_rights_review`. Generic `Approval` != `RightsGrant`. Snapshot/reload creates no implicit permission. Every consumer uses `check_rights`. Append-only history; nothing deleted; no history rewrite.

## `RightsGrant` matching requirements (`_matching_grants`, `_review_backs`) — validate, fail closed; missing scope→DENY
1. **Source identity** `g.source_id == source.source_id`. (not satisfied by global allow.)
2. **Authorized purpose** `purpose` non-empty & `purpose == g.permitted_use`; no wildcard; commercial/redistribution not implicit. 
3. **Jurisdiction** `g.jurisdiction` non-empty & `jurisdiction == g.jurisdiction`. 
4. **Legal interval** `g.applicable_period` typed `LegalInterval`; `as_of` required; `contains(as_of) is True`; unknown/conflicting/conditional→`None`→deny; `_parse_period` conservative unknown; invalid→unknown→deny. 
5. **Grant active period** `g.active_period is not None`; `contains(current.date()) is True`; missing/invalid→deny. 
6. **Revocation status** `not g.revoked`; `_review...`. 
7. **Evaluation-time validity** `_grant_time(g) <= current`; `reviewed_at <= current`; `applicable_period`...; `active_period`. 
8. **Applicable restrictions** `g.restrictions` surfaced (→ALLOW_WITH_CONDITIONS); `unresolved_limitations`→DENY; source `_conditions_for`...; `REUSE_ALLOWED_WITH_CONDITIONS`. 
9. **Required evidence** `g.evidence_ids` non-empty; `g.evidence_integrity` non-empty. 
10. **Reviewer authority** `g.reviewer_authority` non-empty; `g.reviewer_id`,`g.reviewer_role`. 
11. **RightsReview provenance** `_review_backs`: `g.review_id` + `g.approval_id` non-empty + matching `RightsReview` in `reviews`; full scope match (review_id, source_id, proposed_status==g.proposed_status==source_status, reviewer id/authority/role, approval_id, permitted_use, jurisdiction, `_parse_period(r.applicable_period)==g.applicable_period`, restrictions, unresolved, evidence_ids, evidence_integrity); `reviewed_at<=current`. No matching review→deny. 
12. **Conditions / limitations** `g.proposed_status` in allowed + `== source_status`; unresolved→deny; restrictions→ALLOW_WITH_CONDITIONS; `_conditions_for(source)`. 
**Typed intervals** `LegalInterval`/`LegalDate`; half-open + `start_inclusive`/`end_inclusive`; `UNKNOWN/NOT_APPLICABLE/BEFORE_RECORD/CONFLICTING/CONDITIONAL` semantics; `contains→bool|None`, `None`→fail closed. 
**Overlapping/conflicting** recency order `granted_at`; `revocations`; `rt >= t` revocation `revocation time = max(granted_at, revocation_recorded_at)`; **older broad cannot override newer revocation or narrower restriction**; conservative union restrictions; any unresolved→deny; conflicting→fail closed. 

## `apply_rights_review` (only way to create a grant; authorized)
`Approval` required; `action=="rights_review"`, `target_id==source_id`, `actor==review.reviewer_id`, `scope==review.reviewer_authority` no `*`, not currently/at-reviewed-at expired, `approval.approval_id==review.approval_id`; `review.source_id`, `previous_status==cur`, `reviewed_at` not future; `unresolved_limitations` empty; `evidence_ids`; `evidence_integrity`; reviewer id+authority+role; `rationale`; `approval_id`; clearing `REUSE_PROHIBITED`→scoped `permitted_use`+`jurisdiction`+`applicable_period`; `_set_rights(_AUTHORIZED_REVIEW)`; revoke superseded active grants append-only; append `RightsReview`; create scoped `RightsGrant`. **Generic `Approval` cannot**. Evidence submission != status change. `REUSE_PROHIBITED` not irreversible but reassessable only via authorized `RightsReview`. 

## `set_rights_status` / `_set_rights`
`set_rights_status`: `can_transition_rights`; can't clear `REUSE_PROHIBITED`; **entering `REUSE_ALLOWED`/`REUSE_ALLOWED_WITH_CONDITIONS` rejected** (no-approval→`ApprovalRequiredError`, generic approval→`RightsTransitionError`; use `apply_rights_review`); out-of-allowed→revoke grants append-only. `_set_rights`: **private sentinel `_AUTHORIZED_REVIEW`**; `_authorized_review is _AUTHORIZED_REVIEW`; `True` not authorized; re-check `can_transition_rights` + `REUSE_PROHIBITED` + entering-allowed unless authorized; `_validate_source`; only `apply_rights_review` passes sentinel; no grant appended → `check_rights` still DENY. `_authorized_review`. `_set_rights`. 

## Register / update / unregister
`register`/`add`: `_validate_source`; can't change rights/commercial on `allow_duplicate`; can't clear `REUSE_PROHIBITED`; can't bypass; allowed status w/o grant→DENY; new id clears orphan. `update`: can't set `license_or_rights_status`/`commercial_use_status`; no approval/review/history; `_validate_source`. `unregister`/`remove`: can't unregister `REUSE_PROHIBITED`; pops `_rights_grants`; append-only reviews; no re-register bypass. 

## Snapshot / from_snapshot / legacy
`snapshot`: sources + append-only `_rights_reviews` + `_rights_grants`. `from_snapshot`: re-validate source; restore reviews+grants only for known sources; `_review_backs` at check; restored allowed w/o grant→DENY; missing active_period→deny; revoked restored; no implicit permission; no auto-apply; no re-run `apply_rights_review`; `_review_from_dict`; `_interval_from_dict` robust. legacy `_source_from_dict`/`_coerce_rights`. 

## Ingestion (`preview_import` / `commit_import` / `_resolve_source`)
`preview_import` non-mutating; `check_rights`; no grant→`would_block_rights`. `commit_import`: `preview.would_block_rights`→BLOCKED; **recheck `check_rights` incl grants+reviews+approval at commit**→BLOCKED; re-derive `src`; `src.source_id==preview.source_id`; `synthetic_only`; `original_artifact.verify_integrity`; **recompute quarantine server-side from preserved original bytes**; `preview.sha256==artifact.sha256`; `byte_length`; **approval `action='import'`, `target_id=src.source_id`** (not `preview.approval_target`); explicit `Approval` not inferred; no rights bypass; no real ingestion. `_resolve_source` can't create grant. no automatic rights change. 

## API authorization (separate `ApiService._check`, `api.py`)
Default-deny; `KNOWN_ACTIONS`; `AuthorizationExtension` base denies; no authorizer→deny; no context→deny; unknown→deny; empty/non-str target→deny; `allowed is True` only; authorizer-error→deny; audit allow+deny before raise; `health` gated; `storage_audit_recorder` redacts; append-only audit; `AllowAllAuthorizationExtension` test-only; no production auth; no ingestion/rights API; no legal opinion; `production_ready=false`. **Does not replace `check_rights`.** 

## `Approval` (security.py)
`Approval` != `RightsGrant`; `is_valid`/`require` `action`,`target_id`,`actor`,`scope`,`approval_id`,`expires_at`,`conditions_acknowledged`; no wildcard for `rights_review`; no inference from content; not a substitute. 

## Correction / safety / audit
No silently created permission; no status-only; no silent unknown→known; no fabricated dates; `REUSE_PROHIBITED` not bypassable; `OWNER_APPROVAL_REQUIRED`; unresolved→deny; append-only; no delete history; originals preserved; safe ingestion (no eval/exec/pickle; `safe_filename`; `check_path_within`; no `extractall`; `scan_for_dangerous_content`; `is_executable_content`; `UNSAFE_FORMAT`...); no confidential/privileged/PII external; no external AI; no LLM/RAG inside engine; no real data; no legal-opinion; `production_ready=false`. 

## Independent review
Reviewer B (rights/security read-only) re-verified H1/H2/H3/H4/L1/M1 + invariant; then found 1 separate HIGH `commit_import would_quarantine`; **fixed** (server-side recompute + sha256 + approval target). No Critical. Reviewer B reports `TASK_003_A/INDEPENDENT_REVIEWER_B_REPORT.md`. Reviewer A (temporal) `TASK_003_A/INDEPENDENT_REVIEWER_A_REPORT.md`. No Critical/High against the **Workstream-A rights invariant** remains. 

## Workstream-A gate
`READY_WITH_DOCUMENTED_NONBLOCKING_LIMITATIONS` allowed only if every auth route fails closed + no Critical/High. Rights invariant + independent review + regression tests + 348 OK + original CI... **but** Reviewer A temporal CRITICAL/HIGH (separate Workstream F) + no pushed CI on new commit + no real-data/legal/production → overall `NOT_READY_BLOCKED`; Workstream-A-specific see `FINAL_CLOSURE_REPORT`. PR #2 open unmerged. 
