# Owner decisions recorded (attribution qualified; see Provenance)

Kind: descriptive. Audience: owner, architects, engineers. Purpose: official record of the 12 consolidated owner decisions, recorded 2026-12-01 from the `TASK 003-A Final Closure master execution prompt` stated to carry the owner's approval; no verbatim owner text, channel or time is on file (see Provenance below). Non-goals: no production approval, no real-data import approval without data and rights evidence, no merge, no release, no TASK 004.

## Status

- Decision questions: `OWNER_DECISIONS_BATCH.md` (12 categories).
- Recorded owner action, from the prompt cited in Provenance rather than from his words: adopted the recommended default of every category ("adopt all 12 recommendations"), 2026-12-01.
- This closes the **decision** half of `OWNER_DATA_AND_EVIDENCE_GATE`. The **evidence** half stays open: real data (`OWNER_DATA_REQUIREMENTS.md`), per-source rights documents, human/legal review.
- `PROJECT_STAGE=OWNER_DATA_AND_EVIDENCE_GATE`. `PROJECT_STATUS=OWNER_DECISIONS_RECORDED_WAITING_FOR_DATA_RIGHTS_AND_REVIEW`.

## Provenance of this record (added 2026-12-15)

What this file cites as the source of the twelve decisions is not the owner's words. The source recorded at Evidence, and in both append-only clarifications, is the `TASK 003-A Final Closure master execution prompt`, stated to carry his approval of 2026-12-01. A prompt he approved is not the same instrument as a decision he took: the prompt is a document we wrote, and his approval of it is itself recorded here only by our assertion.

No verbatim owner text, channel or time is on file for any of the twelve. This record therefore states his choices without his words.

The twelve remain in force exactly as written. Every one of them is a restriction - no real data, no production, no rights claim, no legal output - and the force of a restriction does not depend on who is credited with it. What is withdrawn is only the claim to quote him. If his dated words for 2026-12-01 are produced, they are added here verbatim with channel and time, and nothing else changes.

## The 12 recorded decisions

| # | Category | Decision recorded (recommended default adopted) | Effect |
|---|---|---|---|
| 1 | `OD-SRC` | Official primary source is authoritative for text; pinned `lexifina` is the working corpus; `LawCodex` evaluation-only; **`Option B` (Ready Data + Gap Filling) adopted finally**; LawVM optional POC, never mandatory | Stage 5 "Approved Technical Roadmap" recorded as approved with documented deferrals |
| 2 | `OD-RIGHTS` | No production reuse of any source until per-source rights evidence; `REUSE_PROHIBITED` cannot be overridden; no blanket rights | Rights blocks stay until documents are supplied |
| 3 | `OD-DATA` | No paywall bypass, no scraping, no credentials; owner supplies approved providers; start with constitution + LawCodex evaluation | Awaits a provider named by the owner |
| 4 | `OD-EG` | Coverage order: Constitution → key codes → amendments and regulations → caselaw once a trustworthy source exists | Fixes the stage 6 priority order |
| 5 | `OD-TIME` | Adopt implemented temporal policies: half-open UTC bitemporal boundaries, unknown-date policy, no silent conflict resolution, append-only corrections; historical period scope decided when data arrives | Reference temporal model recorded as approved |
| 6 | `OD-AUTH` | `OFFICIAL_PRIMARY` required for authenticity claims; SHA-256 + preserved original (implemented); human review required before any production authenticity claim; no OCR accuracy claims | Authenticity bar fixed |
| 7 | `OD-DB` | SQLite as the reference store; production DB choice (e.g. Postgres) deferred until scale evidence exists; append-only + audit as implemented; **no production deployment now** | Reference storage recorded as approved; deployment stays blocked |
| 8 | `OD-RET` | Originals always retained, no history rewrite; immutable original archive; retention durations set when real data arrives | No-erase policy recorded as approved |
| 9 | `OD-SEC` | Production authentication, tenant isolation and monitoring deferred; external approval required before any real ingestion; no production security claim before independent review | Approval gate stays |
| 10 | `OD-API` | Standalone REST/OpenAPI only; RAG/DeepVerifier/8Giga integration only after the stage 13 gate plus explicit owner approval; no legal opinion generation | Integration boundary recorded as approved |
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

- Conversation record, 2026-12-01: owner selected "adopt all 12 recommendations" for the decision question covering the 12-category table. **This describes his selection; it is not his words, and the instrument cited is our execution prompt rather than a verbatim record. See the provenance section above.**
- Recommendation basis: `OWNER_DECISIONS_BATCH.md` recommended defaults; `TASK_002/BUILD_VS_REUSE_ANALYSIS.md`; `TASK_003/REUSE_AND_BUILD_DECISIONS.md`.
- Confidence: the *record* is `VERIFIED`; the recommendations were `ASSUMED` until this record, and are recorded as owner-approved as of 2026-12-01, from the prompt cited in Provenance rather than from any verbatim owner text.

