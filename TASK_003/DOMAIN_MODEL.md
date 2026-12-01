# Domain model

Kind: descriptive. Audience: legal data architects, engineers. Purpose: document implemented canonical model. Non-goals: no legal authority, no production schema, no Egyptian completeness.

## Status

`IMPLEMENTED_BUT_NOT_FULLY_VERIFIED` for synthetic code; `BLOCKED` for real Egyptian data/rights. No numerical score. Implemented `temporal-engine/src/temporal_engine/domain.py`. `VERIFIED` tests 102 in combined suite at last run; exact count may change. No real legal data.

## Principles

- Immutable frozen dataclasses; no silent history overwrite.
- Source identity separate from legal identity.
- Legal assertion separate from evidence.
- Unknown differs from null where semantically necessary; `UNKNOWN`, `NOT_APPLICABLE`, `BEFORE_RECORD`, `CONFLICTING`, `CONDITIONAL`.
- Original text preserved; normalized text separate.
- Stable IDs; explicit relationships; future schema evolution.
- No invented dates, text, citations, evidence, legal effect.
- No `MISSING` vs `UNKNOWN` conflation.

## Entities

| Entity | Implemented fields / notes | Evidence |
|---|---|---|
| `Jurisdiction` | `jurisdiction_id`, `name`, `level`, `parent_jurisdiction_id`, `iso_code` | `domain.py` |
| `JurisdictionLevel` | `COUNTRY`, `REGION`, `CITY`, `OTHER` | `domain.py` |
| `LegalInstrument` | `instrument_id`, `jurisdiction_id`, `instrument_type`, `title`, `original_identifiers`, `source_ids`, `language`, `enactment_date`, `publication_date`, `effective_date`, `commencement_date`, `end_of_effect`, `repeal_date`, `recording_date`, `source_acquisition_date`, `original_text_reference`, `repealed` | `domain.py` |
| `LegalInstrumentType` | Constitution, legislation, amendment, decree, regulation, ministerial, judgment, transitional, other, unknown | `domain.py` |
| `InstrumentVersion` | `version_id`, `instrument_id`, original/normalized text, `LegalInterval`, `TransactionInterval`, source, evidence, hash, correction, unknown fields | `domain.py` |
| `LegalProvision` | `provision_id`, `instrument_id`, label, number, type, container, scope, original_text_reference, source_ids, stable identity note | `domain.py` |
| `ProvisionVersion` | `version_id`, `provision_id`, original text, normalized text, legal interval, transaction, source, evidence, hash, correction, unknown, `variant_kind`, `repealed`, `repeal_text` | `domain.py` |
| `AmendmentInstrument` | `amendment_id`, jurisdiction, title, source, type, enactment/publication/effective, evidence | `domain.py` |
| `AmendmentOperation` | `operation_id`, `AmendmentOperationType`, target, source amendment, evidence, effective `LegalDate`, original/resulting refs, `ExecutionStatus`, `ValidationStatus`, `ConflictStatus`, `Reversibility`, correction relation, order, payload | `domain.py` |
| `RepealEvent` | `event_id`, target, `LegalDate`, partial, affected text, evidence, source amendment | `domain.py` |
| `CommencementEvent` | `event_id`, target, `LegalDate`, condition, unknown date, evidence, source amendment | `domain.py` |
| `TransitionalProvision` | `transitional_id`, instrument, provision, original text, applies_to, start/end, unknown_end, evidence | `domain.py` |
| `LegalCitation` | `citation_id`, source, target provision/instrument, citation text/type, `UncertaintyStatus`, evidence | `domain.py` + `citations.py` |
| `SourceDocument` | `source_id`, name, owner, URL/location, `SourceType`, jurisdiction, coverage, identifiers, acquisition/publication, `RightsStatus`, terms, attribution, restrictions, commercial, verification, reviewer, evidence, hash, original preserved | `domain.py` |
| `EvidenceRecord` | `evidence_id`, source, source/original refs, document hash, page/article, extracted text ref, acquisition timestamp, source version, verification, conflicting evidence, human review | `domain.py` |
| `LegalAssertion` | assertion id, statement, evidence ids, source authenticity, source integrity, text extraction accuracy, legal interpretation, legal effect | `domain.py` |
| `AuditRecord` | `audit_id`, actor, action, target, UTC time, details, tenant | `domain.py` + SQLite |

`JurisdictionRef`, `AmendmentOperation`, `LegalCitation`, etc. are not production-approved; no external schema lock. `OriginalArtifact` in `evidence.py` preserves original bytes. `EvidenceProvenance` append-only chain in `evidence.py`. `SourceDocument` separate `SourceType` categories; no mixing.

## Amendment operation types

`REPLACE_TEXT`, `INSERT_TEXT`, `DELETE_TEXT`, `REPEAL_PROVISION`, `REPEAL_INSTRUMENT`, `RENUMBER_PROVISION`, `MOVE_PROVISION`, `MODIFY_SCOPE`, `DELAY_COMMENCEMENT`, `SET_EFFECTIVE_DATE`, `RETROACTIVE_EFFECT`, `CORRECT_PREVIOUS_AMENDMENT`. `VERIFIED`. Mapping to Master `Insert`, `Replace`, `Delete`, `Partial Amendment`, `Full Repeal`, `Partial Repeal`, `Renumber`, `Move`, `Delayed Commencement`, `Retroactive`, `Transitional`. `REPLACE_TEXT`, `INSERT_TEXT`, `DELETE_TEXT`, repeal, etc. `VERIFIED` synthetic.

## `OperationSource` / `ExecutionAuthorization`

`Global Law`/`LawVM` references inspected. Own `AmendmentOperation` evidence + `SourceDocument` + `EvidenceRecord`. No own `ExecutionAuthorization` dataclass in `temporal-engine`; no claim. `PARTIALLY_IMPLEMENTED`. Evidence not authority. No LawVM mandatory dependency.

## Entity relationship diagram

```mermaid
erDiagram
    JURISDICTION ||--o{ LEGAL_INSTRUMENT : scopes
    SOURCE_DOCUMENT ||--o{ EVIDENCE_RECORD : supports
    LEGAL_INSTRUMENT ||--o{ INSTRUMENT_VERSION : versions
    LEGAL_INSTRUMENT ||--o{ LEGAL_PROVISION : contains
    LEGAL_PROVISION ||--o{ PROVISION_VERSION : versions
    AMENDMENT_INSTRUMENT ||--o{ AMENDMENT_OPERATION : source
    AMENDMENT_OPERATION }o--o{ PROVISION_VERSION : evidence
    LEGAL_PROVISION ||--o{ LEGAL_CITATION : source
    LEGAL_PROVISION ||--o{ LEGAL_CITATION : target
    LEGAL_INSTRUMENT ||--o{ TRANSITIONAL_PROVISION : transitional
    AMENDMENT_INSTRUMENT ||--o{ REPEAL_EVENT : repeal
    AMENDMENT_INSTRUMENT ||--o{ COMMENCEMENT_EVENT : commencement
    PROVISION_VERSION }o--|| EVIDENCE_RECORD : provenance
    SOURCE_DOCUMENT ||--o{ ORIGINAL_ARTIFACT : original
```

## `SYNTHETIC`

All tests use `SYNTHETIC_NOT_REAL_EGYPTIAN_LAW` / synthetic IDs. No real Egyptian legal data. No claim of actual Egyptian legal correctness.

## `OWNER_DATA_AND_EVIDENCE_GATE`

Real Egyptian sources, rights, original text, historical versions, amendment evidence, commencement, repeal, transitional, citations, caselaw, production schema, legal semantics `BLOCKED`.
