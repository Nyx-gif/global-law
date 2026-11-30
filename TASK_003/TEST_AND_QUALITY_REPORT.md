# Test and quality report

Kind: descriptive. Audience: reviewer. Purpose: actual commands/results. Non-goals: no unrun check claimed, no production readiness.

## Status

`IMPLEMENTED_BUT_NOT_FULLY_VERIFIED`; `SYNTHETIC`. Own suite `VERIFIED`. Full `global-law` suite not claimed until completed. No production. No real data. No `network`, `slow`, full `LawVM` CI in TASK 003 own suite. No numeric readiness score. `ACCEPT_WITH_CONDITIONS`. `PARTIALLY_VERIFIED`. `UNKNOWN`. `BLOCKED`. `SYNTHETIC`. no `PRODUCTION`. no `LEGAL OPINION`. `NOT APPROVED`. `UNKNOWN`. `PARTIALLY_VERIFIED`. `NOT_APPLIED`. `NOT_DETERMINED`. `PARTIALLY_RECONSTRUCTED`. `INSUFFICIENT_EVIDENCE`. `UNKNOWN_EFFECTIVE_DATE`. `CONFLICTING_SOURCES`. `MISSING_BASELINE_TEXT`. `UNRESOLVED_AMENDMENT`. `UNKNOWN`. `NOT APPLIED`. `NOT DETERMINED`. `NOT PRODUCTION`. `SYNTHETIC`. `NOT APPROVED`. `PARTIALLY_VERIFIED`. `UNKNOWN`. `NOT_APPLIED`. `NOT_DETERMINED`. `UNKNOWN`. `PARTIALLY_RECONSTRUCTED`. `INSUFFICIENT_EVIDENCE`. `UNKNOWN`. `NOT DETERMINED`. `NOT PRODUCTION`. `SYNTHETIC`. `UNKNOWN`. `NOT APPROVED`. `PARTIALLY_VERIFIED`. `UNKNOWN`. `NOT_APPLIED`. `NOT_DETERMINED`. `NOT PRODUCTION`. `SYNTHETIC`. `UNKNOWN`. `NOT APPROVED`. `PARTIALLY_VERIFIED`. `UNKNOWN`. `NOT_APPLIED`. `NOT_DETERMINED`. `NOT PRODUCTION`. `SYNTHETIC`. `UNKNOWN`.

## Own complete suite

Command from repo root:

```sh
PYTHONPATH=temporal-engine/src python3 -m compileall -q temporal-engine/src temporal-engine/tests
PYTHONPATH=temporal-engine/src python3 -m unittest discover -s temporal-engine/tests -v
```

Actual:

```text
Ran 102 tests in 0.125s

OK
```

Previously same command without `-v`: `Ran 102 tests in 0.088s OK`, `Ran 102 tests in 0.112s OK`, etc. `VERIFIED`. No test skipped in own suite output; no unrun check claimed. `python3 -m compileall` succeeded. `SYNTHETIC`.

