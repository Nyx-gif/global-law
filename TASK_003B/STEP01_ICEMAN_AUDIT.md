PROJECT: Temporal Legal Intelligence Engine (global-law / temporal-engine)
AGENT: Iceman Contributor (Security Audit)
STATUS: DONE
NEED: لا شيء من المالك

# STEP01_ICEMAN_AUDIT.md

تدقيق أمني/سلامة مستقل للـ diff غير الملتزم على الفرع `fix/task-003b-temporal-integrity` (`3dbc3ebe9e4`) في `global-law/`. لا تعديل كود/اختبارات، لا commit/push/PR، لا بيانات حقيقية. synthetic فقط.

## نطاق الدليل المُعايَن

- `git status --short` (في `/media/shehab/DATA/Temporal/global-law`): ثلاث ملفات معدلة (`temporal-engine/src/temporal_engine/query.py`, `temporal-engine/src/temporal_engine/temporal.py`, `temporal-engine/tests/test_task003b_temporal_integrity.py`) وملفان غير متعقبين تحت `TASK_003B/` (`STEP01_DIRECTOR_DECISION.md`, `STEP01_RESEARCH_REPORT.md`) — لا توجد ملفات أخرى معدلة في شجرة المصدر.
- `git diff --unified=5` الكامل: +238/-18 سطر عبر الملفات الثلاث فقط (helper + باراميتر + استبدال inline check + كلاس اختبارات جديد). لا تبعيات جديدة، لا سكربتات/CI، لا ملفات شبكة/تخزين/صلاحيات.
- الملفات المرجعية المقروءة: `TASK_003B/STEP01_DIRECTOR_DECISION.md` (§2.5, §4.1-4.4, §5 CASE 9-12, §6-§7), `TASK_003B/STEP01_RESEARCH_REPORT.md`, وسياق المصدر الكامل حول `version_at`/`_from_selection`/wrappers/اختبارات.

## إعادة تشغيل الحزمة (أساس قبل/بعد)

| الحالة | الأمر | النتيجة المقروءة |
|---|---|---|
| قبل (HEAD بدون diff) | `PYTHONPATH=temporal-engine/src python3 -m unittest discover -s temporal-engine/tests` (شُغّل على نسخة مؤقتة في `/tmp` أعيد فيها نسخ `temporal-engine/` مع إعادة ملفات الثلاثة إلى `HEAD` + ربط `TASK_003_A` للحفاظ على سلوك `REPO_ROOT`؛ بدون لمس شجرة العمل) | `Ran 409 tests in 0.457s` / `OK` |
| بعد (شجرة العمل الحالية بالـ diff) | `PYTHONPATH=temporal-engine/src python3 -m unittest discover -s temporal-engine/tests` (من `global-law/`) | `Ran 425 tests in 0.510s` / `OK` |
| بعد (مستهدف) | `PYTHONPATH=temporal-engine/src python3 -m unittest discover -s temporal-engine/tests -p 'test_task003b_temporal_integrity.py'` | `Ran 69 tests in 0.139s` / `OK` |
| بعد (مستهدف) | `PYTHONPATH=temporal-engine/src python3 -m unittest discover -s temporal-engine/tests -p 'test_query_api.py'` | `Ran 9 tests in 0.001s` / `OK` |

دلتا العدد (+16) يطابق 16 اختباراً جديداً في `F6DirectVersionAtLegacyDowngrade` (CASE 1-7, 9a-c, 10a-c, 11a-b, 12). لم تُعدل اختبارات قائمة.

## ملخص الحكم

- لا توجد ملاحظات **CRITICAL / HIGH / MEDIUM**.
- توجد ملاحظات **LOW / INFORMATIONAL** فقط (انظر السجل). كلها fail-loud أو ضمن حدود القرار الموثقة §4.4/§7.

**حكم نهائي:** لا شيء يمنع إغلاق الخطوة 1 (F6/D2) من منظور أمني/سلامة على هذا الـ diff. شرط الإغلاق يبقى تنفيذ/إثبات بوابة المالك والقرار الخارجي (`NOT_READY_BLOCKED` / `OWNER_DATA_AND_EVIDENCE_GATE`) كما هو في القرار؛ هذا التدقيق لا يغيّره.

