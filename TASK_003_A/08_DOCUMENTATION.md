# 08 — Documentation

Phase 08 of TASK 003-A. Documentation was updated to match the behavior
verified in Phases 03–07. No code changes.

## What changed

`temporal-engine/README.md` (11 lines → full reference) now states, matching
implemented and tested behavior:

- **Synthetic only; standalone; no production DB; stdlib-only
  (`dependencies = []`); no network; Python ≥ 3.12**; `SYNTHETIC_NOT_REAL_EGYPTIAN_LAW`;
  points to `TASK_003/`, `TASK_003_A/`, `openapi.json`, `migrations/`.
- **Authorization — default deny** (OD-SEC-001): explicit `AuthContext` +
  injected `AuthorizationExtension`; no authorizer / missing context /
  unknown action / unapproved actor-target all deny; base class denies;
  `AllowAllAuthorizationExtension` TEST-ONLY and never implicit;
  `health` authorized; published `openapi.json` equals `openapi_document()`;
  `Approval` gating for privileged actions.
- **Audit**: every allow + deny `AuthorizationDecision` emitted to callback
  before `PermissionError`; `storage_audit_recorder` persists immutable
  `AuditRecord`s to append-only `audit_records`.
- **Date precision (OD-TIME-006)**: `LegalDate` fields; `DatePrecision`
  `DAY/MONTH/YEAR/UNKNOWN`; `DateKnowledge` incl. `CONFLICTING`/`CONDITIONAL`;
  no fabricated dates; `CONFLICTING`/`CONDITIONAL` not treated as known;
  indeterminate ordering; verbatim persistence + reload; legacy-row
  conservative reconstruction.
- **Authorized reviewer conflict model (OD-LEGAL)**: never auto-resolve;
  `resolve_conflict_as_authorized_reviewer`; `Approval`
  (`resolve_conflict`, scope, actor==reviewer); complete `ConflictResolution`
  field list incl. `reviewer_role`, `approval_id`, `previous_status`;
  `ConflictStatus.RESOLVED_BY_AUTHORIZED_REVIEWER`; no re-resolution;
  `UncertaintyStatus.CONFLICTING_SOURCES` downstream.
- **Retention (OD-RET)**: not unconditional permanent; `DEFAULT_VARIANT_KIND =
  "RETAIN_INDEFINITE"`; no `"permanent"`; `RetentionClass`/`RetentionMode`/
  `RetentionAction`; `RetentionPolicy.action_for` decides only, never deletes;
  `UNSPECIFIED`+missing+invalid retain conservatively (cannot authorize
  deletion); legal hold wins; `DEFAULT_RETENTION_POLICY`=
  `default-no-automatic-deletion` (originals always retained + evidence+audit
  + DERIVED/CORRECTION conservative + not owner-approved indefinite for every
  class + durations owner/legal OD-RET-002);
  append-only triggers; no production migration, no data deletion.
- **Authenticity**: SHA-256 ≠ authenticity (OD-AUTH-004); `OFFICIAL_PRIMARY`
  evidence-backed (OD-AUTH-001); `RIGHTS_UNKNOWN`; no scraping/paywall
  bypass/unsafe deserialization/execution.
- **Persistence (OD-DB)**: `Storage` protocol; SQLite reference only;
  append-only; no PostgreSQL/hosting.
- **Testing**: exact engine-suite / full-suite / `compileall` commands; list
  of phase test files; no network/secrets.

## Cross-checks

- Every claim in the README maps to a regression test added in Phases 03–07
  (auth `test_api_authorization.py`, precision `test_date_precision_roundtrip.py`,
  reviewer/retention `test_owner_decisions.py`, security `test_security_phase06.py`,
  bounds `test_performance_bounds.py`, contract `test_query_api.py`) or to
  existing engine tests.
- Nothing claims real Egyptian legal correctness, legal opinion, production
  readiness, or production performance.

## Verification

- Engine suite: `Ran 276 tests / OK`.
- Full suite: `Ran 638 tests / OK (skipped=159, expected failures=2)`.
- `compileall` rc=0.

Action label: `IMPLEMENTED`. Synthetic only.
