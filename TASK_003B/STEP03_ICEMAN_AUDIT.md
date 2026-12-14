PROJECT: Temporal Legal Intelligence Engine (global-law / temporal-engine)
AGENT: Iceman Contributor (Security/Architecture Audit, STEP03 / H1 slice 2 / D4)
STATUS: تم — تدقيق قراءة فقط (لا تعديل كود/اختبارات، لا commit/push/PR)
NEED: لا شيء من المالك. قرار الإغلاق يبقى للـ lead بعد مراجعة هذا التقرير.

# STEP03_ICEMAN_AUDIT.md

## 0) نطاق التدقيق ومنهجية الأدلة

- التدقيق قراءة فقط؛ لم أعدّل أي ملف مصدر/اختبار. الملف الوحيد المُنشأ هو هذا التقرير.
- مرجع القرار: `TASK_003B/STEP03_DIRECTOR_DECISION.md` (§1-§8، خصوصاً §4.2/§4.3/§4.5/§5/§6.1/§7).
- مرجع البحث: `TASK_003B/STEP03_H1S2_RESEARCH_REPORT.md` (مصفوفة D0–D15).
- الأدلة المادية: diff الفعلي (`git diff --unified=5` على `temporal.py`/`query.py`/`amendments.py`/`test_task003b_temporal_integrity.py`) + الملفات غير المتتبعة (`commencement.py`, `test_step02_h1_uncertainty.py`, `test_step03_h1s2_correction_parity.py`) داخل `global-law/temporal-engine`.
- طبقة STEP03 المميّزة عن STEP01/02 (حسب قرار STEP03 §6.3): **فقط** إضافة `_correction_gate_relevant` + استدعاؤها داخل `commencement_uncertainty` في `temporal-engine/src/temporal_engine/temporal.py:696-759`، وملف الاختبار الجديد `temporal-engine/tests/test_step03_h1s2_correction_parity.py` (275 سطر، 19 اختباراً). لا يوجد أي استدعاء/استيراد لـ`apply_corrections` في `temporal.py` أو `query.py` (grep = NOT_FOUND). لا تغيير STEP03 على `query.py` فوق ما وضعه STEP02 (انظر §5 أدناه).
- حالة الشجرة وقت التدقيق: فرع `fix/task-003b-temporal-integrity` على `3dbc3ebe9e4` مع تغييرات STEP01/STEP02/STEP03 غير مُلتزمة (`git status --short` أظهر `M amendments.py`, `M query.py`, `M temporal.py`, `M tests/test_task003b_temporal_integrity.py`, و`?? commencement.py`, `?? tests/test_step02_h1_uncertainty.py`, `?? tests/test_step03_h1s2_correction_parity.py` + ملفات TASK_003B). هذا يطابق مقدمة قرار STEP03.
- الأساس المُعاد تشغيله بنفسي: `PYTHONPATH=temporal-engine/src python3 -m unittest discover -s temporal-engine/tests` من `global-law/` → **`Ran 473 tests in 0.785s` / `OK`**. كما أُعيد تشغيل `-k test_a12_6` منفرداً: **`Ran 1 test ... OK`**.

---

## 1) سلامة الحارس (`_correction_gate_relevant` / `commencement_uncertainty`)

### 1.1 لا منح لـEXACT ولا تجاوز للبوابة/F6/الأدلة — مثبت

