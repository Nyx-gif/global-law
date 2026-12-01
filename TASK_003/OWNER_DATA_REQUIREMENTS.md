# Owner data requirements

Kind: descriptive. Audience: owner. Purpose: exact handoff list for real data/evidence. Non-goals: no fabricated source, no production import, no start of next stage.

## Status

`BLOCKED_BY_EXTERNAL_DATA`, `BLOCKED_BY_LEGAL_RIGHTS`, `BLOCKED_BY_OWNER`. `OWNER_DATA_AND_EVIDENCE_GATE`. `PARTIALLY_VERIFIED` synthetic. `UNKNOWN`. `NOT_APPROVED_FOR_IMPORT`. No real data. `NOT PRODUCTION`. No scrape. No paywall. No restricted. No credentials. `SYNTHETIC`.

## What must be supplied or decided

For each requested item, why needed, which module consumes, which test/validation, substitute acceptable, absence blocks production vs feature. `OWNER_DATA_REQUIREMENTS`. `NEXT_STAGE_HANDOFF`. `OWNER_DECISIONS_BATCH`. `SOURCE_RIGHTS_MODEL`. `INGESTION_FRAMEWORK`. `EVIDENCE_AND_PROVENANCE_SPEC`. `PARTIALLY_VERIFIED`. `UNKNOWN`. `BLOCKED`. `SYNTHETIC`.

### 1 Legal source documents or datasets

- Original source documents / datasets; not just PDF presence; original preserved. `SourceDocument`, `OriginalArtifact`. `SourceConnector`, `FileConnector`, `IngestionService`. Synthetic test `test_synthetic_ingestion`. `SYNTHETIC` validation. No `PDF=reliable`. `NOT_APPROVED_FOR_IMPORT`. `BLOCKED_BY_EXTERNAL_DATA`. Production blocks; feature real data validation. `substitute`: synthetic only, not production.
- Constitution + primary legislation + amendments + executive regulations + ministerial + administrative + official gazette + `الوقائع المصرية` + Constitutional Court + Cassation + State Council + other caselaw. `EGYPT COVERAGE`. `lexifina` Constitution known. `LawCodex` 613 originals known. Others `UNKNOWN`. `EgyptianLegalData`. `CONSUMER`. `OWNER_DATA_REQUIREMENTS`. `BLOCKED`. `NOT APPROVED`. `UNKNOWN`. `PARTIALLY_VERIFIED`.
- Egyptian source `original` Arabic + official translations + `official source`. `SourceType`. `SYNTHETIC` not real. `OWNER`. `UNKNOWN`. `PARTIALLY_VERIFIED`. `NOT APPROVED`. `UNKNOWN`.

### 2 Source URLs or provider details

`source_url_or_location`, `source_owner`, `publisher`, `original_source`, `official_source`, `archived_source`, `source_version`, `document_identifiers`, `jurisdiction`, `coverage`, `acquisition`. `SourceDocument`, `SourceRegistry`, `EvidenceRecord`. `FileConnector`, `SourceConnector`. `TEST`. `source provenance`. `UNKNOWN`. no invented URL. `PARTIALLY_VERIFIED`. no scrape. `BLOCKED_BY_EXTERNAL_DATA`. `NOT APPROVED`. `UNKNOWN`.

### 3 Source rights and reuse evidence

`license`, `terms`, `attribution`, `reuse`, `redistribution`, `commercial`, `derivative`, `third-party`, `RESTRICTED`, `official`, `owner approval`, `legal review`. `RightsStatus`, `check_rights`, `Approval`, `IngestionService`. `SOURCE_RIGHTS_MODEL`. `RIGHTS_UNKNOWN`, `RIGHTS_UNDER_REVIEW`, `REUSE_ALLOWED`, `REUSE_ALLOWED_WITH_CONDITIONS`, `REUSE_PROHIBITED`, `OWNER_APPROVAL_REQUIRED`. `UNKNOWN` blocks. `BLOCKED_BY_LEGAL_RIGHTS`. `NOT_APPROVED_FOR_IMPORT`. no restricted. `PARTIALLY_VERIFIED`. `SYNTHETIC`. `DEFER_TO_OWNER`. no paywall. `UNKNOWN`.

### 4 Representative original documents

Original file + metadata + no modified text; `original_text`, `original source`, `source version`, `language`, `original format`, `extraction`. `EvidenceRecord`, `OriginalArtifact`, `UNKNOWN`. `SYNTHETIC` not real. `IngestionService`. `test`. `UNKNOWN`. `NOT APPLIED`. `BLOCKED_BY_DATA`. `PARTIALLY_VERIFIED`. `NOT APPROVED`. `UNKNOWN`.

### 5 Historical versions

