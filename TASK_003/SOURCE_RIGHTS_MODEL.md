# Source rights model

Kind: normative for synthetic engine. Audience: owner, legal reviewer. Purpose: source governance. Non-goals: no legal advice, no rights clearance, no import.

## Status

`IMPLEMENTED_BUT_NOT_FULLY_VERIFIED`; `SYNTHETIC`; real rights `BLOCKED`. `SourceRegistry`, `RightsStatus`, `check_rights`, `Approval`, `SourceDocument`. `VERIFIED` synthetic. No real source rights cleared. No `UNKNOWN` usable. `RIGHTS_UNKNOWN`. No `REUSE_PROHIBITED` override. `CONDITIONAL` conditions. `OWNER_APPROVAL_REQUIRED`. No approval inferred from document. No restricted data downloaded. No app change.

## `RightsStatus`

- `RIGHTS_UNKNOWN`
- `RIGHTS_UNDER_REVIEW`
- `REUSE_ALLOWED`
- `REUSE_ALLOWED_WITH_CONDITIONS`
- `REUSE_PROHIBITED`
- `OWNER_APPROVAL_REQUIRED`

Alias `RightsState`. `RIGHTS_ALL`, `RIGHTS_ALLOWING_REUSE`, `RIGHTS_BLOCKING_REUSE`, `RIGHTS_REQUIRING_APPROVAL`. Default-deny. `RIGHTS_UNKNOWN` not allowed. `RIGHTS_UNDER_REVIEW` not allowed. `REUSE_PROHIBITED` cannot proceed even approval. `REUSE_ALLOWED_WITH_CONDITIONS` only conditions met. `OWNER_APPROVAL_REQUIRED` explicit `Approval`. `is_allowed`, `can_proceed`, `conditions_must_be_met`. `approval_satisfied`. No silent. `SYNTHETIC`.

## `RightsGateDecision`

`ALLOW`, `ALLOW_WITH_CONDITIONS`, `REQUIRE_APPROVAL`, `DENY`. `RightsDecision` source, rights, purpose, reasons, conditions, approval. `check_rights`, `evaluate_rights`, `rights_gate`. `RightsGate`. `source`, `purpose`, `approval`, `now`, `conditions_acknowledged`. `SYNTHETIC`. No legal conclusion.

## `Approval`

`approval_id`, `actor`, `action`, `target_id`, `granted_at`, `scope`, `note`, `conditions_acknowledged`, `expires_at`. Explicit well-formed. `approval_for`. Not inferred. Not from document content. Not default yes. `ApprovalRequiredError`. `SYNTHETIC`. `DEFER_TO_OWNER`. No production approval.

## `SourceRegistry`

`register`, `get`, `list`, `filter`, `set_rights_status`, `rights_gate`, `synthetic_source`, `check_rights`. `SourceRegistryError`, `UnknownSourceError`, `DuplicateSourceError`, `SourceValidationError`, `RightsTransitionError`. `can_transition_rights`. `RIGHTS_TRANSITIONS`. No real data. `VERIFIED` synthetic. `SourceDocument` immutable. No production rights review. `SYNTHETIC`.

## `SourceDocument` fields

`source_id`, `source_name`, `source_owner`, `source_url_or_location`, `source_type`, `jurisdiction_id`, `coverage_period`, `document_identifiers`, `acquisition_date`, `publication_date`, `license_or_rights_status`, `terms_of_use`, `attribution_requirements`, `reuse_restrictions`, `redistribution_restrictions`, `commercial_use_status`, `verification_status`, `reviewer`, `supporting_evidence`, `content_hash`, `original_filename`, `original_preserved`. `original_preserved`. `source` separate from evidence. `SYNTHETIC`.

## `SourceType`

`OFFICIAL_PRIMARY`, `GOVERNMENT_REPRODUCTION`, `OFFICIAL_GAZETTE`, `COURT`, `SECONDARY_LEGAL_DATABASE`, `UNOFFICIAL_REPRODUCTION`, `TRANSLATION`, `UNKNOWN_PROVENANCE`, `SYNTHETIC`. No mixing. `lexifina` official reproduction vs `LawCodex` secondary; no claim. `SYNTHETIC` no real. `RIGHTS_UNKNOWN`. No paywall bypass. No scraping. `BLOCKED_BY_LEGAL_RIGHTS`.

## `Ingestion rights gate`

`IngestionService.require_rights_gate=True`, `require_explicit_approval=True`, `synthetic_only`, `rights_purpose=import`. `preview_import` non-mutating; `dry_run`; `commit_import` explicit approval. `would_block_rights`, `would_require_approval`, `approval_satisfied`, `quarantine`. `REUSE_PROHIBITED` blocks. `UNKNOWN` blocks. `REUSE_ALLOWED_WITH_CONDITIONS`. No real import. `OWNER_APPROVAL_REQUIRED`. `SYNTHETIC`.

## `OWNER_DATA_AND_EVIDENCE_GATE`

Owner/legal must supply rights evidence, attribution, reuse, redistribution, commercial, derivative, restricted source, official source authenticity, production approval. No real production import. `BLOCKED_BY_LEGAL_RIGHTS`. `DEFER_TO_OWNER`. `SYNTHETIC`.