- موقع الحارس: `temporal.py:696-735`. موقع قناة القرار: `commencement_uncertainty` `temporal.py:737-760`.
- `commencement_uncertainty` تُعيد فقط: `(UNRESOLVED_AMENDMENT, CONFLICTING_SOURCES)` عندما بوابة البدء ترجع `CONFLICTING` (`temporal.py:753-754`)، أو `(UNRESOLVED_AMENDMENT, NONE)` عندما البوابة ترجع حالة سيئة (`_BAD_COMMENCEMENT = {CONDITIONAL, CONFLICTING, UNKNOWN_COMMENCEMENT}`, `temporal.py:687-691,755-756`)، أو `(UNRESOLVED_AMENDMENT, NONE)` عندما `_correction_gate_relevant` تعود `True` (`temporal.py:758-759`)، أو `None` خلاف ذلك. **لا مسار يُعيد `EXACT`**.
- ترتيب الاستدعاء (gate-first, guard-last) حرفي كما في قرار §6.2: البوابة أولاً (`commencement_gate`)، ثم فرعا البوابة السيئة، ثم الحارس، ثم `return None` (`temporal.py:750-760`).
- كلا البابين يستدعيان القناة فقط تحت حارس `winner/version is not None and uncertainty == UncertaintyStatus.EXACT` وبعد F6 والأدلة:
  - الباب المباشر (`version_at`): فحص الأدلة `temporal.py:1261-1268`، ثم F6 (`_legacy_operation_precedes`) `temporal.py:1270-1278`، ثم القناة `temporal.py:1280-1287` (داخل `if winner is not None and uncertainty == UncertaintyStatus.EXACT`).
  - باب المحرك (`query.py:_from_selection`): أدلة/نص/مصدر `query.py:196-218`، ثم F6 `query.py:211-218`، ثم القناة `query.py:219-229` (داخل `if version is not None and uncertainty == UncertaintyStatus.EXACT`).
- لذلك لا يمكن للحارس أن يكتب فوق `INSUFFICIENT_EVIDENCE` أو `MISSING_BASELINE_TEXT` أو `PARTIALLY_RECONSTRUCTED` أو فوق نتيجة بوابة صراع قائمة؛ ولا يمكنه رفع حالة غير EXACT.

### 1.2 لا تصنيع لـ`CONFLICTING_SOURCES` من الحارس — مثبت

- الحارس نفسه يعيد `bool` فقط (`temporal.py:696-735`) ولا يُنشئ حالات.
- المسار الوحيد الذي يُعيد `CONFLICTING_SOURCES` هو فرع البوابة `status is CommencementStatus.CONFLICTING` (`temporal.py:753-754`) — أي تصنيع الصراع يبقى وظيفة البوابة، كما اشترط القرار §2.4/§4.2.

### 1.3 D11: الانحراف المُلاحظ في جدول القرار — **موثّق كعدم اتساق نصي في القرار، لا كإخفاء قياس في الاختبار/التنفيذ**

هذا هو السؤال المحوري المطلوب صراحة.

**الوقائع المقاسة (حية، أعيد إنتاجها أثناء التدقيق):**
- D11 (المصفوفة): `a1` نص + `d1` DELAY معروف 2023-01-01 + `d2` DELAY معروف 2024-01-01 + `c1` يُعيد Typing `d2` إلى `REPLACE_TEXT` + `c2` يُعيد Typing `c1` إلى `REPLACE_TEXT`، `known_at=T3`.
- `replay_amendments(...).provision("p1").uncertainty` = `UNRESOLVED_AMENDMENT` (والـ aggregate أيضاً UNRESOLVED_AMENDMENT).
- الباب المباشر = `CONFLICTING_SOURCES / CONFLICTING_SOURCES / reason=CONFLICTING_SOURCES`.
- باب المحرك = `CONFLICTING_SOURCES / CONFLICTING_SOURCES / reason=CONFLICTING_SOURCES`.
- البوابة الخام على العمليات الخام: `commencement_gate(..., known_at=T3)` ترجع `KNOWN_COMMENCED` بتاريخ 2024-01-01 (لأن `d1/d2` لا تزالان DELAY PENDING صالحين في الخام؛ التصحيحات غيّرت النوع في دلالة replay لكنها لا تُعدّل الخام).
- `commencement_uncertainty(...)` على الخام ترجع `(UNRESOLVED_AMENDMENT, NONE)` بسبب الحارس (وليس بسبب البوابة).
- `provision_at(..., operations=())` على نفس نسخ replay ترجع أيضاً `CONFLICTING_SOURCES` (أي الصراع موجود قبل أي قناة H1).

