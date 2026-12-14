# Consolidated owner decisions batch

Kind: descriptive. Audience: owner. Purpose: single batch; no repeated questions. Non-goals: no silent decisions, no production. `DEFER_TO_OWNER`, `BLOCKED_BY_OWNER`, `BLOCKED_BY_EXTERNAL_DATA`, `BLOCKED_BY_LEGAL_RIGHTS`, `BLOCKED_BY_SECURITY_OR_AUTHORIZATION`, `IMPLEMENT_NOW`, `IMPLEMENT_WITH_REVERSIBLE_DEFAULT`.

Only truly blocking items block relevant workstream. Synthetic foundation complete. No routine engineering decision included. `UNKNOWN` not silently chosen. `NO REAL DATA IMPORT`. `NOT PRODUCTION`. `SYNTHETIC`.

Status: all 12 category recommendations adopted by the owner on 2026-12-01; recorded in `OWNER_DECISIONS_RECORDED.md`. This file remains the question set and recommendation basis.

## Fields per question

Decision ID, exact question, why matters, options, recommended default, cost of wrong choice, deferrable?, what can implement before, latest stage required, reversible later?, class. `PARTIALLY_VERIFIED` current. `ASSUMED` recommended not owner approval. `VERIFIED`. `UNKNOWN`. `BLOCKED`. `SYNTHETIC`.

## Category 1 Legal source priorities

- `OD-SRC-001`: Which Egyptian official sources are authoritative? Options official SIS + gazette; `lexifina`; `LawCodex`; other. Recommended official primary + `lexifina` pinned + `LawCodex` evaluation. Wrong choice risks inauthentic law. Deferrable synthetic; blocks real data/production. `BLOCKED_BY_EXTERNAL_DATA`. `DEFER_TO_OWNER`.
- `OD-SRC-002`: Source-of-truth hierarchy for conflicts? Options official source, court, gazette, pinned `lexifina`, `LawCodex`, owner curated. Recommended explicit hierarchy no silent conflict. Wrong choice historical error. `BLOCKED_BY_OWNER`. Latest before real import. Reversible with migration + re-review. `CONFLICTING_SOURCES`.
- `OD-SRC-003`: `Option B` final? `ACCEPT`? recommended `Option B`. no merge. `DEFER_TO_OWNER`. `IMPLEMENT_WITH_REVERSIBLE_DEFAULT` currently. `PARTIALLY_VERIFIED`.
- `OD-SRC-004`: `LawVM` adopt/adapt? recommended evaluate POC, not mandatory. Wrong choice unnecessary dependency. `DEFER_TO_OWNER`. `PARTIALLY_IMPLEMENTED`. no code copied.

## Category 2 Rights and licensing

- `OD-RIGHTS-001`: Production reuse allowed? per source. recommended no until evidence. `RIGHTS_UNKNOWN`, `CONDITIONAL`. `BLOCKED_BY_LEGAL_RIGHTS`.
- `OD-RIGHTS-002`: `LawCodex` production import? no license file. recommended no. `CONDITIONAL`. `RIGHTS_REVIEW_REQUIRED`. `BLOCKED_BY_LEGAL_RIGHTS`.
- `OD-RIGHTS-003`: `lexifina/egypt-law` production import? recommended no until review; official text + CC0 own. `CONDITIONAL`. `RIGHTS_REVIEW_REQUIRED`.
- `OD-RIGHTS-004`: `Global Law` submodule rights? per source. no blanket. `RIGHTS_UNKNOWN`. `BLOCKED_BY_LEGAL_RIGHTS`.
- `OD-RIGHTS-005`: redistribution/derivative DB/commercial? `REUSE_ALLOWED_WITH_CONDITIONS`. no default. `DEFER_TO_OWNER`.
- `OD-RIGHTS-006`: `LawVM` MIT dependency/data separate. no production data. `CONDITIONAL`. `BLOCKED_BY_OWNER`.
- `OD-RIGHTS-007`: `LawVM` dependency audit. recommended required. `PARTIALLY_VERIFIED`. `BLOCKED_BY_SECURITY_OR_AUTHORIZATION`.
- `OD-RIGHTS-008`: `REUSE_PROHIBITED`. cannot override. `NOT_APPROVED_FOR_IMPORT`. `BLOCKED_BY_LEGAL_RIGHTS`. `OWNER_APPROVAL_REQUIRED`.

## Category 3 Data providers

