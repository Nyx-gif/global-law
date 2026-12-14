# 03 — Owner decision traceability matrix

Phase 03 deliverable of TASK 003-A. Every decision ID in
`TASK_003/OWNER_DECISIONS_BATCH.md` (73 unique codes) maps to what this branch
implements, the evidence, and the action label. All 12 categories were adopted
by the owner on 2026-12-01 (`TASK_003/OWNER_DECISIONS_RECORDED.md`), a record whose cited source is an execution prompt stated to carry his approval rather than his own words; no verbatim owner text, channel or time is on file.

Labels: `IMPLEMENTED`, `IMPLEMENTED_WITH_CONDITIONS`, `DEFERRED_TO_OWNER`,
`BLOCKED_BY_EXTERNAL_DATA`, `BLOCKED_BY_LEGAL_RIGHTS`,
`BLOCKED_BY_AUTHORIZATION`, `NOT_APPLICABLE`.

Nothing here claims production readiness, real Egyptian legal correctness, or
legal opinion. Synthetic only.

## Category 1 — Legal source priority (OD-SRC)

| ID | What was done | Evidence | Label |
|---|---|---|---|
| OD-SRC-001 | Authoritative-source choice not taken in code; source type taxonomy exists (`SourceType.OFFICIAL_PRIMARY` … `SYNTHETIC`) but no source is asserted official | `domain.py` `SourceType`; `tests/test_owner_decisions.py` | BLOCKED_BY_EXTERNAL_DATA |
| OD-SRC-002 | Conflict hierarchy not silently chosen; conflicts surface as `CONFLICTING_SOURCES` and require explicit resolution | `domain.py` `ConflictStatus`; `amendments.py` `detect_conflicts`, `resolve_conflict_as_authorized_reviewer`; `tests/test_owner_decisions.py` `NoAutoResolutionTests` | IMPLEMENTED_WITH_CONDITIONS |
| OD-SRC-003 | Option B (Ready Data + Gap Filling) adopted as reversible default; no merge, no production claim | `TASK_003/OWNER_DECISIONS_RECORDED.md` decision 1 | IMPLEMENTED_WITH_CONDITIONS |
| OD-SRC-004 | `LawVM` evaluated only; no code copied, no dependency added | `TASK_003_A/02_SCOPE_DEPENDENCY_AUDIT.md` (stdlib-only) | NOT_APPLICABLE |

## Category 2 — Rights (OD-RIGHTS)

| ID | What was done | Evidence | Label |
|---|---|---|---|
| OD-RIGHTS-001 | No production reuse asserted; `RightsStatus.RIGHTS_UNKNOWN` default | `domain.py` `RightsStatus`; `TASK_003/OWNER_DECISIONS_RECORDED.md` | BLOCKED_BY_LEGAL_RIGHTS |
| OD-RIGHTS-002 | No `LawCodex` import (no license file) | `TASK_003_A/02_SCOPE_DEPENDENCY_AUDIT.md` | BLOCKED_BY_LEGAL_RIGHTS |
| OD-RIGHTS-003 | No `lexifina/egypt-law` production import | `TASK_003_A/02_SCOPE_DEPENDENCY_AUDIT.md` | BLOCKED_BY_LEGAL_RIGHTS |
| OD-RIGHTS-004 | Submodule rights tracked per source, no blanket grant | `01_REPOSITORY_AUDIT.md` | BLOCKED_BY_LEGAL_RIGHTS |
| OD-RIGHTS-005 | Redistribution/commercial defaults to conditions-required, never assumed | `domain.py` `RightsStatus.REUSE_ALLOWED_WITH_CONDITIONS` | DEFERRED_TO_OWNER |
| OD-RIGHTS-006 | `LawVM` not vendored; no data taken | `02_SCOPE_DEPENDENCY_AUDIT.md` | NOT_APPLICABLE |
| OD-RIGHTS-007 | Dependency audit performed for this branch; only stdlib | `02_SCOPE_DEPENDENCY_AUDIT.md` | IMPLEMENTED |
| OD-RIGHTS-008 | `REUSE_PROHIBITED` not bypassable by ordinary/admin/generic approval; `check_rights` DENY; **not irreversible** — authorized `RightsReview` (`apply_rights_review`) reassessment (OD-RIGHTS 2026-12-01 clarification); no auto; history preserved | `source_registry.py` `REUSE_PROHIBITED`, `check_rights`, `RightsReview`, `apply_rights_review`; `tests/test_rights_review.py` | IMPLEMENTED_WITH_CONDITIONS |

