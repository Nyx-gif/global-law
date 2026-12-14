# TASK_003B_TEMPORAL_DESIGN.md (C2 transaction-time integrity)

- base `fix/task-003b-temporal-integrity`, reproducible against `temporal-engine`. synthetic. **Design before code.** no fabricated. 

## 1. النموذج الحالي ومواطن الخلل
`ProvisionVersion` immutable; `legal_interval[valid_from,valid_to)` + `TransactionInterval[recorded_from,recorded_to)` (UTC; `known_at`; `_known_at_or_open`; `_matches_legal`; `version_at`; `_version_transaction_key`; `apply_version_corrections`). C1 fixed `_close_and_append_version`. 

**C2 خلل:** `replay_amendments` `apply_corrections(all_input_ops)` قبل ordering غير مُصفّى بـ `as_of_transaction`/`as_of_legal` (`amendments.py:1655`,`apply_corrections :543`,`:589`,`:771`,`:1707`). `_merge_correction` يُعيد كتابة `AmendmentOperation` (`:475`,`_CORRECTION_FIELDS :440`,`:453`). `CORRECT_PREVIOUS_AMENDMENT` `_apply_operation` no‑op `APPLIED` pop no version (`:2359`); `apply_corrections` يحذف corrections. `correction_of_version_id` لا يُمرّر (`:1444`,`:1487`,calls `:2135…2355`). لا op `recorded_at`. `apply_version_corrections` لا يستعيد pre‑correction. 

## 2. تصحيح حقيقة قانونية vs تصحيح سجل النظام
- **تصحيح حقيقة قانونية (legal correction):** الأدلة تغيّر `legal_interval`/text (official correction/amendment). 
- **تصحيح سجل النظام (system correction):** `CORRECT_PREVIOUS_AMENDMENT` عملية recorded لاحقًا تصحح *معلومات النظام*. **لا تمحو** `AmendmentOperation` أصلية ولا pre‑correction version. **legal‑time vs system‑time مستقلان.** 

## 3. operation-level transaction time؟
**نعم.** `AmendmentOperation` += `recorded_at` UTC + `known_at` (additive optional default `MIN_TRANSACTION_TIME`? **لا `utc_now()` صامت؛** recorded time يجب صريح أو `REPLAY_EPOCH` + flag; `recorded_at<=current`; no future). **`_recorded...`.** filter corrections by `recorded_at`. 

## 4. version-level transaction time؟
**نعم** موجود `TransactionInterval`. correction version `recorded_at`. 

## 5. الحفاظ على الإصدارات السابقة دون تعديلها
append‑only; immutable `ProvisionVersion`; pre‑correction retained; revocation...; no delete. 

## 6. كيف نمثل تصحيح `AmendmentOperation` بعد تسجيله؟
immutable `CORRECT_PREVIOUS_AMENDMENT` op appended; `corrects_operation_id`; `_CORRECTION_FIELDS`; `Correction` `previous_values`/`corrected_values`; **operation-level correction event**; original op retained; ordering by `recorded_at`. **append correction version** `correction_of_version_id`. 

## 7. الحالة القانونية التي عرفها النظام عند وقت سابق؟
`version_at(...,transaction_time=T)` + `_known_at_or_open`. **C2:** correction `_known_at_or_open(correction, T)`; `apply_corrections` filtered `recorded_at<=T`; pre‑correction reconstructable. 

## 8. الحالة القانونية الصحيحة حاليًا وفق الأدلة؟
`transaction_time=None`/now + latest known corrections + `apply_version_corrections` + `conflict_status`. 

## 9. عمليات متداخلة/متعارضة
`detect_conflicts`, `apply_corrections` cycle/self/duplicate, contradictory correction, `ConflictStatus`, `UNRESOLVED`; no silent last-wins legal. H5/H6. 

## 10. منع فقدان intermediate versions
C1. append‑only. no `superseded_at==recorded_at`. 

## 11. منع duplicate application عند replay
`execution_status` honored (H9), `_apply_operation`... `applied_operation_ids`, `UNRESOLVED`, `APPLIED requires mutation`(H8), idempotency, `corrects_operation_id`. 

## 12. append-only audit
`SQLiteStorage`, audit, `Approval`, `RightsReview`, originals. no rewrite. 

## 13. migration
additive optional `recorded_at`/`correction_of_version_id`; old readable; no force rewrite; `_review_from_dict`. no real migration production. 

## 14. SQLite/PostgreSQL abstraction
no schema change forced; additive nullable; `_iso_dt`; `known_at`. 

## 15. API
additive; outputs `correction_of_version_id`, `recorded_at`, conflict; no breaking removal. 

## جدول زمني (مثال synthetic)
```
operation op1 REPLACE_TEXT legal_eff=2022-01-01 recorded_from=T1
correction c1 CORRECT... corrects=op1 legal... recorded_from=T3
provision version v1 [valid_from..valid_to) recorded [T1..?]
correction version v1' correction_of=v1 recorded T3
query transaction_time=T2 (T1<T2<T3) -> v1 as known at T2
query transaction_time=T3 -> corrected as known now
```
| field | meaning |
|---|---|
| valid_from/valid_to | legal time `[..)` |
| recorded_from/recorded_to | system `[..)` |
| operation_id | op identity |
| correction relation | `corrects_operation_id`/`correction_of_version_id` |
| supersession | `superseded_at`,`correction_of_version_id` |
| source evidence | `source_amendment_id`,`evidence_ids`,`evidence_integrity` |
| event ordering | `operation_sort_key`,`recorded_at`,seq; no arbitrary ID legal conflict |
| transaction query | `as_of_transaction` filter `recorded_at<=T` + `_known_at_or_open` |

## خيارات واختيار
**(a) rewrite history** reject. **(b) append-only + additive** chosen least risk. **(c) separate event log rebuilding** more invasive reject. 

## الخلاصة الصادقة
**design complete.** C1 retested. **C2 NOT implemented in this session; `NOT_READY_BLOCKED`.** لا ادّعاء. التنفيذ + Reviewer A + tests + CI (owner push) متبقي. 
