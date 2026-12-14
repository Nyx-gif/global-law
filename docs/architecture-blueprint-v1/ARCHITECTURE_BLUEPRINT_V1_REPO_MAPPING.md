# ARCHITECTURE_BLUEPRINT_V1_REPO_MAPPING.md
## Repo Mapping — من المتطلب إلى الكود والاختبار

> تُراجَع المسارات عند بدء التنفيذ؛ لا تفترض أن الخريطة ثابتة عبر SHA مختلفة.

## 1. النواة الزمنية
| المتطلب | ملفات أولية للفحص | اختبارات/أدلة أولية | ملاحظة |
|---|---|---|---|
| C1 Transaction-time reconstruction | `temporal-engine/src/temporal_engine/amendments.py`, `domain.py`, `temporal.py` | `tests/test_task003b_temporal_integrity.py`, temporal golden tests | أعد الاختبار بعد C2 |
| C2 Correction history | `amendments.py`, `domain.py`, `temporal.py`, `storage.py` | reproduction tests جديدة، snapshot/SQLite tests | قلب Slice 1 |
| H1 Deferred commencement | `amendments.py` | reproduction + regression جديدة | لا حل صامت للشروط/المجهول |
| H2 Retroactive amendments | `amendments.py`, `temporal.py` | reproduction + regression | فصل legal effective عن recorded |
| H3 Inverted intervals | `domain.py`, `amendments.py` | اختبارات interval invalid | typed error أو unresolved، لا crash |
| H4 Date precision | `domain.py`, `temporal.py`, `storage.py`, `api.py` | precision roundtrip + semantics tests | حفظ عبر كل الحدود |
| H5 Tie-breaking | `temporal.py`, `amendments.py`, `storage.py` | ordering tests | ممنوع حسم قانوني بـ version_id صامتًا |
| H6 Conflicts | `amendments.py`, `temporal.py`, domain conflict models | conflict tests | conflict صريح + أدلة محفوظة |
| H7 Partial repeal | `amendments.py`, `domain.py` | partial/full repeal tests | النص المتبقي وتاريخه محفوظان |
| H8 APPLIED no-op | `amendments.py` | status tests | `APPLIED` يعني أثرًا فعليًا |
| H9 Input status | `amendments.py`, `storage.py` | status validation/idempotency tests | لا تنفيذ لـ invalid كأنه جديد |
| H10 Correction link | `domain.py`, `amendments.py`, `temporal.py`, `storage.py`, `api.py` | persistence/snapshot/API tests | الرابط ينجو من كل الحدود |
| N1 System-axis query | `temporal.py` | system-time query tests | يرتبط بنموذج C2 |

## 2. الحقوق والأمن والاستيعاب
| المتطلب | ملفات أولية | أدلة |
|---|---|---|
| Rights gate / grants / reviews | `source_registry.py`, `security.py` | `test_rights_grant_invariant.py`, rights review/scope tests |
| Ingestion integrity | `ingestion.py`, `evidence.py`, `connectors.py` | ingestion security + preview/commit recheck tests |
| Path/file safety | `security.py`, `ingestion.py`, connectors/storage | traversal/safe filename/quarantine tests |
| Audit | storage + API/security bridges | append-only، redaction، deny audit tests |

## 3. الواجهات والتخزين
| المتطلب | ملفات أولية | أدلة |
|---|---|---|
| API default-deny + OpenAPI | `api.py`, `openapi.json` | API authorization/contract tests |
| SQLite persistence/reopen | `storage.py`, migrations | reopen/recovery/snapshot tests |
| Error/pagination/versioning | `api.py`, query layer | contract tests |

## 4. مستندات وتقارير حالية تُستشار ولا تُكرر
- `TASK_003B/`, `reports/TASK_003B/`, `TASK_003_A/`، و`docs/design/TASK_003B_TEMPORAL_DESIGN.md` عند وجودها.
- أي تقرير جديد يجب أن يرتبط بهذه الخريطة بدل إنشاء بنية موازية.

## 5. قواعد التعديل
- ملف واحد/مسؤولية واحدة في كل commit ما أمكن.
- لا تعديل في ملفات discovery أثناء إصلاح النواة إلا بفصل branch/commit واضح.
- كل تغيير كود يقابله اختبار وتحديث traceability.
