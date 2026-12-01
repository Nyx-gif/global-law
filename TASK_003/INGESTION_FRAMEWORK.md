# Ingestion framework

Kind: descriptive. Audience: data engineers. Purpose: safe replaceable ingestion. Non-goals: no real data, no scraping, no production import, no OCR claim.

## Status

`IMPLEMENTED_BUT_NOT_FULLY_VERIFIED`; `SYNTHETIC`. `IngestionService`, `SourceConnector`, `FileConnector`, `OriginalArtifact`, `EvidenceProvenance`, `SourceRegistry`, `check_rights`, `Approval`, `QuarantineStore`, `DuplicateDetector`. `VERIFIED` synthetic tests. No real Egyptian data. No scrape. No restricted. No external. No production. `OWNER_DATA_AND_EVIDENCE_GATE`.

## Source connector interface

`SourceConnector` Protocol `source_id`, `list_documents`, `fetch`. `SourceDocumentRef`, `FetchedDocument`. `FileConnector` local file intake read-only, safe containment, safe filename, size. No network. No `FileConnector` scraping. `SourceDocument`. `PARTIALLY_IMPLEMENTED`. `SYNTHETIC`.

## File intake

`data: bytes`, `filename`, `source_id`, `source`, `rights_status`, `approval`, `acquired_at`, `source_version`, `source_reference`, `original_source_reference`, `page_or_article_location`, `actor`, `max_bytes`, `now`. `safe_filename`, `path traversal`, `size`, `dangerous extension`, `safe_read_bytes`. `FileConnector.fetch`. `original_preserved`. No execution. `VERIFIED`. `SYNTHETIC`.

## Format detection

`DocumentFormat`, `detect_format`, `is_safe_format`, `SAFE_FORMATS`, `UNSAFE_FORMATS`, `TEXT_FORMATS`. `TEXT`, `MARKDOWN`, `HTML`, `XML`, `SVG`, `JSON`, `CSV`, `TSV`, `RTF`, `PDF`, `DOCX`, `XLSX`, `PPTX`, `ODT`, `ODS`, `ODP`, `EPUB`, `ZIP`, etc; `UNKNOWN`, `BINARY`, `EXECUTABLE`, `EMPTY`. `magic`, `extension`, `mismatch`, `safe`. Unknown not safe. No silent. `SYNTHETIC`. `HTML` active content flagged. no execution.

## Document metadata extraction

`SourceDocument`, `SourceDocumentRef`, `OriginalArtifact`, `ImportPreview`, `safe_filename`, `original_filename`, `original_source_reference`, `source_reference`, `source_version`, `source_id`, `acquired_at`, `acquisition_date`, `document_identifiers`. `UNKNOWN`. No invented. `PARTIALLY_IMPLEMENTED`. `SYNTHETIC`.

## Content hashing

`sha256_bytes`, `sha256_text`, `sha256_file`, `hash_original`, `verify_sha256`, `normalized_text_hash`, `is_valid_sha256`, `content_hash`. `ImportPreview.sha256`, `OriginalArtifact.sha256`. `expected_sha256`. `HASH_MISMATCH`. `SOURCE INTEGRITY` not authenticity. `SYNTHETIC`.

## Original file preservation

`OriginalArtifact.capture`, original bytes unmodified + SHA256 + length + original filename. `original_preserved`. `DerivedArtifact`. No overwrite. `schema original_preserved=1`. `VERIFIED`. `SYNTHETIC`.

## Text extraction interface

`TextExtractor`, `SanitizedTextExtractor`, `sanitized_text`, `sanitize_text`, `decode_text_bytes`. Original preserved. `PDF/DOCX/XLSX` not OCR; binary no invented text; no PDF extraction claim. `PARTIALLY_IMPLEMENTED`. `SYNTHETIC`. `UNKNOWN`. `INSUFFICIENT_EVIDENCE`. `MISSING_BASELINE_TEXT`.

## Normalization pipeline

`ConservativeNormalizer`, `normalize_text`, `normalize_text_for_dedup`, `sanitize_text`, `remove_control_characters`, `strip_bom`, `normalize_unicode`, `normalize_newlines`. Normalized for matching separate; no original overwrite. No legal correction. `PARTIALLY_IMPLEMENTED`. `SYNTHETIC`.

