# Amendment replay specification

Kind: normative for synthetic engine. Audience: engineers. Purpose: define deterministic replay. Non-goals: no Egyptian language parsing claim, no production.

## Status

`IMPLEMENTED_BUT_NOT_FULLY_VERIFIED`; `SYNTHETIC`; real Egyptian `BLOCKED`. `replay_amendments` implemented. `LawVM` optional not mandatory. No real data.

## Required operation types

`REPLACE_TEXT`, `INSERT_TEXT`, `DELETE_TEXT`, `REPEAL_PROVISION`, `REPEAL_INSTRUMENT`, `RENUMBER_PROVISION`, `MOVE_PROVISION`, `MODIFY_SCOPE`, `DELAY_COMMENCEMENT`, `SET_EFFECTIVE_DATE`, `RETROACTIVE_EFFECT`, `CORRECT_PREVIOUS_AMENDMENT`. `VERIFIED`. Master names `Insert`, `Replace`, `Delete`, `Partial Amendment`, `Full Repeal`, `Partial Repeal`, `Renumber`, `Move`, `Delayed Commencement`, `Retroactive`, `Transitional`. `Partial Amendment` = text patch; `Partial Repeal` = targeted delete; `Full Repeal` = `REPEAL_PROVISION`; `REPEAL_INSTRUMENT`. `TransitionalProvision`. `CommencementEvent`, `RepealEvent`.

## Operation fields

`operation_id`, `operation_type`, `target_id`, `source_amendment_id`, `evidence_id`, `effective_date` `LegalDate`, `original_text_reference`, `resulting_text_reference`, `execution_status`, `validation_status`, `conflict_status`, `reversibility`, `corrects_operation_id`, `correction_relationship`, `legal_order`, payload (`old_text`, `new_text`, `insert_text`, `delete_text`, `repeal_text`, `new_provision_number`, `new_container`, `new_scope`, `new_effective_date`, `payload`), `evidence_ids`. `SOURCE AMENDMENT`, `EVIDENCE REFERENCE`, `LEGAL EFFECT DATE OR UNRESOLVED`, `ORIGINAL TEXT REF`, `RESULTING TEXT REF`, `EXECUTION STATUS`, `VALIDATION STATUS`, `CONFLICT STATUS`, `REVERSIBILITY/CORRECTION`. `VERIFIED`. No evidence -> domain `ValueError`. `SYNTHETIC`.

## Ordering

- `as_of_legal` restrict operations effective on/before date; later `PENDING`. Unknown `NOT_APPLIED_UNKNOWN_DATE`.
- `as_of_transaction` filter base versions by system time. `recorded_at` explicit. No wall clock. `REPLAY_EPOCH`.
- Corrections resolved first deterministically, cycle-safe; contradictory/cyclic corrections `CONFLICT`/`INVALID`; no history erase.
- total order `(known effective, effective date, legal_order, source_amendment_id, operation_id, operation_type, target_id)`. `order_operations`. `UNKNOWN` effective not sorted as known. No Python order accident. `SYNTHETIC` test reversed order.

## Replay

1. Preserve original source versions; immutable base. no overwrite.
2. `MISSING_BASELINE_TEXT` -> `INSUFFICIENT_EVIDENCE`/`MISSING_BASELINE_TEXT`; no fabricated text.
3. `REPLACE_TEXT`: `old_text` must match if supplied; replace; `new_text` required. `original text reference`, `resulting reference`.
4. `INSERT_TEXT`: `insert_text`; no invented target.
5. `DELETE_TEXT`: `delete_text` must match; no silent.
6. `REPEAL_PROVISION`: `repealed=true`, retain original text/version; `repeal_text`, `repeal_date`; not return current text; `partial` flag. `REPEAL_INSTRUMENT`. no silent. `Partial repeal` targeted `DELETE_TEXT`, not full repeal. `UNRESOLVED` where cannot prove.
7. `RENUMBER_PROVISION`: `new_provision_number`; stable `provision_id`; no history loss.
8. `MOVE_PROVISION`: `new_container`; stable id; no silent target hijack.
9. `MODIFY_SCOPE`: `new_scope`.
10. `DELAY_COMMENCEMENT` / `SET_EFFECTIVE_DATE`: effective/new_effective; `UNKNOWN` -> not applied; `CommencementStatus`.
11. `RETROACTIVE_EFFECT`: legal effective can precede recording; not known before recording; no invented.
12. `CORRECT_PREVIOUS_AMENDMENT`: correct `corrects_operation_id`; append correction; preserve old; `correction_relationship`.
13. `TransitionalProvision`: separate; no silent saving; `PARTIALLY_RECONSTRUCTED`.
14. Multi-target separate operations; no one invalid hides others.

## Deterministic output `ReplayResult`

`provisions`, `versions`, `applications`, `applied`, `invalid`, `unresolved`, `pending`, `conflicting`, `conflicts`, `corrections`, `commencement`, `repeals`, `transitional`, `evidence`, `evidence_ids`, `missing_evidence`, `renumbered`, `moved`, `scope_changes`, `instruments_repealed`, `uncertainty`, `as_of_legal`, `as_of_transaction`, `recorded_at`. `ReplayedProvision` final state + `version_chain`. `SYNTHETIC`.

## Invalid + conflicts

`ExecutionStatus.INVALID` + `ValidationStatus.INVALID` invalid target/payload; `UNRESOLVED`; `NOT_APPLIED_UNKNOWN_DATE`; `PENDING`; `CONFLICT`. `ConflictStatus`. Conflicting source evidence `CONFLICTING_SOURCES`. `old_text` mismatch, duplicate operation ids, same-target/same-slot incompatible, contradictory/cyclic corrections `CONFLICT`. Not silently applied. No legal precedence invented; `RESOLVED_BY_OWNER` only explicit. `UNRESOLVED EVENTS`. `INSUFFICIENT_EVIDENCE`. `NOT_APPLIED`. `PARTIALLY_RECONSTRUCTED`. `MISSING_COMMENCEMENT`. No silently dropped operations. `LawVM` discipline reference.

## Evidence

Every applied op evidence ids propagated; `missing_evidence`; `evidence_verified`; `EvidenceRecord`; original text preserved; source integrity vs authenticity vs extraction vs interpretation vs legal effect separate. `evidence_required=True`; `INSUFFICIENT_EVIDENCE`. `CORRECT_PREVIOUS_AMENDMENT` evidence. No legal authority claim. `SYNTHETIC`.

## Optional LawVM adapter

`LawVM` inspected. `StructuralAction` mapping reference; not mandatory. No Egyptian frontend. `PARTIALLY_IMPLEMENTED`. No code copied. Owner decision `DEFER_TO_OWNER`.

## Tests

`test_amendments_golden.py`, `test_synthetic_ingestion.py`, `test_golden.py`, `test_query_api.py`. Actual `python3 -m unittest discover...`. `SYNTHETIC`. No real Egyptian legal data. No production claim.