---

## Append-only dated clarification — 2026-12-01 (TASK 003-A Final Recorded Owner Decisions; attribution qualified, see Provenance)

> This entry **appends**; it does not erase the historical record above. Where
> previous wording is ambiguous, it is **clarified**, not silently overwritten.

### OD-RIGHTS — Recorded owner clarification (attribution qualified; see Provenance): official public sources, evidence submission, prohibition and reassessment

Source: TASK 003-A Final Closure master execution prompt, stated to carry the owner's approval of 2026-12-01. The prompt is our document, not his words; see the provenance section above. **Historical note:** recorded `OD-RIGHTS` row 2 says "`REUSE_PROHIBITED` cannot be overridden" and `OD-RIGHTS-008` says it cannot be overridden; this clarifies scope. It does **not** mean `REUSE_PROHIBITED` can be bypassed.

Recorded as owner-confirmed, from the prompt cited above; no verbatim owner text is on file:

1. Legal/intellectual materials were researched and downloaded by the owner.
2. Owner-identified sources are official sources and publicly accessible.
3. Owner can supply source URLs, original documents, and additional evidence when required.
4. This recorded owner selection is preserved as **provenance + recorded attestation**, with no verbatim owner text on file; it is **not** a substitute for recording source identity, publication, applicable terms, and evidence.
5. **Public accessibility and official publication do NOT imply unrestricted commercial reuse.**
6. **Absence of a separate licence document does NOT imply permanent/irreversible `REUSE_PROHIBITED`.**
7. **Source-by-source** rights assessment with evidence, scope, applicable period, conditions, reviewer decision.
8. Owner may submit additional rights documents/evidence at any time.
9. **Submission of a document does not automatically change rights status.**
10. New evidence is assessable via a documented, auditable **RightsReview**.
11. `REUSE_PROHIBITED` blocks reuse within its recorded scope. **Not** bypassable by ordinary user, administrator, or generic approval.
12. `REUSE_PROHIBITED` is **not irreversible for all time**. Reassessment requires a **separate authorized review** on relevant new evidence.
13. Change to `REUSE_ALLOWED` requires a **recorded, authorized decision** establishing source, permitted use, scope, conditions, effective period.
14. **Incomplete, conflicting, expired, irrelevant, or out-of-scope evidence cannot lift a restriction.**
15. **All previous decisions, evidence, and review history remain preserved.**
16. Until a new decision is formally recorded, the existing restriction remains effective.

Implementation distinction: not a blanket licence for every source; not classify all owner-collected sources prohibited for lack of a licence; represent actual evidence + uncertainty; preserve reassessment; **no scraping / paywall bypass / unauthorized access**; no real source data imported now. **Does not** change `check_rights` `REUSE_PROHIBITED → DENY` (cannot bypass reuse); reassessment is a distinct authorized rights-mutation step, not a reuse bypass. **Supersedes/Clarifies** any code/doc phrasing `REUSE_PROHIBITED` terminal/irreversible; **not** "always `REUSE_ALLOWED`"; not blanket production reuse.

### OD-MODEL — Recorded owner approval (attribution qualified; see Provenance): external AI model providers

Source: TASK 003-A Final Closure master execution prompt, stated to carry the owner's approval of 2026-12-01. The prompt is our document, not his words; see the provenance section above.

The owner's recorded approval covers **external AI model providers as an allowed architectural capability.** Recorded as owner-approved direction, with the attribution qualified as above: the instrument is the `TASK 003-A Final Closure master execution prompt` stated to carry his approval, not a verbatim record of his words. Neither the permission granted here nor the prohibitions below are weakened by that qualification.

Implementation requirements:
1. External providers supported through controlled provider interfaces/config.
2. Provider selection **configurable; not hardwired** to one vendor.
3. Preserve provider identity, model identity, request purpose, applicable config/version where relevant.
4. Provider approval **≠** unrestricted disclosure of confidential legal data.
5. Client case files, privileged communications, confidential matter documents, personal data, sensitive material **must not** be sent externally unless applicable security/privacy/contractual/authorization/data-protection requirements + explicit authorization are satisfied.
6. **Synthetic, public, or appropriately de-identified** data for testing.
7. **Do not train external models on client data.**
8. **Ability to disable external providers + provider-specific policies.**
9. **Not** authorize production deployment or real client-data processing.
10. **Does NOT introduce LLM orchestration, RAG, embeddings, or chatbot into the Temporal Legal Intelligence Engine itself.**

The engine remains an **independent temporal legal data service**; any future consumer may use its documented API under separately approved integration controls. **No external-provider execution capability is added by this decision.** This task adds only the policy/config record + consistency reconciliation, not a new LLM subsystem.
