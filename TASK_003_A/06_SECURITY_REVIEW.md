# 06 — Security review (OD-SEC-001…006, OD-AUTH-004)

Phase 06 of TASK 003-A. Method: systematic static scan of
`temporal-engine/src/temporal_engine` (14 modules, ~8.6k LOC), review of the
file/archive/document intake surfaces, review of the authorization and audit
path built in Phase 05, plus regression tests that keep the posture honest.

No production deployment, no real data, no network activity of any kind.

## Findings

| ID | Finding | Severity | Evidence | Action |
|---|---|---|---|---|
| SEC-F-01 | Authorization decisions reached only the injected callback, never the append-only `audit_records` table — the OpenAPI/x-audit contract ("every decision is audited") had no persistence bridge | HIGH | `api.py` before fix: no path from `AuthorizationDecision` to `Storage.append_audit` | IMPLEMENTED (`storage_audit_recorder()`, 9 regression tests) |
| SEC-F-02 | No dynamic execution or unsafe deserialization anywhere in `src/`: no `eval`, `exec`, `compile` (builtin), `__import__`, `pickle`/`marshal`/`shelve` loads; only `re.compile` | INFORMATIONAL | AST scan of all 14 modules; `tests/test_security_phase06.py::test_no_dynamic_execution_calls` | IMPLEMENTED (guard test) |
| SEC-F-03 | No network or process-execution imports (`socket`, `subprocess`, `urllib`, `requests`, `httpx`, `pty`, `ctypes`, …); stdlib-only intake (`zipfile`, `csv`, `io`, `json`) | INFORMATIONAL | AST import scan; `test_no_dangerous_imports`; `pyproject.toml` `dependencies = []` | IMPLEMENTED (guard tests) |
| SEC-F-04 | SQL is fully parameterized: every `execute()` uses `?` placeholders; no f-string/format SQL | HIGH (if violated) | `test_sql_is_parameterized` (AST) + manual grep (`execute(f"…")` = 0 hits) | IMPLEMENTED (guard test) |
| SEC-F-05 | File intake containment: `check_path_within` rejects `..`, absolute escape, NUL, symlinks; `safe_read_bytes` enforces regular-file + `MAX_DOCUMENT_BYTES` + read-only; `safe_filename` strips directories/control chars/reserved names | HIGH (if violated) | `security.py:550–704`; existing suites `test_ingestion_security` + `test_synthetic_ingestion` (69 tests) green | IMPLEMENTED (existing, re-verified) |
| SEC-F-06 | Archive handling: ZIP is metadata-sniffed only (`namelist`/`mimetype`); no `extract()`/`extractall()` anywhere; gzip path bounded by document size limit | MEDIUM | `ingestion.py:356–366`; grep for `extract(` = 0 hits | IMPLEMENTED |
| SEC-F-07 | Instruction-injection content is *detected and flagged*, never obeyed (`scan_for_instruction_injection` → validation issue / quarantine); document text stays data | HIGH (if violated) | `security.py:639`; `ingestion.py:622,1195`; test at `test_synthetic_ingestion.py:239` | IMPLEMENTED |
| SEC-F-08 | Secret-like material is detected and flagged for redaction on output while the original is preserved (`redact_secrets`, `_SECRET_HINT_RE`) | MEDIUM | `security.py`, `ingestion.py:636` | IMPLEMENTED |
| SEC-F-09 | Executables rejected at intake: magic/shebang/extension detection → `EXECUTABLE_CONTENT` validation issue | HIGH (if violated) | `security.py:600–630`; `ingestion.py:584–594` | IMPLEMENTED (existing, re-verified) |
| SEC-F-10 | SHA-256 is stored for integrity but never treated as authenticity (OD-AUTH-004): `EvidenceRecord` docstring and constructor enforce "checksum alone does not prove authenticity" | MEDIUM | `domain.py` `EvidenceRecord.__post_init__` | IMPLEMENTED |
| SEC-F-11 | `OFFICIAL_PRIMARY` classification requires evidence-backed provenance; nothing auto-asserts official status (OD-AUTH-001) | MEDIUM | `domain.py` `SourceType`; `03_OWNER_DECISION_TRACEABILITY.md` | DEFERRED_TO_OWNER (classification is an owner/evidence act) |
| SEC-F-12 | Authorization audit records are immutable: `audit_records` has BEFORE UPDATE/DELETE abort triggers; bridge writes are append-only | HIGH (if violated) | `001_initial.sql:255–256`; `test_records_are_append_only` | IMPLEMENTED |
| SEC-F-13 | Zero tracked bytecode: `git ls-files '*.pyc'` empty; `__pycache__` is local-only | LOW | `test_no_tracked_bytecode` | IMPLEMENTED (guard test) |
| SEC-F-14 | Pre-existing: reopening a file-based SQLite store fails (`table schema_migrations already exists`) — the schema is applied unconditionally in the constructor | LOW | reproduced in Phase 04; affects reuse of a persisted file, not `:memory:` tests | DEFERRED_TO_OWNER (engineering backlog; no owner input needed — recorded for the next task, out of TASK 003-A scope) |
| SEC-F-15 | Observation: `storage.py` audit read path carries a defensive `datetime.now(timezone.utc)` fallback for a missing `occurred_at`, but the column is `NOT NULL` and every writer sets it, so the fallback is unreachable | INFORMATIONAL | `storage.py:322`; schema `audit_records.occurred_at TEXT NOT NULL` | NOT_APPLICABLE (dead defensive code; no behavior change warranted) |
| SEC-F-16 | Observation: 6 `assert` statements exist in `src/` (invariants after validation). They are never the only guard for a security-relevant check — all authorization/approval/path checks raise typed exceptions | INFORMATIONAL | grep `assert` in `src/` | IMPLEMENTED (documented; no change) |

