# Storage and migration design

Kind: descriptive. Audience: engineers, DBA. Purpose: local append-only reference storage. Non-goals: no production DB selection, no destructive migration, no production data.

## Status

`IMPLEMENTED_BUT_NOT_FULLY_VERIFIED`; `SYNTHETIC`. `SQLiteStorage`, `Storage`, `migrations/001_initial.sql`, `001_initial.rollback.sql`. `VERIFIED` schema + rollback test. Production DB `DEFER_TO_OWNER`. No production DB modified. No real data. No external dependency.

## Existing stack

`origin/main` no production DB; `Global Law` git submodules; `LawVM` `farchive`/SQLite reference not adopted. `SQLite` standard library chosen local reference. `Storage` `Protocol` replaceable. `Storage` not API DB access. `SYNTHETIC`.

## `SQLiteStorage`

`:memory:` default; file local; `PRAGMA foreign_keys=ON`, `recursive_triggers=ON`, `journal_mode=WAL` for file; transactional `with connection`. `initialize`. `append...`. `list...`. `append_audit`. `audit_records`. `rollback_sql`. No `UPDATE` original; no `DELETE`; append-only triggers. `Correction` append. `schema_migrations`. `close`. No production backup. `SYNTHETIC`.

## Version-controlled schema

`migrations/001_initial.sql`. `migrations/001_initial.rollback.sql`. Tables:

`schema_migrations`, `jurisdictions`, `sources`, `evidence`, `legal_instruments`, `legal_provisions`, `instrument_versions`, `provision_versions`, `amendment_instruments`, `amendment_operations`, `repeal_events`, `commencement_events`, `transitional_provisions`, `legal_citations`, `audit_records`. No submodule changes. No production schema. `SYNTHETIC`.

## Persistence abstraction

`Storage` `append_provision_version`, `list_provision_versions`, `append_amendment_operation`, `list_amendment_operations`, `append_audit`, `audit_records`. `TemporalQueryEngine` value objects not DB. `ApiService` no DB. `SourceRegistry` separate. Future production adapters implement `Storage`. No direct DB consumers. `PARTIALLY_IMPLEMENTED`. `SYNTHETIC`.

## Entities persisted / interface

`Jurisdiction`, `SourceDocument`, `EvidenceRecord`, `LegalInstrument`, `LegalProvision`, `InstrumentVersion`, `ProvisionVersion`, `AmendmentInstrument`, `AmendmentOperation`, `RepealEvent`, `CommencementEvent`, `TransitionalProvision`, `LegalCitation`, `AuditRecord`. `SOURCE RIGHTS`, `EVIDENCE`, `CITATION`, `AUDIT`. `RightsStatus`, `EvidenceVerificationStatus`, `HumanReviewStatus`. `Unknown` explicit. `LegalDate`; schema has `legal_start/legal_end` + `legal_*_knowledge` + **`legal_*_precision` + `legal_*_uncertainty` + `legal_*_original_text`** (and `amendment_operations` effective/new_effective precision columns). **`DatePrecision` DAY/MONTH/YEAR/UNKNOWN round-tripped verbatim** by `storage._legal_date_from_columns`/`_operation_from_row`, incl. `new_effective_date` knowledge/precision/uncertainty/original_text; no fabricated dates; legacy NULL → conservative reconstruction; see `TASK_003_A/04_DATE_PRECISION.md`. `UNKNOWN`. No silent. `SYNTHETIC`.

## `ProvisionVersion` persistence

`version_id`, `provision_id`, original text, normalized, `legal_start`, `legal_end`, inclusivity, `legal_start_knowledge`, `legal_end_knowledge`, `transaction_recorded_at`, `transaction_superseded_at`, source, evidence, hash, `correction_of_version_id`, unknown fields, `variant_kind`, `repealed`, `repeal_text`. Append-only. `transaction` UTC. `legal` date. `unknown`. `source`. `evidence`. `SYNTHETIC`.

## `AmendmentOperation` persistence

`operation_id`, type, target, source amendment, evidence, effective, original/resulting, execution, validation, conflict, reversibility, correction, order, payload, evidence ids. `source_amendment_id` FK; `evidence_id` FK. `append_amendment_operation`. Append-only trigger. `SYNTHETIC`.

## Integrity constraints

`PRIMARY KEY`, `FOREIGN KEY`, `NOT NULL`, `CHECK(original_preserved=1)`, `UNIQUE`, `PRAGMA foreign_keys`, `foreign_key_check`. `schema_migrations`. `append-only` triggers. `no silent merge`. `UNKNOWN`. `PARTIALLY_IMPLEMENTED`. `SYNTHETIC`.

## Temporal indexes

`idx_provision_versions_provision`, `idx_provision_versions_transaction`, `idx_provision_versions_legal`, `idx_amendment_operations_target`, `idx_amendment_operations_effective`, `idx_audit_target`. No performance claim. `SYNTHETIC`. Basic perf `MISSING`.

## Append-only + corrections

`provision_versions_append_only_update/delete`, `instrument_versions_append_only_update/delete`, `amendment_operations_append_only_update/delete`, `audit_records_append_only_update/delete`. `CORRECT_PREVIOUS_AMENDMENT`, `correction_of_version_id`. No `UPDATE`, no `DELETE`, no force history rewrite. `append`. `SYNTHETIC`.

## Audit history

`audit_records` append-only. `AuditRecord`, `append_audit`. `ApiService` audit callback. `actor`, `action`, `target`, `occurred_at`, `details`, `tenant`. No tamper-proof production claim. `PARTIALLY_IMPLEMENTED`. `SYNTHETIC`.

## Reversible development migrations

`001_initial.rollback.sql` `DROP INDEX`, `DROP TABLE`. No production rollback. Rollback test isolated temp DB. No destructive production. `OWNER` approval. `PARTIALLY_IMPLEMENTED`. `SYNTHETIC`.

## Local test DB

`SQLiteStorage(":memory:")`, `tempfile` file test, `PRAGMA foreign_key_check`. Synthetic source + provision. `no production`. `no real data`. `VERIFIED`. `SYNTHETIC`.

## Backup restore

`journal_mode=WAL`, `rollback_sql`, no production backup tested. `PARTIALLY_IMPLEMENTED`. `BLOCKED_BY_OWNER`. SQLite backup `.backup` doc not run. No claim. `SYNTHETIC`.

## Migration verification

`schema_migrations version=1 name=001_initial`, `PRAGMA foreign_key_check`, append-only test, rollback. `VERIFIED`. `SYNTHETIC`. No production. `PARTIALLY_IMPLEMENTED`.

## `OWNER_DATA_AND_EVIDENCE_GATE`

Production DB, migrations, real data schema, retention, encryption, backups, access, tenant, audit, rights `BLOCKED_BY_OWNER`. No production DB. `SYNTHETIC`.
