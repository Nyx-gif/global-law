# C2_REPRODUCTION.md (read-only, synthetic, no file writes to engine)

Run: `cd temporal-engine && PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python3 - <<EOF ...`. SYNTHETIC_NOT_REAL_EGYPTIAN_LAW. base + `a1`(REPLACE_TEXT 2021 v1 recorded t1) + `c1`(CORRECT_PREVIOUS_AMENDMENT corrects=a1 v1-corrected effective t3 recorded t3). replay `recorded_at=t3`. 

Observed (this turn):
- **no filter:** texts=`[original, v1-corrected]`. **pre-correction `v1` NOT in output.** `correction_of_version_id=[None,None]`. `corrections=1`. `provision_at(2021-06, transaction_time=t2(T1<T2<T3))`→`(None,NONE)`; `transaction_time=t3`→`(v1-corrected,NONE)`. `apply_version_corrections(t2).corrected_excluded=()`, `(t3)=()`. 
- **`as_of_transaction=t2(T1<T2<T3)`:** **correction still applied**; texts=`[original,v1-corrected]`; pat t2 `(None)`; no filtering. 
- **`as_of_legal=2022`:** **correction still rewrites.** 
- `apply_corrections(operations)`. **no `as_of_transaction`.** `AmendmentOperation.recorded_at` **absent**. 

**C2 CRITICAL confirmed. NOT_READY_BLOCKED.** `_apply_operation CORRECT_PREVIOUS_AMENDMENT` no-op `APPLIED`. `correction_of_version_id` not produced. See `docs/design/TASK_003B_TEMPORAL_DESIGN.md`. 
