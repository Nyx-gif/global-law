# Evidence and provenance specification

Kind: normative for synthetic engine. Audience: reviewers, legal data. Purpose: define evidence model. Non-goals: no legal authority, no checksum authenticity, no production certification.

## Status

`IMPLEMENTED_BUT_NOT_FULLY_VERIFIED`; `SYNTHETIC`; real source `BLOCKED`. `EvidenceRecord`, `LegalAssertion`, `SourceDocument`, `OriginalArtifact`, `EvidenceProvenance`, `ProvenanceChain`. `VERIFIED` synthetic. No real Egyptian evidence. No checksum-only authenticity. No legal interpretation. `legal_effect_status=NOT_DETERMINED`.

## `EvidenceRecord`

`evidence_id`, `source_id`, `source_reference`, `original_source_reference`, `document_hash`, `page_or_article_location`, `extracted_text_reference`, `acquisition_timestamp`, `source_version`, `evidence_verification_status`, `conflicting_evidence`, `human_review_status`. UTC timezone. `document_hash` required. `EvidenceVerificationStatus.UNVERIFIED/VERIFIED/DISPUTED/UNKNOWN`. `HumanReviewStatus`. `conflicting_evidence`. `NOT_DETERMINED`. `SYNTHETIC`.

## `OriginalArtifact` / `DerivedArtifact`

Original bytes preserved unmodified + SHA-256 + byte length + original filename. Derived sanitized/extracted/normalized text separate + references original hash. `original_preserved`. No original mutation. `OriginalArtifact.verify_integrity`. `sha256_bytes`, `sha256_text`, `sha256_file`, `verify_sha256`, `normalized_text_hash`. `content hash` not authenticity. No OCR/PDF extraction claim. `SYNTHETIC`.

## `EvidenceProvenance`

Source id, source reference, original source reference, content hash, acquisition timestamp, source version, verification, human review, conflicting evidence; append-only `ProvenanceChain` `ProvenanceEvent`. `ProvenanceAction`. `to_domain_record`. `new_evidence_id`, `new_event_id`. `build_evidence_provenance`. No silent custody edit. `SYNTHETIC`.

## `Provenance` query

`TemporalQueryEngine.provenance(version)`, `ApiService.retrieve_source_evidence`. `source_id`, `evidence_ids`, `original_text_reference`, `content_hash`, `source_authenticity_status`, `source_integrity_status`, `text_extraction_accuracy_status`, `legal_interpretation_status=NOT_DETERMINED`, `legal_effect_status=NOT_DETERMINED`, `unknown_fields`, note. `has_provenance`. `INSUFFICIENT_EVIDENCE`. `missing evidence`. `UNKNOWN`. `SYNTHETIC`.

## `LegalAssertion`

`assertion_id`, `statement`, `evidence_ids`, `source_authenticity_status`, `source_integrity_status`, `text_extraction_accuracy_status`, `legal_interpretation_status`, `legal_effect_status`. `VERIFIED` code; not production. `evidence is not authority`. `LawVM` reference `ExecutionAuthorization`. No own `ExecutionAuthorization`. No silent promotion.

## Five distinctions

1. Source authenticity. `UNKNOWN`, `VERIFIED`, `DISPUTED`, official `SourceType`. Checksum no.
2. Source integrity. SHA-256 + original preserved. Checksum no authenticity.
3. Text extraction accuracy. `UNKNOWN` unless evidence; no OCR claim; sanitized derived separate.
4. Legal interpretation. `NOT_DETERMINED`; no legal opinion.
5. Legal effect determination. `NOT_DETERMINED`; no production legal effect; `UNKNOWN_EFFECTIVE_DATE`, `CONFLICTING_SOURCES`, `INSUFFICIENT_EVIDENCE`. No fabricated legal effect.

## `SourceDocument`

`source_id`, `source_name`, `source_owner`, `source_url_or_location`, `source_type`, `jurisdiction_id`, `coverage_period`, `document_identifiers`, `acquisition_date`, `publication_date`, `license_or_rights_status`, `terms_of_use`, `attribution_requirements`, `reuse_restrictions`, `redistribution_restrictions`, `commercial_use_status`, `verification_status`, `reviewer`, `supporting_evidence`, `content_hash`, `original_filename`, `original_preserved`. `SourceType.OFFICIAL_PRIMARY`, `GOVERNMENT_REPRODUCTION`, `OFFICIAL_GAZETTE`, `COURT`, `SECONDARY_LEGAL_DATABASE`, `UNOFFICIAL_REPRODUCTION`, `TRANSLATION`, `UNKNOWN_PROVENANCE`, `SYNTHETIC`. No mixing. `VERIFIED` code.

## `Citation`

`LegalCitation`, `CitationResolutionEngine`. `resolution_status`. `UNRESOLVED_AMENDMENT`, `CONFLICTING_SOURCES`, `INSUFFICIENT_EVIDENCE`. No target invented. `PARTIALLY_IMPLEMENTED`. `SYNTHETIC`.

## `SOURCE & RIGHTS`

`RightsStatus` separate. `SOURCE_RIGHTS_MODEL`. `RIGHTS_UNKNOWN`, `RIGHTS_UNDER_REVIEW`, `REUSE_ALLOWED`, `REUSE_ALLOWED_WITH_CONDITIONS`, `REUSE_PROHIBITED`, `OWNER_APPROVAL_REQUIRED`. No unknown rights usable. `Approval`. No document content approval. `BLOCKED_BY_LEGAL_RIGHTS`. `SYNTHETIC`.

## Audit

`AuditRecord`, SQLite `audit_records` append-only trigger, `append_audit`. No tamper-proof production claim. `PARTIALLY_IMPLEMENTED`. No secrets. `redact_secrets`. No sensitive data committed. `SYNTHETIC`.