**الاستنتاج الميكانيكي:** صراع D11 الحالي يأتي من كشف تعارض النسخ داخل `version_at` (نسختان ساريتان متداخلتان `p1@d1`/`p1@d2`) **قبل** استشارة قناة البدء؛ وليس من بوابة البدء ولا من الحارس. الحارس لم يُستدعَ أصلاً في D11 لأن `uncertainty` كانت قد أصبحت غير EXACT قبل خط `temporal.py:1280`.

**التناقض النصي:**
- تقرير البحث `STEP03_H1S2_RESEARCH_REPORT.md:254` يثبّت D11 كـ `Replay provision=UNRESOLVED_AMENDMENT | Direct raw=CONFLICTING_SOURCES | Engine raw=CONFLICTING_SOURCES | Resolved=CONFLICTING_SOURCES` (يطابق الواقع).
- اختبار STEP03 `test_step03_h1s2_correction_parity.py:225-236` يثبّت نفس القيم الواقعية ويعلّق: "overlapping versions set CONFLICTING_SOURCES before the gate is consulted..." (صادق ميكانيكياً).
- قرار STEP03 §4.3 جدول D11 يكتب `Direct (d1)=UNRESOLVED` و`Engine (d1)=UNRESOLVED` مع ملاحظة "both doors conflict `CONFLICTING_SOURCES`" — هذا **متناقض داخلياً وخاطئ** في عمودي عدم اليقين (كان يجب أن يكونا CONFLICTING_SOURCES/CONFLICTING_SOURCES).
- قرار STEP03 §4.2/§6.2 يبرر ترتيب gate-first بأنه "يحفظ D11's measured CONFLICTING_SOURCES" — هذا **إسناد ميكانيكي غير دقيق** لـD11 تحديداً: الذي يحفظ D11 فعلاً هو حارس "فقط عندما uncertainty==EXACT" في البابين + كشف تعارض النسخ السابق للبوابة. أما ترتيب gate-first داخل `commencement_uncertainty` فهو خاصية دفاعية صحيحة عموماً (تحفظ صراعاً **صادراً من البوابة**)، لكنها ليست سبب نجاة D11.

**حكم D11:** التثبيت في **الاختبار** صادق (يطابق القياس والواقع). التثبيت في **تقرير البحث** صادق. **جدول القرار §4.3 ونص §6.2/§4.2** فيهما انحراف توصيفي/ميكانيكي عن D11 (تبسيط خاطئ في الجدول + إسناد سبب خاطئ). هذا الانحراف **لا يُنشئ مسار EXACT خاطئ** ولا يُغيّر نتيجة التنفيذ، لكنه يُضعف قابلية الاعتماد على القرار كمرجع ميكانيكي دقيق، ويجب تصحيحه توثيقياً إذا أُغلق STEP03 رسمياً.

**تصنيف:** `ICM-S03-001` — LOW (توثيق/صدق مرجع القرار؛ لا أثر تنفيذي سلامة).

---

## 2) دلالة `known_at` ومدخلات الزمن المشوهة

### 2.1 `recorded_at=None` على التصحيح — يُعامل "معلوم عند القطع" (محافظ)

- الدليل: `temporal.py:710-715` يسمح بالاستمرار عندما `known_at is None` أو `c.recorded_at is None` أو `ensure_system_time(c.recorded_at) <= known_at`؛ والتعليق يصرّح "recorded_at is None: selector fallback = known at the cutoff (conservative)".
- هذا يطابق D8 (اختبار STEP03 يثبّت `PARTIALLY_RECONSTRUCTED` على البابين لأن F6 يسبق) ويطابق قرار §4.5 residual 3.

### 2.2 مدخل مشوه لـ`recorded_at` — fail-loud، مع اختلاف نوع/موضع الاستثناء عن مسارات أخرى

أعدت إنتاج السلوك حيّاً (كائنات Duck-typed وصلت فعلاً إلى مسار الحارس لأن البوابة تتخطى التصحيح غير commencement-type):