## سجل الملاحظات

### ICM-F6-001 — LOW (موثوقية واجهة): `operations=None` لا يُعامل كـ "لا سياق" بل ينهار `TypeError`

- **الموقع:** `temporal-engine/src/temporal_engine/temporal.py:651-672` (`_legacy_operation_precedes`) + التوقيع `temporal.py:891` (`operations: Sequence[AmendmentOperation] = ()`).
- **الدليل:** استدعاء حي (synthetic) على الشجرة الحالية:
  - `provision_at([v2], "p1", date(2023,1,1), operations=None)` → `TypeError: 'NoneType' object is not iterable` (من `temporal.py:666` أي تكرار `for op in operations`).
- **مقارنة النمط القائم:** `known_evidence_ids` في نفس الدالة له مسار صريح لـ `None` (`temporal.py:1168-1171`: `if ... known_evidence_ids is not None: ...`) ويُعامل غيابه كـ "لا تحقق"، بينما `operations` لا يملك نفس الحارس.
- **سيناريو التأثير:** مستدعٍ يمرر `operations=None` (خلطاً مع نمط `known_evidence_ids=None`) يحصل على تعطل وقت الاستعلام بدل نتيجة آمنة/حتمية. التأثير موثوقية/توافر (fail-loud) وليس تجاوزاً صامتاً إلى `EXACT`.
- **تصنيف:** LOW — لا ينتج ادعاء `EXACT` خاطئ؛ السلوك fail-loud ومتسق مع غياب التحقق العام على شكل المدخلات في باقي الـ API، لكنه غير متسق مع باراميتر `known_evidence_ids` المجاور. ليس ضمن حدود §7 بل سلوك واجهة جانبي؛ لا يحجب الإغلاق لأنه لا يفتح مساراً صامتاً.

### ICM-F6-002 — LOW (موثوقية/متانة): عناصر عمليات مشوهة تُسقط الاستعلام (fail-loud) بلا تحقق شكلي

- **الموقع:** `temporal-engine/src/temporal_engine/temporal.py:666-671`.
- **الدليل (استدعاءات حية synthetic):**
  - عنصر بلا `target_id` → `AttributeError: 'Bad' object has no attribute 'target_id'`.
  - عنصر بلا `effective_date` → `AttributeError: 'Bad2' object has no attribute 'effective_date'`.
  - عنصر بـ `effective_date=None` → `AttributeError: 'NoneType' object has no attribute 'knowledge'` (من داخل `is_known`).
  - `operations="abc"` (iterable خاطئ النوع) → `AttributeError: 'str' object has no attribute 'target_id'`.
  - بالمقابل: `effective_date` معروف لكن `value=None` لا يُخفض (يعيد `EXACT`) لأن `is_known()` تعيد False والحارس `value is not None` موجود (`temporal.py:669-671`).
- **مقارنة النمط القائم:** الحارس القديم داخل `query.py` (الذي استُبدل) كان يصل إلى نفس الحقول بنفس الافتراضات (`op.target_id`, `is_known(op.effective_date)`, `op.effective_date.value`) — السلوك مكافئ قبل/بعد.
- **تصنيف:** LOW (موثوقية). لا يوجد مسار silent-misclassification إلى `EXACT`؛ الأنماط المشوهة تفشل loudly. اتساق مع بقية الـ API التي تعتمد عقود نوع الـ dataclass ولا تتحقق runtime من كل عنصر.

### ICM-F6-003 — INFORMATIONAL (حدود موثقة §4.4/R4): محور النظام مع تاريخ قانوني مجهول لا يُخفض حتى مع عملية legacy

- **الموقع:** `temporal.py:663-665` (رجوع مبكر عندما `legal_date is None`) + اختيار المحور `temporal.py:900-960`/منطق `as_of`.
- **الدليل (probe synthetic):**
  - `version_at([...], legal_date=None, transaction_time=2024-06-01Z, axis=SYSTEM_TRANSACTION_TIME, operations=[legacy recorded_at=None, effective 2021-01-01])` → `EXACT` (نفس النتيجة بدون operations).
  - نفس الحالة على محور القانون مع `legal_date=None` تعيد `UNKNOWN_EFFECTIVE_DATE` مبكراً (مسار مختلف).
