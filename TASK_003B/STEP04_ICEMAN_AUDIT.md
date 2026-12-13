PROJECT: Temporal Legal Intelligence Engine (global-law / temporal-engine)
AGENT: Iceman Contributor (independent security/architecture audit, STEP04 / events D5)
STATUS: تم — تدقيق قراءة فقط؛ لا تعديل كود/اختبارات/commits
NEED: لا شيء من المالك

# STEP04_ICEMAN_AUDIT.md

نطاق التدقيق: شريحة STEP04 (D5) غير المـcommitted فوق طبقات STEP01–STEP03 على HEAD `3dbc3ebe9e4` (فرع `fix/task-003b-temporal-integrity`). لم أعدّل أي ملف مصدر/اختبار. هذا التقرير هو الملف الجديد الوحيد.

## منهجية الأدلة

- قرأت القرار: [`TASK_003B/STEP04_DIRECTOR_DECISION.md`](TASK_003B/STEP04_DIRECTOR_DECISION.md) وتقرير البحث [`TASK_003B/STEP04_EVENTS_RESEARCH_REPORT.md`](TASK_003B/STEP04_EVENTS_RESEARCH_REPORT.md) (§2.5، §8).
- قرأت الـdiff الفعلي (`git diff --unified=5 -- <4 ملفات>`) وقرأت الملفات الحالية كاملة/مقاطعها: [`temporal-engine/src/temporal_engine/commencement.py`](../temporal-engine/src/temporal_engine/commencement.py)، [`temporal-engine/src/temporal_engine/domain.py`](../temporal-engine/src/temporal_engine/domain.py):598-625، [`temporal-engine/src/temporal_engine/temporal.py`](../temporal-engine/src/temporal_engine/temporal.py):663-775,985-1040,1280-1325,1310-1415، [`temporal-engine/src/temporal_engine/amendments.py`](../temporal-engine/src/temporal_engine/amendments.py):52-86,1180-1435,1810-1825، [`temporal-engine/src/temporal_engine/query.py`](../temporal-engine/src/temporal_engine/query.py):1-40,85-105,210-235، واختبارات STEP04/STEP02/STEP03/التكامل.
- أعدت تشغيل الأساس بنفسي: `PYTHONPATH=temporal-engine/src python3 -m unittest discover -s temporal-engine/tests` → `Ran 485 tests in 0.747s` / `OK`.
- أعدت تشغيل `F6Case12AuditV2.test_a12_6_exactly_one_exemption_on_real_tree` منفرداً → `Ran 1 test ... OK`.
- تحققت من تجميد السطر 99 مقابل HEAD: `git show HEAD:temporal-engine/src/temporal_engine/query.py` سطر 99 = الحالي بايتياً (`selection = provision_at(self.versions, provision_id, _coerce_date(legal_date), transaction_time)` بدون `operations`/`commencements`).
- تشغيل مجسات قراءة فقط (بدون تغيير كود) على الكود الحالي لتثبيت سلوك التباعد المذكور في السؤال 1/2.

## تمييز طبقة STEP04 عن STEP01–STEP03 (ضمن نفس الـdiff غير المـcommitted)

الـdiff ضد HEAD يخلط STEP01–STEP03 مع STEP04 لأنهم غير مـcommitted معاً. حدود STEP04 الفعلية (مطابقة لـ §4/§6 من القرار):

