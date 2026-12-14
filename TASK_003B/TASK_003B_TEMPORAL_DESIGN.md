# TASK_003B_TEMPORAL_DESIGN.md

- base `work/temporal-engine-foundation@b4ea23d...`, branch `fix/task-003b-temporal-integrity`. synthetic. 

## 1. Current version model
`ProvisionVersion` (`domain.py`): immutable; `version_id`, `provision_id`, `original_text`, `normalized_text`, `legal_interval: LegalInterval`, `transaction: TransactionInterval`, `source_id`, `evidence_ids`, `content_hash`, `correction_of_version_id`, `unknown_fields`, `variant_kind`, `repealed`, `repeal_text`. `InstrumentVersion`. 

## 2. Current transaction-time model
`TransactionInterval` `[recorded_at, superseded_at)`, UTC, naive rejected, `superseded_at>=recorded_at`, `known_at(t)= t>=recorded_at and (superseded_at is None or t<superseded_at)`. `_known_at_or_open`. `_version_transaction_key`. `apply_version_corrections`. `_close_and_append_version`. 

## 3. Why intermediate versions disappeared (C1)
`_close_and_append_version` set `prev.transaction.superseded_at=rec` (transaction-close `prev`) **and** new `recorded_at=rec`, appended `superseded_at=rec`. `known_at` `t<superseded_at` + `t<recorded_at` + uniform `recorded_at` → `recorded_at==superseded_at` empty `[t,t)`. base dropped at `t>=rec`. 

## 4. Why corrections rewrote history (C2)
`replay_amendments` `apply_corrections(all_input_ops)` **before** ordering, not filtered by `as_of_transaction`. `_apply_operation CORRECT_PREVIOUS_AMENDMENT` pops applied id, no version. `_close_and_append_version` `correction_of_version_id` never passed. `_merge_correction`. `apply_version_corrections` hides original once correction known. no operation-level `recorded_at`. 

## 5. Can current schema represent both?
Partially. `TransactionInterval` per version + `correction_of_version_id` + append-only + `apply_version_corrections`. But C1 `_close_and_append_version` abused `superseded_at`, and C2 replay `apply_corrections` rewrites input + no per-op `recorded_at` + no correction version + `correction_of_version_id` not produced. 

## 6. Smallest coherent change (implemented: C1 only; C2 proposed)
**C1 (implemented, commit `4ff13d2...`):** `_close_and_append_version` close only `legal_interval.end`, `transaction=prev.transaction`; appended `recorded_at=rec`,`superseded_at=None`; don't drop base; `known_at` hardened. + regression `test_task003b_temporal_integrity`. 
**C2 (proposed, NOT implemented; `NOT_READY_BLOCKED`):** 
- Don't `apply_corrections` inputs before ordering; don't rewrite originals. 
- Add `AmendmentOperation.recorded_at` (system time; `reviewed_at`...) UTC; filter `as_of_transaction`. 
- On correction, **append** correction `ProvisionVersion` with `correction_of_version_id=corrected_version_id`, distinct `recorded_at`, preserve pre-correction (append-only); `_apply_operation CORRECT_PREVIOUS_AMENDMENT`... `apply_rights...`. 
- Keep original op + `Correction.previous_values`. 
- `apply_version_corrections` hides original only for `transaction_time>=correction recorded_at`, never deletes. 

## 7. Old records readable? 
C1 backward-compatible (no schema change; reads legacy; not drop). C2 proposed additive `recorded_at` default + `correction_of_version_id` existing. 

## 8. Snapshot/reload 
C1 preserves transaction intervals + `superseded_at` + `correction_of_version_id`. `_interval_from_dict` robust. `SQLiteStorage`. **C1 tested**; snapshot/sqlite C1 not added (existing snapshot tests + C1; `NOT_READY` for full C2). 

## 9. Deterministic ordering 
`order_operations`, `operation_sort_key`, `_version_transaction_key`. **H5** arbitrary `version_id` tiebreak not fully resolved; conflict→`CONFLICTING_SOURCES`; not claiming. C1 no arbitrary ID as legal evidence added. 

## 10. Old APIs compatible? 
C1 no signature change; `known_at`. C2 proposed additive. 

## 11. Migrations 
C1 none. C2 proposed additive optional `recorded_at`. `migrations/001_initial.sql`. no real data. 

## 12. Tests 
C1 `test_task003b_temporal_integrity` + existing 349. **C2 + H1-H10 + full independent Reviewer A re-verify NOT done.** `NOT_READY_BLOCKED`. 