- **المرجع:** القرار §4.4 R4 يذكر صراحة: "The guard fires on both axes whenever a legal date is known (`as_of is not None`); on `SYSTEM_TRANSACTION_TIME` with `legal_date=None` it does not." و§6 يسميه ضمن الحدود المراقبة.
- **تصنيف:** INFORMATIONAL — فجوة صامتة محتملة نظرياً لكنها ضمن حدود القرار الموثقة صراحة؛ لا تُصنف عيباً تنفيذياً خارج D2.

### ICM-F6-004 — INFORMATIONAL (حدود موثقة §7/تصميم): omission الافتراضي `operations=()` يبقي فجوة EXACT عند عدم تمرير السياق

- **الموقع:** `temporal.py:891` (default `()`)، `temporal.py:700-705` (docstring يصرّح بالدلالة)، `temporal.py:1215-1310` (wrappers تمرر `**kwargs`).
- **الدليل:**
  - `provision_at` بدون `operations` يعيد `EXACT` في وجود legacy op (CASE 4 يثبّت هذا). `instrument_at` نفس الشيء: بدون operations = `EXACT`؛ مع operations = `PARTIALLY_RECONSTRUCTED` (probe synthetic مؤكد).
  - CASE 12 (`tests/test_task003b_temporal_integrity.py:1009-1042`) يمسح `src/temporal_engine/*.py` غير `temporal.py` ويطلب كلمة `operations=` في أي استدعاء مباشر لأسماء المحددات؛ الاستثناء الوحيد المصرّح به هو `query.py:99` (`selection = provision_at(self.versions, provision_id, _coerce_date(legal_date), transaction_time)`) لأن المحرك يطبق الحارس في `_from_selection` (`query.py:193-227`) بنفس الـ predicate.
  - لا توجد استدعاءات محددات خارج `src/temporal_engine/` و`tests/` (بحث `grep` على `*.py`).
- **تصنيف:** INFORMATIONAL — الخطر معروف ومقبول تصميمياً في D2 (§4.1/§6/§7)؛ الحماية العملية هي CASE 12 + docstring + توحيد المحرك. ليس انحرافاً تنفيذياً عن القرار.

### ICM-F6-005 — INFORMATIONAL (غطاء اختبار/حراسة): CASE 12 حراسة fail-loud لكنها محدودة النطاق وهشّة على رقم السطر

- **الموقع:** `temporal-engine/tests/test_task003b_temporal_integrity.py:1009-1042`.
- **الدليل:**
  - التحليل AST فقط (`ast.parse` + `ast.walk`) دون تنفيذ كود؛ قراءة ملفات عبر `Path(__file__).resolve().parents[1] / "src" / "temporal_engine"` ثم `glob("*.py")` غير تعاودي؛ لا اعتماد على cwd؛ لا مسار مستخدم؛ لا كتابة. (يطابق سؤال 3.)
  - يطابق أسماء الدوال المجردة/الصفات (`version_at|provision_at|at_legal_time|at_system_time|version_at_legal_time|version_at_transaction_time|instrument_at`) ويعتبر وجود الكلمة المفتاحية `operations` كافياً (حتى `operations=()` يمر) — وهذا متسق مع قرار D2/C2.
  - الاستثناء مربوط بهوية `query.py` + رقم السطر `99` (`query.py:99` مؤكد أنه استدعاء `provision_at` داخل `retrieve_provision_as_of`). أي تحريك للسطر سيُفشل الاختبار (false-positive fail-loud) لا silent pass.
  - لا يمسح `temporal.py` نفسه، ولا خارج `src/temporal_engine/`، ولا يستدعي دلالات aliasing ديناميكية. لا توجد حزمة فرعية تحت `src/temporal_engine/` حالياً (مجلد واحد فقط).
- **تصنيف:** INFORMATIONAL — ليس عيباً أمنياً؛ أداة حراسة محافظة (تفشل بصخب لا بصمت).

### ICM-F6-006 — INFORMATIONAL (معمارية): أول استيراد خاص عابر للوحدات داخل الحزمة