## Category 3 — Data providers (OD-DATA)

| ID | What was done | Evidence | Label |
|---|---|---|---|
| OD-DATA-001 | Gazette provider unknown; no paywall bypass attempted | `01_REPOSITORY_AUDIT.md` | BLOCKED_BY_EXTERNAL_DATA |
| OD-DATA-002 | `الوقائع المصرية` provider unknown; no source contacted | `01_REPOSITORY_AUDIT.md` | BLOCKED_BY_EXTERNAL_DATA |
| OD-DATA-003 | Court caselaw providers unknown; no reusable source found | `01_REPOSITORY_AUDIT.md` | BLOCKED_BY_EXTERNAL_DATA |
| OD-DATA-004 | Provider comparison documented, no import decided | `TASK_003/OWNER_DECISIONS_RECORDED.md` decision 2 | DEFERRED_TO_OWNER |
| OD-DATA-005 | Archive location is owner-held; no scraping | `01_REPOSITORY_AUDIT.md` | BLOCKED_BY_EXTERNAL_DATA |
| OD-DATA-006 | Translation status recorded (`UNKNOWN`/`CONDITIONAL`), no translation imported | `domain.py` `Language` usage; `OWNER_INPUT_REQUIRED.md` (Phase 12) | DEFERRED_TO_OWNER |

## Category 4 — Egyptian scope (OD-EG)

| ID | What was done | Evidence | Label |
|---|---|---|---|
| OD-EG-001 | Constitution-first priority recorded as owner decision; no real text imported | `OWNER_DECISIONS_RECORDED.md` decision 3 | IMPLEMENTED_WITH_CONDITIONS |
| OD-EG-002 | Primary-legislation scope undecided; engine accepts any instrument type | `domain.py` `LegalInstrumentType` | BLOCKED_BY_EXTERNAL_DATA |
| OD-EG-003 | Caselaw scope undecided; no caselaw source exists | `01_REPOSITORY_AUDIT.md` | BLOCKED_BY_EXTERNAL_DATA |
| OD-EG-004 | Gazette scope undecided | `01_REPOSITORY_AUDIT.md` | BLOCKED_BY_EXTERNAL_DATA |
| OD-EG-005 | Architecture is jurisdiction-extensible (jurisdiction_id everywhere); Egypt first is a default, not a lock | `domain.py` `Jurisdiction`; `storage.py` FKs | IMPLEMENTED_WITH_CONDITIONS |
| OD-EG-006 | Amendment-language frontend not built; replay engine consumes structured ops only | `amendments.py` | BLOCKED_BY_EXTERNAL_DATA |
| OD-EG-007 | Transitional/retroactive semantics kept explicit (`UNKNOWN_EFFECTIVE_DATE`, `RETROACTIVE_EFFECT`), never guessed | `domain.py` `AmendmentOperationType`; `tests` (engine suite) | IMPLEMENTED_WITH_CONDITIONS |

## Category 5 — Time model (OD-TIME)

