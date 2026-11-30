# Implementation dependency graph

Kind: descriptive. Audience: architects. Purpose: show module dependencies and stage order. Non-goals: no runtime diagram claim.

## Module graph

```text
temporal_engine.domain
├── temporal_engine.temporal
│   ├── temporal_engine.amendments
│   └── temporal_engine.query
├── temporal_engine.amendments
├── temporal_engine.citations
├── temporal_engine.evidence
│   └── temporal_engine.ingestion
├── temporal_engine.security
│   ├── temporal_engine.source_registry
│   ├── temporal_engine.ingestion
│   └── temporal_engine.connectors
├── temporal_engine.source_registry
│   └── temporal_engine.ingestion
├── temporal_engine.storage
├── temporal_engine.api -> temporal_engine.query + temporal_engine.domain
├── temporal_engine.connectors -> temporal_engine.ingestion + temporal_engine.security + temporal_engine.evidence
└── temporal_engine.golden
```

`query` can consume `amendments` output `ProvisionVersion` but does not require it. `api` exposes `TemporalQueryEngine`, not storage. `ingestion` rights-gated; no real data. `storage` standalone reference. No external dependencies. No other projects.

## Stage order

1. Stage A baseline + TASK 002 read. `STAGE_BREAKDOWN`.
2. Stage B `domain` + `TEMPORAL_SEMANTICS`.
3. Stage C `amendments` + `AMENDMENT_REPLAY_SPEC`.
4. Stage D `evidence` + `source_registry` + `SOURCE_RIGHTS_MODEL`.
5. Stage E `storage` + migrations + `STORAGE_AND_MIGRATION_DESIGN`.
6. Stage F `query` + `citations`.
7. Stage G `api` + `openapi.json`.
8. Stage H `ingestion` + `connectors` + `INGESTION_FRAMEWORK`.
9. Stage I `golden` + synthetic tests.
10. Stage J `security` + `TEST_AND_QUALITY_REPORT`.
11. Stage K docs + ADR.
12. `OWNER_DATA_AND_EVIDENCE_GATE`.

## Public seams tested

- `LegalDate`, `LegalInterval`, `TransactionInterval`, `BitemporalInterval`, value objects.
- `replay_amendments`.
- `TemporalQueryEngine`.
- `CitationResolutionEngine`.
- `SQLiteStorage` / `Storage`.
- `ApiService`, `openapi_document`.
- `IngestionService`, `SourceConnector`, `FileConnector`, `SourceRegistry`, `check_rights`, `Approval`.
- `OriginalArtifact`, `EvidenceProvenance`, `sha256_bytes`.
- `load_golden_dataset`.

## Data flow

```text
synthetic source -> safe original bytes -> rights gate -> preview/dry-run -> approval (no real import)
-> evidence/provenance -> append-only versions + amendment operations
-> deterministic replay -> bitemporal query/citation -> versioned API response with evidence + uncertainty
```

No direct DB access for API consumers. No future RAG runtime. No real data at this stage.