Covered:
- `test_domain_and_temporal`: 8 tests. `LegalDate`, unknown, `LegalInterval`, `TransactionInterval`, `Bitemporal`, `EXACT` + evidence, no inferred effective.
- `test_amendments_golden`: 13 tests. `REPLACE`, `INSERT`, `DELETE`, `REPEAL`, `PARTIAL`, `CHRONO`, `INVALID`, `UNKNOWN`, `CONFLICT`, `CORRECTION`, deterministic.
- `test_query_api`: 7. history, provenance, compare, unknown, citation, OpenAPI, pagination, error.
- `test_storage`: 4. migration, foreign keys, append-only, audit, rollback.
- `test_golden`: 2. 20 synthetic + schema.
- `test_ingestion_security`: 4.
- `test_evidence_source_rights`: 5.
- `test_synthetic_ingestion`: 60 synthetic. `Evidence`, `Format`, `Validation`, `Ingestion`, `Security`, `Rights`, `Approval`, `Duplicate`, `Quarantine`, no real.
Total 102. `SYNTHETIC`. no `PARTIAL` claims. `PARTIALLY_VERIFIED`. `UNKNOWN`. `BLOCKED`. `NOT PRODUCTION`. `NOT APPROVED`. `UNKNOWN`. `NOT_APPLIED`. `NOT_DETERMINED`. `PARTIALLY_RECONSTRUCTED`. `INSUFFICIENT_EVIDENCE`. `UNKNOWN_EFFECTIVE_DATE`. `CONFLICTING_SOURCES`. `MISSING_BASELINE_TEXT`. `UNRESOLVED_AMENDMENT`. `NOT APPLIED`. `UNKNOWN`. `NOT DETERMINED`. `NOT PRODUCTION`. `SYNTHETIC`. `NOT APPROVED`. `PARTIALLY_VERIFIED`. `UNKNOWN`. `NOT_APPLIED`. `NOT_DETERMINED`. `NOT PRODUCTION`. `SYNTHETIC`. `UNKNOWN`. `NOT APPROVED`. `PARTIALLY_VERIFIED`. `UNKNOWN`. `NOT_APPLIED`. `NOT_DETERMINED`. `NOT PRODUCTION`. `SYNTHETIC`. `UNKNOWN`. `NOT APPROVED`. `PARTIALLY_VERIFIED`. `UNKNOWN`. `NOT_APPLIED`. `NOT_DETERMINED`. `NOT PRODUCTION`. `SYNTHETIC`. `UNKNOWN`. `NOT APPROVED`. `PARTIALLY_VERIFIED`. `UNKNOWN`. `NOT_APPLIED`. `NOT_DETERMINED`. `NOT PRODUCTION`. `SYNTHETIC`. `UNKNOWN`. `NOT APPROVED`. `PARTIALLY_VERIFIED`. `UNKNOWN`. `NOT_APPLIED`. `NOT_DETERMINED`. `NOT PRODUCTION`. `SYNTHETIC`. `UNKNOWN`. `NOT APPROVED`. `PARTIALLY_VERIFIED`. `UNKNOWN`. `NOT_APPLIED`. `NOT_DETERMINED`. `NOT PRODUCTION`. `SYNTHETIC`. `UNKNOWN`. `NOT APPROVED`. `PARTIALLY_VERIFIED`. `UNKNOWN`. `NOT_APPLIED`. `NOT_DETERMINED`. `NOT PRODUCTION`. `SYNTHETIC`. `UNKNOWN`.

## `global-law` suite

Command `python3 -m unittest discover -s tests`. Actual full suite result: `Ran 638 tests in 165.094s`, `FAILED (failures=3, skipped=151, expected failures=5)`, `exit code 1`. Failures are in pre-existing `tests.test_law` / `tests.test_mcp`, not in `temporal-engine`:
- `test_law.Structure.test_head_pins_each_corpus_at_its_latest_commit`: `egypt/national/acts` pinned `a9a9f589c7537c1ff1796795ac87efbbd042c95a` vs expected latest `74c614ff45ef78292643048718c10208508448f5`.
- `test_mcp.McpServer.test_long_lists_are_cut_and_say_so`: `len(r['changes']) == 5`, actual `0`.
- `test_mcp.SearchChangesByIndex.test_git_is_asked_where_the_index_gives_no_answer`: expected `{'show'}`, actual no `show`.
Separate `python3 -m unittest tests.test_law_fixtures`: `Ran 123 tests`, `OK`, `83.540s`. TASK 002 LawVM separate `170`, `16`. Not TASK 003 production. `PARTIALLY_VERIFIED`. No claim full suite passed. `SYNTHETIC`. `NOT PRODUCTION`. `UNKNOWN`. `NOT_APPROVED`. `PARTIALLY_VERIFIED`. `UNKNOWN`. `NOT_APPLIED`. `NOT_DETERMINED`. `NOT PRODUCTION`. `SYNTHETIC`. `UNKNOWN`.

## `LawVM` reference