## Validation pipeline

`ValidationReport`, `ValidationIssue`, `ValidationSeverity`, `validate_document`, `ValidationStatus`. `NOT_BYTES`, `EMPTY`, `SIZE`, `UNSAFE_FILENAME`, `DANGEROUS`, `EXECUTABLE`, `UNKNOWN_FORMAT`, `UNSAFE_FORMAT`, `FORMAT_MISMATCH`, `ENCODING`, `HASH_MISMATCH`, `MISSING_SOURCE_ID`, `ORIGINAL_NOT_PRESERVED`, `INSTRUCTION_INJECTION_SUSPECTED`, `SECRET_LIKE`. `require_known_format`, `require_safe_format`, `require_source_id`, `original_preserved`, `max_bytes`, `expected_sha256`. No silent. `VERIFIED`. `SYNTHETIC`.

## Provenance recording

`EvidenceProvenance`, `ProvenanceChain`, `OriginalArtifact`, `EvidenceRecord`, `SourceDocument`, `source_reference`, `original_source_reference`, `document_hash`, `acquisition_timestamp`, `source_version`, `verification`, `human review`, `conflicting`. `NOT_DETERMINED`. `SYNTHETIC`.

## Rights verification gate

`SourceRegistry`, `check_rights`, `RightsStatus`, `RightsGate`, `require_rights_gate`, `rights_purpose`, `synthetic_only`. `RIGHTS_UNKNOWN`, `RIGHTS_UNDER_REVIEW`, `REUSE_ALLOWED`, `REUSE_ALLOWED_WITH_CONDITIONS`, `REUSE_PROHIBITED`, `OWNER_APPROVAL_REQUIRED`. default deny. `BLOCKED_BY_LEGAL_RIGHTS`. no restricted. `SYNTHETIC`.

## Duplicate detection

`DuplicateDetector`, `DuplicateCheck`, `DuplicateStatus`, `DuplicatePolicy`, `token_similarity`, exact SHA256 + normalized + token. `FLAG/SKIP/REJECT`. No silent merge. Original vs translation vs consolidated not duplicate; no claim. `VERIFIED`. `SYNTHETIC`. `register`. `dedup`. `NOT_APPROVED`.

## Quarantine

`QuarantineStore`, `QuarantineRecord`, `QuarantineReason`, `QuarantineState`. `quarantine`, `release` explicit approval. `would_quarantine`, `quarantine_reasons`. Unsafe filename, oversized, executable, dangerous, unknown format, encoding, validation, rights, duplicate, injection. No silent import. `VERIFIED`. `SYNTHETIC`.

## Import preview + dry-run

`preview_import`, `ImportPreview`, `dry_run`, `planned_actions`, `would_import`, `would_quarantine`, `would_block_rights`, `would_require_approval`, `approval_satisfied`, `dry_run=True`. No side effects preview. `SYNTHETIC`. `UNKNOWN`. `NOT APPLIED`. `VERIFIED`.

## Explicit approval before real ingestion

`commit_import`, `require_explicit_approval`, `Approval`, `approval_for`, `ApprovalRequiredError`, `DEFAULT_APPROVAL_ACTION=import`, `target`, `scope`, `conditions`. `require_rights_gate`. `REUSE_ALLOWED...`. No approval inferred. No real ingestion in TASK 003. `BLOCKED_BY_OWNER`. `SYNTHETIC`. `OWNER_DATA_AND_EVIDENCE_GATE`.

## Failed / missing files

`ValidationFailed`, `Quarantine`, `UNKNOWN_FORMAT`, `ENCODING`, `EMPTY`, `SIZE`, `HASH_MISMATCH`, `UNRESOLVED`, no silent. `ImportStatus`, `ImportResult`, `preview`. `quarantine`. `UNKNOWN`. `SYNTHETIC`. `OWNER_DATA_REQUIREMENTS`.

## Synthetic test

`test_synthetic_ingestion.py`, `test_ingestion_security.py`, `test_evidence_source_rights.py`. `SYNTHETIC_NOT_REAL_EGYPTIAN_LAW`. `VERIFIED` actual tests. No real legal data. `SYNTHETIC`.