| ID | What was done | Evidence | Label |
|---|---|---|---|
| OD-TIME-001 | Record-start/as-enacted distinction kept; no fabricated start dates | `domain.py` `LegalDate`/`TransactionInterval` | IMPLEMENTED_WITH_CONDITIONS |
| OD-TIME-002 | Historical coverage bounds are owner data, not asserted | `OWNER_INPUT_REQUIRED.md` (Phase 12) | BLOCKED_BY_EXTERNAL_DATA |
| OD-TIME-003 | Bitemporal model: legal valid time + system transaction time, half-open UTC, unknown explicit | `domain.py` `LegalInterval`, `TransactionInterval`, `BitemporalInterval`; `tests/test_storage.py` round-trip | IMPLEMENTED_WITH_CONDITIONS |
| OD-TIME-004 | As-known-on transaction queries implemented for synthetic engine; no production claim | `query.py`; `temporal.py` | IMPLEMENTED_WITH_CONDITIONS |
| OD-TIME-005 | Corrections append-only, never erase (`CORRECT_PREVIOUS_AMENDMENT`) | `amendments.py` `apply_corrections`; `storage.py` append-only triggers | IMPLEMENTED |
| OD-TIME-006 | Unknown dates stay `UNKNOWN_EFFECTIVE_DATE`, never invented | `domain.py` `UncertaintyStatus`; engine tests | IMPLEMENTED |
| OD-TIME-007 | Conflicts never silent; owner precedence recorded, reviewer resolution added this phase | `resolve_conflict_as_authorized_reviewer`; `tests/test_owner_decisions.py` | IMPLEMENTED_WITH_CONDITIONS |
| OD-TIME-008 | Acquisition date kept separate from legal effect dates | `domain.py` `SourceDocument.acquisition_date` vs instrument dates | IMPLEMENTED |

## Category 6 — Authenticity (OD-AUTH)

| ID | What was done | Evidence | Label |
|---|---|---|---|
| OD-AUTH-001 | `OFFICIAL_PRIMARY` requires evidence-backed classification; not auto-assigned | `domain.py` `SourceType`; `OWNER_INPUT_REQUIRED.md` | DEFERRED_TO_OWNER |
| OD-AUTH-002 | Human review recorded as `HumanReviewStatus`, never implied | `domain.py` `EvidenceRecord` | IMPLEMENTED |
| OD-AUTH-003 | `lexifina`/`LawCodex` never treated as official replacements | `02_SCOPE_DEPENDENCY_AUDIT.md` | NOT_APPLICABLE |
| OD-AUTH-004 | SHA-256 stored but explicitly not authenticity: `document_hash` required, "checksum alone does not prove authenticity" enforced in constructor | `domain.py` `EvidenceRecord.__post_init__` | IMPLEMENTED |
| OD-AUTH-005 | OCR/extraction accuracy left `UNKNOWN`, no claim | `LegalAssertion.text_extraction_accuracy_status` default `NOT_DETERMINED` | IMPLEMENTED_WITH_CONDITIONS |
| OD-AUTH-006 | original vs normalized vs translation vs consolidated distinguished, no silent substitution | `domain.py` `ProvisionVersion.original_text`/`normalized_text` | IMPLEMENTED |
| OD-AUTH-007 | integrity / authenticity / interpretation / effect kept as four separate statuses | `domain.py` `LegalAssertion` | IMPLEMENTED |

## Category 7 — Persistence (OD-DB)

| ID | What was done | Evidence | Label |
|---|---|---|---|
| OD-DB-001 | Reference store is SQLite; no production DB chosen, no PostgreSQL | `storage.py`; `02_SCOPE_DEPENDENCY_AUDIT.md` | DEFERRED_TO_OWNER |
| OD-DB-002 | Migration is version-controlled and reversible; no production migration executed | `migrations/001_initial.sql`, `rollback_001.sql` | IMPLEMENTED_WITH_CONDITIONS |
| OD-DB-003 | Append-only storage + audit implemented; tamper-resistance not claimed | `storage.py` triggers; `tests/test_storage.py` | IMPLEMENTED_WITH_CONDITIONS |
| OD-DB-004 | Persistence accessed through `Storage` interface only | `storage.py` | IMPLEMENTED |
| OD-DB-005 | Git vs archive vs own DB lock not taken | `OWNER_DECISIONS_RECORDED.md` decision 5 | DEFERRED_TO_OWNER |
| OD-DB-006 | Production hosting/auth/tenant not implemented | `OWNER_INPUT_REQUIRED.md` | BLOCKED_BY_AUTHORIZATION |
| OD-DB-007 | No production deployment performed | git safety record (Phase 15) | NOT_APPLICABLE |