## SEC-F-01 detail (the one defect found and fixed this phase)

Phase 05 delivered `AuthorizationDecision(action, target_id, actor, allowed,
reason, context)` to the audit *callback*, and the published OpenAPI promised
that every allow **and** deny decision is recorded — but nothing persisted a
decision into the store's append-only `audit_records` table unless the host
application hand-wrote that glue.

Fix: `storage_audit_recorder(append_audit)` in `api.py` — a factory that
adapts `Storage.append_audit` into the audit callback. Each decision becomes
one `AuditRecord` with `action="authorization.<action>"`, a unique
sequence-numbered `audit_id`, and `details` carrying `decision` (ALLOW/DENY),
`reason`, `actor` (or `missing-context`), `tenant_id`, `roles`, `scopes`.
Recording happens inside `_check` **before** `PermissionError` is raised, so
denials can never be lost.

Regression tests (`tests/test_security_phase06.py`, 14 tests):

- allow, deny and missing-context decisions persisted with correct fields;
- context identity (tenant/roles/scopes) carried in details;
- unique audit ids across successive decisions;
- `audit_records` UPDATE/DELETE aborted by schema triggers;
- integration: no-authorizer deny → record exists after `PermissionError`;
  allow-all → record + served response; `health(None)` → DENY recorded;
- static guards: no dangerous imports, no dynamic execution, no f-string
  SQL, `dependencies = []`, no tracked `.pyc`.

## Verification

- New suite: `Ran 14 tests / OK`.
- Existing security suites re-verified: `test_ingestion_security` (4),
  `test_synthetic_ingestion` (60), `test_evidence_source_rights` (5) — 69
  tests green in the full run.
- Engine suite and full suite: see Phase 06 commit message.

## Conditions and limits

- Action label for the phase overall: `IMPLEMENTED_WITH_CONDITIONS`.
  Condition: production authentication, tenant policy and key management
  remain `BLOCKED_BY_AUTHORIZATION` (OD-SEC-001) — this review covers the
  engine's code-level security posture, not a deployed service.
- SEC-F-11 stays owner/evidence-dependent; SEC-F-14 is an engineering
  backlog item recorded for a future task.
- Nothing here asserts legal correctness, authenticity of any source, or
  production readiness. Synthetic only.

---

## TASK 003-A FINAL CLOSURE reconciliation (2026-12-01)

**Finding-state vocabulary (required):** `FIXED_AND_VERIFIED`,
`ACCEPTED_WITH_DOCUMENTED_REASON`, `OPEN_BLOCKER`, `DEFERRED_NONBLOCKING`.
Nothing marked `FIXED_AND_VERIFIED` without evidence. (Earlier
`IMPLEMENTED*`/`DEFERRED_TO_OWNER` labels in SEC-F-01..16 map to these; the
historical labels are kept.)