| طبقة | دليل/ملفات مميزة | الحالة |
|---|---|---|
| STEP01/F6 (سابق) | `_require_operations`، `_legacy_operation_precedes`، كتلة خفض F6 في [`temporal.py:1285-1293`](../temporal-engine/src/temporal_engine/temporal.py):1285-1293 و [`query.py:219-227`](../temporal-engine/src/temporal_engine/query.py):219-227، ماسح CASE12 v2 واختبارات F6/D2b في `test_task003b_temporal_integrity.py` | خارج نطاق STEP04 (موجود في diff لكنه ليس دلتا D5). |
| STEP02/H1 (سابق) | نقل البوابة إلى [`commencement.py`](../temporal-engine/src/temporal_engine/commencement.py) كوحدة مستقلة، `_correction_gate_relevant`/`commencement_uncertainty`، أسلاك H1 الأساسية | أساس موجود؛ STEP04 يعدّل داخله. |
| STEP03/H1S2 (سابق) | منطق correction-gate relevance في [`temporal.py:703-743`](../temporal-engine/src/temporal_engine/temporal.py):703-743 + `test_step03_h1s2_correction_parity.py` | خارج نطاق STEP04. |
| **STEP04/D5 (محور التدقيق)** | `CommencementEvent.recorded_at` + `__post_init__` ([`domain.py:610-619`](../temporal-engine/src/temporal_engine/domain.py):610-619)؛ فلترة recorded_at في البوابة ([`commencement.py:111-119`](../temporal-engine/src/temporal_engine/commencement.py):111-119) وتحديث docstring؛ `_require_commencements` ([`temporal.py:663-669`](../temporal-engine/src/temporal_engine/temporal.py):663-669) وتمرير `commencements` عبر `commencement_uncertainty`/`version_at`/wrappers/engine؛ `known_at` + فلترة أحداث في `commencement_of` ([`amendments.py:1190,1204-1206,1221-1229,1819`](../temporal-engine/src/temporal_engine/amendments.py):1190,1204-1206,1221-1229,1819)؛ استيراد `ensure_utc` في amendments؛ plumbing في [`query.py:22,24,91,93,220-225`](../temporal-engine/src/temporal_engine/query.py):22,24,91,93,220-225؛ `test_step04_events_recorded_at.py`. | **هذا هو STEP04**. |

ملاحظة طبقية: `commencement.py` ملف جديد غير متعقب (كله يظهر كإضافة)، لكن جسمه = نقل STEP02 + دلتا STEP04 (السطور 111–119 والتوثيق المرتبط بالحدث). لا يوجد تعديل في `_merge_correction`/`_gate_for`.

## سجل النتائج

### ICEMAN-STEP04-01 — تباعد دلالي بين البوابة و`commencement_of` عند `recorded_at=None` في سيناريو مختلط (هدف واحد، أكثر من مصدر)
- **الشدة:** MEDIUM
- **الموقع:** [`commencement.py:111-119`](../temporal-engine/src/temporal_engine/commencement.py):111-119، [`commencement.py:140-144`](../temporal-engine/src/temporal_engine/commencement.py):140-144 مقابل [`amendments.py:1221-1229`](../temporal-engine/src/temporal_engine/amendments.py):1221-1229، [`amendments.py:1349-1375`](../temporal-engine/src/temporal_engine/amendments.py):1349-1375.
- **الدليل (مجس قراءة فقط):**
  - حالة A (حدث واحد `recorded_at=None`): البوابة = `UNKNOWN_COMMENCEMENT`؛ `commencement_of` = `MISSING_COMMENCEMENT` (فرق تسمية/صنف، نفس أثر "غير مثبت").
  - حالة B (حدث معروف بتاريخ مسجل صالح + حدث آخر لنفس الهدف `recorded_at=None`): البوابة = `UNKNOWN_COMMENCEMENT` (يحسم `bad_status` قبل `known_dates`، `commencement.py:140-142`)؛ `commencement_of` = `KNOWN_COMMENCED` بتاريخ 2023-01-01 لأن `missing_flag` يُضبط لكن لا يُفحص قبل مسار `known_dates` (`amendments.py:1349`).
  - حالة G (استدلال كود): حقل أداة/تشريع معروف + حدث `recorded_at=None` يعطي نفس نمط التباعد؛ `commencement_of` يقرأ حقول instrument/amendment (§3 في الدالة) بينما البوابة لا تنظر إلا للأحداث/العمليات.
- **التقييم:** البوابة محافظة كما هو مقصود ("Unknown system time is a gap..." تعليق `commencement.py:114-116`) وتُسقِط الهدف كله عند recorded_at=None — وهذا معلن في البحث §8 ("downgrades the whole target... conservative by construction"). التباعد مع `commencement_of` للحالة G معلن في §8 ("can still report `KNOWN_COMMENCED` from instrument/amendment fields while the gate reports `UNKNOWN_COMMENCEMENT`"). **غير المعلن صراحةً** هو حالة B (حدث آخر معروف + حدث unknown-recorded-time لنفس الهدف): `commencement_of` قد يصرّح `KNOWN_COMMENCED` بينما بوابة الاختيار/الـreplay gate ترفض EXACT. الأثر الأمني على محددات EXACT محدود (البوابة هي التي تمنع false-EXACT)، لكن ملخص replay/`commencement_status` قد يضلّل مستهلكاً يقرأ `commencement_of` وحده.
- **الحكم:** لا يثبت false-EXACT في المحدد؛ لكنه فجوة اتساق دلالي تستحق تثبيتاً صريحاً (اختبار/قرار) قبل أي مستهلك يعتمد `commencement_of` كمصدر وحيد مكافئ للبوابة.