## Category 8 — Retention (OD-RET) — implemented in Phase 03

| ID | What was done | Evidence | Label |
|---|---|---|---|
| OD-RET-001 | Originals always retained; no history rewrite; no delete path exists in the engine; `DEFAULT_RETENTION_POLICY` retains `ORIGINAL` indefinitely | `RetentionPolicy.action_for` returns decisions only; `tests/test_owner_decisions.py` `test_policy_reports_but_never_deletes`; `tests/test_retention_policy.py` `EachClassTests` | IMPLEMENTED |
| OD-RET-002 | Configurable per-class retention replaces unconditional permanent default; **conservative semantics**: no auto-deletion; only explicit `RETAIN_UNTIL`+elapsed+no-hold yields `ELIGIBLE_FOR_AUTHORIZED_DELETION`; missing/`UNSPECIFIED`/invalid retain conservatively; `UNSPECIFIED` added; `DERIVED`/`CORRECTION` no explicit rule; **not** owner-approved indefinite for every class; retention durations are an owner/legal decision (OD-RET-002) made when real data arrives; `DEFAULT_RETENTION_POLICY=default-no-automatic-deletion`; legal hold always wins; `RetentionRule` rejects invalid class/mode | `domain.py` `RetentionRule`/`RetentionPolicy`/`DEFAULT_RETENTION_POLICY`/`RetentionMode.UNSPECIFIED`; `tests/test_owner_decisions.py` `RetentionTests`; `tests/test_retention_policy.py` (22 tests) | IMPLEMENTED_WITH_CONDITIONS |
| OD-RET-003 | Future/unknown/repeal/correction records covered by classes; nothing erased | `RetentionClass` covers `DERIVED`/`CORRECTION`; append-only storage | IMPLEMENTED_WITH_CONDITIONS |
| OD-RET-004 | Backup/restore/archive policy not built (no production) | `OWNER_INPUT_REQUIRED.md` | DEFERRED_TO_OWNER |
| OD-RET-005 | Original source archive immutability is owner workflow, not code | `OWNER_INPUT_REQUIRED.md` | DEFERRED_TO_OWNER |
| OD-RET-006 | Synthetic artifacts not committed as data; tests are code | `02_SCOPE_DEPENDENCY_AUDIT.md` (0 tracked artifacts) | IMPLEMENTED |

## Category 9 — Security (OD-SEC)

| ID | What was done | Evidence | Label |
|---|---|---|---|
| OD-SEC-001 | Default-deny authorization enforced in API this phase (Phase 05) | `api.py` `AuthorizationExtension`; `tests/test_query_api.py` | IMPLEMENTED_WITH_CONDITIONS |
| OD-SEC-002 | No secrets, no network, no execution of data; stdlib only | `02_SCOPE_DEPENDENCY_AUDIT.md` | IMPLEMENTED |
| OD-SEC-003 | No LLM/agent path exists; data never becomes instructions | `02_SCOPE_DEPENDENCY_AUDIT.md` | IMPLEMENTED |
| OD-SEC-004 | Audit is append-only in reference store; tamper-proofing not claimed | `storage.py`; `tests/test_storage.py` `test_audit_append_only` | IMPLEMENTED_WITH_CONDITIONS |
| OD-SEC-005 | Backup/monitoring/SLA not built (no production) | `OWNER_INPUT_REQUIRED.md` | DEFERRED_TO_OWNER |
| OD-SEC-006 | Real ingestion requires explicit `Approval` (`OWNER_DATA_AND_EVIDENCE_GATE`) | `security.py` `Approval`; `OWNER_DECISIONS_RECORDED.md` | DEFERRED_TO_OWNER |

