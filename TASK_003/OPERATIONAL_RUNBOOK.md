# Operational runbook

Kind: descriptive. Audience: operators, owner, reviewers. Purpose: how to verify, run, back up, and recover the standalone synthetic `temporal-engine`. Non-goals: no production deployment, no SLA, no monitoring stack, no real data, no merge, no release.

## Scope

- `PROJECT_STAGE=OWNER_DATA_AND_EVIDENCE_GATE`. `SYNTHETIC`. no `PRODUCTION`.
- The engine is an in-process Python package: no HTTP transport ships, no daemon, no external dependency. `API_CONTRACT.md`, `REUSE_AND_BUILD_DECISIONS.md`.
- Every step below runs offline from the repository root. No network, no secrets.

## 1 Verify a build

| Step | Command | Expected evidence |
|---|---|---|
| Full repository suite | `python3 -m unittest discover -s tests` | `Ran 638 tests in 154.915s`, `OK (skipped=159, expected failures=2)`, exit 0 (`TEST_AND_QUALITY_REPORT.md`) |
| Engine suite | `PYTHONPATH=temporal-engine/src python3 -m unittest discover -s temporal-engine/tests` | `Ran 102 tests`, `OK` |
| Fixture suite | `python3 -m unittest tests.test_law_fixtures` | `123 OK` (`TASK_003_FINAL_REPORT.md`) |
| Byte-compile | `python3 -m compileall -q temporal-engine/src` | exit 0 |

Reading the results:

- Full-suite skips are corpus-availability skips; the command that removes one is named in the skip text (`python3 tools/countries.py add <country>`). Skips are not failures.
- The two `expected failures` are `@out_of_date`-marked tests with a reason string in the decorator. Do not delete the markers. `TEST_AND_QUALITY_REPORT.md`.
- A green full suite in this clone requires no corpora checked out (the CI state, `submodules: false`).

## 2 Run the API surface

- Start: construct `ApiService` in process; no server binary ships. `temporal-engine/src/temporal_engine/api.py`.
- Health check: `GET /v1/health` (in `temporal-engine/openapi.json`) returns `{"status": "ok", "version": ..., "production_ready": false}`. `api.py` `health()`.
- Consumer contract, endpoints, error and pagination rules: `TASK_003/API_CONTRACT.md`.
- Consumers never touch the database directly; the service boundary is the only seam. `IMPLEMENTATION_DEPENDENCY_GRAPH.md`.

## 3 Storage, backup, recovery

- Storage: append-only SQLite. Schema `temporal-engine/migrations/001_initial.sql`; rollback `001_initial.rollback.sql`.
- Backup: stop writes, copy the database file together with `migrations/`, record a sha256 of the copy. (For real data this procedure must be re-approved by the owner; `DEFER_TO_OWNER`.)
- Recovery: restore the copied file; to undo a migration run `001_initial.rollback.sql`. Verified by `tests/test_storage.py::test_reversible_migration_rollback_on_isolated_db`.
- Append-only guarantees: `test_append_only_versions_and_roundtrip`, `test_audit_append_only`. These are application-level guarantees only: the host file system can still alter the file. Tamper-resistance is **not** claimed.

## 4 Ingestion incidents: quarantine, never deletion

- Every ingest is rights-gated and goes through preview + dry-run before any write. `INGESTION_FRAMEWORK.md`; `check_rights`, `Approval` in `security.py`.
- Evidence: `test_format_detection_original_preservation_dry_run_and_rights_gate`, `test_unknown_rights_blocked`, `test_reuse_prohibited_cannot_be_overridden`.
- Failed or suspicious files land in quarantine with a report; originals are never mutated. `test_safe_extraction_and_normalization_do_not_mutate_original`, `test_original_preservation_hash_and_integrity`.
- Injection-looking content is stored as data, never executed. `test_prompt_injection_is_data_not_instruction`.
- Checksums prove integrity, not authenticity. `test_checksum_not_authenticity`.

## 5 Known-issue triage

| Symptom | First check | Do not |
|---|---|---|
| Query refuses or returns uncertainty | by design: unknown date, conflicting sources, missing baseline produce a correct refusal. `AMENDMENT_REPLAY_SPEC.md` | do not invent dates or text |
| Full-suite skip count changed | corpus checkout state (`python3 tools/countries.py add <country>`, `git submodule update --init`) | do not weaken or delete tests |
| An `@out_of_date` expected failure appears | the reason string in the decorator | do not remove the marker to go green |
| Any request to import real data | stop; owner gate `OWNER_DATA_REQUIREMENTS.md`, `OWNER_DECISIONS_BATCH.md` | do not substitute synthetic data for real data |
| Secret-looking string in output | `redact_secrets` path; report it | do not commit credentials |

## 6 Owner-only operations (out of scope for this runbook)

Production deployment, authentication/authorization rollout, tenant isolation, ops logging and monitoring, performance/scale benchmarks, releases and merges: `DEFER_TO_OWNER` / `BLOCKED_BY_SECURITY_OR_AUTHORIZATION`. See `SECURITY_ASSESSMENT.md`, `EXISTING_CAPABILITIES_MATRIX.md`, `OWNER_DECISIONS_BATCH.md`.

## Evidence status

Commands in section 1 were executed; actual outputs recorded in `TEST_AND_QUALITY_REPORT.md`. `VERIFIED`. `SYNTHETIC`. `NOT PRODUCTION`. no `SLA`.