### ICEMAN-STEP04-02 — عدم تماثل تحمل duck-typed event بلا حقل `recorded_at` (بوابة تخفّض، `commencement_of` ينهار)
- **الشدة:** LOW
- **الموقع:** [`commencement.py:112`](../temporal-engine/src/temporal_engine/commencement.py):112 (`getattr(ev, "recorded_at", None)`) مقابل [`amendments.py:1221`](../temporal-engine/src/temporal_engine/amendments.py):1221 (`if ev.recorded_at is None:` وصول مباشر).
- **الدليل (مجس):** كائن يشبه الحدث بلا سمة `recorded_at` ⇒ `commencement_gate` يعيده `UNKNOWN_COMMENCEMENT` (محافظ، لا كراش)؛ `commencement_of` يرفع `AttributeError: 'DuckEvent' object has no attribute 'recorded_at'`.
- **التقييم:** النوع المصرّح `Sequence[CommencementEvent]` و`CommencementEvent` frozen dataclass يحوي الحقل دائماً (افتراضي None)، لذا لا مسار بناء حالي مكشوف. لكن الأسلوبين غير متسقين داخل نفس الشريحة؛ وأي duck/نسخة قديمة عابرة ستُعامل بشكل مختلف بين البابين. ليس كسر إنشاءات قائمة مثبتاً.

### ICEMAN-STEP04-03 — حارس `commencements=None` لا يغطي `commencement_uncertainty`/`commencement_gate` مباشرة (TypeError خام)
- **الشدة:** LOW
- **الموقع:** [`temporal.py:663-669`](../temporal-engine/src/temporal_engine/temporal.py):663-669 (الحارس موجود)، [`temporal.py:1030-1033`](../temporal-engine/src/temporal_engine/temporal.py):1030-1033، [`query.py:93`](../temporal-engine/src/temporal_engine/query.py):93 (نقاط الحراسة الفعلية)؛ لكن [`temporal.py:746-775`](../temporal-engine/src/temporal_engine/temporal.py):746-775 (`commencement_uncertainty`) يمرر القيمة مباشرة إلى `commencement_gate`.
- **الدليل (مجس):** `commencement_uncertainty('p1', [], None)` ⇒ `TypeError: 'NoneType' object is not iterable` (ليس `ValueError` النظيفة التي تسمّي `commencements=()`). 
- **التقييم:** القرار §4.4 طلب الحارس عند `version_at` وengine init فقط، وهذا متحقق. الدوال الأدنى مستوى تبقى أقل صرامة؛ الفجوة معلوماتية ما لم يصبح `commencement_uncertainty` حدّاً عاماً مستدعاً خارج المسارين المحروسين.

### ICEMAN-STEP04-04 — CASE12 يفرض `operations=` لا `commencements=` (فجوة تدقيق تماثلية)
- **الشدة:** INFORMATIONAL
- **الموقع:** [`tests/test_task003b_temporal_integrity.py:850-945`](../temporal-engine/tests/test_task003b_temporal_integrity.py):850-945 (`_scan_selector_calls` يفحص غياب `operations` فقط)؛ [`query.py:99`](../temporal-engine/src/temporal_engine/query.py):99 معفى ومقصود.
- **الدليل:** استدعاء محدد جديد يمرر `operations=` لكنه ينسى `commencements=` لن يُمسك بواسطة CASE12. حالياً لا يوجد مسار إنتاجي جديد: line 99 معفى ولا يمرر أيّاً منهما، و`_from_selection` يطبق البوابة بنفسه ([`query.py:220-231`](../temporal-engine/src/temporal_engine/query.py):220-231) لذا عدم تمرير `commencements` إلى provision_at@99 مقصود وآمن.
- **التقييم:** ليس عيب STEP04 بحد ذاته؛ هو حدّ لنطاق تدقيق CASE12 القائم (المصمم لـ F6).

### ICEMAN-STEP04-05 — قاعدة co-change (gate ↔ commencement_of) موثقة في القرار لا في الكود
- **الشدة:** INFORMATIONAL
- **الموقع:** لا تعليق co-change في [`commencement.py`](../temporal-engine/src/temporal_engine/commencement.py) أو [`amendments.py:1180-1229`](../temporal-engine/src/temporal_engine/amendments.py):1180-1229؛ القرار §2 يصرّح "No `_merge_correction` code is touched..." والبحث §5/§8 يصف التباعدات.
- **الدليل:** `git diff` لا يحتوي `merge_correction`/`_gate_for`. تأكيد grep = لا نتائج.
- **التقييم:** فجوة توثيق فقط؛ الخطر مستقبلي (تعديل gate دون إعادة تحقق commencement_of). القرار يغطي الشريحة الحالية.