| حالة (تصحيح duck-typed، البوابة تتخطاه) | النتيجة |
|---|---|
| `recorded_at=datetime(... )` naive | `NaiveDatetimeError: transaction_time must be timezone-aware...` (من `ensure_system_time` داخل الحارس، `temporal.py:714`) — fail-loud |
| `recorded_at="2024-03-01"` (غير datetime) | `TypeError: transaction_time must be a datetime.datetime, got str` — fail-loud |
| غياب سمة `recorded_at` أصلاً | `AttributeError: 'types.SimpleNamespace' object has no attribute 'recorded_at'` (وصول مباشر `c.recorded_at` في `temporal.py:712`) — fail-loud |
| `recorded_at=None` | Conservative downgrade كما في D8 (`UNRESOLVED_AMENDMENT,NONE` من الحارس عند انطباق بقية الشروط) |

ملاحظات مقارنة:
- البوابة تستخدم `getattr(op, "recorded_at", None)` ثم `ensure_utc` (`commencement.py:130-134`) بينما الحارس يستخدم وصولاً مباشراً `c.recorded_at` ثم `ensure_system_time` (`temporal.py:712-714`)؛ و`_legacy_operation_precedes` يستخدم `getattr` أيضاً (`temporal.py:680`). هذا عدم اتساق موضعي: الحارس ينهار `AttributeError` على كائن بلا سمة `recorded_at`، بينما البوابة/مسار F6 كانا سيتعاملان معه كـ"لا recorded_at". **كلاهما fail-loud عملياً على مدخل مشوه**، لكن بنوع/شروط مختلفة.
- فرق نوع الاستثناء (`ensure_system_time`/`NaiveDatetimeError` vs `ensure_utc`/`ValueError`) هو نفس نمط `ICM-S02-001` الموثّق (فرق نوع فقط على مدخل غير صالح؛ لا مسار صامت إلى EXACT).
- على كائن `AmendmentOperation` حقيقي لا يمكن الوصول لهذه الحالات لأن `__post_init__` يتحقق/يطبّع `recorded_at` (`domain.py:587-591`).

**تصنيف:** `ICM-S03-002` — INFORMATIONAL (fail-loud، لا مسار صامت؛ عدم اتساق `getattr`/نوع الاستثناء يقع في فئة ICM-F6-002/ICM-S02-001 القائمة).

---

## 3) قراءة `payload`/حقول التصحيح من مستدعٍ غير موثوق

### 3.1 حوادث fail-loud (ليست صامتة)

أعيد إنتاجها حيّاً على Duck-typed corrections (تجاوزت `__post_init__`):

| حالة | النتيجة |
|---|---|
| `payload="not-a-mapping"` (truthy غير Mapping) | `AttributeError: 'str' object has no attribute 'get'` عند `p.get` (`temporal.py:722-731`) |
| `payload=[1,2]` | `AttributeError: 'list' object has no attribute 'get'` |
| `payload=42` | `AttributeError: 'int' object has no attribute 'get'` |

هذه حوادث fail-loud (تعطّل استعلام) وليست تجاوزاً صامتاً، لكنها تخالف حرف قرار §6.1 ("Do not raise on malformed corrections. The selector must stay usable over a project's history; skip and stay conservative"). على `AmendmentOperation` حقيقي هذا المسار مغلق بـ`__post_init__` (`domain.py:573-575` يرفض payload غير Mapping).

**تصنيف:** `ICM-S03-003` — LOW (موثوقية/متانة على مدخل duck-typed غير موثوق؛ fail-loud وليس false-EXACT؛ الواقع العملي محمي بـ`__post_init__`).

### 3.2 مسار تجاوز صامت محتمل (duck-typed فقط): فحص نوع العملية بالهوية `is not`