`record starts`, `current-only`, `as-enacted`, `consolidated`, `original`, `historical version`, `In-force`, `Enacted`, `Published`, `Effective`, `End of Effect`, `Repeal`, `Recording`, `Source Acquisition`, `LEGAL VALID TIME`, `SYSTEM TRANSACTION TIME`. `ProvisionVersion`, `InstrumentVersion`, `LegalInterval`, `TransactionInterval`, `append-only`, `Global Law` reference. `BLOCKED_BY_DATA`. `UNKNOWN`. `MISSING_BASELINE_TEXT`. `PARTIALLY_RECONSTRUCTED`. `SYNTHETIC`. `NOT APPROVED`. no fabricated. `UNKNOWN`.

### 6 Amendment instruments

`AmendmentInstrument`, original amending text, `source`, `evidence`, `operation`, `target`, `old/new`, `effective`, `repeal`, `commencement`, `transitional`. `AmendmentOperation`, `replay_amendments`, `CORRECT_PREVIOUS_AMENDMENT`. `UNRESOLVED`, `CONFLICTING`. `UNKNOWN`. `BLOCKED_BY_DATA`. `PARTIALLY_VERIFIED`. `SYNTHETIC`. `NOT APPROVED`. `UNKNOWN`.

### 7 Official publication evidence

Official gazette/`الوقائع المصرية`, publication date, issue, official source, original. `publication != effective`. `Publication Date` separate. `SourceType.OFFICIAL_GAZETTE`, `UNKNOWN`. `BLOCKED_BY_EXTERNAL_DATA`. `BLOCKED_BY_LEGAL_RIGHTS`. no paywall. `PARTIALLY_VERIFIED`. `SYNTHETIC`. `NOT APPROVED`. `UNKNOWN`.

### 8 Commencement and effective-date evidence

`ENACTMENT`, `PUBLICATION`, `EFFECTIVE`, `COMMENCEMENT`, `END OF EFFECT`, `REPEAL`, `RECORDING`, `SOURCE ACQUISITION`. `LegalDate`, `DateKnowledge.UNKNOWN`, `CONDITIONAL`, `CONFLICTING`, `BEFORE_RECORD`. `DELAY_COMMENCEMENT`, `SET_EFFECTIVE_DATE`, `RETROACTIVE_EFFECT`, `MISSING_COMMENCEMENT`, `UNKNOWN_EFFECTIVE_DATE`, `PENDING`. `CommencementEvent`, `TransitionalProvision`, `APPLIES`, `MODIFIES`. No inference. `BLOCKED_BY_DATA`. `PARTIALLY_VERIFIED`. `UNKNOWN`. `NOT APPLIED`. `SYNTHETIC`. no production. `UNKNOWN`.

### 9 Known corrections and conflicting sources

`CORRECT_PREVIOUS_AMENDMENT`, `corrected_by`, `corrigendum`, `Correction`, `CorrectionResolution`, `CONFLICTING_SOURCES`, `ConflictStatus`, `append-only`, `human review`. `UNKNOWN`, `DISPUTED`, `RESOLVED_BY_OWNER`. `evidence`. `CONFLICTING`. `UNRESOLVED`. `PARTIALLY_RECONSTRUCTED`. `BLOCKED_BY_OWNER`. `PARTIALLY_VERIFIED`. `SYNTHETIC`. no silent. `UNKNOWN`.

### 10 Jurisdiction-specific policy decisions

`Jurisdiction`, `Egypt`, `record starts`, `current-only`, `future`, `transitional`, `saving`, `commencement`, `retroactivity`, `conflict`, `unknown`, `language`, `citation`, `human legal validation`, `SYSTEM TIME`, `RIGHTS`. `BLOCKED_BY_OWNER`. `PARTIALLY_VERIFIED`. `UNKNOWN`. no `LEGAL OPINION`. no invented. `SYNTHETIC`. no production. `UNKNOWN`.

## `OWNER_DATA_AND_EVIDENCE_GATE` output

No real-data-dependent work starts until owner supplies. Owner decisions (all 12 categories) recorded 2026-12-01 in `OWNER_DECISIONS_RECORDED.md`; what remains is data, rights evidence and review, not decisions. `NEXT_STAGE_HANDOFF`. `UNKNOWN`. `BLOCKED`. `SYNTHETIC`. `NOT PRODUCTION`. `NO MERGE`. `NO REAL DATA`. `NO REAL RIGHTS`. `NO REAL EVIDENCE`. `NOT APPROVED`. `UNKNOWN`. `PARTIALLY_VERIFIED`. no numeric score. `OWNER_DATA_REQUIREMENTS`. `OWNER_DECISIONS_BATCH`. `PROJECT_STAGE=OWNER_DATA_AND_EVIDENCE_GATE`. `PROJECT_STATUS=OWNER_DECISIONS_RECORDED_WAITING_FOR_DATA_RIGHTS_AND_REVIEW`.
