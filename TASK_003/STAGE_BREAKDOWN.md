# Stage breakdown

Kind: descriptive. Audience: owner, architects, engineers. Purpose: translate Master Roadmap `/media/shehab/DATA/Temporal /Temporal.md` and TASK 003 into small verifiable steps. Non-goals: no real data import, no production deployment, no RAG runtime, no merge.

## Source

- `/media/shehab/DATA/Temporal /Temporal.md`, 420 lines, `Master Roadmap - Temporal Legal Intelligence Engine`, Data-First Hybrid Architecture. `VERIFIED`.
- `TASK 002` deliverables read from `docs/task-002-data-first-engine-benchmark` @ `7b9a1fe86fbec2d6caaf2032a86bb047737928bd` (PR #1): `TASK_002/*`. `VERIFIED`.
- TASK 001 not found on `origin/main`; not fabricated. `BLOCKED`.
- Proposed strategy `Option B - Ready Data + Gap Filling`. `IMPLEMENT_WITH_REVERSIBLE_DEFAULT`.
- Master roadmap says no RAG runtime, no vector DB, no embeddings, no chatbot, no agent orchestration, no legal opinion generation. `VERIFIED`.
- Master roadmap stage 5 owner gate is not treated as irreversible owner approval. TASK 003 permits maximum safe reversible implementation before owner data/evidence gate; no production import. `VERIFIED` instruction reconciliation.

## Small-step execution

### Stage 1 discovery and repository intelligence

1. Verify `origin/main`, PR #1, TASK 002. `VERIFIED`.
2. Read entire `TASK_002` (on `docs/task-002-data-first-engine-benchmark` @ `7b9a1fe86fbec2d6caaf2032a86bb047737928bd`, PR #1). `VERIFIED`.
3. Confirm no existing application. `VERIFIED`.
4. Reuse nothing automatically. `IMPLEMENT_WITH_REVERSIBLE_DEFAULT`.
5. Record `IMPLEMENTATION_BASELINE`, `EXISTING_CAPABILITIES_MATRIX`, `REUSE_AND_BUILD_DECISIONS`, `IMPLEMENTATION_DEPENDENCY_GRAPH`. `IMPLEMENTED`.
6. Outputs: Repository Inventory, Architecture Comparison, License, Ready Engine Candidates, Dependency Map. `PARTIALLY VERIFIED` from TASK 002 + TASK 003.

### Stage 2 Egyptian legal data discovery

1. Reuse TASK 002 `READY_DATASETS_INVENTORY`. `VERIFIED`.
2. Reuse `EGYPT_LEGAL_COVERAGE_REPORT`. `VERIFIED`.
3. Identify missing Constitution original, primary law, amendments, executive regulations, ministerial, administrative, gazette, `الوقائع المصرية`, Constitutional Court, Cassation, State Council, other caselaw. `VERIFIED` gap list.
4. Do not scrape or download restricted data. `IMPLEMENTED`.
5. Stop real data at gate. `OWNER_DATA_AND_EVIDENCE_GATE`.
6. Outputs `OWNER_DATA_REQUIREMENTS`, `OWNER_DECISIONS_BATCH`. `IMPLEMENTED`.
7. Source authority matrix in `SOURCE_RIGHTS_MODEL`. `IMPLEMENTED`.
8. Acceptance numeric actual counts from TASK 002; no new real data. `PARTIALLY VERIFIED`.

### Stage 3 data quality and coverage

1. Define Completeness, Authenticity, Historical Coverage, Amendment Coverage, Effective Dates, Text Quality, Metadata, Rights, Provenance, Importability. `IMPLEMENTED`.
2. Distinguish PDF presence vs reliable complete legal text. `IMPLEMENTED`.
3. Ingestion dry-run validation + quarantine + duplicate + preview. `IMPLEMENTED`.
4. Synthetic test. `SYNTHETIC`.
5. Output `TEST_AND_QUALITY_REPORT`, `OWNER_DATA_REQUIREMENTS`. `IMPLEMENTED`.
6. No production data import. `IMPLEMENTED`.

### Stage 4 ready temporal engine evaluation

1. Reuse TASK 002 `TEMPORAL_ENGINE_BENCHMARK`, `TEMPORAL_ENGINE_EXPERIMENTS`. `VERIFIED`.
2. Start LawVM + Global Law. `VERIFIED`.
3. Do not adopt mandatory LawVM. `REUSE_AND_BUILD_DECISIONS`.
4. Require representative legal tests before adoption. `OWNER_DATA_AND_EVIDENCE_GATE`.
5. Capabilities checked: PIT, partial, multiple, full/partial repeal, delayed, retroactive, transitional, provenance, conflicts, bitemporal/addability. `IMPLEMENTED` synthetic + TASK 002.
6. No `EXISTS_AND_VERIFIED` claim for Egyptian engine. `VERIFIED`.

### Stage 5 architecture selection and recorded owner decisions

1. Choose `Option B`. Owner-adopted 2026-12-01, `OWNER_DECISIONS_RECORDED`. `VERIFIED`.
2. Do not irreversibly lock DB, bitemporal details, source rights, API. `IMPLEMENTED`.
3. Consolidated `OWNER_DECISIONS_BATCH`. `IMPLEMENTED`.
4. Owner decisions: all 12 categories recorded 2026-12-01 (`OWNER_DECISIONS_RECORDED`). Production, real data, final DB, full bitemporal and production API remain gated on external evidence, not on decisions: `BLOCKED_BY_EXTERNAL_DATA`, `BLOCKED_BY_LEGAL_RIGHTS`, `BLOCKED_BY_SECURITY_OR_AUTHORIZATION`.
5. ADR log. `IMPLEMENTED` in `TASK_003/ADR`.
6. Outputs `DOMAIN_MODEL`, `TEMPORAL_SEMANTICS`, `STORAGE_AND_MIGRATION_DESIGN`, `API_CONTRACT`. `IMPLEMENTED`.
7. No `main` changes; PR separate. `IMPLEMENTED`.

### Stage 6 data acquisition and normalization

1. Build source registry, original preservation, extraction interface, normalization, stable IDs, dedupe, lineage, rights, verification. `IMPLEMENTED` synthetic framework.
2. No real acquisition. `OWNER_DATA_AND_EVIDENCE_GATE`.
3. Failed/missing files quarantine + preview + dry-run. `IMPLEMENTED`.
4. No broad import. `IMPLEMENTED`.
5. Outputs `INGESTION_FRAMEWORK`. `IMPLEMENTED`.
6. Gate `OWNER_DATA_AND_EVIDENCE_GATE`. `PARTIALLY_VERIFIED`.

### Stage 7 temporal legal model

1. Publication, Enactment, Effective, End of Effect, Repeal, Recording, Source Acquisition. `IMPLEMENTED`.
2. Unknown + precision + uncertainty. `IMPLEMENTED`.
3. Do not infer effective from publication. `IMPLEMENTED`.
4. Do not use Git/upload timestamps as legal effect. `IMPLEMENTED`.
5. Legal Valid Time + System Transaction Time. `IMPLEMENTED`.
6. Legal instrument, provision, versions, amendment, operation, repeal, commencement, transitional, citation, source, evidence. `IMPLEMENTED`.
7. `TEMPORAL_SEMANTICS`. `IMPLEMENTED`.
8. SQLite schema + migrations. `IMPLEMENTED` + test.

### Stage 8 amendment and repeal engine

1. `REPLACE_TEXT`, `INSERT_TEXT`, `DELETE_TEXT`, `REPEAL_PROVISION`, `REPEAL_INSTRUMENT`, `RENUMBER_PROVISION`, `MOVE_PROVISION`, `MODIFY_SCOPE`, `DELAY_COMMENCEMENT`, `SET_EFFECTIVE_DATE`, `RETROACTIVE_EFFECT`, `CORRECT_PREVIOUS_AMENDMENT`. `IMPLEMENTED`.
2. Map Master `Insert`, `Replace`, `Delete`, `Partial Amendment`, `Full Repeal`, `Partial Repeal`, `Renumber`, `Move`, `Delayed Commencement`, `Retroactive`, `Transitional`. `IMPLEMENTED`.
3. Deterministic replay + legal order + invalid + unresolved + conflict + missing commencement + evidence + no invention + unresolved output. `IMPLEMENTED`.
4. Optional LawVM adapter not required. `REUSE_AND_BUILD_DECISIONS`.
5. `Unresolved Events Registry` as `ReplayResult`. `IMPLEMENTED`.
6. Synthetic Golden. `IMPLEMENTED`.
7. Real Egyptian replay not proven. `OWNER_DATA_AND_EVIDENCE_GATE`.

### Stage 9 temporal query and citation engine

1. Get Provision at Date. `IMPLEMENTED`.
2. History. `IMPLEMENTED`.
3. Compare. `IMPLEMENTED`.
4. Amending laws. `IMPLEMENTED`.
5. Repeal history. `IMPLEMENTED` via amendment history filter.
6. Resolve citations. `IMPLEMENTED` conservative, no invented target.
7. Effective period. `IMPLEMENTED`.
8. Source evidence. `IMPLEMENTED`.
9. Bitemporal. `IMPLEMENTED`.
10. Uncertainty. `IMPLEMENTED`.
11. `CITATION` model. `IMPLEMENTED`.
12. `API_CONTRACT`. `IMPLEMENTED`.

### Stage 10 temporal API

1. Versioned OpenAPI. `IMPLEMENTED`.
2. Request/response/error/pagination/versioning. `IMPLEMENTED`.
3. Auth + authorization extension points. `IMPLEMENTED`, no production auth claim.
4. Audit logs. `IMPLEMENTED`.
5. No direct DB access. `IMPLEMENTED`.
6. Future consumers named but no runtime integration. `IMPLEMENTED`.
7. API contract tests. `IMPLEMENTED`.

### Stage 11 golden temporal dataset and testing

1. `SYNTHETIC_NOT_REAL_EGYPTIAN_LAW`. `IMPLEMENTED`.
2. 20+ scenarios. `IMPLEMENTED`.
3. legal valid + transaction. `IMPLEMENTED`.
4. input/expected/uncertainty/provenance/failure. `IMPLEMENTED`.
5. correct results + correct refusal. `IMPLEMENTED`.
6. separate golden real vs synthetic. `IMPLEMENTED`; real golden `BLOCKED_BY_DATA`.
7. `GOLDEN_DATASET_SPEC`. `IMPLEMENTED`.
8. `TEST_AND_QUALITY_REPORT`. `IMPLEMENTED` actual output after tests.

### Stage 12 security operations deployment

1. permissions + tenant extension. `IMPLEMENTED`, no production claim.
2. source/document protection. `IMPLEMENTED`, evidence in `SECURITY_ASSESSMENT`.
3. append-only audit in app + SQLite; tamper-resistant not claimed. `IMPLEMENTED`.
4. backup/restore procedure. `IMPLEMENTED`, steps in `OPERATIONAL_RUNBOOK`.
5. health check `ApiService.health` (`production_ready=false`) `IMPLEMENTED`; performance benchmark `MISSING` + `OWNER_DATA_AND_EVIDENCE_GATE`; ops logging/monitoring `MISSING`; no SLA.
6. versioning/migrations. `IMPLEMENTED` + rollback.
7. `TEST_AND_QUALITY_REPORT`. `IMPLEMENTED`.
8. roadmap stage 12 deliverables: security assessment `SECURITY_ASSESSMENT` `IMPLEMENTED`; operational runbook `OPERATIONAL_RUNBOOK` `IMPLEMENTED`; deployment package `MISSING` + `BLOCKED_BY_OWNER`; monitoring `MISSING` beyond health.
9. no production deployment. `DEFER_TO_OWNER`.

### Stage 13 release and integration readiness

1. data completeness within scope. `PARTIALLY_VERIFIED`.
2. date integrity. `IMPLEMENTED` synthetic; real `OWNER_DATA_AND_EVIDENCE_GATE`.
3. reconstruction accuracy. `PARTIALLY_VERIFIED` synthetic; real blocked.
4. evidence. `IMPLEMENTED`.
5. API. `IMPLEMENTED`.
6. tests. `IMPLEMENTED` actual output.
7. security. `PARTIALLY_VERIFIED`.
8. performance. `IMPLEMENTED` basic, no scale claim.
9. docs. `IMPLEMENTED`.
10. rights. `BLOCKED_BY_LEGAL_RIGHTS`.
11. `READY`, `READY WITH CONDITIONS`, `NOT READY`. Use `ACCEPT_WITH_CONDITIONS`, not production ready. `PARTIALLY_VERIFIED`.
12. No production RAG before gate. `IMPLEMENTED`.
13. `NEXT_STAGE_HANDOFF`. `IMPLEMENTED`.
14. Project stage `OWNER_DATA_AND_EVIDENCE_GATE`. `PARTIALLY_VERIFIED`.

## Master roadmap execution map

`1 Discovery`, `2 Evaluation`, `3 Owner Gate` (decisions recorded 2026-12-01, `OWNER_DECISIONS_RECORDED`), `4 Data Foundation`, `5 Engine Development`, `6 Validation`, `7 Release Gate`. TASK 003 implements reversible parts of 4-6; gates 3 (evidence half) and 7 remain open. Parallel tracks: Repository Benchmark, Egyptian Data Research, Rights, Engine, Domain Modeling, Normalization. No broad import or final architecture before owner data. No exclusions violated.

## Actual evidence rule

`VERIFIED`, `IMPLEMENTED_BUT_NOT_FULLY_VERIFIED`, `ASSUMED`, `UNKNOWN`, `BLOCKED`, `SYNTHETIC`. No numeric readiness scores. Actual test output in `TEST_AND_QUALITY_REPORT.md`.
