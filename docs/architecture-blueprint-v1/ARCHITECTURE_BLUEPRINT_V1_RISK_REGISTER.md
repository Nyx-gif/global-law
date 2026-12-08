# ARCHITECTURE_BLUEPRINT_V1_RISK_REGISTER.md
## سجل المخاطر — Risk Register

| ID | الخطر | الأثر | الاحتمالية الأولية | الوقاية / التخفيف | مؤشر تحقق | الحالة |
|---|---|---|---|---|---|---|
| R-01 | التصحيح يعيد كتابة معتقد النظام السابق | فقدان الثقة في historical reconstruction | عالية | append-only correction + recorded time + اختبارات T1/T2/T3 | C2 reproduction ثم regression | مفتوح حتى إغلاق C2 |
| R-02 | نتيجة قانونية مضللة من synthetic success | ادعاء صحة قانون مصري بلا دليل | متوسطة | وسم synthetic + فصل legal validation gate | لا production claim من synthetic | قائم كضابط |
| R-03 | تجاوز حقوق عبر status أو Approval عام | reuse غير مُرخّص | متوسطة | rights gate وحيد fail-closed + grant matching | Reviewer B bypass attempts | يحتاج إعادة تصديق على SHA |
| R-04 | فقدان DatePrecision | EXACT كاذب عند month/year | عالية | semantics صريحة + uncertain عند الحدود | H4 tests عبر الحدود كلها | مفتوح |
| R-05 | حسم تعارض بـ version_id أو ترتيب تعسفي | نسخة خاطئة بصمت | متوسطة | deterministic ordering موثق + conflict صريح | H5/H6 tests | مفتوح |
| R-06 | crash عند interval مقلوب | replay كامل يتوقف بلا تقرير | متوسطة | typed validation/UNRESOLVED | H3 tests | مفتوح |
| R-07 | APPLIED كاذب على no-op | ثقة زائفة في اكتمال العملية | متوسطة | `APPLIED` يعني أثرًا فعليًا فقط | H8 tests | مفتوح |
| R-08 | تجاهل حالة إدخال invalid | تنفيذ مكرر أو فاسد | متوسطة | validation/idempotency قبل replay | H9 tests | مفتوح |
| R-09 | فقدان correction link في persistence/API | رابط التصحيح غير قابل للتتبع | متوسطة | اختبارات snapshot/SQLite/API round-trip | H10 tests | مفتوح |
| R-10 | حدود النظام تُعامل كقانون حالي | معرفة مستقبلية تُنسب للماضي | عالية | transaction-time filters صريحة | C2 queries | مفتوح |
| R-11 | أعداد تغطية مختلقة أو README-only | قرار بيانات خاطئ | متوسطة | VERIFIED/ESTIMATED/UNVERIFIED/TODO لكل رقم | discovery evidence | ضابط قائم |
| R-12 | خلط public access بـ commercial reuse | مخالفة حقوق | متوسطة | rights assessment مستقل لكل مصدر | evidence register | ضابط قائم |
| R-13 | SQLite لا تكفي تشغيليًا لاحقًا | قيود أداء/تزامن | منخفضة الآن | abstraction + قياس قبل PostgreSQL | ops evidence | مؤجل بأدلة |
| R-14 | تغيير واسع يكسر C1 أو الحقوق | regressions مخفية | متوسطة | commits صغيرة + full regression + reviewers | كل SHA نهائي | ضابط تنفيذ |

## قواعد السجل
- الخطر لا يُغلق بالوصف؛ يغلق باختبار ومراجعة.
- أي Critical/High جديد يُضاف فورًا ولا يُخفى لتجميل الحالة.
- المخاطر القانونية/الحقوقية التي تحتاج مراجعًا مختصًا تبقى `OWNER_APPROVAL_REQUIRED` أو blocked، لا تُحسم برمجيًا.
