# Data integration strategy

Kind: descriptive. Audience: architects, data engineers, owner. Purpose: propose future ingestion, normalization, boundaries, and preservation. Non-goals: no production pipeline implementation, no dataset import, no schema change, no RAG.

## Summary

Preserve original source documents and never overwrite them. Build a derived, auditable layer that keeps source document, extracted text, normalized text, legal instrument, provision, provision version, amendment event, and derived historical text distinct. Reuse `Global Law` for source-preserving git history and `LawVM` for temporal replay if owner approves a POC. Do not merge conflicting identifiers or dates silently. No production ingestion pipeline is implemented in TASK 002.

## Proposed boundary

```text
Legal Sources
-> Data Acquisition
-> Source & Rights Registry
-> Normalization
-> Temporal Legal Model
-> Amendment & Repeal Engine
-> Temporal Query Engine
-> Temporal Legal API
-> Future RAG / DeepVerifier consumers
```

The Temporal Engine owns legal temporal data and business rules. Future RAG and DeepVerifier consumers use documented APIs and contracts, not internal databases. No RAG, embeddings, vector search, chatbot, or agent orchestration is implemented. No production schemas or databases are changed.

## Source acquisition

1. Inventory source before acquisition: exact URL, owner, jurisdiction, legal category, retrieval timestamp, original format, source version, source hash, rights status, attribution, redistribution, commercial, derivative, and restricted-source flags.
2. Prefer official primary sources for Egyptian law. Treat `LawCodex` as secondary evaluation/cross-check. Treat `Global Law` as technical aggregation. Treat `LawVM` as engine, not data source.
3. Do not download restricted legal documents. Do not use paywalled Official Gazette or `الوقائع المصرية` without owner rights. Do not scrape if source terms disallow. No credentials are stored.
4. Acquire into isolated storage, not production. Preserve original bytes exactly. Record `acquisition timestamp`, `source URL`, `source hash`, `retrieved`, `archived source`, `publisher`, `language`, `format`.
5. No unverified source data is committed. No downloaded third-party datasets, large binary corpora, temporary artifacts, or restricted documents are committed in TASK 002.

## Source and rights registry

Proposed fields, not implemented:

- `source_id`, `source_url`, `archived_source`, `publisher`, `authority_level`, `official_status`, `jurisdiction`, `legal_category`, `original_source`, `source_version`, `acquisition_timestamp`, `retrieval_timestamp`, `content_hash`, `original_filename`, `mime_type`, `language`, `rights_status`, `license`, `license_url`, `attribution`, `redistribution`, `commercial_use`, `derivative_database`, `third_party_restrictions`, `unknown_rights`, `verification_status`, `owner_review_status`
- `rights_status`: `APPROVED FOR EVALUATION`, `APPROVED FOR INTERNAL TESTING`, `CONDITIONAL`, `RIGHTS REVIEW REQUIRED`, `NOT APPROVED FOR IMPORT`, `UNKNOWN`
- `authority_level`: `official primary source`, `government-published reproduction`, `secondary legal database`, `unofficial reproduction`, `translation`, `unknown provenance`, `synthetic test data`. Do not mix categories.
- `history_type`: `in-force`, `replayed`, `as-enacted`, `current-only`, `metadata-only`, `unknown`. Do not claim historical completeness.

## Layers

### Source document

Original file, original text, original URL, original metadata, original identifiers, original publication info, content hash, acquisition timestamp, rights status, verification status. Never overwrite original source. Corrections are new records, not edits to original evidence.

### Extracted text

Text extracted from original without legal correction. Keep extraction method, language, warnings, missing images/tables, OCR status, source span. Do not silently correct wording. `LawCodex` notes printed typing errors in `lexifina` English; preserve.

### Normalized text

Derived text for matching/search only. Keep normalization rules and version. Do not replace extracted text. Normalization may collapse spacing/quotes/dashes/tatweel only if documented; no silent legal correction. `lexifina` documents specific normalization in `REPRODUCE.md`. `LawVM` says source-faithful replay and explicit findings.

### Legal instrument

Stable instrument ID separate from source ID. Keep original identifier, jurisdiction, type, title, language, enacted date, publication date, effective date, source instrument IDs. Do not merge records with conflicting identifiers or dates. Keep aliases and crosswalks with evidence. `Global Law` `MigrationEvent` and lineage are relevant for provisions, not proof of source identity.

### Provision

Addressable unit (article, section, subsection, item, heading, annex, preamble) with stable ID, label, address, source span, source document, language. Keep renumbering/move/split/merge lineage, no silent target hijacking. `LawVM` `LegalAddress`, `MigrationEvent`, `RENUMBER`, `MOVE` are relevant. `Global Law` `law.py log` says renumbered provisions start new history; exact renames followed in `law.py log`, but limits exist.

### Provision version

Version of provision at legal time. Keep `effective`, `enacted`, `published`, `expires`, `repeal`, `recording`, `legal_valid_time`, `system_transaction_time`, `variant_kind`, `temporary`, `transitional`, `applicability`, `unknown_date`, `conflict_status`, `content_hash`, `source`, `correction`. No empty effective for executable version; represent unknown separately. `LawVM` `ProvisionVersion.effective` required and non-empty.

### Amendment event