- `OD-DATA-001`: Official gazette provider/access rights? no paywall bypass. `BLOCKED_BY_EXTERNAL_DATA`. `BLOCKED_BY_LEGAL_RIGHTS`.
- `OD-DATA-002`: `الوقائع المصرية` provider? no source. `BLOCKED_BY_EXTERNAL_DATA`.
- `OD-DATA-003`: Court of Cassation/Constitutional/State Council/other caselaw providers? no reusable source. `BLOCKED_BY_EXTERNAL_DATA`.
- `OD-DATA-004`: `LawCodex` vs `lexifina` vs additional Egyptian providers? `LawCodex` evaluation, `lexifina` constitution. no import. `PARTIALLY_VERIFIED`. `DEFER_TO_OWNER`.
- `OD-DATA-005`: original source archive location/provider? owner. no scraper. `BLOCKED_BY_EXTERNAL_DATA`.
- `OD-DATA-006`: official translations? Arabic authoritative in `lexifina`; English not official. `CONDITIONAL`. `UNKNOWN`. `DEFER_TO_OWNER`.

## Category 4 Egyptian coverage priorities

- `OD-EG-001`: Constitution first? `lexifina` Constitution. `IMPLEMENT_WITH_REVERSIBLE_DEFAULT` synthetic; real data blocked. `PARTIALLY_VERIFIED`.
- `OD-EG-002`: Scope primary legislation, amendments, executive regulations, ministerial, administrative? recommended prioritize complete Constitution + key codes then rest. `BLOCKED_BY_EXTERNAL_DATA`. `DEFER_TO_OWNER`.
- `OD-EG-003`: Caselaw scope Constitutional, Cassation, State Council, other? no source. `BLOCKED_BY_EXTERNAL_DATA`.
- `OD-EG-004`: Official Gazette/`الوقائع المصرية` scope? no source. `BLOCKED_BY_EXTERNAL_DATA`.
- `OD-EG-005`: Other jurisdictions? architecture extensible; Egypt first. `IMPLEMENT_WITH_REVERSIBLE_DEFAULT`. no data.
- `OD-EG-006`: Egyptian amendment-language frontend scope? needed for replay; not proven. `BLOCKED_BY_OWNER`. `BLOCKED_BY_EXTERNAL_DATA`.
- `OD-EG-007`: transitional/saving/retroactive semantics Egyptian? need evidence. `PARTIALLY_RECONSTRUCTED`. `UNKNOWN_EFFECTIVE_DATE`. `CONFLICTING_SOURCES`. `BLOCKED_BY_OWNER`.

## Category 5 Historical coverage period

- `OD-TIME-001`: `record starts`, `current-only`, `as-enacted`, original vs consolidated. no fabricated. `PARTIALLY_VERIFIED`.
- `OD-TIME-002`: historical start/end date scope? owner. no claim. `BLOCKED_BY_DATA`.
- `OD-TIME-003`: `LEGAL VALID TIME` vs `SYSTEM TRANSACTION TIME` boundaries? implemented half-open UTC + unknown; `in_force` vs `governing` reference. `IMPLEMENTED_BUT_NOT_FULLY_VERIFIED`. `DEFER_TO_OWNER` full bitemporal production. `PARTIALLY_VERIFIED`.
- `OD-TIME-004`: full `SYSTEM TRANSACTION TIME` as-known-on required? own synthetic supports; no production claim. `DEFER_TO_OWNER`. `PARTIALLY_IMPLEMENTED`. no `system_as_of` in reference LawVM.
- `OD-TIME-005`: correction policy `CORRECT_PREVIOUS_AMENDMENT`, append, no erase. `IMPLEMENT_NOW`. `PARTIALLY_VERIFIED`. `CONFLICTING`. `UNKNOWN`. no silent.
- `OD-TIME-006`: unknown date policy `UNKNOWN_EFFECTIVE_DATE`, `PENDING`, no invented. `IMPLEMENT_NOW`. `PARTIALLY_VERIFIED`.
- `OD-TIME-007`: conflict policy `CONFLICTING_SOURCES`, no silent. `IMPLEMENT_NOW`. owner legal precedence `RESOLVED_BY_OWNER`. `BLOCKED_BY_OWNER`.
- `OD-TIME-008`: source acquisition date not legal effect. `IMPLEMENT_NOW`. `VERIFIED`. `SOURCE ACQUISITION`. `RECORDING`. `PUBLICATION`. `ENACTMENT`. `EFFECTIVE`. `END OF EFFECT`. `REPEAL`. separate.

## Category 6 Source authenticity requirements