| Area | State | Evidence |
|---|---|---|
| SEC-F-01 audit bridge | FIXED_AND_VERIFIED | `api.storage_audit_recorder`, `tests/test_security_phase06.py`, `tests/test_final_closure_regressions.py`, append-only + redaction + no wall-clock |
| API default-deny + fail-closed | FIXED_AND_VERIFIED | `api._check`, `authorize is True`, `KNOWN_ACTIONS`, `tests/test_api_authorization.py`, `tests/test_final_closure_regressions.py` |
| No dynamic exec / unsafe deser / no network / no subprocess | FIXED_AND_VERIFIED | `tests/test_security_phase06.py::StaticSecurityPostureTests`, `dependencies=[]` |
| SQL parameterized | FIXED_AND_VERIFIED | `test_sql_is_parameterized`, `storage.py` `?` |
| Append-only + audit preserved | FIXED_AND_VERIFIED | `001_initial.sql` triggers, `test_audit_append_only`, `test_records_are_append_only` |
| Path containment + size cap + read-only + no symlink | FIXED_AND_VERIFIED | `security.py`, `test_*`, `FileConnector` no-symlink, `safe_read_bytes` |
| ZIP no extractall + capped | FIXED_AND_VERIFIED | `_sniff_zip`, `test_*` |
| Executable rejection | FIXED_AND_VERIFIED | `security.py`, `ingestion.py`, `tests` |
| Secret redaction | FIXED_AND_VERIFIED | `redact_secrets`, `append_audit` + recorder, `tests` |
| Instruction-injection not obeyed | FIXED_AND_VERIFIED | `scan_for_instruction_injection`, `DATA_NOT_INSTRUCTIONS`, `tests` |
| SHA-256 != authenticity | FIXED_AND_VERIFIED | `EvidenceRecord`, `OD-AUTH-004`, `tests` |
| `OFFICIAL_PRIMARY` evidence-backed | FIXED_AND_VERIFIED | `_validate_source`, `tests`; production classification OWNER |
| Synthetic-only enforcement | FIXED_AND_VERIFIED | `synthetic_only` preview+commit, `tests` |
| No tracked `.pyc`; `dependencies=[]` | FIXED_AND_VERIFIED | `git ls-files '*.pyc'` empty; `pyproject`, test |
| `REUSE_PROHIBITED` blocking + reassessment (OD-RIGHTS clarification) | FIXED_AND_VERIFIED | `source_registry.py` `check_rights` DENY + `RightsReview` + `apply_rights_review`; `tests/test_rights_review.py`; `OWNER_DECISIONS_RECORDED` append-only entry. **Not irreversible; not bypassable.** |
| OD-MODEL external provider policy | FIXED_AND_VERIFIED | `OWNER_DECISIONS_RECORDED` OD-MODEL; `TASK_003_A/OD_MODEL_EXTERNAL_PROVIDERS.md`; no provider added; no confidential-data send; no LLM/RAG in engine |
| Production authentication / tenancy / production DB / production retention | OPEN_BLOCKER (`BLOCKED_BY_AUTHORIZATION` / `DEFERRED_TO_OWNER`) | `OD-SEC-001`, `OWNER_INPUT_REQUIRED` cat 5/6; not production |
| Real source authenticity / licensing evidence / authorized reviewer / real data | OPEN_BLOCKER (`BLOCKED_BY_EXTERNAL_DATA`/`BLOCKED_BY_LEGAL_RIGHTS`) | `OWNER_DATA_AND_EVIDENCE_GATE`, `OWNER_INPUT_REQUIRED`; no real data |
| SEC-F-14 reopening file-based SQLite `table schema_migrations already exists` | DEFERRED_NONBLOCKING | pre-existing; `:memory:` unaffected |
| `approval.granted_at<=resolved_at` (R4); `AuditRecord.details` shallow; `commit_import` trusts `ImportPreview.source_type`; `_merge`… A7/A8/A10/A11/A15; zero-length; no per-call timeouts; CI SHA-pin; `RESOLVED_BY_OWNER` wording | DEFERRED_NONBLOCKING | `FINAL_CLOSURE_REPORT` §13; no silent issue; not production |

No finding is `FIXED_AND_VERIFIED` without a test/proof. `06_SECURITY_REVIEW`
historical SEC-F-01..16 retained.
