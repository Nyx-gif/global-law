# C2_CORRECTION_HISTORY_REMEDIATION.md

- **Priority CRITICAL. Implemented in Slice 1. Reviewer A verdict: PASS WITH DOCUMENTED LIMITATIONS on `a9e4132c5de6eb779933af00c799d4388329f405`.**
- Commits: `87f708cd91c70c80753ce54d3710810256802342` (core), `7c0399989fa50c4d0edab0cbf71a21d814ebde07` (hardening), `c3998f6cc9febaefc1b5bfc3e8d60ef5e7796e1c` (status reconciliation), `a9e4132c5de6eb779933af00c799d4388329f405` (F4 predecessor refresh).

## Implemented model
- `AmendmentOperation.recorded_at` explicit system time (UTC), distinct from legal `effective_date`; `None` preserves legacy fallback semantics.
- Replay builds the legal chain from original non-correction operations. Corrections no longer rewrite target operations before ordering.
- Each known correction appends an overlay version linked by `correction_of_version_id`, stamped at the correction's recorded time.
- `as_of_transaction` excludes future/unknown-time operations and corrections.
- Correction-of-correction chains are processed topologically; duplicate correction ids are deterministic and rejected; causally early corrections are `UNRESOLVED`.
- Effective-date corrections create/refresh predecessor overlays so the legal timeline remains contiguous and later root corrections refresh stale predecessor segments.
- `Correction.status` is reconciled with overlay application outcomes; cycle corrections emit `CONFLICT` applications.
- SQLite persists `recorded_at`, migrates older DBs by adding the column, validates expected tables, and reopens existing databases.

## Documented limitations (Reviewer A)
- Legacy operations without explicit recorded time retain fallback semantics; unknown-time causality at finite `as_of_transaction` is fail-closed (`PENDING`), but legacy clamp/query-level limitations remain documented.
- Query-level evidence verification is not carried on `ProvisionVersion`; replay-level evidence uncertainty does not fully propagate to every `provision_at` result.
- A reversed effective-date-plus-text combination can still yield flagged `CONFLICTING_SOURCES`/partial reconstruction rather than a clean exact answer.
- H1–H10 and N1 remain open; overall project remains `NOT_READY_BLOCKED`.

## Tests
`tests/test_task003b_temporal_integrity.py::C2CorrectionHistory` — prior-belief preservation, future exclusion, chains, causality, duplicates, parallel corrections, effective-date continuity, predecessor refresh, transitive downstream flag, unsupported/no-op corrections, SQLite round-trip/reopen, determinism. Full temporal-engine suite: 373 passed at `a9e4132` before documentation-only updates.
