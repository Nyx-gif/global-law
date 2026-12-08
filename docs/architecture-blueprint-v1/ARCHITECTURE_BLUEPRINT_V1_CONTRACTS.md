# ARCHITECTURE_BLUEPRINT_V1_CONTRACTS.md
## Contracts — Temporal Legal Intelligence

> عقود ملزمة للتنفيذ. عند التعارض: النص الأصرح والأكثر fail-closed هو المعتمد حتى يوجد قرار موثق.

## 1. عقد الزمن القانوني Legal Valid Time
- Interval نصف مفتوح غالبًا: `[start, end)`.
- Boundary مجهول لا يُختلق؛ النتيجة `UNKNOWN_EFFECTIVE_DATE` أو `PARTIALLY_RECONSTRUCTED`.
- `DatePrecision`: `DAY/MONTH/YEAR/UNKNOWN` يجب أن تبقى عبر ingestion/storage/query/serialization/API. ممنوع تحويل month/year إلى يوم دقيق دون قاعدة قرار موثقة.
- `CONFLICTING/CONDITIONAL` لا تُعامل كمعروفة ولا تُحسم صامتًا.

## 2. عقد زمن النظام System Transaction Time
- `TransactionInterval` بنموذج `[recorded_at, superseded_at)` بتوقيت UTC.
- `recorded_at` يجب ألا يكون fabricated من محتوى الوثيقة.
- `superseded_at` إغلاق transaction فقط عند supersession حقيقي، لا عند إضافة legal period جديدة (درس C1).
- الاستعلام التاريخي: «ماذا اعتقد النظام عند T؟» يجب أن يبقى قابلًا للإجابة بعد تصحيحات لاحقة.

## 3. عقد النسخ والتصحيح
- كل `ProvisionVersion` immutable؛ أي تعديل = نسخة جديدة.
- ارتباطات مطلوبة عند وجودها: `correction_of_version_id`، `supersedes_version_id` إن اعتُمد، source/evidence، previous/resulting version.
- تصحيح عملية سابقة لا يمحو العملية ولا النسخة التي وُجدت قبل التصحيح.
- عند replay: العملية الأصلية تبقى في الأثر، والتصحيح حدث لاحق بوقت تسجيل مستقل.

**مثال synthetic فقط:**
| كيان | valid | recorded | العلاقة |
|---|---|---|---|
| base | `[2020-01-01, ∞)` | `T0` | — |
| op a1 | `[2021-01-01, ∞)` | `T1` | نتيجة `v1` |
| correction c1 | يؤثر على `[2021-01-01, ∞)` قانونيًا | `T3` | `corrects=a1`, `corrects_version=v1` |
| query عند `T2` حيث `T1<T2<T3` | — | قبل التصحيح | ترى `v1` |
| query عند `T3` فأكثر | — | بعد التصحيح | ترى النسخة المصححة |

## 4. عقد العمليات والتكرار
- حالة تنفيذ صريحة: `APPLIED` فقط إذا تحقق الأثر المعلن؛ غير ذلك `NO_OP/REJECTED/UNRESOLVED/FAILED` حسب الـ vocabulary الموجود.
- `execution_status/validation_status/conflict_status` المدخلة تُحترم أو تُرفض صراحة؛ لا تُعاد كتابتها صامتًا إلى `APPLIED`.
- replay deterministic وidempotent: إعادة نفس الأحداث لا تُضاعف الأثر.
- invalid/inverted interval: خطأ typed أو `UNRESOLVED`، ممنوع crash غير منضبط وممنوع تبديل الحدود صامتًا.

## 5. عقد الحقوق Rights Gate
- البوابة الوحيدة الملزمة: `check_rights`.
- قاعدة صلبة: **rights status alone never authorizes**.
- `ALLOW` و`ALLOW_WITH_CONDITIONS` يتطلبان `RightsGrant` صريحًا صالحًا مطابقًا: source identity، purpose، jurisdiction، legal interval، active period، غير revoked، صالح عند وقت التقييم، evidence كافية، reviewer authority، provenance من `RightsReview`.
- `REUSE_ALLOWED` بلا grant ⇒ `DENY`. `REUSE_ALLOWED_WITH_CONDITIONS` بلا grant ⇒ `DENY`.
- `REUSE_PROHIBITED` ⇒ `DENY`. `OWNER_APPROVAL_REQUIRED` ⇒ `DENY` حتى authorized review. Generic `Approval` لا يساوي `RightsGrant`.
- Missing scope ⇒ fail closed. أقدم grant واسع لا يتغلب على revocation أو restriction أحدث.

## 6. عقد Ingestion والأدلة
- `preview_import` بلا آثار جانبية؛ `commit_import` يعيد فحص الحقوق من الـ registry ولا يثق في `ImportPreview` قادم من caller.
- إعادة حساب quarantine و`allowed_formats` وSHA وbyte_length وintegrity من الأصل المحفوظ.
- الارتباط بالأصل: source ref، evidence ids/integrity، operation id، actor عند الاقتضاء، reason.
- SHA256 يثبت integrity فقط، لا authenticity قانونية.

## 7. عقد API والأخطاء
- `ApiService` in-process contract ما لم توجد بوابة production منفصلة.
- Default-deny؛ unknown action/empty target/non-True authorizer result ⇒ deny مُسجّل.
- أخطاء مُنمذجة: validation، conflict، unknown_date، rights_denied، not_found/insufficient_evidence، مع `uncertainty` صريح.
- Pagination: `limit/offset` موثقة ومتسقة؛ لا تغيير كاسر في V1 دون versioning.
- لا legal opinion تلقائي ولا وصول DB مباشر للمستهلكين.

## 8. عقد التخزين والـ audit
- Append-only audit وevidence؛ حذف/تعديل التاريخ ممنوع.
- SQLite هو reference implementation؛ أي تجريد PostgreSQL مشروط بدليل تشغيلي لا تفضيل نظري.
- Snapshot/restore يجب ألا يخلق permission ضمنيًا ولا يفقد transaction history أو correction links.
- Secret redaction في audit logs.

## 9. قواعد الامتثال لأي تغيير
أي تعديل عقد يحتاج: قرار في Decision Register + regression tests + تحديث Traceability + مراجعة مناسبة للبوابة المتأثرة.
