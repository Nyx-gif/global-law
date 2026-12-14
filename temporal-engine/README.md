# Temporal Legal Intelligence Engine

Standalone independent Python package. **Synthetic only**: no real legal data,
no production database, no external dependencies, no network, no integration
with other projects. Synthetic fixtures are labeled
`SYNTHETIC_NOT_REAL_EGYPTIAN_LAW`. Python ≥ 3.12, standard library only
(`dependencies = []`). See `../TASK_003/` and `../TASK_003_A/` for phase
documentation, and `openapi.json` for the versioned API contract.

## What it does

Bitemporal (legal-valid-time × system-transaction-time), append-only
reconstruction of legal provisions from synthetic amendment operations
(`amendments.py` `replay_amendments`), deterministic ordering, conflict
detection, temporal querying (`query.py`), evidence/provenance tracking
(`evidence.py`), citation resolution (`citations.py`), secure intake
(`ingestion.py` + `security.py`), and a persistence abstraction
(`storage.py`).

Within one `replay_amendments` call, an explicit `recorded_at`/`transaction_time`
also enters the unified known-at ceiling (`min` with `as_of_transaction` when
both are present), in addition to stamping reconstructed versions; every
known-at question in the call -- base-version visibility included -- is judged
at that same ceiling (`None` = no ceiling).

## Authorization — default deny

There is no implicit access. Every `ApiService` operation requires **both**
an explicit `AuthContext` **and** an injected `AuthorizationExtension`
authorizer that approves `(actor, action, target_id)`.

- No authorizer → deny. Missing context → deny. Unknown action → deny.
  Unapproved actor/action/target → deny (`PermissionError`).
- The base `AuthorizationExtension` denies everything; production policy is
  an owner decision (OD-SEC-001).
- `AllowAllAuthorizationExtension` exists **only for tests** and is never
  injected implicitly.
- **Every decision, allow and deny, is emitted** as
  `AuthorizationDecision(action, target_id, actor, allowed, reason, context)`
  to the `audit` callback *before* any `PermissionError` is raised.
- `storage_audit_recorder(storage.append_audit)` persists every decision to
  the append-only `audit_records` table as one immutable `AuditRecord`.
- `health(context)` is authorized like every other operation; `/v1/health`
  documents 401/403. The published `openapi.json` equals
  `api.openapi_document()` (asserted by test).
- `security.Approval` gates explicit privileged actions (e.g.
  conflict resolution); no automatic approval.

## Date precision (OD-TIME-006)

`LegalDate` = `(value, precision, knowledge, uncertainty, original_text)`.
`precision` ∈ `DAY | MONTH | YEAR | UNKNOWN`; `knowledge` ∈
`KNOWN | UNKNOWN | NOT_APPLICABLE | BEFORE_RECORD | CONFLICTING |
CONDITIONAL`. **Nothing fabricates a concrete date** (no fake Jan-1, no
unknown→epoch); a missing value stays `None`. `CONFLICTING`/`CONDITIONAL`
are never treated as fully known; `compare_legal_dates` returns `None`
(indeterminate) rather than ordering unknowns; uncertainty and original text
are preserved. **Precision, knowledge, uncertainty and original text are
persisted and reload verbatim** across `provision_versions` and
`amendment_operations` (incl. `new_effective_date`); legacy rows without
precision columns reconstruct conservatively.

## Conflicts — authorized reviewer model (OD-LEGAL)

Conflicts are **never** silently resolved. `detect_conflicts` and
`replay_amendments` only ever emit `POSSIBLE_CONFLICT` / `CONFLICTING_SOURCES`
/ `UNRESOLVED`. The only supported resolution path is
`amendments.resolve_conflict_as_authorized_reviewer(...)`, which requires an
explicit `Approval` (`action="resolve_conflict"`, target = conflict id,
scope matching reviewer authority, approval actor == reviewer) and produces a
complete `ConflictResolution`: `resolution_id`, `conflict_id`,
`reviewer_id`, `reviewer_authority`, `reviewer_role`, `resolved_at` (UTC),
`rationale`, `evidence_refs`, `source_versions`, `previous_status` (must be
unresolved), `approval_id`. Result status:
`ConflictStatus.RESOLVED_BY_AUTHORIZED_REVIEWER`. No arbitrary user can
resolve; already-resolved conflicts cannot be re-resolved. The engine emits
`UncertaintyStatus.CONFLICTING_SOURCES` downstream; it never claims
`EXACT` on conflicted records.

