# Reuse and build decisions

Kind: descriptive. Audience: owner, architects. Purpose: record what is reused and what is built. Non-goals: no production adoption, no license clearance.

## `Option B - Ready Data + Gap Filling`

`IMPLEMENT_WITH_REVERSIBLE_DEFAULT`. No irreversible owner decision. `PARTIALLY_VERIFIED`.

## Reuse

- `Global Law` / `Nyx-gif/global-law`: source-preserving git, provenance, `law.py`, MCP, append-only, history types. `EXISTS_AND_VERIFIED`; no automatic data import; no production claim.
- `lexifina/egypt-law`: Constitution-only evaluation. `EXISTS_AND_VERIFIED`; not complete Egyptian corpus; rights review.
- `LawCodex/eg`: broad original Arabic texts for evaluation/cross-check. `EXISTS_BUT_UNVERIFIED`; `CONDITIONAL`; no import.
- `LawVM`: optional evaluated reference/adapter; `MIT`; not mandatory; no Egyptian frontend proven. `EXISTS_AND_VERIFIED` core + `PARTIALLY_IMPLEMENTED` adaptation.
- UK Legislation / legalize-eu: reference architecture only; not Egyptian data; conditional licenses. `EXISTS_AND_VERIFIED` docs; no reuse.
- `farchive` etc in LawVM: not adopted. `BLOCKED_BY_OWNER`.
- SQLite: local reference storage only; production DB `DEFER_TO_OWNER`. No new external dependency in `temporal-engine`.
- Python stdlib: no external dependency; `unittest`. No framework lock.

## Build

- Canonical `temporal_engine.domain`.
- `temporal_engine.temporal` bitemporal core.
- `temporal_engine.amendments` deterministic replay.
- `temporal_engine.source_registry`, `evidence`, `security`.
- `temporal_engine.storage.SQLiteStorage`, `Storage`.
- `temporal_engine.query`, `citations`.
- `temporal_engine.api`, `openapi.json`.
- `temporal_engine.ingestion`, `connectors`.
- `temporal_engine.golden`.
- Synthetic tests + 20-case Golden.
- `TASK_003` docs + ADRs.

## Not build / not adopt

No chatbot, RAG runtime, vector DB, embeddings, semantic search, agent orchestration, legal opinion generation, lawyer UI, trading, production infrastructure, scraper, real data import, production DB, external project integration. No `LawVM` mandatory dependency. No `LawCodex` source-code copy. No `Global Law` source-code copy. No external source/data copied. No legal text fabricated.

## `IMPLEMENT_WITH_REVERSIBLE_DEFAULT` decisions

- `SQLiteStorage` local reference, `Storage` interface. Production DB `DEFER_TO_OWNER`.
- Half-open intervals; unknown explicit. Boundary semantics can be revised with migration but not silently.
- Synthetic-only until `OWNER_DATA_AND_EVIDENCE_GATE`.
- API service not HTTP server; versioned contract first. Production auth `PARTIALLY_IMPLEMENTED`.
- `Option B` working direction; `DEFER_TO_OWNER` for final.
- `UNKNOWN` rights blocks. `REUSE_PROHIBITED` cannot be overridden.
- `CORRECT_PREVIOUS_AMENDMENT` append correction; no history rewrite.

## `DEFER_TO_OWNER`

See `OWNER_DECISIONS_BATCH.md`. No silent changes to TASK 001/TASK 002 decisions.

## `BLOCKED_BY_EXTERNAL_DATA`

Real Egyptian sources, original texts, history, amendments, commencement, repeal, transitional, citations, caselaw, gazette, official source evidence, rights evidence. No fabricated data.

## `BLOCKED_BY_LEGAL_RIGHTS`

Production reuse/redistribution/derivative DB without owner/legal approval. `LawCodex` conditional. `lexifina` review. `UNKNOWN` not allowed.

## `BLOCKED_BY_SECURITY_OR_AUTHORIZATION`

Production authn/authz, tenant isolation, malware scanner, backup, secret management, audit tamper-resistance, deployment. Not implemented production. No external authorization obtained.

## `BLOCKED_BY_OWNER`

TASK 001 location, `Option B`, source hierarchy, real data, production DB, full bitemporal, API consumers, production readiness, future merge, TASK 003 next. Not blocking synthetic foundation.
