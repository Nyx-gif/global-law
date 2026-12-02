# H1_H10_REMEDIATION_MATRIX.md
Finding | still-exists(re-inspected) | reproduced(prior Reviewer A + code) | fix | tests | status
H1 deferred commencement | YES `_COMMENCEMENT_TYPES` uses op.effective not new_effective_date | `_apply_operation` | NOT_IMPLEMENTED | TODO | NOT_READY_BLOCKED
H2 retroactive | YES ordering `effective_date` not `new_effective_date`, inverted→UNRESOLVED | repro | NOT_IMPLEMENTED | TODO | NOT_READY_BLOCKED
H3 inverted | YES uncaught `LegalInterval` ValueError non-`RETROACTIVE_EFFECT` | repro | NOT_IMPLEMENTED (C1 reduces one path) | TODO | NOT_READY_BLOCKED
H4 precision ignored | YES `contains` ignores `DatePrecision`; ordering | repro | NOT_IMPLEMENTED | TODO | NOT_READY_BLOCKED
H5 version tiebreak | YES `_version_transaction_key` version_id str; `a10`/`a2` | repro | NOT_IMPLEMENTED (C1 not ID ordering) | TODO | NOT_READY_BLOCKED
H6 conflicting versions | YES `detect_conflicts` slot-only; conflicting `DateKnowledge` | repro | NOT_IMPLEMENTED | TODO | NOT_READY_BLOCKED
H7 partial repeal | YES no text reduce; UNRESOLVED; no PARTIALLY_AMENDED | repro | NOT_IMPLEMENTED | TODO | NOT_READY_BLOCKED
H8 APPLIED no-op | YES instrument-only APPLIED; `CORRECT_PREVIOUS_AMENDMENT` APPLIED no version | repro | NOT_IMPLEMENTED | TODO | NOT_READY_BLOCKED
H9 input status ignored | YES `execution_status`/`validation_status`/`conflict_status` re-derived | repro | NOT_IMPLEMENTED | TODO | NOT_READY_BLOCKED
H10 missing correction relation | YES `correction_of_version_id` not produced by replay | repro | NOT_IMPLEMENTED | TODO | NOT_READY_BLOCKED
C1 | fixed | repro | `_close_and_append_version` | test_task003b | fixed+tested
C2 | NOT_READY_BLOCKED | repro | proposed | TODO | NOT_READY_BLOCKED

Nothing silently downgraded. No invented legal interpretation. Independent Reviewer A re-verify NOT done. `NOT_READY_BLOCKED`.