## إجابات مباشرة على أسئلة التدقيق (1–7)

1. **دلالة None في البوابة:** `None recorded_at` ⇒ `_consider(None)` ⇒ `UNKNOWN_COMMENCEMENT` ([`commencement.py:113-119`](../temporal-engine/src/temporal_engine/commencement.py):113-119)، و`bad_status` يسبق `known_dates` في الإرجاع ([`commencement.py:140-144`](../temporal-engine/src/temporal_engine/commencement.py):140-144)، كما أن الأحداث تُعالج قبل العمليات. هذا محافظ ومعلن (تعليق F6-analogy + §8). لكنه يُخفّض الهدف كله حتى مع حدث معروف آخر (مثبت بالمجس B) — محافظ زائد لكنه معلن في §8. **التباعد مع `commencement_of`:** `commencement_of` يضع `missing_flag=True` لـ None-recorded_at ثم قد يعود `KNOWN_COMMENCED` إذا وُجد known_date من حدث/عملية/حقل أداة ([`amendments.py:1221-1223,1349-1375`](../temporal-engine/src/temporal_engine/amendments.py):1221-1223,1349-1375). حالة instrument-fields معلنة في §8؛ حالة "حدث جيد + حدث بلا recorded_at" غير مصرّح بها نصاً (انظر ICEMAN-STEP04-01).
2. **فلترة known_at:** المقارنة `>` صارمة وليست `>=` ([`commencement.py:117`](../temporal-engine/src/temporal_engine/commencement.py):117، [`amendments.py:1224`](../temporal-engine/src/temporal_engine/amendments.py):1224)؛ اختبار `ae8c` يثبت حد القطع. `ensure_utc` يرفض naive بـ `ValueError` ويرفض non-datetime بـ `AttributeError` (fail-loud، لا bypass صامت) ويطبّع aware offset. ترتيب الفحص: None يُفحص قبل `ensure_utc` في الموضعين (gate: 113 ثم 117؛ commencement_of: 1221 ثم 1224). `getattr` في البوابة يعطي downgrade محافظ لكائن بلا حقل؛ الوصول المباشر في `commencement_of` يعطي crash (ICEMAN-STEP04-02).
3. **حارس الحدود:** `_require_commencements` بعد `_require_operations` مباشرة في `version_at` ([`temporal.py:1030-1033`](../temporal-engine/src/temporal_engine/temporal.py):1030-1033) قبل بناء `seq`/أي اختيار ⇒ يرفع حتى مع versions فارغة (ومثبت بنمط `ae10`). في المحرك على السطر 93 قبل `tuple()` ([`query.py:93`](../temporal-engine/src/temporal_engine/query.py):93). الرسالة تسمي `None` و`commencements=()` ([`temporal.py:665-669`](../temporal-engine/src/temporal_engine/temporal.py):665-669). wrappers الستة تمرر `**kwargs` فعلاً ([`temporal.py:1319-1408`](../temporal-engine/src/temporal_engine/temporal.py):1319-1408)؛ `ae10` يغطي version_at/provision_at/at_legal_time/instrument_at/engine + يقبل ()/[] (لا يغطي مباشرة version_at_legal_time/version_at_transaction_time/at_system_time لكنهم تفويض مباشر). دلالة `()` كـ"لا سياق" متسقة مع `operations=()` (وكلاهما يُقبل ويُحوَّل إلى tuple فارغ).
4. **قفل الأسطر/CASE12:** 22/24/91/93 تعديلات داخل نفس السطر (مؤكد بالقراءة). كتلة 220–224 أضيف فيها سطر `self.commencements,` (السطر الجديد 223) فانزاحت بقية الكتلة +1 — وهذا معلن في قرار §4.3 ("+1 below 99") ولا يمس 99. السطر 99 مطابق بايتياً لـ HEAD (محقق). `test_a12_6` PASS منفرداً؛ baseline كامل 485 PASS (يشمل a12_7 وcase12). لا استدعاء محدد جديد فوق 99. CASE12 يفحص غياب `operations=` فقط وليس `commencements=`؛ عدم تمرير `self.commencements` إلى `provision_at`@99 مقصود وآمن لأن `_from_selection` يطبق البوابة بنفسه ([`query.py:220-231`](../temporal-engine/src/temporal_engine/query.py):220-231).
5. **نموذج domain:** `__post_init__` يطبّع aware offset عبر `ensure_utc` ويرفض naive/non-datetime بـ `ValueError("CommencementEvent.recorded_at must be a timezone-aware datetime")` ([`domain.py:612-619`](../temporal-engine/src/temporal_engine/domain.py):612-619، مثبت بالمجس و`ae7`). الحقل آخر وبافتراضي None فلا كسر إنشاءات. الكائن frozen dataclass ⇒ مساواة/hashing تشمل `recorded_at`؛ حدثان يختلفان فيه فقط غير متساويين (مثبت بـ `ae7`) — دلالة مقصودة ومتسقة مع "حقيقة نظام زمن مختلفة". لا عمود تخزين/قراءة/كتابة لـ `CommencementEvent.recorded_at`؛ `storage.py` يذكر `commencement_events` فقط كاسم جدول في قائمة (`storage.py:225`) ولا يسرّد/يفك تسلسل الحدث.
6. **قاعدة co-change:** لا أثر لـ `_merge_correction`/`_gate_for` في diff (grep فارغ). القاعدة (أي تعديل مستقبلي على commencement_gate يعيد التحقق من commencement_of) غير موثقة في الكود، فقط في القرار/البحث (ICEMAN-STEP04-05).
7. **تبعية/شبكة/أسرار/bقايا:** لا تبعيات/شبكة/أسرار/API جديدة في diff (استيرادات stdlib/داخلية فقط). البقايا المعلنة في البحث §8: condition مُتجاهل في البوابة (مؤكد كودياً: البوابة لا تقرأ condition)، cutoff mismatch، recorded_at=None يخفض الهدف كله — كلها مطابقة للسلوك. **لكن** "موصوفة بصدق في docstrings الكود" جزئياً فقط: docstring البوابة يذكر unknown-recorded-time وفلترة cutoff؛ ولا يذكر صراحة "يُسقط الهدف كله حتى مع مصدر آخر معروف" ولا تباعده مع `commencement_of`. docstring `commencement_of` يذكر "unknown recorded time is missing" لكنه لا يذكر التباعد مع بوابة UNKNOWN. التباعدات موثقة في القرار/البحث أكثر من الكود.