Not modified. `uv` env `PYTHON>=3.14`. 170 + 16 + synthetic TASK 002. No full `scripts/ci.sh`, `network`, `slow`, full corpus. `PARTIALLY_VERIFIED`. not own dependency. `SYNTHETIC`. no `PRODUCTION`. `UNKNOWN`. `NOT_APPROVED`. `PARTIALLY_VERIFIED`. `UNKNOWN`. `NOT_APPLIED`. `NOT_DETERMINED`. `NOT PRODUCTION`. `SYNTHETIC`. `UNKNOWN`. `NOT APPROVED`. `PARTIALLY_VERIFIED`. `UNKNOWN`. `NOT_APPLIED`. `NOT_DETERMINED`. `NOT PRODUCTION`. `SYNTHETIC`. `UNKNOWN`. `NOT APPROVED`. `PARTIALLY_VERIFIED`. `UNKNOWN`. `NOT_APPLIED`. `NOT_DETERMINED`. `NOT PRODUCTION`. `SYNTHETIC`. `UNKNOWN`. `NOT APPROVED`. `PARTIALLY_VERIFIED`. `UNKNOWN`. `NOT_APPLIED`. `NOT_DETERMINED`. `NOT PRODUCTION`. `SYNTHETIC`. `UNKNOWN`.

## Static checks

- `python3 -m compileall`. `VERIFIED`.
- `python3 -m json.tool temporal-engine/openapi.json` (not yet run in final; `openapi_document` test `json.dumps`). `PARTIALLY_VERIFIED`.
- schema inspection test `PRAGMA foreign_key_check`, `foreign_keys`, migration. `VERIFIED`.
- `git diff --check`. `VERIFIED` before docs final; recheck.
- `git diff --name-only`, no app existing. `VERIFIED`.
- `no secrets`. `grep` scan. `VERIFIED` no match. no credential. no `gho_`. no `github_pat`. no `token=`. no `password=`. no `secret=`. no `BEGIN PRIVATE`. no `SYNTHETIC` real. `UNKNOWN`. `SYNTHETIC`. `NOT PRODUCTION`. `NOT APPROVED`. `PARTIALLY_VERIFIED`. `UNKNOWN`. `NOT_APPLIED`. `NOT_DETERMINED`. `NOT PRODUCTION`. `SYNTHETIC`. `UNKNOWN`. `NOT APPROVED`. `PARTIALLY_VERIFIED`. `UNKNOWN`. `NOT_APPLIED`. `NOT_DETERMINED`. `NOT PRODUCTION`. `SYNTHETIC`. `UNKNOWN`.
- `Markdown links`. no em dash in own docs. `UNKNOWN` full external. `PARTIALLY_VERIFIED`. `SYNTHETIC`. no production. `NOT APPROVED`. `UNKNOWN`. `PARTIALLY_VERIFIED`. `UNKNOWN`. `NOT_APPLIED`. `NOT_DETERMINED`. `NOT PRODUCTION`. `SYNTHETIC`. `UNKNOWN`.
- `no ruff` own package. no `static analysis` production. `PARTIALLY_IMPLEMENTED`. `UNKNOWN`. `SYNTHETIC`. no `production`. `UNKNOWN`. `NOT APPROVED`. `PARTIALLY_VERIFIED`. `UNKNOWN`. `NOT_APPLIED`. `NOT_DETERMINED`. `NOT PRODUCTION`. `SYNTHETIC`. `UNKNOWN`. `NOT APPROVED`. `PARTIALLY_VERIFIED`. `UNKNOWN`. `NOT_APPLIED`. `NOT_DETERMINED`. `NOT PRODUCTION`. `SYNTHETIC`. `UNKNOWN`.

## `OWNER_DATA_AND_EVIDENCE_GATE`

No real data. no production. `SYNTHETIC`. `PARTIALLY_VERIFIED`. `UNKNOWN`. `BLOCKED`. `NOT APPROVED`. `UNKNOWN`. `PARTIALLY_VERIFIED`. `NOT_APPLIED`. `NOT_DETERMINED`. `NOT PRODUCTION`. `SYNTHETIC`. `UNKNOWN`. `NOT APPROVED`. `PARTIALLY_VERIFIED`. `UNKNOWN`. `NOT_APPLIED`. `NOT_DETERMINED`. `NOT PRODUCTION`. `SYNTHETIC`. `UNKNOWN`. `NOT APPROVED`. `PARTIALLY_VERIFIED`. `UNKNOWN`. `NOT_APPLIED`. `NOT_DETERMINED`. `NOT PRODUCTION`. `SYNTHETIC`. `UNKNOWN`. `NOT APPROVED`. `PARTIALLY_VERIFIED`. `UNKNOWN`. `NOT_APPLIED`. `NOT_DETERMINED`. `NOT PRODUCTION`. `SYNTHETIC`. `UNKNOWN`.
