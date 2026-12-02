# C2_CORRECTION_HISTORY_REMEDIATION.md
- **Priority CRITICAL. NOT remediated. `NOT_READY_BLOCKED`.** Verified on actual code (prior independent Reviewer A + re-inspection); not claimed closed. 

## reproducible defect (not hidden)
`replay_amendments` `apply_corrections(all_input_ops)` before `order_operations`, **not** filtered by `as_of_transaction`/`as_of_legal`; `_apply_operation CORRECT_PREVIOUS_AMENDMENT` `applied_operation_ids.pop`, `APPLIED`, no `_close_and_append_version`, no version; `_close_and_append_version` `correction_of_version_id` never passed by callers; `_merge_correction` `_CORRECTION_FIELDS` rewrites input op; no `AmendmentOperation.recorded_at`/`operation_recorded_at`. `apply_version_corrections` `_known_at_or_open` hides original once correction known but can't reconstruct pre-correction replay output. `correction_of_version_id` exists on `ProvisionVersion` + `apply_version_corrections` + `correction_chain`, **not produced by replay**. 

## design (TASK_003B_TEMPORAL_DESIGN §4,6,8)
proposed minimal coherent additive model; **not implemented.** 

## no false claim
C1 fixed; **C2 remains.** append-only rights separate. 

