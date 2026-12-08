# ARCHITECTURE_BLUEPRINT_V1_FRAMEWORK_POC_CRITERIA.md
## معايير POC واختيار الحل الزمني

## 1. الغرض
اختيار أقل نموذج متماسك لـ C2 وH1–H10 بالأدلة، لا بإضافة framework أو تجريد جديد بلا حاجة.

## 2. الخيارات قيد المقارنة
| الخيار | الفكرة | المخاطرة الأساسية |
|---|---|---|
| A. Timestamp فقط | الاعتماد على `recorded_at` وحده لترتيب الأحداث | تساوي الطوابع يفقد الترتيب أو يخلق tiebreak تعسفيًا |
| B. Timestamp + sequence حتمي | `recorded_at` + sequence/ordering داخلي موثق للأحداث المتزامنة | يحتاج عقدًا واضحًا حتى لا يتحول الـ sequence إلى دليل قانوني مختلق |
| C. Append-only correction versions | كل تصحيح = حدث ونسخة جديدة مرتبطة بالأصل | تغيير أوسع، لكنه الأكثر أمانة تاريخيًا |

> الاتجاه المبدئي للدراسة: دمج B وC عند الحاجة فقط. لا اعتماد نهائي قبل POC واختبارات ومراجعة.

## 3. معايير التقييم الإلزامية
1. **Bitemporal correctness:** استرجاع المعتقد السابق والحالي مستقلًا.
2. **No historical rewriting:** لا حذف ولا تعديل صامت للنسخ السابقة.
3. **Determinism:** نفس الأحداث = نفس الترتيب والنتيجة؛ لا `version_id` كحكم قانوني.
4. **Precision preservation:** DAY/MONTH/YEAR/UNKNOWN لا تُفقد.
5. **Conflict honesty:** التعارض يُظهر كـ conflict/unknown، لا يُحسم صامتًا.
6. **Backward compatibility:** قراءة السجلات القديمة وsnapshot/SQLite الحالية.
7. **Migration cost/risk:** تغييرات إضافية nullable مفضلة على rewrite شامل.
8. **Testability:** كل خيار له reproduction مقاسة قبل وبعد.
9. **Operability:** لا تعقيد تشغيلي أو اعتماد خارجي جديد بلا دليل.
10. **Rights isolation:** لا حل زمني يضعف rights gate أو evidence.

## 4. تجارب POC المطلوبة (synthetic فقط)
- ثلاث نسخ متتالية وأحداث بنفس الطابع الزمني.
- Query قبل/عند/بعد transition.
- تصحيح عملية ثم تصحيح التصحيح.
- replay مكرر وإعادة ترتيب فاسدة.
- snapshot/restore وSQLite close/reopen.
- تواريخ month/year/unknown/conflicting.
- عمليات invalid/no-op/inverted.

## 5. شروط الرفض Kill Criteria
- يلزم rewrite للتاريخ المنشور أو حذف نسخ قائمة.
- لا يمكن استرجاع معتقد سابق.
- يحوّل المجهول إلى تاريخ دقيق.
- يحسم تعارضًا قانونيًا بخوارزمية ترتيب صامتة.
- يكسر C1 أو rights invariants دون إثبات بديل آمن.

## 6. مخرج POC
جدول مقارنة بنتائج فعلية: scenario، expected، actual، pass/fail، تكلفة migration، توصية. ثم نقل القرار إلى Decision Register قبل التنفيذ الكامل.