- `OD-AUTH-001`: official authenticity criteria? `SourceType.OFFICIAL_PRIMARY`, `GOVERNMENT_REPRODUCTION`, evidence. no checksum-only. `UNKNOWN`. `BLOCKED_BY_OWNER`.
- `OD-AUTH-002`: original text verification human review? `HumanReviewStatus`, `EvidenceVerificationStatus`. no production. `BLOCKED_BY_OWNER`.
- `OD-AUTH-003`: `lexifina`/`LawCodex` not official replacement. no. `PARTIALLY_VERIFIED`. `CONDITIONAL`.
- `OD-AUTH-004`: checksum requirement SHA256 + original preserved. implemented. checksum no authenticity. `IMPLEMENT_NOW`. `VERIFIED`.
- `OD-AUTH-005`: OCR/PDF extraction accuracy. no claim; `UNKNOWN`. `PARTIALLY_IMPLEMENTED`. no OCR. `BLOCKED_BY_OWNER`.
- `OD-AUTH-006`: `original source` vs `normalized`, `translation`, `consolidated`, `as-enacted`. no silent. `IMPLEMENTED`. `PARTIALLY_VERIFIED`.
- `OD-AUTH-007`: source integrity vs authenticity vs legal interpretation vs legal effect. separate. `IMPLEMENTED`. `NOT_DETERMINED`. `VERIFIED`.

## Category 7 Database and deployment choices

- `OD-DB-001`: production DB `SQLite` vs Postgres vs other? local SQLite reference; production `DEFER_TO_OWNER`. `PARTIALLY_IMPLEMENTED`. no production DB. `BLOCKED_BY_OWNER`.
- `OD-DB-002`: schema/migration production? version-controlled + reversible; no production migration. `DEFER_TO_OWNER`. `PARTIALLY_VERIFIED`.
- `OD-DB-003`: append-only storage + audit? implemented reference; no tamper-proof. `IMPLEMENTED_BUT_NOT_FULLY_VERIFIED`. `BLOCKED_BY_SECURITY`. `DEFER_TO_OWNER`.
- `OD-DB-004`: storage interface `Storage`. no direct DB API. `IMPLEMENTED`. `PARTIALLY_VERIFIED`. no production.
- `OD-DB-005`: `Global Law` git vs `LawVM` farchive vs own DB? no lock. `Option B`. `DEFER_TO_OWNER`. `PARTIALLY_VERIFIED`.
- `OD-DB-006`: production `API` hosting/auth/tenant? not implemented. `BLOCKED_BY_OWNER`. `BLOCKED_BY_SECURITY`. no deployment.
- `OD-DB-007`: no production deployment now. `DEFER_TO_OWNER`. no release.

## Category 8 Retention and archival policy

- `OD-RET-001`: retain originals always? implemented; no delete. `IMPLEMENTED`. no production. `DEFER_TO_OWNER`.
- `OD-RET-002`: retention duration for originals/derived/evidence/audit/corrections? owner. `BLOCKED_BY_OWNER`. no silent deletion. no history rewrite.
- `OD-RET-003`: `future`, `unknown`, `repeal`, corrections retention? no erase. `PARTIALLY_VERIFIED`. `DEFER_TO_OWNER`.
- `OD-RET-004`: backup/restore/archive policy? no production tested. `PARTIALLY_IMPLEMENTED`. `BLOCKED_BY_SECURITY`. `SYNTHETIC`.
- `OD-RET-005`: `original source archive` immutable? recommended. no production. `PARTIALLY_VERIFIED`. `DEFER_TO_OWNER`.
- `OD-RET-006`: `SYNTHETIC` artifacts retention? temporary not committed. `IMPLEMENTED`. no `.research` committed. `VERIFIED`.

## Category 9 Operational security requirements

- `OD-SEC-001`: production `authentication`, `authorization`, `tenant isolation`, `API` security? `AuthContext`, `AuthorizationExtension`, no production. `BLOCKED_BY_SECURITY_OR_AUTHORIZATION`. `DEFER_TO_OWNER`.
- `OD-SEC-002`: source/document protection, encryption, `secrets`, `redaction`, `audit`, `no execution`, `malware`? `security.py`, no malware external, no production. `BLOCKED_BY_SECURITY`. `PARTIALLY_IMPLEMENTED`.
- `OD-SEC-003`: `prompt injection` safe data. no LLM. `IMPLEMENTED`. no `agent`. `VERIFIED`. no `legal` from data. no `approval` inferred. `UNTRUSTED`.
- `OD-SEC-004`: `audit` tamper resistance? append-only reference; no production. `PARTIALLY_IMPLEMENTED`. `BLOCKED_BY_SECURITY`.
- `OD-SEC-005`: `backup`, `restore`, `monitoring`, `SLA`, `performance`? no production. `BLOCKED_BY_OWNER`. `PARTIALLY_IMPLEMENTED`.
- `OD-SEC-006`: `external approval` before real ingestion? `Approval`. `OWNER_APPROVAL_REQUIRED`. no real import. `BLOCKED_BY_OWNER`. `SYNTHETIC`.

