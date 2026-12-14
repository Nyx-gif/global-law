# OD-MODEL — External AI model providers (recorded as owner-approved 2026-12-01; no verbatim owner text on file)

## Decision
The owner's recorded approval covers **external AI model providers as an allowed architectural
capability.** Recorded append-only in `TASK_003/OWNER_DECISIONS_RECORDED.md`
(OD-MODEL, 2026-12-01), with the attribution qualified as the Provenance section below states: the instrument is the `TASK 003-A Final Closure master execution prompt` stated to carry his approval, not a verbatim record of his words. The permission and the prohibitions that follow are unchanged.

## Provenance (added 2026-12-15)

The heading of this file says "recorded as owner-approved 2026-12-01; no verbatim owner text on file". The instrument behind that date is the `TASK 003-A Final Closure master execution prompt`, stated to carry his approval. It is not a verbatim record of his words, and no channel or time is on file for it. The decision below is unchanged and stays in force as a restriction on what the engine may do; what this note withdraws is only the claim that the file quotes him. See the provenance section in `TASK_003/OWNER_DECISIONS_RECORDED.md`.

## Requirements (all honored / reconciled; no provider added)
1. External providers supported through **controlled provider interfaces +
   configuration**. *Currently no external-provider execution capability
   exists; nothing is built.*
2. **Provider selection configurable; not hardwired** to one vendor.
3. Preserve **provider identity, model identity, request purpose, applicable
   config/version** where relevant (for any future consumer; not claimed in
   engine).
4. Provider approval **≠** unrestricted disclosure of confidential legal data.
5. **Client case files, privileged communications, confidential matter
   documents, personal data, sensitive material must NOT** be sent externally
   unless applicable security/privacy/contractual/authorization/data-protection
   requirements **+ explicit authorization** are satisfied.
6. **Synthetic, public, or appropriately de-identified** data for testing.
   (Engine uses `SYNTHETIC_NOT_REAL_EGYPTIAN_LAW`.)
7. **Do not train external models on client data.**
8. **Ability to disable external providers + provider-specific policies.**
9. **Not** authorize production deployment or real client-data processing.
10. **Does NOT introduce LLM orchestration, RAG, embeddings, or chatbot into
    the Temporal Legal Intelligence Engine.**

## Reconciliation with current repository
- No external model provider, LLM inference, agent orchestration, RAG,
  embeddings, vector DB/search, or chatbot exists in `temporal-engine`
  (`dependencies=[]`; stdlib-only; no network; `OD-API-001`; `OD-API-004`).
  No `8Giga`/`DeepVerifier` integration.
- This decision is an **architectural policy record**, not an integration.
  **No external provider code is added.**
- **API boundary:** engine is an independent temporal legal data service;
  any future consumer uses documented `openapi.json` API under **separately
  approved** integration controls; no internal DB exposure; no legal-opinion
  generation; synthetic-only now.
- **Security/data handling** preserved (`06_SECURITY_REVIEW`): no secret
  logging, safe intake, default-deny, append-only audit, no unapproved
  network; `OD-SEC`, `OD-RIGHTS`, `OD-DB`.
- `OD-MODEL` does **not** weaken `REUSE_PROHIBITED`, `RIGHTS_UNKNOWN`,
  `OFFICIAL_PRIMARY`, `OWNER_DATA_AND_EVIDENCE_GATE`, retention, or
  `RESOLVED_BY_AUTHORIZED_REVIEWER`; no real data; no production.
