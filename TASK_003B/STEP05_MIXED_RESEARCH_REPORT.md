PROJECT: Temporal Legal Intelligence Engine
AGENT: SubQ Savant (Research — design evidence, STEP05 mixed commencement)
STATUS: تم — بحث تصميمي بمحاكاة كاملة في /tmp؛ لا قرار ولا تعديل في المستودع
NEED: قرار المدير على الخيار (أ) واسم الحالة الجديدة؛ لا شيء من المالك

# STEP05_MIXED_RESEARCH_REPORT.md

## 1. الخلاصة

`commencement_of` اليوم تُرجع `KNOWN_COMMENCED` (أو `NOT_YET_COMMENCED`) بثقة عندما يوجد تاريخ معروف ولو كان معه مصدر مجهول واحد. البوابة المشتركة في نفس الموقف تُرجع `UNKNOWN_COMMENCEMENT` بلا تاريخ. التوصية: **الخيار (أ)** — قيمة enum جديدة `KNOWN_WITH_UNKNOWN_COMMENCEMENT = "KNOWN_WITH_UNKNOWN_COMMENCEMENT"` تُرجع بعد فرع `CONFLICTING` وقبل فرع `known_dates`، مع الاحتفاظ بالتاريخ المعروف نفسه (أبكر معروف) وreason صريح. التكلفة المقاسة: سطر واحد في `commencement.py` + 20 سطراً في `amendments.py`؛ الحزمة الكاملة تبقى **485/485 OK** ولا اختبار واحد ينكسر. لا يوجد اليوم اختبار واحد يثبّت الحالة المختلطة (أي أن التغيير غير مغطى لا أن الحالة مقصودة). `missing_sources` غير ضروري للتمييز؛ تكلفته المقاسة 18 سطراً مضافاً + سطراً معدلاً، والتوصية تأجيله.

## 2. خط الأساس والمنهج

- الفرع: `fix/task-003b-temporal-integrity`، HEAD `3dbc3ebe9e4`، مع STEP01–STEP04 غير مـcommitted فوقه. لم أعدّل أي ملف في المستودع.
- أعدت تشغيل الأساس في المستودع: `PYTHONPATH=temporal-engine/src python3 -m unittest discover -s temporal-engine/tests` → `Ran 485 tests ... OK`.
- المحاكاة: نسختان كاملتان من `temporal-engine` في `/tmp/temporal_step05/base` (اليوم) و`/tmp/temporal_step05/after` (التصميم)، ونسخة ثالثة `/tmp/temporal_step05/ms` لقبول `missing_sources`. نسخت أيضاً `TASK_003_A` إلى جذر المحاكاة كي لا يُتخطى اختبار التوثيق (`test_phase_docs_make_no_performance_claims`)، فصار الأساس في /tmp مطابقاً للمستودع: `Ran 485 tests ... OK` بلا skip.
- كل قياس أدناه إعادة تشغيل فعلية (`PYTHONPATH=src python3 -m unittest discover -s tests` ومجسات مباشرة)، لا استدلال من الكود وحده.

## 3. خريطة المستهلكين

### 3.1 أين تُعرَّف `CommencementStatus` ومن يستوردها

- التعريف الوحيد: [`commencement.py:36`](../temporal-engine/src/temporal_engine/commencement.py) (المنزل الوحيد منذ STEP02؛ `domain.py` لا يعرّفها).
- المستوردون:
  - [`amendments.py:79-84`](../temporal-engine/src/temporal_engine/amendments.py): `CommencementStatus` و`commencement_gate as _commencement_gate` و`legal_date_kind as _legal_date_kind`، ويعاد تصديرها في `__all__` (سطر 105).
  - [`temporal.py:64`](../temporal-engine/src/temporal_engine/temporal.py): `COMMENCEMENT_TYPES, CommencementStatus, commencement_gate`.
  - [`test_step04_events_recorded_at.py:17`](../temporal-engine/tests/test_step04_events_recorded_at.py): من `temporal_engine.commencement`.
  - لا يستوردها `api.py` ولا `storage.py` ولا `openapi.json`.