- الدليل: `temporal.py:707` يستخدم `if c.operation_type is not AmendmentOperationType.CORRECT_PREVIOUS_AMENDMENT: continue`.
- قياس حي: تمرير تصحيح بـ`operation_type="CORRECT_PREVIOUS_AMENDMENT"` (نص عادي لا عضو Enum) يجعل الحارس يتخطاه ويعيد `None` (لا تخفيض)، رغم أن القيمة تساوي Enum من حيث `==`.
- السبب: `AmendmentOperationType` هو `str, Enum` لكن المقارنة بالهوية ترفض النص العادي. على `AmendmentOperation` حقيقي لا يحدث لأن `__post_init__` يُحوّل إلى عضو Enum (`domain.py:578-579`).
- الأثر: bypass صامت (لا تخفيض) فقط على مدخل غير موثوق/duck-typed؛ لا ينتج EXCEPT crash ولا ينتج "تصنيع EXACT"، لكنه قد يُفقد تخفيضاً محافظاً كان يجب أن يحدث لو كان الكائن صالحاً.

**تصنيف:** `ICM-S03-004` — LOW (bypass صامت محتمل على مدخل duck-typed غير موثوق؛ محمي بالتحقق البنائي للنوع الحقيقي).

### 3.3 حالات لا تُنتج تجاوزاً صامتاً (محافظ/سليم)

- `payload=None` → `or {}` يصبح `{}` ثم يسقط إلى فحص `t.operation_type in COMMENCEMENT_TYPES`؛ إن كان الهدف commencement يُخفض محافظاً (مُقاس: يعيد UNRESOLVED_AMENDMENT). سليم.
- `target_id` بقيمة غير نصية في payload (`{"field":"target_id","value":42}` أو `{"target_id":42,...}`) لا يُنتج bypass: تحقق النطاق يستخدم `target_id != t.target_id and target_id != merged_target`؛ بما أن `t.target_id` الحقيقي يساوي `target_id` المطلوب تظل المقارنة الأولى False فيبقى التصحيح in-scope ويُخفض محافظاً (مُقاس). سليم محافظاً.
- `operation_type` غير صالح في payload (`"BOGUS_TYPE"` أو int) لا يطابق COMMENCEMENT_TYPES لكنه لا يُسقط التخفيض إذا كان الهدف نفسه commencement-type أو كان هناك مسار حقل/تاريخ مؤثر (مُقاس). سليم محافظاً.
- غياب `corrects_operation_id` / كونه فارغاً → تخطٍّ صريح (`temporal.py:709-710`). لا يمكن ربط التصحيح بهدف؛ التخطي محافظ من حيث عدم التخمين.
- `corrects_operation_id` يشير إلى هدف غير موجود في `by_id` → تخطٍّ (`temporal.py:716-719`) مع تعليق "target not supplied: same blindness as the gate". هذا موثّق في الكود وموثّق في قرار §4.2 ("If the target operation is not supplied, skip (same blindness as the gate; declared residual)") وضمن معنى "omitted-correction blindness" في §4.5. **موثّق كعمى معلن (residual) وليس ثغرة غير مصرّح بها**، لكن الدقة أدق من عبارة "omitted correction operations" العامة.

### 3.4 ملاحظة نطاقية على "target_id" غير النصي عند المقارنة العكسية

- إذا كان `t.target_id` نفسه غير نصي (duck-typed) طابق الاستعلام نصياً؟ مثال مقاس: target object يحمل `target_id=123` والاستعلام `"p1"` → الحارس لم يطابق (`None`) لأن المقارنة `"p1" != 123` True ولا يوجد merged_target يعوض. هذا fail-open على مدخل مشوه النوع (لا تخفيض) وليس crash. على كائنات حقيقية النوع لا يظهر؛ لكنه يندرج تحت حساسية المدخلات غير الموثوقة.

**تصنيف:** INFORMATIONAL ضمن ICM-S03-004/003 (نفس فئة مدخلات duck-typed).

---

## 4) الحدود المعمارية (تكرار المعرفة / غياب apply_corrections)

### 4.1 تكرار معرفة `_merge_correction` — موجود ومصرّح به جزئياً، لكنه دين تقني حقيقي

