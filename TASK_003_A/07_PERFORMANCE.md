# 07 — Performance and resource bounds (OD-PERF-001…004)

Phase 07 of TASK 003-A. Scope: the `temporal-engine` reference engine only.
**No numerical performance targets, no invented scores, no SLA, no production
performance claim.** No real corpus, no production data volume.

## Defect evidence

- Pre-phase review found correct pagination already implemented
  (`Page.limit 1..1000`, `offset >= 0`, `Page.slice` caps output) and a
  document size cap already implemented (`security.MAX_DOCUMENT_BYTES` =
  25 MiB via `enforce_size_limit` + `safe_read_bytes`).
- Coverage gap found: only `Page(limit=0)` was tested; no test asserted the
  upper bound (`limit=1001`), negative offset, slicing behavior, or any
  `enforce_size_limit`/`safe_read_bytes` size-cap behavior. **No defect in
  production code was found in this phase; only missing regression tests.**

## Regression tests added

`temporal-engine/tests/test_performance_bounds.py` — 13 tests:

Pagination bounds:
- limit 1 and 1000 accepted; 0, 1001, negative, huge rejected (`ValueError`).
- offset 0 and large accepted; `offset=-1` rejected.
- `slice` respects limit/offset; returns a `tuple`; offset past end → `()`.
- paged API endpoint (`retrieve_amendment_history`) never exceeds `limit`;
  default page caps output; unpaged returns all in-memory items.
- OpenAPI `Page` schema documents `minimum 1`, `maximum 1000`, `default 50`.

Document size:
- `MAX_DOCUMENT_BYTES == 25 * 1024 * 1024`.
- `enforce_size_limit`: 0 and exactly-cap allowed; cap+1 raises
  `SizeLimitExceededError`; negative raises `ValueError`.
- `safe_read_bytes` enforces `max_bytes` on a real temp file; rejects
  over-limit reads; rejects an oversized file by actual size; a file exactly
  at the cap is accepted.

No invented scores / no invented performance claims (OD-PERF-001):
- OpenAPI document contains no `latency`/`throughput`/`qps`/`sla`/`p99`.
- Query results carry uncertainty, never fabricated `score`/`confidence`/
  `relevance` fields.
- Phase documents in `TASK_003_A/` make no `99.9%`/`sub-second`/`qps`/`p99`
  claims (this document records measured runtimes explicitly).

## Measured evidence (OD-PERF-004)

Measured on this machine, synthetic data only:

| Suite | Result | Time |
|---|---|---|
| `temporal-engine` engine suite (`PYTHONPATH=src python3 -m unittest discover -s tests`) | **Ran 276 tests / OK** (phase-time snapshot; see `FINAL_CLOSURE_REPORT` for current; originally Ran 192 / 179+13) | ~0.5 s |
| Full repository suite (root, `PYTHONPATH=temporal-engine/src python3 -m unittest discover -s tests`) | `Ran 638 tests / OK (skipped=159, expected failures=2)`; skipped = corpus-availability, 2 = `@out_of_date` expected failures; no network | ~210 s this run (dominated by the repository's own corpus tests, not this engine) |
| `python3 -m compileall -q src tests` | rc=0 | — |

- **No network**: stdlib-only engine; no `socket`/`urllib`/`requests`/
  `subprocess` imports (also asserted by a Phase 06 static test); the suite
  needs no network access.
- **No slow suites introduced**: all 13 new tests are pure bound checks with
  no timing flakiness; engine suite stays sub-second.
- `dependencies = []` (OD-RIGHTS-007).

## OD-PERF checklist

| ID | Status | Evidence |
|---|---|---|
| OD-PERF-001 | `IMPLEMENTED` | no numerical targets claimed; no invented scores; guard tests |
| OD-PERF-002 | `IMPLEMENTED_WITH_CONDITIONS` | pagination bounds + OpenAPI + tests; **condition:** no SLA/latency claim |
| OD-PERF-003 | `IMPLEMENTED_WITH_CONDITIONS` | 25 MiB document cap + input validation + tests; **condition:** no production load profile |
| OD-PERF-004 | `IMPLEMENTED` | measured runtimes above; no network; no slow suites; no `TEST_AND_QUALITY_REPORT.md` claim of production performance |

## Observations (not changed this phase)

- `Page.slice` always materializes the full input `Sequence` in memory; output
  is capped but input is not streamed. LOW; no change requested for a
  synthetic reference store.
- `retrieve_amendment_history`/`retrieve_repeal_history` build the full list
  then slice; no unbounded output because `Page.limit <= 1000`. INFORMATIONAL.
- No per-call timeouts are imposed by the engine itself (no I/O, no network,
  no subprocess); resource limits at the host level are an owner/production
  concern. DEFERRED_TO_OWNER.

Action label: `IMPLEMENTED_WITH_CONDITIONS`. Synthetic only; no production
performance guarantee.