### 3.2 كل من يقرأ `CommencementResult.status`

`CommencementResult` معرّفة في [`amendments.py:265`](../temporal-engine/src/temporal_engine/amendments.py) ومصدّرة في `__all__` (سطر 112). القارئون:

1. [`amendments.py:2043`](../temporal-engine/src/temporal_engine/amendments.py): `comm_status = comm.status` عبر `record_commencement` → تُحمل في `OperationApplication.commencement_status` (الحقل سطر 200، الإسناد 1939).
2. [`amendments.py:2052`](../temporal-engine/src/temporal_engine/amendments.py): `_target_comm.status` لنفس الحقل.
3. [`amendments.py:2924`](../temporal-engine/src/temporal_engine/amendments.py): `c.status.value` داخل مفتاح إزالة التكرار وترتيب `ReplayResult.commencement`.
4. [`amendments.py:279-284`](../temporal-engine/src/temporal_engine/amendments.py): الخاصية `missing` — لا مستدعي لها في `src` ولا في الاختبارات (grep).
5. الاختبارات: `test_step04_events_recorded_at.py` فقط، في `ae8d` (السطور 163–169: `entry.status` و`a1.commencement_status`).

### 3.3 التسلسل/API

لا يوجد. `openapi.json` لا يذكر commencement، و`api.py` لا يعرض replay ولا `CommencementResult` (أقرب شيء `retrieve_amendment_history` يعيد `AmendmentOperation` لا `OperationApplication`)، و`storage.py` لا تسلسل `ReplayResult` ولا `CommencementResult` (`_json` مستخدمة فقط لتفاصيل audit وبعض حقول النسخ/العمليات). إذاً إضافة عضو enum أو حقل dataclass لا تغيّر أي عقد API.

### 3.4 الاختبارات التي تثبت قيماً مختلطة اليوم

**صفر.** الدليل: أدخلت مؤقتاً في نسخة /tmp علامة تُطبع عند دخول فرع `known_dates` مع `missing_flag=True`، وشغّلت الحزمة كاملة: 485 اختباراً، **0** مرات دخول. الاختبار الوحيد الذي يقرأ `Rev.commencement` هو `ae8d`، وفيه الحدث `recorded_at=T4` مفلتر بـ`known_at=T3` (ليس مجهولاً بل غير معروف بعد)، ثم أزلت العلامة. لا احتكاك بأي اختبار قائم.

## 4. المحاكاة: التصميم المقترح

الفرق الحقيقي المنفذ في `/tmp/temporal_step05/after` (diff مقابل base):

- [`commencement.py`](../temporal-engine/src/temporal_engine/commencement.py): سطر واحد بعد `COMMENCED`:
  `KNOWN_WITH_UNKNOWN_COMMENCEMENT = "KNOWN_WITH_UNKNOWN_COMMENCEMENT"`.
- [`amendments.py`](../temporal-engine/src/temporal_engine/amendments.py): داخل `if known_dates:` بعد الفرز واختيار `chosen`، وقبل فرع `as_of_legal`:
  - الشرط: `if missing_flag:`.
  - النتيجة: `status=CommencementStatus.KNOWN_WITH_UNKNOWN_COMMENCEMENT` و`commencement_date=chosen` (أبكر معروف) وكل الحقول الأخرى كما هي.
  - reason: `"known commencement date; unknown commencement sources present"` أو `"commencement after as_of_legal; unknown commencement sources present"` إذا كان `chosen.value > as_of_legal`.

**نتيجة الحزمة الكاملة في /tmp/after: `Ran 485 tests ... OK`.** عدد الاختبارات المكسورة: **صفر** (لا حالة مختلطة ولا أثر جانبي). اختبارات STEP04 وحدها: `Ran 12 tests ... OK`. `compileall`: OK.

## 5. قياس الحالات (commencement_of اليوم → بعد التغيير)

كل الحالات synthetic، `known_at=T3`، `LEGAL=2024-06-01`، التاريخ المعروف 2023-01-01 ما لم يُذكر.