- الحارس في `temporal.py` يقرأ مفاتيح/مسارات تعرفها أيضاً `_merge_correction` في `amendments.py:530+`: `field`/`corrected_field`، `value`/`corrected_value`، `payload["target_id"]`، `field == "target_id"`، `payload["operation_type"]`، `correction.new_effective_date`.
- هذا **تكرار معرفة دلالية** (semantic knowledge duplication) حول "ما الذي يجعل التصحيح مؤثراً على البدء/الهدف". القرار يعترف صراحة: "divergence guard, not duplication removal" (§5.1) و"mirror the merge engine's field routes..." (§4.2) ويؤجل (d2/d3/نقل resolver) إلى شرائح لاحقة.
- الخطر: أي مسار دمج جديد في `_merge_correction` يغيّر commencement-relevance ولم يُحاكَ في الحارس قد يُنتج false-EXACT مستقبلاً. لا يوجد في الكود مؤشر صيانة (TODO/مرجع) يربط الحارس بـ`_merge_correction`؛ الاعتماد على القرار/الذاكرة المؤسسية فقط.
- في المقابل، الحارس محافظ تصميمياً (presence-based) لذلك divergence المرجح عملياً هو "missed downgrade => false EXACT" فقط إذا ظهر مسار جديد غير مغطى؛ وليس over-downgrade.

**تصنيف:** `ICM-S03-005` — MEDIUM (دين تباعد معماري مع أثر سلامة محتمل مستقبلي؛ mitigated حالياً بالقرار/الاختبارات D0-D15 وكون الشريحة slice 2 فقط).

### 4.2 غياب `apply_corrections` من المسار السيليكتر — مثبت

- `grep -n "apply_corrections" src/temporal_engine/temporal.py src/temporal_engine/query.py` → لا شيء (`NOT_FOUND`). 
- الاستدعاءان الوحيدان للقناة المشتركة: `temporal.py:1237` و`query.py:220`. لا نقل مقنّع عبر selector.
- `query.py:99` لا يمرر operations (يبقى `provision_at(self.versions, provision_id, _coerce_date(legal_date), transaction_time)`) — وهذا مقصود ومقفول باختبار a12_6.

---

## 5) صفر تغيير `query.py` في شريحة STEP03 (التحقق)

- `query.py` في diff الشجرة الحالي **معدّل** عن HEAD (`git diff --stat` يظهر +31/-؟ ضمن 4 ملفات)، لكن هذا التعديل يطابق نطاق STEP01/STEP02 الموثّق في قرار STEP02 §5.2/§5.3: إضافة `_legacy_operation_precedes/_require_operations/commencement_uncertainty/ensure_system_time` للاستيراد على السطر 24، إضافة `conflict_status/reason` محليين، استبدال فحص legacy المضمّن باستدعاء `_legacy_operation_precedes`، وإضافة فرع H1 في `_from_selection` (`query.py:219-229`).
- قرار STEP03 §4.6 نصّ صراحة: "query.py needs no edit: commencement_uncertainty is already imported on line 24 and already called at line 220..." أي STEP03 بنى فوق حالة STEP02 ولم يضف delta جديداً على query.py. هذا متسق مع الواقع (الفرع الموجود هو نفسه الذي وصفه STEP02).
- السطر 24 الحالي: `from .temporal import VersionSelection, _legacy_operation_precedes, _require_operations, compare_versions, is_known, provision_at, commencement_uncertainty, ensure_system_time` (ممتد، بدون إضافة سطر جديد).
- السطر 99 الحالي: `selection = provision_at(self.versions, provision_id, _coerce_date(legal_date), transaction_time)` (بدون operations) — ثابت.
- `test_a12_6_exactly_one_exemption_on_real_tree` يمر (OK). والمجموعة الكاملة 473 OK.
- الحارس يصل البابين فعلاً عبر الدالة المشتركة `commencement_uncertainty`: direct = `temporal.py:1280-1287`، engine = `query.py:219-229`. لا استدعاء selector جديد فوق line 99.

**حكم:** شرط "صفر تغيير query.py لهذه الشريحة" متحقق كـ**صفر delta خاص بـSTEP03**؛ التعديلات الموجودة على query.py مُنسبة إلى STEP01/STEP02 وليست مخالفة STEP03.

---

## 6) تبعيات/شبكة/أسرار/تخزين + صدق البقايا المعلنة