## Category 10 API consumers and integration requirements

- `OD-API-001`: consumers `RAG`, `DeepVerifier`, `Legal Agents`, legal apps, `8Giga`? no runtime; standalone; later `REST`/`OpenAPI`. `BLOCKED_BY_OWNER`. no merge. no RAG production.
- `OD-API-002`: API `v1`, `OpenAPI`, `evidence`, `uncertainty`, `pagination`, `auth`, `tenant`, `audit`, `versioning`. implemented contract; no production. `PARTIALLY_VERIFIED`. `DEFER_TO_OWNER`.
- `OD-API-003`: no direct DB. `IMPLEMENTED`. `PARTIALLY_VERIFIED`. `DEFER_TO_OWNER`. no `SQL`.
- `OD-API-004`: `Legal Opinion` excluded. `no RAG runtime`. `VERIFIED`. `BLOCKED_BY_OWNER`. no `future integration` without approval.

## Category 11 Performance and scale targets

- `OD-PERF-001`: no numerical targets. no scale claim. `UNKNOWN`. `PARTIALLY_IMPLEMENTED`. `DEFER_TO_OWNER`. no invented scores. no full benchmark. `SYNTHETIC`. `BLOCKED_BY_DATA`.
- `OD-PERF-002`: `pagination`, indexes. no performance. `PARTIALLY_IMPLEMENTED`. `UNKNOWN`. `DEFER_TO_OWNER`. `VERIFIED` code. no `SLA`.
- `OD-PERF-003`: `max document bytes`, `max pagination`, `input validation`. implemented; `MAX_DOCUMENT_BYTES`. no production. `PARTIALLY_VERIFIED`. `DEFER_TO_OWNER`.
- `OD-PERF-004`: `test runtime`, no full `network`, no `slow`, no full `LawVM ci`. `VERIFIED` actual. no production. `SYNTHETIC`. `DEFER_TO_OWNER`.

## Category 12 Human review and legal validation policies

- `OD-LEGAL-001`: `human review` before legal production? `HumanReviewStatus`, `NOT_DETERMINED`, no legal opinion. `BLOCKED_BY_OWNER`. `PARTIALLY_IMPLEMENTED`. no production.
- `OD-LEGAL-002`: conflict resolution? no silent; `RESOLVED_BY_OWNER`. `CONFLICTING_SOURCES`. `BLOCKED_BY_OWNER`. `PARTIALLY_VERIFIED`.
- `OD-LEGAL-003`: `UNKNOWN_EFFECTIVE_DATE`, `INSUFFICIENT_EVIDENCE`, `MISSING_BASELINE_TEXT`, `UNRESOLVED_AMENDMENT`, `PARTIALLY_RECONSTRUCTED`, `NOT_DETERMINED`. no fabricated. `IMPLEMENTED`. `PARTIALLY_VERIFIED`.
- `OD-LEGAL-004`: `legal validity`, `source authenticity`, `text extraction`, `legal interpretation`, `legal effect` separate. `IMPLEMENTED`. `VERIFIED`. no `legal opinion`. `SYNTHETIC`.
- `OD-LEGAL-005`: no real Egyptian legal correctness without owner/legal review + real evidence. `BLOCKED_BY_OWNER`. `BLOCKED_BY_DATA`. `SYNTHETIC`. no production.
- `OD-LEGAL-006`: `OWNER_DATA_AND_EVIDENCE_GATE`. owner supply. no auto TASK 004. no merge. `BLOCKED`. `PARTIALLY_VERIFIED`.

## `OWNER_DATA_AND_EVIDENCE_GATE`

No additional implementation asked. Stop real-data-dependent work; synthetic foundation ready. All 12 category decisions recorded 2026-12-01 in `OWNER_DECISIONS_RECORDED.md`. `PROJECT_STAGE=OWNER_DATA_AND_EVIDENCE_GATE`. `PROJECT_STATUS=OWNER_DECISIONS_RECORDED_WAITING_FOR_DATA_RIGHTS_AND_REVIEW`. `ACCEPT_WITH_CONDITIONS`. not production. no merge. no TASK 004. `NEXT_STAGE_HANDOFF`. `OWNER_DATA_REQUIREMENTS`. `NO REAL DATA`. `NO REAL RIGHTS`. `NO REAL EVIDENCE`. `NOT PRODUCTION`.