| # | الحالة | اليوم | بعد التغيير | البوابة | المحدد (direct/engine) |
|---|---|---|---|---|---|
| أ | حدث معروف + حدث `recorded_at=None` | `KNOWN_COMMENCED` 2023-01-01 | `KNOWN_WITH_UNKNOWN_COMMENCEMENT` 2023-01-01 | `UNKNOWN_COMMENCEMENT` بلا تاريخ | `UNRESOLVED_AMENDMENT` (قبل وبعد) |
| ب | حدث معروف + حدث `unknown_date` | `KNOWN_COMMENCED` 2023-01-01، `event_ids=('e1','e3')` | `KNOWN_WITH_UNKNOWN_COMMENCEMENT` 2023-01-01 | `UNKNOWN_COMMENCEMENT` | `UNRESOLVED_AMENDMENT` |
| ج | عملية نفاذ معروفة + عملية بلا `new_effective_date` | `KNOWN_COMMENCED` 2023-01-01 | `KNOWN_WITH_UNKNOWN_COMMENCEMENT` 2023-01-01 | `UNKNOWN_COMMENCEMENT` | `UNRESOLVED_AMENDMENT` |
| د | تاريخ instrument معروف + حدث None | `KNOWN_COMMENCED` 2023-01-01 | `KNOWN_WITH_UNKNOWN_COMMENCEMENT` 2023-01-01 | `UNKNOWN_COMMENCEMENT` (البوابة ترى الحدث لا instrument) | البوابة لا ترى instrument؛ المحدد يبقى `UNRESOLVED` بسبب الحدث |
| هـ | NOT_YET: معروف 2025-01-01 + `as_of_legal=2024-06-01` + حدث None | `NOT_YET_COMMENCED` 2025-01-01، reason `"commencement after as_of_legal"` | `KNOWN_WITH_UNKNOWN_COMMENCEMENT` 2025-01-01، reason `"commencement after as_of_legal; unknown commencement sources present"` | `UNKNOWN_COMMENCEMENT` (الحدث None) | لا ينطبق (المحدد لا يقرأ commencement_of) |
| و | تاريخان معروفان متعارضان + حدث None | `CONFLICTING` بلا تاريخ | `CONFLICTING` بلا تاريخ (الفرع الأول يبقى أولاً) | `CONFLICTING` | `UNRESOLVED_AMENDMENT` |
| ز | معروف + conditional فقط بلا missing | `KNOWN_COMMENCED` 2023-01-01 | `KNOWN_COMMENCED` 2023-01-01 | `KNOWN_COMMENCED` 2023-01-01 | `EXACT` |
| ح | معروف + NPA | `KNOWN_COMMENCED` 2023-01-01 | `KNOWN_COMMENCED` 2023-01-01 | `KNOWN_COMMENCED` 2023-01-01 | — |

قياسات مساندة:

- **الفلترة بعد as_of:** حدث `recorded_at=T4` (معروف أو `unknown_date`) مع `known_at=T3` يُفلتر قبل ضبط `missing_flag`، ويبقى `KNOWN_COMMENCED` والمحدد `EXACT` قبل وبعد. هذا يحقق بند Instinct 4 الثاني حرفياً.
- **الحالة (هـ) تفقد تمييز NOT_YET من الـstatus:** بعد التغيير الحالة الجديدة لا تقول "لم يبدأ بعد"؛ المعلومة باقية في `commencement_date` وreason. إن أراد المدير إبقاءها في status فهذا يعني قيمتين جديدتين لا قيمة واحدة (انظر §9).
- **event_ids:** حدث `recorded_at=None` **لا** يُجمع (continue قبل append) — مؤكد: `event_ids=('e1',)`؛ حدث `unknown_date` **يُجمع** (`('e1','e3')`)؛ حدث بعد القطع لا يُجمع.
- **أثر جانبي جديد مقاس:** عملية نفاذ `INVALID` بلا `new_effective_date` + عملية معروفة → بعد التغيير `KNOWN_WITH_UNKNOWN_COMMENCEMENT` بينما البوابة `KNOWN_COMMENCED` (البوابة تُسقط غير الصالحة، `commencement_of` لا تُسقطها أصلاً). الاتجاه محافظ لكنه تباعد جديد يستحق قراراً: إما قبوله، أو مواءمة فلترة العمليات في commencement_of مع البوابة، أو حصر missing_flag بالعمليات المؤهلة.

