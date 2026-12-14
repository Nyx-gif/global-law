# ARCHITECTURE_BLUEPRINT_V1_DECISION_REGISTER.md
## سجل القرارات — Decision Register

> لا يُغيّر أي قرار مالك OD-* إلا بقرار صريح جديد من المالك. القرارات المقترحة أدناه لا تُنفذ كحقائق قبل اعتمادها واختبارها.

## قرارات قائمة يجب الحفاظ عليها
| ID | القرار | الحالة | ملاحظة |
|---|---|---|---|
| OD-SRC | Official primary أولًا؛ Lexifina auxiliary؛ LawCodex discovery/evaluation | قائم | لا رفع لمصدر ثانوي إلى official-primary بلا دليل |
| OD-RIGHTS | attestation ≠ license؛ public ≠ commercial reuse؛ prohibited يُراجع فقط بـ authorized RightsReview | قائم | evidence submission لا يغيّر الحالة وحده |
| OD-MODEL | external AI اختياري vendor-neutral مستقبلًا، بلا تفعيل الآن وبلا بيانات سرية | قائم | لا LLM/RAG/embeddings داخل المحرك |
| OD-TIME | bitemporal، لا fabricated dates، corrections تحفظ التاريخ | قائم | أساس C1/C2 |
| OD-AUTH | production assertions تحتاج OFFICIAL_PRIMARY؛ SHA integrity ≠ authenticity | قائم | human review عند الاقتضاء |
| OD-DB | SQLite reference مع abstraction؛ PostgreSQL عند وجود دليل | قائم | لا migration إنتاجية في V1 |
| OD-RET | حفظ الأصول، لا rewrite، legal hold، فترات احتفاظ قابلة للضبط لاحقًا | قائم | eligible ≠ deleted |
| OD-SEC | minimum security الآن: validation، traversal، secrets، audit، safe upload | قائم | بوابات الحقوق fail-closed |
| OD-API | REST/OpenAPI مستقل؛ لا integration قبل بوابات ومالك؛ لا legal opinion تلقائي | قائم | in-process API ليست production |
| OD-LEGAL | التعارض القانوني يبقى حتى authorized reviewer مسجل | قائم | لا حل صامت |

## قرارات مطلوب حسمها داخل التنفيذ
| ID | السؤال | الخيارات | معيار الحسم | الحالة |
|---|---|---|---|---|
| D-T01 | هل يلزم `AmendmentOperation.recorded_at`؟ | إضافي صريح / بديل مكافئ موثق | استرجاع معتقد سابق بعد تصحيح لاحق | مقترح — يُحسم بالتصميم وPOC |
| D-T02 | كيف يُمثّل تصحيح عملية؟ | append correction version + link / event فقط | الحفاظ على النسخة السابقة وروابط قابلة للاستعلام | مقترح |
| D-T03 | كيف تُرتّب أحداث بنفس الطابع؟ | deterministic sequence داخلي | لا حسم قانوني بـ ID تعسفي | مقترح |
| D-T04 | دلالات `DatePrecision` عند الحدود | indeterminate عند عدم الحسم / توسيع interval موثق | لا EXACT كاذب | مقترح يحتاج POC |
| D-T05 | Deferred commencement | النص قبل commencement يبقى الأصل؛ الشرط/المجهول لا يُنفّذ | H1 reproduction ناجحة | مقترح |
| D-T06 | Retroactive effect | الترتيب والأثر بـ legal start الفعلي لا recorded order وحده | H2 tests | مقترح |
| D-T07 | Inverted interval | typed rejection أو UNRESOLVED | H3 بلا crash | مقترح |
| D-T08 | Partial repeal | أثر جزئي فقط مع بقاء الباقي بوضوح | H7 tests | مقترح |
| D-T09 | Conflict detection | cross-slot + DateKnowledge conflicts صريحة | H6 tests | مقترح |
| D-T10 | Input status/idempotency | احترام الحالة أو رفض صريح | H8/H9 tests | مقترح |

## قرارات محجوزة للمالك
- أي تغيير OD-*، merge، push للـ CI، production، بيانات حقيقية، حقوق/تراخيص حقيقية، مراجع قانوني مُرخّص، external provider. تُسجل في Owner Review ولا تُنفذ من داخل الـ Blueprint.