## ما لم يُرصد (ضمن نطاق STEP04)

- لا تعديل على `_merge_correction`/`_gate_for`/مسار الدمج.
- لا استدعاء محدد جديد فوق السطر 99؛ line 99 بايتياً ثابت.
- لا تغيير واجهة API/OpenAPI/ingestion/connector/تخزين/مهاجرات.
- `ensure_utc` مستورد من موطنه `domain` في amendments (لا دورة import).
- لا أدلة على كتابة شبكة/أسرار/تبعية جديدة.

## الحكم النهائي (لإغلاق الشريحة)

**لا يوجد مانع أمني/معماري CRITICAL/HIGH مُثبت يمنع إغلاق STEP04-D5** ضمن حدود ما أُعلن (model+gate+channel+commencement_of filtering، بدون storage/API).

**لكن يوجد قيدان يجب حملهما كسجل صريح قبل الإغلاق/الخطوة التالية:**
1. **MEDIUM (ICEMAN-STEP04-01):** تباعد دلالي حقيقي في حالة مختلطة (حدث معروف + حدث unknown-recorded_at لنفس الهدف): البوابة تمنع false-EXACT (محافظ)، بينما `commencement_of` قد يُرجع `KNOWN_COMMENCED`. هذا لا يكسر شرط الأمان selector-side، لكنه يعني أن `commencement_of` ليس مرآة مطابقة للبوابة في هذا السيناريو؛ التوثيق الحالي يذكر حالة instrument-fields ولا يذكر هذه الحالة صراحة.
2. **LOW (ICEMAN-STEP04-02/03):** عدم تماثل duck-typing (`getattr` مقابل وصول مباشر) + حارس None غير موحّد على `commencement_uncertainty` مباشرة.

**توصية إغلاق:** يُغلق STEP04-D5 تقنياً (الاختبارات 485 خضراء، line-lock سليم، الحارس في نقاط الحدود المطلوبة موجود) مع تسجيل ICEMAN-STEP04-01 كبقية معلنة يجب أن تُحسم نصّاً/اختباراً إذا أصبح `commencement_of` مصدراً مُستهلكاً مستقلاً مكافئاً للبوابة.