## 6. `missing_sources`: التكلفة والحكم

نفذته في `/tmp/temporal_step05/ms` لقياس التكلفة الفعلية:

- **التكلفة المقاسة:** 18 سطراً مضافاً + سطر واحد معدل (diff مقابل after)، بلا أي كسر: `Ran 485 tests ... OK`.
  - حقل واحد على `CommencementResult`: `missing_sources: tuple[str, ...] = ()`.
  - مجمّع محلي + 6 نقاط إمداد: 3 للأحداث (`event:<id>` في `recorded_at=None` و`unknown_date` وفرع kind المجهول)، 2 للعمليات (`operation:<id>` عند غياب `new_effective_date` أو kind مجهول)، 1 للتعديل (`amendment:<id>`).
  - تمرير `missing_sources=missing_out` في 7 مواضع بناء نتيجة، و`missing_out` مضاف إلى مفتاح إزالة التكرار في [`amendments.py:2924`](../temporal-engine/src/temporal_engine/amendments.py) (لو نُسي، تندمج نتيجتان تختلفان فيه فقط).
- **القيم المقاسة:** `('event:e2',)` للحالة (أ)، `('event:e3',)` لـ(ب)، `('operation:d2',)` لـ(ج)، `('amendment:p1',)` لـ(ل)، و`('event:e2',)` لحدث None وحده.
- **المستهلكون/API:** لا أحد يقرأ `missing_sources` اليوم، ولا تسلسل لها في API أو تخزين (كما في §3.3).
- **التفاعل مع `event_ids`:** `event_ids` تُظهر الحدث `unknown_date` لكنها لا تُظهر الحدث `recorded_at=None` (لأنه `continue` قبل `append`). إذاً `missing_sources` يضيف للـNone-recorded ما ينقص `event_ids`، لكنه ليس ضرورياً لمعرفة أن هناك فجوة: الحالة الجديدة نفسها تقول ذلك.
- **الحكم: ترف تشخيصي لا ضرورة للتمييز.** الحالة الجديدة + التاريخ + reason تكفي للإجابة "هل هذا يقين؟ لا". التفصيل لكل مصدر يفيد عند المعالجة/التدقيق لاحقاً، وInstinct سمح به مشروطاً ("لو احتجت"). التوصية: تأجيله؛ التصميم جاهز وقابل للإضافة بأثر صفري إن قرر المدير غير ذلك. ملاحظة: instrument المجهول لا يمدّ `missing_sources` ولا `missing_flag` اليوم (انظر §10).

## 7. البوابة مقابل `commencement_of` بعد الإصلاح

البوابة لا تنتج الحالة الجديدة، بدليل ثنائي:

1. المخرج الوحيد المحتمل للبوابة هو `bad_status` من `_consider` و`KNOWN_COMMENCED` من `known_dates` أو `None` ([`commencement.py:89-141`](../temporal-engine/src/temporal_engine/commencement.py))، و`_consider` يسند فقط `UNKNOWN_COMMENCEMENT`/`CONDITIONAL`/`CONFLICTING`؛ و`legal_date_kind` لا تُرجع العضو الجديد.
2. `grep KNOWN_WITH_UNKNOWN` في `/tmp/after/src` يعطي فقط تعريف الـenum في `commencement.py:42` وموضع البناء الوحيد `amendments.py:1346` — لا مسار بوابة.

التباعد المتبقي (متعمد ومعلن، ليس تناقضاً):

