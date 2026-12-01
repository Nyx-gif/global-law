# Owner decisions recorded

Kind: descriptive. Audience: owner, architects, engineers. Purpose: official record of the 12 consolidated owner decisions, recorded 2026-12-01 in direct conversation with the owner. Non-goals: no production approval, no real-data import approval without data and rights evidence, no merge, no release, no TASK 004.

## Status

- Decision questions: `OWNER_DECISIONS_BATCH.md` (12 categories).
- Owner action: adopted the recommended default of every category ("adopt all 12 recommendations"), 2026-12-01.
- This closes the **decision** half of `OWNER_DATA_AND_EVIDENCE_GATE`. The **evidence** half stays open: real data (`OWNER_DATA_REQUIREMENTS.md`), per-source rights documents, human/legal review.
- `PROJECT_STAGE=OWNER_DATA_AND_EVIDENCE_GATE`. `PROJECT_STATUS=OWNER_DECISIONS_RECORDED_WAITING_FOR_DATA_RIGHTS_AND_REVIEW`.

## The 12 recorded decisions

| # | Category | Decision recorded (recommended default adopted) | Effect |
|---|---|---|---|
| 1 | `OD-SRC` | Official primary source is authoritative for text; pinned `lexifina` is the working corpus; `LawCodex` evaluation-only; **`Option B` (Ready Data + Gap Filling) adopted finally**; LawVM optional POC, never mandatory | Stage 5 "Approved Technical Roadmap" approved with documented deferrals |
| 2 | `OD-RIGHTS` | No production reuse of any source until per-source rights evidence; `REUSE_PROHIBITED` cannot be overridden; no blanket rights | Rights blocks stay until documents are supplied |
| 3 | `OD-DATA` | No paywall bypass, no scraping, no credentials; owner supplies approved providers; start with constitution + LawCodex evaluation | Awaits a provider named by the owner |
| 4 | `OD-EG` | Coverage order: Constitution → key codes → amendments and regulations → caselaw once a trustworthy source exists | Fixes the stage 6 priority order |
| 5 | `OD-TIME` | Adopt implemented temporal policies: half-open UTC bitemporal boundaries, unknown-date policy, no silent conflict resolution, append-only corrections; historical period scope decided when data arrives | Reference temporal model approved |
| 6 | `OD-AUTH` | `OFFICIAL_PRIMARY` required for authenticity claims; SHA-256 + preserved original (implemented); human review required before any production authenticity claim; no OCR accuracy claims | Authenticity bar fixed |
| 7 | `OD-DB` | SQLite as the reference store; production DB choice (e.g. Postgres) deferred until scale evidence exists; append-only + audit as implemented; **no production deployment now** | Reference storage approved; deployment stays blocked |
| 8 | `OD-RET` | Originals always retained, no history rewrite; immutable original archive; retention durations set when real data arrives | No-erase policy approved |
| 9 | `OD-SEC` | Production authentication, tenant isolation and monitoring deferred; external approval required before any real ingestion; no production security claim before independent review | Approval gate stays |
| 10 | `OD-API` | Standalone REST/OpenAPI only; RAG/DeepVerifier/8Giga integration only after the stage 13 gate plus explicit owner approval; no legal opinion generation | Integration boundary approved |
| 11 | `OD-PERF` | No invented readiness numbers, no SLAs; benchmarks only with real data at scale | Numeric claims remain forbidden |
| 12 | `OD-LEGAL` | Human/legal review required before any production legal output; conflicts `RESOLVED_BY_OWNER`; no correctness claim without real evidence | Review gate fixed |

## What this unblocks now

- Stage 5 is complete: all six outputs exist, the sixth (`Approved Technical Roadmap`) now carries recorded owner approval.
- Source hierarchy (category 1) and coverage order (category 4) bind the stage 6 acquisition plan the moment data arrives.
- Every later `RESOLVED_BY_OWNER` / `OWNER_APPROVAL_REQUIRED` flag resolves against this record.

## What remains blocked (needs external input, not more decisions)

1. Real Egyptian data and approved providers → `OWNER_DATA_REQUIREMENTS.md` (`BLOCKED_BY_EXTERNAL_DATA`).
2. Per-source rights documents → category 2 (`BLOCKED_BY_LEGAL_RIGHTS`).
3. Human/legal review before production legal output → category 12 (`BLOCKED_BY_OWNER`).
4. Independent security review, production auth, monitoring, deployment → categories 7 and 9 (`BLOCKED_BY_SECURITY_OR_AUTHORIZATION`).

## Evidence

- Conversation record, 2026-12-01: owner selected "adopt all 12 recommendations" for the decision question covering the 12-category table.
- Recommendation basis: `OWNER_DECISIONS_BATCH.md` recommended defaults; `TASK_002/BUILD_VS_REUSE_ANALYSIS.md`; `TASK_003/REUSE_AND_BUILD_DECISIONS.md`.
- Confidence: the *record* is `VERIFIED`; the recommendations were `ASSUMED` until this record, and are owner-approved as of 2026-12-01.