## Retention (OD-RET)

Retention is an explicit policy, **not** unconditional permanent retention.

- `DEFAULT_VARIANT_KIND = "RETAIN_INDEFINITE"`; `ProvisionVersion.variant_kind`
  and the `provision_versions` schema default match; no `"permanent"` literal;
  **this label is not a retention-policy grant** (retention is governed by
  `RetentionPolicy`; nothing is auto-deleted).
- `RetentionPolicy` + `RetentionRule` per `RetentionClass`
  (`ORIGINAL | DERIVED | EVIDENCE | AUDIT | CORRECTION`); modes
  `UNSPECIFIED | RETAIN_INDEFINITE | RETAIN_UNTIL | LEGAL_HOLD`.
- `RetentionPolicy.action_for(...)` **decides only**, returns
  `RETAIN` or `ELIGIBLE_FOR_AUTHORIZED_DELETION`; it never deletes.
  **Only** an explicit `RETAIN_UNTIL` rule whose date has passed can yield
  `ELIGIBLE_FOR_AUTHORIZED_DELETION`, which is not an executed deletion.
  Legal hold always wins; `UNSPECIFIED`, missing, or invalid rules retain
  conservatively and can never authorize deletion; no unapproved automatic
  deletion.
- `DEFAULT_RETENTION_POLICY` = `default-no-automatic-deletion`, **not** a
  legally-approved retention schedule and **not** unconditional permanent
  retention for every class: originals always retained, no history rewrite
  (recorded OD-RET-001); `EVIDENCE` and `AUDIT` are retained and never
  silently destroyed; `DERIVED`/`CORRECTION` have no rule (conservative
  retention); **retention durations are an owner/legal decision made later
  (OD-RET-002)**; any class can be made explicit by an authorized policy.
  Nothing is deleted by this policy.
- Original source, provenance, evidence and append-only audit trail are
  preserved; storage triggers forbid `UPDATE`/`DELETE` on append-only tables.
- Actual deletion, legal hold administration and backup/archive policy are
  owner workflows (OD-RET); **no production migration, no data deletion**.

## Authenticity and integrity

SHA-256 (`document_hash`) verifies **integrity**, not **authenticity**
(OD-AUTH-004): `EvidenceRecord` rejects treating a checksum as proof.
`SourceType.OFFICIAL_PRIMARY` requires evidence-backed classification;
`RightsStatus` defaults to `RIGHTS_UNKNOWN`; no scraping, no paywall
bypass, no unsafe deserialization, no execution of document content.

## Persistence (OD-DB)

`Storage` protocol; `SQLiteStorage` is a **local reference store**, not a
production database. No PostgreSQL, no production hosting, no production
migration. Append-only + FK + transactional inserts; `migrations/001_initial.sql`
+ `migrations/001_initial.rollback.sql`. Synthetic-only.

## Local verification

```sh
# engine suite (from temporal-engine/)
PYTHONPATH=src python3 -m unittest discover -s tests

# full repository suite (from repository root)
PYTHONPATH=temporal-engine/src python3 -m unittest discover -s tests

# byte-compile
python3 -m compileall -q temporal-engine/src temporal-engine/tests
```

No network or secrets required. `tests/test_api_authorization.py`,
`tests/test_date_precision_roundtrip.py`, `tests/test_owner_decisions.py`,
`tests/test_security_phase06.py`, `tests/test_performance_bounds.py`,
`tests/test_query_api.py` cover authorization, precision, reviewer/retention,
security and contract behavior.