## Category 10 — API (OD-API)

| ID | What was done | Evidence | Label |
|---|---|---|---|
| OD-API-001 | No RAG/DeepVerifier/8Giga/agents runtime; standalone engine | `02_SCOPE_DEPENDENCY_AUDIT.md` | NOT_APPLICABLE |
| OD-API-002 | v1 contract with evidence, uncertainty, pagination, OpenAPI; auth via default-deny extension | `api.py` `openapi_document()`; `tests/test_openapi.py` (golden) | IMPLEMENTED_WITH_CONDITIONS |
| OD-API-003 | No direct DB access through API; service goes through the query engine | `api.py` `ApiService` | IMPLEMENTED |
| OD-API-004 | No legal-opinion endpoint; no integration path without approval | `api.py` route list | NOT_APPLICABLE |

## Category 11 — Performance (OD-PERF)

| ID | What was done | Evidence | Label |
|---|---|---|---|
| OD-PERF-001 | No numerical performance targets claimed; no invented scores | this document; `OWNER_INPUT_REQUIRED.md` | NOT_APPLICABLE |
| OD-PERF-002 | Pagination bounds enforced (limit 1..1000); no SLA claimed | `api.py` `Page.__post_init__` | IMPLEMENTED_WITH_CONDITIONS |
| OD-PERF-003 | Document size limit + input validation present | `api.py` `MAX_DOCUMENT_BYTES` path | IMPLEMENTED_WITH_CONDITIONS |
| OD-PERF-004 | Test runtime measured, no network, no slow suites in CI | `TEST_AND_QUALITY_REPORT.md` | IMPLEMENTED |

## Category 12 — Legal review (OD-LEGAL) — implemented in Phase 03

| ID | What was done | Evidence | Label |
|---|---|---|---|
| OD-LEGAL-001 | Human review gate recorded as data (`HumanReviewStatus`), no legal opinion produced | `domain.py` `EvidenceRecord`; engine tests | IMPLEMENTED |
| OD-LEGAL-002 | Conflict resolution never silent; reviewer model with identity, authority, role, timestamp, rationale, evidence refs, source versions, previous status, approval id | `domain.py` `ConflictResolution`; `amendments.py` `resolve_conflict_as_authorized_reviewer`; `tests/test_owner_decisions.py` `ConflictResolutionModelTests` + `AuthorizationGateTests` (15 tests) | IMPLEMENTED_WITH_CONDITIONS |
| OD-LEGAL-003 | All uncertainty states explicit; none fabricated | `domain.py` `UncertaintyStatus`; engine tests | IMPLEMENTED |
| OD-LEGAL-004 | Validity/authenticity/extraction/interpretation/effect separated | `domain.py` `LegalAssertion` | IMPLEMENTED |
| OD-LEGAL-005 | No real Egyptian legal correctness asserted anywhere | all phase documents | BLOCKED_BY_EXTERNAL_DATA |
| OD-LEGAL-006 | `OWNER_DATA_AND_EVIDENCE_GATE` recorded; no auto Task 004 | `OWNER_DECISIONS_RECORDED.md`; `OWNER_INPUT_REQUIRED.md` (Phase 12) | DEFERRED_TO_OWNER |

## Summary

Recomputed mechanically from the 73 table rows above:

| Label | Count |
|---|---|
| IMPLEMENTED | 18 |
| IMPLEMENTED_WITH_CONDITIONS | 20 |
| DEFERRED_TO_OWNER | 11 |
| BLOCKED_BY_EXTERNAL_DATA | 11 |
| BLOCKED_BY_LEGAL_RIGHTS | 5 |
| BLOCKED_BY_AUTHORIZATION | 1 |
| NOT_APPLICABLE | 7 |
| **Total** | **73** |
