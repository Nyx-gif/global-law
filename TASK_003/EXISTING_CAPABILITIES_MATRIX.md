# Existing capabilities matrix

Kind: descriptive. Audience: architects. Purpose: classify capabilities honestly. Non-goals: no `EXISTS_AND_VERIFIED` without evidence.

Status: `EXISTS_AND_VERIFIED`, `EXISTS_BUT_UNVERIFIED`, `PARTIALLY_IMPLEMENTED`, `MISSING`, `BLOCKED_BY_DATA`, `BLOCKED_BY_OWNER`.

| Capability | Status | Evidence | Notes |
|---|---|---|---|
| TASK 001 discovery | `BLOCKED_BY_DATA` | no TASK 001 files on `origin/main` | not fabricated |
| TASK 002 repository benchmark | `EXISTS_AND_VERIFIED` | `TASK_002/*` on `docs/task-002-data-first-engine-benchmark` @ `7b9a1fe86fbec2d6caaf2032a86bb047737928bd` (PR #1) | previous task; open, not merged; files not on this branch |
| Global Law provenance + as-of reads | `EXISTS_AND_VERIFIED` | TASK 002 `TEMPORAL_ENGINE_BENCHMARK`, 123 tests | parent + submodules; limits |
| Global Law Egyptian data | `PARTIALLY_IMPLEMENTED` + `BLOCKED_BY_DATA` | `egypt/national/acts`, `lexifina/egypt-law` Constitution-only `current-only` | no complete Egyptian history |
| `lexifina/egypt-law` | `EXISTS_AND_VERIFIED` | pinned `a9a9f...`, counts, `tools/on.py`, `law.py` | Constitution only |
| `LawCodex/eg` | `EXISTS_BUT_UNVERIFIED` + `BLOCKED_BY_OWNER` | TASK 002 counts; no license file; `status unknown` | evaluation only; no import |
| `LawVM` | `EXISTS_AND_VERIFIED` + `PARTIALLY_IMPLEMENTED` | `eliask/lawvm`, 170+16 tests | no Egyptian frontend; no full bitemporal; not mandatory |
| Canonical domain model | `EXISTS_AND_VERIFIED` | `temporal_engine.domain`, tests | immutable value objects; no production schema lock |
| Legal instrument / provision / versions | `EXISTS_AND_VERIFIED` | `LegalInstrument`, `LegalProvision`, `InstrumentVersion`, `ProvisionVersion` | synthetic tests |
| Separate temporal dates | `EXISTS_AND_VERIFIED` | `LegalInstrument` fields, `LegalDate`, `TransactionInterval` | publication not inferred as effective; Git not legal time |
| Unknown dates / precision | `EXISTS_AND_VERIFIED` | `DateKnowledge`, `DatePrecision`, tests | unknown != null |
| Legal Valid Time | `EXISTS_AND_VERIFIED` | `LegalInterval`, `LEGAL_VALID_TIME`, tests | half-open default |
| System Transaction Time | `EXISTS_AND_VERIFIED` | `TransactionInterval`, `SYSTEM_TRANSACTION_TIME`, append-only, bitemporal test | UTC; no production tamper-proof claim |
| Bitemporal queries | `EXISTS_AND_VERIFIED` | `retrieve_bitemporal`, `version_at`, `BitemporalInterval`, test | synthetic; real Egyptian blocked |
| Later corrections | `EXISTS_AND_VERIFIED` | `CORRECT_PREVIOUS_AMENDMENT`, `correction_of_version_id`, `corrected_by`, test | old records not erased |
| Amendment model | `EXISTS_AND_VERIFIED` | `AmendmentOperationType`, `AmendmentOperation`, `AmendmentInstrument` | 12 required types + mapping |
| Deterministic replay | `EXISTS_AND_VERIFIED` | `replay_amendments`, tests | no real Egyptian replay |
| Invalid targets / unresolved | `EXISTS_AND_VERIFIED` | `ExecutionStatus`, tests | not silently dropped |
| Conflict handling | `EXISTS_AND_VERIFIED` | `ConflictStatus`, `check_no_overlapping...` in reference pattern, `conflicting`, test | no legal precedence invented |
| Missing commencement | `EXISTS_AND_VERIFIED` | `UNKNOWN_EFFECTIVE_DATE`, `NOT_APPLIED_UNKNOWN_DATE`, `pending`, test | no invented date |
| Evidence provenance | `EXISTS_AND_VERIFIED` | `EvidenceRecord`, `SourceDocument`, `EvidenceProvenance`, `OriginalArtifact`, `SourceAnchor` reference | checksum not authenticity |
| Source rights registry | `EXISTS_AND_VERIFIED` | `SourceRegistry`, `RightsStatus`, `check_rights`, default deny | no production rights clearance |
| Original preservation | `EXISTS_AND_VERIFIED` | `OriginalArtifact`, ingestion original, schema `original_preserved=1` | no overwrite |
| Citation resolution | `PARTIALLY_IMPLEMENTED` | `LegalCitation`, `CitationResolutionEngine`, `resolve_citation`, test | no complete Egyptian citation graph |
| Temporal query engine | `EXISTS_AND_VERIFIED` | `TemporalQueryEngine`, `QueryResult`, `HistoricalComparison`, tests | synthetic |
| Retrieve instrument / provision | `PARTIALLY_IMPLEMENTED` | `ApiService.retrieve_legal_instrument`, `retrieve_legal_provision` | no real instrument registry persistence test |
| Retrieve at date / bitemporal | `EXISTS_AND_VERIFIED` | `retrieve_provision_as_of`, `retrieve_bitemporal`, API | synthetic |
| Compare versions | `EXISTS_AND_VERIFIED` | `compare`, `HistoricalComparison`, diff | no legal interpretation |
| Amendment history / repeal history | `EXISTS_AND_VERIFIED` | `amendment_history`, `repeal_history`, `REPEAL_OPERATIONS`, API | synthetic |
| Source evidence endpoint | `PARTIALLY_IMPLEMENTED` | `retrieve_source_evidence`, `Provenance` | no production auth |
| Citation endpoint | `PARTIALLY_IMPLEMENTED` | `retrieve_citation_references`, `CitationResolutionEngine` | conservative |
| Uncertainty endpoint | `EXISTS_AND_VERIFIED` | `UncertaintyStatus`, `retrieve_uncertainty...`, `ApiError`, test | no fabricated completeness |
| Versioned OpenAPI | `EXISTS_AND_VERIFIED` | `openapi.json`, `openapi_document`, API test | no production auth claim |
| Error model / pagination | `EXISTS_AND_VERIFIED` | `ApiError`, `Page`, test | no production schema lock |
| Authn/authz extension | `PARTIALLY_IMPLEMENTED` | `AuthContext`, `AuthorizationExtension`, `tenant_id`, security schemes | no production auth |
| Audit logs | `PARTIALLY_IMPLEMENTED` | `AuditRecord`, `append_audit`, SQLite trigger, API audit callback | no tamper-proof production claim |
| Append-only storage | `EXISTS_AND_VERIFIED` | `SQLiteStorage`, schema triggers, `append`, test | local reference; no production DB |
| Version-controlled schema | `EXISTS_AND_VERIFIED` | `migrations/001_initial.sql` | no existing production schema |
| Reversible migration | `EXISTS_AND_VERIFIED` | `001_initial.rollback.sql`, isolated test | not production rollback plan alone |
| Integrity constraints | `EXISTS_AND_VERIFIED` | `PRAGMA foreign_keys`, schema `NOT NULL`, `CHECK`, test | no full legal semantic validation |
| Temporal indexes | `EXISTS_AND_VERIFIED` | schema indexes | no performance benchmark at scale |
| Source connector interface | `EXISTS_AND_VERIFIED` | `SourceConnector`, `FileConnector`, `FetchedDocument`, `OriginalArtifact` | no scraping; no network connector |
| Format detection | `EXISTS_AND_VERIFIED` | `DocumentFormat`, `detect_format`, test | no OCR/PDF extraction claim |
| Text extraction interface | `PARTIALLY_IMPLEMENTED` | `TextExtractor`, `SanitizedTextExtractor`, sanitized text | no OCR/PDF extraction; binary returns no invented text |
| Normalization pipeline | `PARTIALLY_IMPLEMENTED` | `ConservativeNormalizer`, `normalize_text`, dedup | original never overwritten |
| Stable IDs | `EXISTS_AND_VERIFIED` | `instrument_id`, `provision_id`, `version_id`, `operation_id`, `evidence_id` | renumber does not create new legal provision silently |
| Duplicate detection | `EXISTS_AND_VERIFIED` | `DuplicateDetector`, exact + normalized + token, test | no silent merge |
| Quarantine | `EXISTS_AND_VERIFIED` | `QuarantineStore`, reasons, test | no real data |
| Import preview / dry-run | `EXISTS_AND_VERIFIED` | `preview_import`, `dry_run`, `ImportPreview`, test | no side effects in preview |
| Explicit approval | `EXISTS_AND_VERIFIED` | `Approval`, `approval_for`, `commit_import`, `require_explicit_approval`, test | approval not inferred from documents |
| Rights gate | `EXISTS_AND_VERIFIED` | `check_rights`, default deny, `REUSE_PROHIBITED`, test | no legal rights conclusion |
| Safe document handling | `EXISTS_AND_VERIFIED` | `security.py`, path traversal, size, type, UTF-8, no execution, test | no malware certification |
| Malware scanning integration point | `PARTIALLY_IMPLEMENTED` | `scan_for_dangerous_content`, doc point | no external malware scanner bundled; no claim |
| Prompt-injection safe data | `EXISTS_AND_VERIFIED` | `scan_for_instruction_injection`, data not instructions, test | no LLM used |
| Secrets redaction | `PARTIALLY_IMPLEMENTED` | `redact_secrets`, `contains_secret_like`, test in subagent suite | no secret scanner production claim |
| Health checks | `PARTIALLY_IMPLEMENTED` | `ApiService.health`, production_ready=false | no ops monitoring |
| Config validation | `PARTIALLY_IMPLEMENTED` | dataclass validation, page/size/rights checks | no full env config system |
| Basic performance benchmarks | `MISSING` + `OWNER_DATA_AND_EVIDENCE_GATE` | no scale test run | not claimed |
| Backup/restore | `PARTIALLY_IMPLEMENTED` | SQLite rollback test + docs to implement | no production backup tested |
| Deployment package | `MISSING` + `BLOCKED_BY_OWNER` | no production infrastructure | no deployment |
| Operational runbook | `EXISTS_AND_VERIFIED` | `TASK_003/OPERATIONAL_RUNBOOK.md` | synthetic scope; owner-only ops listed as out of scope |
| Security assessment | `EXISTS_AND_VERIFIED` | `TASK_003/SECURITY_ASSESSMENT.md` | no pentest, no production claim; gaps listed |
| Owner decisions (12 categories) | `EXISTS_AND_VERIFIED` | `TASK_003/OWNER_DECISIONS_RECORDED.md` | recorded 2026-12-01; data, rights and review still open |
| Production readiness | `MISSING` + `BLOCKED_BY_DATA` + `BLOCKED_BY_OWNER` | no real data, no production tests | not claimed |
| Real Egyptian Golden Cases | `BLOCKED_BY_DATA` | synthetic 20 cases only | no real golden cases fabricated |
| RAG integration | `MISSING` + `BLOCKED_BY_OWNER` | excluded | no production RAG before gate |