- لا تبعيات جديدة، لا I/O، لا شبكة، لا أسرار، لا مخزن جديد، لا مسارات API جديدة. التغيير في `temporal.py` يستخدم imports محلية موجودة (`AmendmentOperationType` من domain، `COMMENCEMENT_TYPES` من commencement) وكلاهما كان متاحاً في طبقة STEP02.
- البقايا المعلنة في القرار §4.5/§5:
  - **D15 over-downgrade (وحيد مسجل):** مثبت بالاختبار `test_conservative_register_is_exactly_d15` وبالمنطق (الحارس presence-based ولا يستطيع إثبات safety). **صادق.**
  - **Omitted-correction blindness:** مثبت (الحارس يرى ما يُمرر فقط). **صادق.**
  - **recorded_at=None corrections treated as known-at-cutoff:** مثبت بالكود والتعليق. **صادق.**
  - **Unmeasured shapes / invalid corrections may be over-downgraded:** مثبت (لا فحص execution/validation/conflict على التصحيح نفسه؛ فقط type/id/target/field). **صادق.**
  - **Conflict status gate-only:** مثبت (الحارس يعيد NONE). **صادق.**
  - **R-H1-EVENTS (commencements=()، لا recorded_at للأحداث):** مثبت في `commencement_uncertainty` docstring `temporal.py:745-747`. **صادق.**
- بقايا غير مُعلنة صراحة لكن منخفضة الأثر: (أ) عدم اتساق `getattr` لـ`recorded_at` في الحارس مقابل البوابة/F6؛ (ب) افتراض `payload.get` على duck-typed non-Mapping؛ (ج) فحص هوية `operation_type`؛ (د) عدم وجود رابط صيانة صريح إلى `_merge_correction`. كلها fail-loud أو duck-typed-only أو موثقة ضمنياً بفئة المخاطر العامة.

---

## 7) سجل النتائج المصنّف

| ID | الشدة | الموقع | الملخص | الدليل/السيناريو |
|---|---|---|---|---|
| ICM-S03-001 | LOW | `TASK_003B/STEP03_DIRECTOR_DECISION.md` §4.3 (جدول D11) و§4.2/§6.2 | تناقض/إسناد ميكانيكي خاطئ لـD11: الجدول يعطي Direct/Engine = UNRESOLVED بينما القياس والاختبار والبحث والواقع = CONFLICTING_SOURCES؛ ونص gate-first يُنسب نجاة D11 للبوابة بينما السبب الفعلي هو تعارض النسخ قبل البوابة + حارس EXACT-only. | reproduction حي: replay provision UNRESOLVED_AMENDMENT؛ gate raw = KNOWN_COMMENCED؛ commencement_uncertainty = (UNRESOLVED_AMENDMENT,NONE)؛ provision_at بدون operations = CONFLICTING_SOURCES؛ مع operations = CONFLICTING_SOURCES. البحث:254 يطابق الواقع. الاختبار:225-236 يطابق الواقع. |
| ICM-S03-002 | INFORMATIONAL | `temporal.py:712-715` | عدم اتساق مع gate/F6: الحارس يصل إلى `c.recorded_at` مباشرة ويستخدم `ensure_system_time` (لا `getattr`/`ensure_utc`)؛ مدخل مشوه يعطي fail-loud لكن بنوع/شرط مختلف (NaiveDatetimeError/TypeError/AttributeError). | repro حي: naive datetime → NaiveDatetimeError؛ string → TypeError؛ missing attr → AttributeError. على AmendmentOperation حقيقي مستحيل بسبب `domain.py:587-591`. نمط ICM-S02-001/ICM-F6-002. |
| ICM-S03-003 | LOW | `temporal.py:721-723` | `p = c.payload or {}` ثم `p.get(...)` يفترض Mapping؛ payload duck-typed truthy غير Mapping يسبب `AttributeError` (fail-loud) خلاف نص §6.1 "Do not raise on malformed corrections". | repro حي: payload=str/list/int → AttributeError. على AmendmentOperation حقيقي مرفوض في `domain.py:573-575`. |
| ICM-S03-004 | LOW | `temporal.py:707` | فحص `operation_type` بالهوية (`is not`) يتخطى تصحيحاً duck-typed نوعه نص `"CORRECT_PREVIOUS_AMENDMENT"` (يساوي Enum بـ`==` لا بـ`is`) فيُفقد تخفيض محافظ (bypass صامت على مدخل غير موثوق فقط). | repro حي: plain-string op_type → guard returns None؛ `== True`, `is False`. على AmendmentOperation حقيقي `__post_init__` يُحوّل للـEnum (`domain.py:578-579`). |
| ICM-S03-005 | MEDIUM | `temporal.py:696-735` مقابل `amendments.py:530+` (`_merge_correction`) | تكرار معرفة مسارات تصحيح commencement-relevant بدون رابط صيانة؛ divergence مستقبلي قد يُنتج false-EXACT إذا أضيف مسار merge جديد غير مُحاكى. | مراجعة الكود المقارن: الحارس يحاكي field/corrected_field/value/corrected_value/target_id/operation_type/new_effective_date؛ merge يضيف أيضاً نسخ حقول CORRECTION_FIELDS generically وpayload merge واسع. القرار يعترف بالدين (§5.1) ويؤجل refactor. |