Separate event from resulting provision version. Keep event ID, source instrument, operation type, target, payload, source text/span, `enacted`, `effective`, `expires`, `retroactive`, `delayed commencement`, `condition`, `unknown commencement`, `partial repeal`, `full repeal`, `renumber`, `move`, `insert`, `replace`, `delete`, `transitional`, `saving`, `conflict`, `unknown`. No Git timestamp is legal effective date. No silent legal-state mutation. `LawVM` evidence is not authority; `ExecutionAuthorization` required.

### Derived historical text

Materialized point-in-time text is derived output, re-derivable from source + events + rules. Keep `materialized_as_of`, `query_type`, `as-of legal time`, `as-known-on system time`, source/event versions, findings, residuals, confidence. Not source truth. `Global Law` `materialized_as_of` and `LawVM` `materialized_as_of` are not full system-time proof. No production API in TASK 002.

## Temporal model

Explicitly distinguish, per task:

- Enactment Date
- Publication Date
- Effective Date
- End of Effect
- Repeal Date
- Recording Date
- Legal Valid Time
- System Transaction Time

`Global Law` uses `In-force`, `Enacted`, `Published`, `Corrections`, `record starts`, `future`, `materialized_as_of`; no guarantee every corpus has all. `LawVM` uses `effective`, `enacted`, `expires`, `materialized_as_of`, `OperationSource`, `corrected_by`; no full `system_as_of` in inspected `materialize_pit`. Unknown dates are `UNKNOWN`, `pending`, `pending_external_resolution`, `pending_decree`, `pending_condition`, `UNTRIGGERED`, or `BLOCKED`, not invented dates. Conflicting sources are preserved. Later corrections are new system-time records. Historical knowledge reconstruction requires full system-time query; not claimed.

Egyptian requirements include delayed commencement, retroactive effect, transitional provisions, unknown/uncertain dates, conflicting sources, later corrections, historical knowledge reconstruction. No Egyptian parser or production rules are implemented. `Applies`, `Modifies`, commencement orders, saving rules may need manual claims in `LawVM`.

## Normalization and duplicate handling

- Keep original files, text, source URLs, metadata, identifiers, hashes, acquisition timestamps, rights status, verification status.
- Do not overwrite originals. No destructive transformation. No production ingestion in TASK 002.
- Duplicates: same instrument multiple sources, same text multiple identifiers, Arabic vs English, original vs consolidated, as-enacted vs consolidated, corrected vs original, scanned vs digital, `LawCodex` vs `lexifina`. Do not silently merge. Use `duplicate_cluster_id`, `duplicate_status`, `duplicate_evidence`, `authoritative_source`, `conflict_status`, `rights_status`. Separate language version from duplicate. `art-*-bis` not duplicate base article. No full duplicate scan run for `LawCodex`.
- Alternate editions: `original`, `consolidated`, `revised`, `translated`, `official`, `secondary`, `archived`, `corrected`, `future`, `temporary`. Link alternate editions, not overwrite. No silent conflicting identifier/date merge.
- `Global Law` uses submodules and git history; `LawCodex` `status unknown`; `lexifina` current-only; no production import.

## Reuse mapping

- `Global Law`: git history, source fidelity, `In-force`, `Enacted`, `Published`, `Corrections`, `future`, `history`, `SOURCES`, `REPRODUCE`, `MCP`, `law.py`, `read_law`, `resolve_citations`, `provision_history`. No legal text in parent; submodule rights separate.
- `lexifina/egypt-law`: Constitution-only source-preserving data; no full Egyptian replay.
- `LawCodex/eg`: broad original Arabic texts evaluation; no consolidated history; `status unknown`.
- `LawVM`: `ProvisionTimeline`, `ProvisionVersion`, `LegalOperation`, `TemporalEvent`, `ActivationRule`, `compile_timelines`, `materialize_pit`, `provision-state`, `read`, `resolve`, `OperationSource`, `SourceAnchor`, `Finding`, `ExecutionAuthorization`, `MigrationEvent`; no Egyptian frontend verified; no full system-time.
- UK Legislation: CLML schema, effects, OGL/EUR-Lex/Westlaw reference; not Egyptian data.
- legalize-eu: EU reference; not Egyptian data; not official.
- No external source code or dataset copied into `Nyx-gif/global-law` without explicit license and reuse assessment. TASK 002 copies no external source code/data.

## Integration boundary and API

No API implemented. Proposed future API, not contract yet:

- stable `TemporalLegalAPI`
- source rights endpoint not legal advice
- `read_law(jurisdiction, instrument, provision, as_of, as_known_on, query_type)`
- `provision_history`, `amendment_history`, `resolve_citations`, `evidence`, `unknowns`, `conflicts`, `source`, `rights`
- stable `provision-state` seam inspired by `LawVM`, no direct internal DB access
- `materialized_as_of`, `materialized_as_known_on`, `query_type`, `unknown_date`, `conflict`, `evidence`, `limits`, `provenance`
- consumers: future RAG, DeepVerifier; no direct DB access; documented APIs and contracts; no embeddings/RAG/chatbot/orchestration.

## Owner decisions

1. Choose source hierarchy and official sources for Egypt.
2. Approve acquisition/rights review before any import.
3. Approve `LawVM` POC and API direction.
4. Decide required temporal semantics: full bitemporal? system transaction time? transitional/saving? conflict precedence?
5. Decide data storage: reuse git + `Global Law`, `LawVM`, separate DB; no schema change now.
6. Decide whether `LawCodex` can be used beyond evaluation.
7. Decide TASK 003 scope; not started.

No production ingestion, no schema migration, no data import, no application code, no test change, no submodule pointer change.
