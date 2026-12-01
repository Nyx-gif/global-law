# Owner input required — consolidated (TASK 003-A)

**One file, 7 categories, no one-question-at-a-time.** Everything that
blocks merge-review readiness *beyond engineering* is here, each with:
**(a) why it is needed, (b) current evidence, (c) what is blocked, (d) what
continues without it.**

Context. The 12 owner-decision categories in
`TASK_003/OWNER_DECISIONS_BATCH.md` were **adopted on 2026-12-01**
(`TASK_003/OWNER_DECISIONS_RECORDED.md`, 73 codes) —
`PROJECT_STATUS=OWNER_DECISIONS_RECORDED_WAITING_FOR_DATA_RIGHTS_AND_REVIEW`.

**Engineering state (distinct facts, not a blocker):**
- **committed locally** on `work/temporal-engine-foundation`;
- **pushed to the owner's fork `origin/work/temporal-engine-foundation`**
  (nothing published to upstream `lexifina/global-law`; `main` unchanged;
  PR #1 untouched);
- **PR review state:** PR #2 (`Nyx-gif/global-law`) is **open**, base
  `main`, head `work/temporal-engine-foundation`; **not merged**, no
  auto-merge, not closed;
- **merge state:** **not merged** (no claim of merge-readiness for
  automatic merging; see `FINAL_CLOSURE_REPORT.md`);
- **production authorization state:** **none** — not production-ready, no
  real data, no production auth, no production DB, no legal authenticity;
- **external/owner blockers:** concrete data, rights evidence, authorized
  reviewer, production approvals remain below; `OWNER_DATA_AND_EVIDENCE_GATE`
  holds any real-data / production work. See `FINAL_CLOSURE_REPORT.md`
  for exact test evidence. Cross-references: OD codes
(`TASK_003/OWNER_DECISIONS_BATCH.md`), `TASK_003/OWNER_DATA_REQUIREMENTS.md`,
`TASK_003_A/03_OWNER_DECISION_TRACEABILITY.md`, phase docs `04_`–`08_`.

Labels: `BLOCKED_BY_EXTERNAL_DATA`, `BLOCKED_BY_LEGAL_RIGHTS`,
`BLOCKED_BY_AUTHORIZATION`, `DEFERRED_TO_OWNER`.

---

## Category 1 — Authorized legal data sources & coverage scope

**(a) Why.** The engine can reconstruct legal time only from *original,
authentic* Egyptian sources; currently nothing real is imported. Which
official sources are authoritative, and what coverage is required, is an
owner decision (OD-SRC-001, OD-DATA-001…005, OD-EG-001…007, OD-TIME-002).
**(b) Evidence.** `SourceType.OFFICIAL_PRIMARY`, `RightsStatus`, and
`UncertaintyStatus` exist; `01_REPOSITORY_AUDIT.md` found no real source in
scope; repo corpora are separate `lexifina`/`LawCodex`/`egypt-law` pinned
references with no production authorization; `SYNTHETIC_NOT_REAL_EGYPTIAN_LAW`
only. `TASK_003/OWNER_DATA_REQUIREMENTS.md` §1–8 lists every required
artifact; translation status `UNKNOWN/CONDITIONAL` (OD-DATA-006);
historical coverage bounds `UNKNOWN` (OD-TIME-002).
**(c) Blocked.** Real Egyptian data import, any `OFFICIAL_PRIMARY`
classification, historical coverage claims, production readiness.
`BLOCKED_BY_EXTERNAL_DATA`. *(Not a block on this branch's synthetic work.)*
**(d) Continues.** All synthetic engineering, tests, docs, phases, review;
`OWNER_DATA_AND_EVIDENCE_GATE` recorded; no scraping/paywall bypass.

## Category 2 — Source rights, reuse & redistribution evidence

**(a) Why.** No source may be reused, redistributed, derivative-used, or
commercially used without documented rights (OD-RIGHTS-001…008). Unknown
rights block real import, never silently pass.
**(b) Evidence.** `RightsStatus` defaults `RIGHTS_UNKNOWN`;
`REUSE_PROHIBITED`/`REUSE_ALLOWED_WITH_CONDITIONS` never auto-set;
`check_rights` + `Approval` (`OWNER_DATA_AND_EVIDENCE_GATE`);
`02_SCOPE_DEPENDENCY_AUDIT.md` — no real data imported; `pyproject`
`dependencies = []`; no `LawCodex` license file found; no `lexifina` reuse;
`SOURCE_RIGHTS_MODEL.md`. `TASK_003/OWNER_DATA_REQUIREMENTS.md` §3.
**(c) Blocked.** Any production reuse/redistribution/commercial use; any
source import; `OFFICIAL_PRIMARY`/`OFFICIAL_GAZETTE` weighting.
`BLOCKED_BY_LEGAL_RIGHTS`. **(d) Continues.** Synthetic-only engineering;
rights model and gate implemented; nothing reused without evidence.

## Category 3 — Source authenticity & original-version evidence

**(a) Why.** Integrity ≠ authenticity (OD-AUTH-001…007). `OFFICIAL_PRIMARY`
requires evidence-backed classification; SHA-256 verifies integrity only;
original vs normalized vs translation vs consolidated must not be silently
substituted; OCR/extraction accuracy `UNKNOWN`.
**(b) Evidence.** `EvidenceRecord.document_hash` + "checksum alone does not
prove authenticity" enforced in `domain.py`; `EvidenceVerificationStatus`,
`HumanReviewStatus`, `ValidationStatus`, `LegalAssertion` (integrity/
authenticity/interpretation/effect separated); `EvidenceRecord` requires `document_hash` and
rejects treating a checksum as authenticity (`ValueError: 'document_hash is
required; checksum alone does not prove authenticity'`); `EVIDENCE_AND_PROVENANCE_SPEC.md`;
`TASK_003_A/06_SECURITY_REVIEW.md` SEC-F-10/11. `TASK_003/OWNER_DATA_REQUIREMENTS.md` §4,7.
**(c) Blocked.** Treating any source as official/authentic; any
authenticity claim; verifying real documents. `BLOCKED_BY_EXTERNAL_DATA` +
`DEFERRED_TO_OWNER`. **(d) Continues.** Integrity hashing; explicit
unknowns; provenance tracking; synthetic fixtures.

## Category 4 — Authorized legal reviewer (conflict resolution)

**(a) Why.** Conflicts are never silently resolved; resolution requires an
**authorized human reviewer** with verified identity/authority/role and an
explicit approval (OD-LEGAL-001…006). No arbitrary user; no auto-resolution.
**(b) Evidence.** `ConflictStatus.RESOLVED_BY_AUTHORIZED_REVIEWER`;
`amendments.resolve_conflict_as_authorized_reviewer` requires
`security.Approval` (`action="resolve_conflict"`, scope match, actor ==
reviewer); `ConflictResolution` records `resolution_id`, `conflict_id`,
`reviewer_id`, `reviewer_authority`, `reviewer_role`, `resolved_at` (UTC),
`rationale`, `evidence_refs`, `source_versions`, `previous_status`,
`approval_id`; no re-resolution; `detect_conflicts`/`replay` never resolve;
`tests/test_owner_decisions.py` (15 reviewer-model/authorization tests; 30 total incl. retention);
`03_OWNER_DECISION_TRACEABILITY.md` OD-LEGAL; `OWNER_DECISIONS_RECORDED.md`
(decision 12). **No reviewer identity has been supplied.**
**(c) Blocked.** Real conflict resolution on real data; production reviewer
onboarding; any `RESOLVED_BY_AUTHORIZED_REVIEWER` on real records.
`DEFERRED_TO_OWNER` / `BLOCKED_BY_AUTHORIZATION`. **(d) Continues.**
Mechanism + tests + audit; conflicts stay `CONFLICTING_SOURCES`/`UNRESOLVED`.

## Category 5 — Production database & persistence

**(a) Why.** The reference store is local SQLite; production DB, hosting,
backup, migration, tenancy are owner decisions (OD-DB-001…007).
**(b) Evidence.** `Storage` protocol (no SQLite-only binding at API level);
`SQLiteStorage` **reference only**; `migrations/001_initial.sql` +
`001_initial.rollback.sql`; append-only triggers; FK; `STORAGE_AND_MIGRATION_DESIGN.md`;
`04_DATE_PRECISION.md`. **No production DB, no PostgreSQL, no production
migration.** Known pre-existing issue recorded in `06_SECURITY_REVIEW.md`
SEC-F-14: reopening a file-based SQLite store raises `table
schema_migrations already exists` (not fixed; out of scope).
**(c) Blocked.** Production persistence, hosting, scaling, backup/restore,
production migration, data retention enforcement in production.
`DEFERRED_TO_OWNER` / `BLOCKED_BY_AUTHORIZATION`. **(d) Continues.**
Synthetic SQLite reference, round-trip tests, reversible migration,
append-only design.

## Category 6 — Production authentication, authorization & tenant policy

**(a) Why.** Mechanism is implemented; production policy is not
(OD-AUTH-001…007, OD-SEC-001, OD-API, OD-DB-006). **Default deny does not
replace a real identity provider.**
**(b) Evidence.** `ApiService` default-deny `AuthorizationExtension`;
`AuthContext(actor/tenant_id/roles/scopes)`; deny on no-authorizer/missing
context/unknown action/unapproved; `AllowAllAuthorizationExtension` TEST-ONLY
never implicit; `health` authorized; every allow+deny `AuthorizationDecision`
audited **before** raise; `storage_audit_recorder` → append-only
`audit_records`; `security.Approval` (`actor`,`action`,`target`,`scope`,`expires_at`);
OpenAPI `bearerAuth` + default-deny `x-authorization`; `openapi.json ==
openapi_document()`; `tests/test_api_authorization.py`,
`tests/test_security_phase06.py`; `05_API_AUTHORIZATION.md`. **No production
auth configured.**
**(c) Blocked.** Production authentication, authorization policy, tenant
isolation, key management, production authorizer injection, monitoring/SLA
(OD-SEC-005). `BLOCKED_BY_AUTHORIZATION` / `DEFERRED_TO_OWNER`. **(d)
Continues.** Synthetic use with explicit injected authorizer; tests.

## Category 7 — Retention policy, legal hold & authorized deletion

**(a) Why.** Retention must be explicit, not unconditional permanent
retention; originals, provenance, evidence, corrections, audit preserved;
deletion only via authorized workflow; legal hold honored
(OD-RET-001…006, OD-DB, OD-SEC-004).
**(b) Evidence.** `DEFAULT_VARIANT_KIND="RETAIN_INDEFINITE"` (no
`"permanent"`; schema + amendments + domain aligned);
`RetentionPolicy`/`RetentionRule`/`RetentionClass`/`RetentionMode`;
`UNSPECIFIED|RETAIN_INDEFINITE|RETAIN_UNTIL|LEGAL_HOLD`; `action_for` **decides only**
→ `RETAIN`/`ELIGIBLE_FOR_AUTHORIZED_DELETION`, **never deletes**; legal hold
wins; `DEFAULT_RETENTION_POLICY`=`default-no-automatic-deletion` (originals
always retained + evidence+audit retained + not silently destroyed +
DERIVED/CORRECTION no-rule conservative + **not** owner-approved indefinite
for every class; durations owner/legal OD-RET-002); append-only
triggers; no delete path in engine; `tests/test_owner_decisions.py`
`RetentionTests` + `tests/test_retention_policy.py`. `OWNER_DECISIONS_RECORDED.md` **decision 8 (`OD-RET`)**. **No owner
retention policy values, legal-hold administration, backup/archive policy,
or authorized-deletion workflow supplied.**
**(c) Blocked.** Production retention periods, legal holds, backup/restore,
archive immutability, executed authorized deletion. `DEFERRED_TO_OWNER`.
**(d) Continues.** Configurable policy + conservative defaults + tests; no
automatic deletion anywhere.

---

## Summary table

| # | Category | Primary OD codes | Label | What continues |
|---|---|---|---|---|
| 1 | Legal data sources & coverage | OD-SRC, OD-DATA, OD-EG, OD-TIME-002 | BLOCKED_BY_EXTERNAL_DATA | synthetic engineering |
| 2 | Rights & reuse evidence | OD-RIGHTS | BLOCKED_BY_LEGAL_RIGHTS | rights model + gate; synthetic only |
| 3 | Authenticity & original versions | OD-AUTH | BLOCKED_BY_EXTERNAL_DATA / DEFERRED_TO_OWNER | integrity hashing + unknowns + provenance |
| 4 | Authorized reviewer | OD-LEGAL | DEFERRED_TO_OWNER / BLOCKED_BY_AUTHORIZATION | mechanism + tests; no auto-resolution |
| 5 | Production database | OD-DB | DEFERRED_TO_OWNER / BLOCKED_BY_AUTHORIZATION | Storage + SQLite reference + reversible migration |
| 6 | Production auth & tenant policy | OD-AUTH, OD-SEC-001, OD-DB-006 | BLOCKED_BY_AUTHORIZATION | default-deny + audit; explicit injection |
| 7 | Retention / legal hold / deletion | OD-RET | DEFERRED_TO_OWNER | configurable policy; conservative default; no auto-delete |

No category has been resolved by inference; none is silently defaulted; no
real data, rights evidence, reviewer, production approval, or policy values
have been fabricated. Owner-decision *recommendations* were adopted on
2026-12-01; concrete *data/rights/review/approval* remains here.