**لا توجد نتائج CRITICAL أو HIGH.** لا مسار مُثبت لـfalse-EXACT على كائنات `AmendmentOperation` الصالحة ضمن D0-D15 أو ضمن المسارات المفحوصة.

---

## 8) الحكم النهائي (هل يمنع شيء إغلاق الشريحة؟)

**لا يوجد مانع إغلاق لشريحة STEP03 كما هي محددة (D4 / H1 slice 2) ضمن حدودها المعلنة.**

مبررات الحكم:
- الحارس لا يمنح EXACT ولا يصنع CONFLICTING_SOURCES؛ البوابة تبقى صاحبة الصراع؛ F6 والأدلة تسبقانه في البابين؛ والاستدعاء في الدالة المشتركة يغطي البابين فعلاً (`temporal.py:1237`, `query.py:220`).
- لا تطبيق لـ`apply_corrections` في selector؛ لا تغيير STEP03 على query.py؛ line 99 ثابت و`test_a12_6` يمر.
- الأساس أعيد تشغيله: 473 اختباراً OK (يطابق المتوقع).
- D15 هو التخفّض المحافظ الوحيد المسجل ومثبت باختبار مخصص.
- D11: التنفيذ/الاختبار آمنان وصادقان قياسياً؛ الخلل في **نص القرار** (جدول §4.3 + إسناد §4.2/§6.2) وليس في الكود. هذا لا يمنع إغلاق الشريحة لكنه يستحق تصحيحاً توثيقياً قبل اعتبار القرار مرجعاً ميكانيكياً نهائياً.

**تحفظات يجب أن تبقى ظاهرة بعد الإغلاق (ليست مانعة):**
1. ICM-S03-001: صحّح توصيف D11 في قرار STEP03 (أو أضف erratum) حتى لا يُورَّث فهم ميكانيكي خاطئ.
2. ICM-S03-005: دين التباعد مع `_merge_correction` يجب أن يُعالج في شريحة refactor الموعودة (d2/d3/pure-move) قبل توسيع سطح التصحيحات.
3. ICM-S03-003/004/002: كلها على مدخلات duck-typed غير صالحة (fail-loud أو bypass محافظ مفقود)؛ إن أصبح selector مدخلاً عاماً لبيانات غير موثوقة خارج dataclass validation، يلزم hardening دفاعي (تحقق نوع payload / مقارنة operation_type بالمساواة لا الهوية / getattr متسق لـrecorded_at).

**خلاصة سطر واحد:** الشريحة آمنة للإغلاق على حدودها المُعلنة؛ لا false-EXACT مثبت؛ العيب الحقيقي الوحيد في هذه الدفعة هو صدق توصيف D11 داخل وثيقة القرار لا داخل الكود/الاختبار.