- **الموقع:** `temporal-engine/src/temporal_engine/query.py:24` يستورد `_legacy_operation_precedes` من `.temporal`؛ التعريف في `temporal.py:651`.
- **الدليل:**
  - بحث `grep` عن `from .temporal import _` / `from .amendments import _` / `from .query import _` داخل `src/temporal_engine/` لم يعطِ مطابقات أخرى (هذا أول استيراد خاص عابر للوحدات في المصدر).
  - لا دورة اعتماد: `temporal.py` يستورد من `.domain` فقط (رأس الملف `temporal.py:1-60`)، و`query.py` يستورد من `.temporal` كما كان سابقاً.
  - الدالة pure predicate بدون I/O/حالة عالمية؛ اسمها خاص لكن القرار §4.3 أمر بهذا التوحيد حرفياً.
- **تصنيف:** INFORMATIONAL — حدود أسلوب/encapsulation، لا خطر أمني ولا دورة. قرار متعمّد وموثق.

## إجابات مباشرة على أسئلة التدقيق المطلوبة

1. **تدهور أمني/سلامة؟** لم يُرصد. الـ helper pure (لا I/O، لا شبكة، لا تنفيذ ديناميكي، لا أسرار، لا logging). أسبقية الأدلة قبل legacy محفوظة في المسارين: `temporal.py` يضع كتلة evidence عند `1168-1175` ثم كتلة legacy عند `1176-1184` وكلاهما مشروط بـ `uncertainty == EXACT`; و`query.py` يبقي legacy كـ `elif` أخير بعد كتل evidence (`202-216` ثم `217-225`). CASE 11a/11b يثبتان عدم انقلاب الأولوية.
2. **متانة الواجهة (`operations=None` / عناصر ناقصة):** crash fail-loud (TypeError/AttributeError) وليس نتيجة صامتة خاطئة؛ متسق مع سلوك الحارس القديم ومع نمط الـ API القائم على dataclass contracts، لكنه غير متسق مع `known_evidence_ids=None`. مصنّف LOW (موثوقية) لا أمني.
3. **CASE 12 وpath traversal/تنفيذ/cwd:** لا traversal (مسار ثابت من `__file__` + `glob("*.py")` غير تعاودي داخل مجلد واحد)، لا تنفيذ كود (AST parse فقط)، لا اعتماد cwd. آمن ضمن هدفه.
4. **استيراد خاص عابر للوحدات:** أول حالة في المصدر؛ لا دورة؛ قرار §4.3. INFORMATIONAL.
5. **تبعية/شبكة/تخزين/حقوق-Auth-API/أسرار:** لا شيء جديد في الـ diff. لم يُرصد.
6. **ادعاءات EXACT صامتة متبقية:** المسار العام عبر `version_at` موحّد (نقطة اختناق وحيدة لإنشاء `VersionSelection` في `temporal.py:959/1014/1184`). `instrument_at` يرث الإصلاح عبر `**kwargs` ويعمل عند تمرير `operations` (probe). الفجوات المتبقية هي: omission الافتراضي (ICM-F6-004) وR4 محور النظام/تاريخ قانوني مجهول (ICM-F6-003) — كلاهما ضمن حدود D2 الموثقة §4.4/§7، لذا INFORMATIONAL.

## القيود المتبقية (غير مُسدَّاة بهذا التدقيق/الخطوة)

- H1/H2/F7/F11/R3 و`QueryResult.reason` pre-existing quirk خارج النطاق (القرار §7) — لم تُفحص كتغييرات مطلوبة.
- لم تُجرَ أي مراجعة حقوق/ترخيص بيانات أو بوابة مالك؛ `NOT_READY_BLOCKED` و`OWNER_DATA_AND_EVIDENCE_GATE` بلا تغيير.

## Verdict

**PASS WITH INFORMATIONAL/LOW NOTES.** لا ملاحظات CRITICAL/HIGH/MEDIUM. لا شيء في هذا الـ diff يفتح حقناً/تجاوز صلاحية/تسريب أسرار أو يُنتج `EXACT` صامتاً خارج الحدود الموثقة للقرار D2. إغلاق الخطوة 1 ممكن تقنياً من منظور هذا التدقيق الأمني/السلامة، مع بقاء قيود القرار والبوابة كما هي.