| الموقف | البوابة | `commencement_of` بعد الإصلاح |
|---|---|---|
| معروف + مجهول | `UNKNOWN_COMMENCEMENT`، **بلا تاريخ** — حكم أمان: لا يمكن ترتيب النص بأمان | `KNOWN_WITH_UNKNOWN_COMMENCEMENT`، **بالتاريخ** — تحليل: يوجد تاريخ معروف وفجوة |
| الكل معروف | `KNOWN_COMMENCED` بأحدث تاريخ آمن | `KNOWN_COMMENCED` بأبكر تاريخ (دلالة مختلفة أصلاً) |
| معروف + conditional knowledge | `CONDITIONAL` (البوابة أكثر تحفظاً) | `KNOWN_COMMENCED` (سابق للتغيير) |
| لا معروف + حدث مجهول | `UNKNOWN_COMMENCEMENT` | `MISSING_COMMENCEMENT` (فرق تسمية/صنف قائم) |
| NPA + مجهول | `UNKNOWN_COMMENCEMENT` | `NOT_APPLICABLE` (سابق، §10) |

التوثيق المقترح: فقرة في docstring كل من البوابة و`commencement_of` تقول إن `UNKNOWN_COMMENCEMENT` في البوابة حكم أمان بلا تاريخ، بينما الحالة الجديدة في `commencement_of` تحليل بتاريخ وفجوة، مع الجدول أعلاه في تقرير/تعليق. لا حاجة لتغيير seniority/ranking داخل البوابة؛ لكن العضو الجديد سيُتجاهل بصمت لو وصل مستقبلاً إلى `rank` في [`commencement.py:99-107`](../temporal-engine/src/temporal_engine/commencement.py) أو إلى `_BAD_COMMENCEMENT` في [`temporal.py:699-703`](../temporal-engine/src/temporal_engine/temporal.py) (الأخير سيعيد `None` أي fail-open). الأفضل من إضافة كود ميت: اختبار ثابت أن مخرجات البوابة ضمن `{None, KNOWN_COMMENCED, UNKNOWN_COMMENCEMENT, CONDITIONAL, CONFLICTING}`.

## 8. حالات القبول المقترحة (حرفية)

```
AC1  commencement_of("p1", commencements=[known e1 2023-01-01 recorded=T1, e2 recorded=None], known_at=T3)
     status=KNOWN_WITH_UNKNOWN_COMMENCEMENT, commencement_date.value=2023-01-01,
     reason="known commencement date; unknown commencement sources present", event_ids=("e1",)
AC2  نفس AC1 مع e3 unknown_date=True بدل e2
     نفس status/date/reason, event_ids=("e1","e3")
AC3  operations=[delay d1 new_effective_date=2023-01-01, delay d2 new_effective_date=None]
     نفس status/date/reason
AC4  instrument مع commencement_date=2023-01-01 + حدث recorded_at=None
     نفس status/date/reason
AC5  as_of_legal=2024-06-01, حدث معروف 2025-01-01 + حدث recorded_at=None
     status=KNOWN_WITH_UNKNOWN_COMMENCEMENT, commencement_date.value=2025-01-01,
     reason="commencement after as_of_legal; unknown commencement sources present"
AC6  تاريخان معروفان مختلفان + حدث recorded_at=None
     status=CONFLICTING, commencement_date.value is None, reason="conflicting commencement information"
AC7  معروف + conditional فقط بلا missing
     status=KNOWN_COMMENCED, commencement_date.value=2023-01-01, reason="known commencement date"
AC8  معروف + NPA
     status=KNOWN_COMMENCED, commencement_date.value=2023-01-01
AC9  known_at=T3 وحدث recorded_at=T4 (سواء known أو unknown_date) + حدث معروف
     status=KNOWN_COMMENCED (الحدث غير المعروف بعد لا يُحسب مجهولاً)
AC10 البوابة لا تنتج الحالة الجديدة: commencement_gate(...) status ∈ {None, KNOWN_COMMENCED,
     UNKNOWN_COMMENCEMENT, CONDITIONAL, CONFLICTING} في كل حالات الاختبار
```

## 9. مصفوفة الخيارات والتوصية

| الخيار | الأثر | الحكم |
|---|---|---|
| **(أ) قيمة enum جديدة** `KNOWN_WITH_UNKNOWN_COMMENCEMENT` | 1 سطر enum + 20 سطراً؛ 0 كسر؛ التاريخ يبقى ظاهراً؛ الحالة تقول "ناقص" لا "مجهول" | **موصى به** |
| (ب) إعادة استخدام `UNKNOWN_COMMENCEMENT` | إما فقدان التاريخ (مخالفة بند 3)، أو `UNKNOWN` مع تاريخ معروف وهذا تناقض اسمي/دلالي ويخلط معنى البوابة "فشل مغلق بلا تاريخ"؛ كما أنه يطمس الفرق بين "لا شيء معروف" و"معروف ناقص" | مرفوض (Instinct 1) |
| (ج) missing يغلب بلا تاريخ | الحالة تصبح `MISSING_COMMENCEMENT` بلا تاريخ؛ يفقد التاريخ المعروف | مرفوض (Instinct 3) |
| (د) reason فقط | الحالة تبقى `KNOWN_COMMENCED` وتُقرأ كيقين؛ reason غير قابل للقراءة الآلية | مرفوض ضمناً |

**التوصية الواحدة:** (أ) بقيمة واحدة `KNOWN_WITH_UNKNOWN_COMMENCEMENT`، والفرع بعد `CONFLICTING` وقبل `known_dates`، مع `missing_sources` مؤجلاً. إن أراد المدير الحفاظ على تمييز NOT_YET داخل status، فالمتغير الوحيد المعقول هو قيمتان (`KNOWN_WITH_UNKNOWN_COMMENCEMENT` و`NOT_YET_WITH_UNKNOWN_COMMENCEMENT`) بدل واحدة؛ لم أحاكيه لأنه يخالف صياغة المطلوب "قيمة جديدة" وأبند Instinct 4 الذي قال إن NOT_YET مع مجهول تأخذ الحالة الجديدة.

## 10. ملاحظات جانبية مكتشفة (خارج التصميم المطلوب، لا تغيير فيها)

1. **instrument المجهول لا يضبط `missing_flag`:** comment في [`amendments.py:1288`](../temporal-engine/src/temporal_engine/amendments.py) يقول "missing only if nothing else known"، لكن الكود لا يضبطه. مقاس: instrument بتاريخين مجهولين وحده → `MISSING_COMMENCEMENT` reason `"no commencement information found..."` (لا "date unknown")؛ instrument مجهول + حدث معروف → `KNOWN_COMMENCED` بلا فجوة. أي أن الحالة الجديدة لا تغطي هذا المصدر. قرار للمدير: توسيع الإصلاح ليشمل instrument (سيغيّر الحالتين إلى الحالة الجديدة) أو إبقاؤه.
2. **NPA يتغلب على missing عندما لا يوجد تاريخ معروف:** حدث None + حدث NPA → `NOT_APPLICABLE` بينما البوابة `UNKNOWN_COMMENCEMENT`. نفس صنف المشكلة (حالة واثقة مع فجوة) لكن خارج نطاق الفرع المطلوب.
3. **معروف + conditional knowledge:** `commencement_of` = `KNOWN_COMMENCED` والبوابة = `CONDITIONAL` (قائم قبل التغيير، اتجاه البوابة الأكثر تحفظاً).
4. **فقدان NOT_YET من status في الحالة المختلطة:** مقصود بحسب بند Instinct 4، ومعالج بـreason + التاريخ؛ يحتاج توثيقاً كي لا يُقرأ كخطأ.
5. **`CommencementResult.missing`** لا تشمل الحالة الجديدة (لأن لها تاريخاً)، ولا مستدعي لها أصلاً؛ لا حاجة لتغييرها.

## 11. حدود البحث

- محاكاة فقط في /tmp؛ لم أعدّل المستودع (الملف الوحيد الجديد هو هذا التقرير)، ولا commit/push/PR.
- لم أعدّل اختبارات النسخة لإخفاء أي كسر؛ لم يكن هناك كسر أصلاً.
- القياسات على بيانات synthetic فقط (لا بيانات حقيقية)، وعلى Python 3.12 كما في البيئة الحالية.
- لم أفحص أثر التغيير على أي مستهلك خارج هذا المستودع (لا يوجد عقد API متأثر بحسب §3.3).
