PROJECT: Temporal Legal Intelligence Engine
AGENT: SubQ Savant (Research — design evidence, STEP12 gate condition)
STATUS: تم: بحث تصميمي بمحاكاة كاملة في /tmp؛ لا كود ولا قرار ملزم في المستودع
NEED: المدير يقرر بين الخيارات (أ)/(ب)/(ج)/(د) في §6؛ التوصية: بوابة fail-closed + سجل منفصل (ب)

# STEP12_CONDITION_RESEARCH_REPORT.md

## 0. الخلاصة

- **العدّ أولاً:** يوجد 75 حدث `CommencementEvent` يُبنى فعلياً بـ`condition` غير `None` في المستودع كله (1 في السيناريو الذهبي `conditional_event`، و74 في اختبارات التخزين)، وصف legacy واحد يُقرأ من قاعدة قديمة يحمل `condition='cond-x'`. صفر أحداث مشروطة تأتي من مسار إنتاجي: `ingestion.py` و`connectors.py` و`api.py` و`golden.py` لا تذكر `CommencementEvent` إطلاقاً، والوحيد الذي يبني الحدث في `src` هو فك ترميز التخزين `storage.py:183` الذي ينقل `row["condition"]` كما هو.
- **الخرم حي وليس استشرافياً في مسار التخزين:** حدث مشروط محفوظ في SQLite يصل إلى البوابة ويجعل `replay_amendments` يطبّق عملية النص (`APPLIED`, `EXACT`) و`TemporalQueryEngine` يقول `EXACT` اليوم. بعد إصلاح البوابة يصير الاثنان `UNRESOLVED_AMENDMENT` (مقاس في §5).
- **لا اختبار واحد يثبت السلوك الخاطئ:** الحزمة 595 كلها تمر اليوم، وكل متغيرات الإصلاح لا تكسر أي اختبار دلالي. الكسر الحقيقي الوحيد هو pin لعناوين الأسطر في `test_step06_caller_audit.py` (ومعه pin أعمدة التخزين في المتغيرين `V2` و`V4` اللذين يضيفان أعمدة).
- **الـ19 golden لا تتغير في أي متغير:** 0/19 سيناريو تغيّر إسقاطه، لأن السيناريو الذهبي الوحيد الذي فيه حدث مشروط (`conditional_event`) تاريخه `LegalDate` مشروط أصلاً، فالحالة الناتجة `CONDITIONAL` قبل الإصلاح وبعده.
- **التوصية:** إصلاح البوابة fail-closed إلزامي، وسجل الحسم الأنسب هو **(ب)** في §6: كائن `ConditionFulfillment` منفصل بجدول تخزين خاص. السبب الحاسم ضد (أ): الحدث frozen والكتابة `INSERT` فقط بلا أي مسار `UPDATE`، فلا يمكن تسجيل تحقق لاحق على حدث سبق حفظه. الخيار بلا سجل (ج في §6) أرخص بأكثر من عشرة أضعاف (12 سطراً مقابل 154) لكنه يحمّل `CommencementEvent` دورين ويكلّف كل مستهلك أن يتعلم استثناء سجلات التحقق.

## 1. العدّ (شرط Instinct قبل التصميم)

### 1.1 المنهج

مسح AST لكل ملفات `.py` في المستودع كله بحثاً عن `condition` غير `None` في استدعاءات `CommencementEvent` وأدوات البناء التي تمرّره (`event`, `_ev`, `_event`)، ثم عدّ الأمثلة وقت التشغيل يدوياً من الحلقات. كل الأعداد اصطناعية (`SYNTHETIC_NOT_REAL_EGYPTIAN_LAW`) ولا تمس بيانات حقيقية.

### 1.2 النتيجة

| الموضع | النوع | العدد وقت التشغيل |
|---|---|---|
| `temporal-engine/tests/step08_scenarios.py:141` (`event("e1", CONDITIONAL, condition="ratification")`) | سيناريو ذهبي (`conditional_event`) | 1 |
| `temporal-engine/tests/test_step09_commencement_storage.py:150` داخل `test_full_roundtrip_matrix` (حلقة `for condition in (None, "if gazetted")`: 12 شكل × 3 `recorded_at` × 2 `unknown_date`) | اختبار تخزين | 72 |
| `temporal-engine/tests/test_step09_commencement_storage.py:288` `condition="if notified"` | اختبار تخزين | 1 |
| `temporal-engine/tests/test_step09_commencement_storage.py:359` `condition="hidden"` | اختبار تخزين | 1 |
| **مجموع ما يُبنى في Python** | | **75** |
| `temporal-engine/tests/test_step09_commencement_storage.py:490` إدخال SQL خام `condition='cond-x'` ثم قراءته في `:545` | صف legacy يُفكّ إلى حدث مشروط | 1 |
| `temporal-engine/src/temporal_engine/storage.py:183` `condition=row["condition"]` | فك ترميز إنتاجي (بيانات تابعة للصف، ليست قيمة ثابتة) | غير محدد |

### 1.3 التوزيع والحكم على الحجم

- 74 من 75 (98.7%) اختبارات تخزين: دورتها round-trip فقط، ولا تمرّ بالبوابة.
- 1 من 75 سيناريو ذهبي يمرّ بالبوابة، لكن تاريخه `LegalDate` مشروط (`value=None`) لا تاريخ معروف.
- 0 fixtures إدخال: `step08_replay_golden.json` مخرج مُسجّل، و`step09_legacy_schema_001.sql` يحوي العمود بلا صف مشروط.
- 0 أمثلة في الوثائق: تقارير `TASK_003B` تناقش `condition` نصاً لكن لا snippet قابل للتشغيل يضبطه.
- 0 مسار إنتاجي يُنتج حدثاً مشروطاً اليوم: `ingestion.py`, `connectors.py`, `api.py`, `golden.py` كلها 0 إشارات إلى `CommencementEvent`؛ `storage._commencement_event_from_row` هو الباني الإنتاجي الوحيد، وهو قارئ لا مُنتِج.

**القراءة:** العدد صغير جداً ومحصوّر في الاختبارات، لكن الخرم ليس استشرافياً لأن صفاً مشروطاً واحداً في التخزين يكفي لجعل البوابة تدّعي معرفة تاريخ. الإصلاح رخيص بالحجم، ومهم بالمعنى.

## 2. خريطة البوابة الحالية بدقة

### 2.1 `commencement_gate` (`commencement.py:67-146`)

- `_consider(d)` (`:94-112`): `None` ⇒ `UNKNOWN_COMMENCEMENT`؛ `legal_date_kind(d)` إذا أعطى `KNOWN_COMMENCED` يُضاف إلى `known_dates`؛ وإلا رُتِّبت الحالات السيئة `{UNKNOWN: 0, CONDITIONAL: 1, CONFLICTING: 2}` (`:104-108`) ويُحفظ الأعلى فقط في `bad_status`.
- حلقة الأحداث (`:114-124`): تصفية الهدف (`:115-116`)؛ `recorded_at is None` ⇒ `_consider(None)` أي `UNKNOWN` (`:117-120`)؛ تصفية القطع `recorded_at > known_at` تُهمَل (`:122-123`)؛ ثم `_consider(None if ev.unknown_date else ev.commencement_date)` (`:124`). **`ev.condition` لا يُقرأ إطلاقاً** في البوابة.
- حلقة العمليات (`:125-139`): فقط `DELAY_COMMENCEMENT` و`SET_EFFECTIVE_DATE` (`:28-33`)؛ `PENDING` فقط (`:128`)؛ لا `INVALID` (`:130`)؛ لا `CONFLICTING_SOURCES/UNRESOLVED` (`:132`)؛ تصفية القطع (`:134-136`)؛ ثم `_consider(op.new_effective_date)` (`:139`).
- الحسم (`:141-146`): أي `bad_status` يغلب كل التواريخ المعروفة ويعيد `(bad, None, max(known_recorded))`؛ وإلا يُعاد أحدث تاريخ معروف `KNOWN_COMMENCED`، أو `(None, None, None)`.
- `legal_date_kind` (`:51-64`): تاريخ `DateKnowledge.CONDITIONAL` يعطي `CONDITIONAL`؛ `KNOWN` بقيمة يعطي `KNOWN_COMMENCED`.

### 2.2 `commencement_of` (`amendments.py:1036-1320`)

- حلقة الأحداث (`:1077-1114`): `recorded_at is None` ⇒ `EVENT_UNKNOWN` ثم `continue` (`:1084-1087`)؛ تصفية القطع (`:1088-1089`)؛ تسجيل `event_ids/evidence/source` (`:1090-1095`)؛ `if ev.condition:` تجمع النص في `conditions` وتضبط `conditional_flag` (`:1096-1098`)؛ `unknown_date` ⇒ `EVENT_UNKNOWN` (`:1099-1102`)؛ ثم تصنيف `commencement_date` (`:1103-1114`) حيث `KNOWN_COMMENCED` يُضاف إلى `known_dates` (`:1103-1104`).
- الأسباب السباعية (`missing_causes`) من STEP06: `EVENT_UNKNOWN` (`:1086`, `:1100`, `:1113`)، `OPERATION_UNKNOWN` (`:1130`, `:1143`)، `INSTRUMENT_UNKNOWN` (`:1163`)، `MISSING_AMENDMENT` (`:1189`).
- ترتيب الحسم: التعارض أولاً (`:1204-1218`، ويشمل تاريخين معروفين مختلفين)، ثم المختلط `KNOWN_WITH_UNKNOWN_COMMENCEMENT` عندما يوجد تاريخ معروف و`missing_flag` (`:1226-1245`)، ثم `NOT_YET_COMMENCED`/`KNOWN_COMMENCED` (`:1246-1261`)، ثم `NOT_APPLICABLE` (`:1263-1275`)، ثم `CONDITIONAL` إذا `conditional_flag or condition is not None` (`:1278-1291`)، ثم `MISSING_COMMENCEMENT` (`:1293-1320`).
- `condition = conditions[0] if conditions else None` (`:1200`): مع حدثين مشروطين يُعرض شرط واحد فقط في حقل `condition`، بينما `missing_causes` يحمل الباقي.
- `CommencementResult.missing` (`amendments.py:255-260`) يغطي `MISSING_COMMENCEMENT` و`UNKNOWN_COMMENCEMENT` فقط، لا `CONDITIONAL` ولا المختلط.

### 2.3 المستهلكون

- **المنتقي (`temporal.py`)**: `_BAD_COMMENCEMENT = {CONDITIONAL, CONFLICTING, UNKNOWN_COMMENCEMENT}` (`:721-725`)؛ `commencement_uncertainty` (`:768-792`) يحوّل `CONFLICTING` إلى `(UNRESOLVED_AMENDMENT, CONFLICTING_SOURCES)` وغيره إلى `(UNRESOLVED_AMENDMENT, NONE)`؛ ويُطبَّق في `version_at` فقط ما دامت الحالة `EXACT` (`:1316-1327`).
- **الـreplay (`amendments.py`)**: `_gate_for` (`:1776-1783`) مع cache مفتاحه `(target_id, known_at)`؛ `_adjusted_legal_date` (`:1785-1794`)؛ رفض عملية النص عند بوابة غير `KNOWN_COMMENCED` (`:1927-1935`)؛ `record_commencement` (`:1724-1739`).
- **الترتيب**: `operation_ordering_date` (`:441-481`) لا يحرّك تاريخ العملية النصية إلا إذا كانت البوابة `KNOWN_COMMENCED` وتاريخها أحدث (`:476-481`).

### 2.4 موضع إدخال الشرط الآمن

- في البوابة: داخل حلقة الأحداث فقط، بعد تصفية الهدف والقطع، وقبل `_consider` للتاريخ. لا تُمس حلقة العمليات ولا ترتيب `bad_status`.
- في `commencement_of`: داخل حلقة الأحداث، بعد تسجيل المصدر والدليل، وقبل فرع `unknown_date` والتصنيف. يُضبط `conditional_flag` ويُضاف السبب، ويُمنع فقط `known_dates.append` للحدث المشروط غير المتحقق، مع إبقاء تصنيف `CONFLICTING`/`NOT_APPLICABLE` ظاهراً.
- هذا لا يمس فروع العمليات والأداة والتعديل ولا ترتيب الحسم، فتبقى مقاييس STEP05/06 كما هي. القياس في §3.3: كل اختبارات `ac1-ac11` و`ROWS` في `test_step06_symmetry` و9072 توليفة في `test_step06_property` تمرّ.

## 3. الإصلاح fail-closed

### 3.1 القاعدة المقاسة (المتغير `V1`)

حدث `condition` غير `None` وغير مُثبت التحقق: لا يدخل `known_dates` أبداً، ويُعامل كـ`CONDITIONAL` في البوابة، ويضيف سبباً ظاهراً في `commencement_of`.

```python
# commencement.py: داخل حلقة الأحداث
if getattr(ev, "condition", None):
    _consider(LegalDate(value=None, precision=DatePrecision.UNKNOWN,
                        knowledge=DateKnowledge.CONDITIONAL,
                        uncertainty=ev.condition))
    continue
_consider(None if ev.unknown_date else ev.commencement_date)
```

```python
# amendments.py: داخل حلقة الأحداث
if ev.condition:
    conditions.append(ev.condition)
    conditional_flag = True
    missing_flag = True
    missing_causes.add("CONDITION_UNRESOLVED")
...
if kind == CommencementStatus.KNOWN_COMMENCED:
    if not ev.condition:
        known_dates.append(ev.commencement_date)
```

### 3.2 البدائل المقاسة

- **سبب مستقل أم حالة مستقلة؟** القائمة الحالية `CONDITIONAL` كافية، ولا حاجة لقيمة enum جديدة. إضافة status جديد للبوابة تكسر `test_ac10_gate_never_emits_new_status` (المجموعة المسموحة خمس حالات فقط) وتفرض تحديث `_BAD_COMMENCEMENT` وكل مستهلك؛ تكلفة بلا عائد لأن `CONDITIONAL` تعني بالضبط "الشرط غير محسوم".
- **بدون سبب `CONDITION_UNRESOLVED`** (المتغير `v1b_no_cause`): الحزمة تبقى 595 بلا كسر دلالي إضافي، لكن حدثاً معروفاً آخر + حدث مشروط يعطي `KNOWN_COMMENCED` (مقاس: `conditional + known => KNOWN_COMMENCED 2022-06-01`)، وهذا يخالف حكم Instinct ("المختلطة لو فيه معروف تاني"). السبب ليس تزييناً، بل هو ما يجعل الحالة المختلطة تظهر.
- **`CONDITIONAL` قبل `recorded_at=None`** (المتغير `v1c_cond_first`): الحدث المشروط ذو الوقت المجهول يصبح `CONDITIONAL` بدل `UNKNOWN`/`MISSING`، مع نفس الكسر الوحيد (pin). أوصي به لأنه يظهر سبب الشرط كما طلب الحكم، والفرق الآخر لفظي في تصنيف سيئين كلاهما يفشل مقفولاً.
- **تسمية المختلط:** `KNOWN_WITH_UNKNOWN_COMMENCEMENT` تُعاد استخدامها كما هي. تسمية أدق جديدة تعني تعديل enum و20 موضعاً (4 في `src` و16 في الاختبارات) بلا تغيير قانوني.

### 3.3 ماذا ينكسر فعلاً

| المتغير | الحزمة (595) | الكسر | golden |
|---|---|---|---|
| `V0` اليوم | OK | 0 | 0/19 |
| `V1` بوابة فقط | 1 failure, 1 skip | `test_repo_call_sites_match_allowlist` (pin عناوين أسطر) | 0/19 |
| `V1b` بلا سبب | 1 failure, 1 skip | نفس الـpin | 0/19 |
| `V1c` شرط أولاً | 1 failure, 1 skip | نفس الـpin | 0/19 |
| `V2` حقول على الحدث | 2 failures, 1 skip | pin الأسطر + `test_fresh_database_has_columns_and_indexes` | 0/19 |
| `V3` كائن منفصل | 1 failure, 1 skip | pin الأسطر | 0/19 |
| `V4` حدث تحقق | 2 failures, 1 skip | pin الأسطر + pin أعمدة التخزين | 0/19 |

الـskip الوحيد في نسخة `/tmp` سببه غياب وثائق `TASK_003_A` عن النسخة، وليس تغيّراً سلوكياً.

**الإجابة على سؤال "أي اختبار يثبت أن المشروط معروف اليوم؟":** لا يوجد. السيناريو الذهبي الوحيد `conditional_event` تاريخه مشروط أصلاً، فإسقاطه لا يتغير. الحزمة لا تحرس هذا الخرم اليوم، لذا يجب إضافة اختبارات جديدة للسلوك fail-closed مع التنفيذ.

## 4. سجل الحسم المنفصل

المبدأ المشترك في كل التصاميم: النص الحر `condition` لا يمنح تحققاً أبداً. التحقق يأتي فقط من حقول/كائن مُهيكل يحمل تاريخ التحقق ودليله ووقت تسجيله.

### 4.1 (أ) حقول جديدة على `CommencementEvent` (المتغير `V2`)

```python
condition_fulfilled_at: LegalDate | None = None
condition_evidence_id: str | None = None
condition_recorded_at: datetime | None = None
```

- **توقيع البوابة:** بلا تغيير؛ `condition_verified(ev, known_at)` يقرأ الحقول الثلاثة.
- **السلوك:** متحقق (تاريخ معروف + دليل + `condition_recorded_at` داخل القطع) ⇒ الحدث يُعامل كتاريخه العادي؛ غير متحقق أو مسجّل بعد القطع أو بلا وقت تسجيل ⇒ `CONDITIONAL` (مقاس).
- **التخزين:** ثلاثة أعمدة في `commencement_events` + ALTER في `initialize` + `001_initial.sql`؛ الاسترجاع مع فك ترميز الحدث نفسه.
- **القياس:** 4 ملفات `src`، +78/−3، migration +4/−1، كسران ظاهران، 0/19 golden.
- **العيب الحاسم:** التحقق يصل غالباً بعد تخزين الحدث، والحدث frozen والجدول `INSERT` فقط بلا أي `UPDATE` (لا يوجد مسار update ولا trigger يسمح به). إضافة تحقق لاحق تتطلب `UPDATE` جديداً، وهو خرق لنهج append-only الذي بناه STEP09/STEP11. تصلح (أ) فقط لو كان التحقق معروفاً عند أول إدخال.

### 4.2 (ب) كائن/جدول منفصل `ConditionFulfillment` (المتغير `V3`)

```python
@dataclass(frozen=True)
class ConditionFulfillment:
    fulfillment_id: str
    condition_event_id: str
    fulfilled_at: LegalDate
    evidence_id: str
    source_amendment_id: str | None = None
    recorded_at: datetime | None = None
```

- **توقيع البوابة:** `commencement_gate(..., known_at=None, fulfillments: Sequence[ConditionFulfillment] = ())`؛ و`commencement_of(..., fulfillments=())`؛ و`replay_amendments(..., fulfillments=())`؛ و`commencement_uncertainty(..., fulfillments=())`؛ و`version_at(..., fulfillments=())`؛ و`TemporalQueryEngine(..., fulfillments=())`.
- **السلوك:** `verified_condition_event_ids(events, fulfillments, known_at)` في `commencement.py` هو الرأي الواحد: يشترط أن يكون الحدث ضمن المجموعة، والتاريخ معروفاً، والدليل موجوداً، و`recorded_at` للسجل داخل القطع. بعد القطع أو بلا وقت تسجيل أو بلا دليل ⇒ لا تحقق (مقاس).
- **التخزين:** جدول `condition_fulfillments` بمفتاح `fulfillment_id` وFK إلى `commencement_events(event_id)` وفهرس `(condition_event_id, recorded_at)`؛ `append_condition_fulfillment` و`list_condition_fulfillments(known_at)`؛ migration في `001_initial.sql` و`rollback` ونفس ALTER/`CREATE TABLE IF NOT EXISTS` في `initialize`.
- **الاسترجاع:** استعلام ثانٍ مقصوص بالقطع، منفصل عن جلب الأحداث.
- **القياس:** 6 ملفات `src`، +154/−9، migration +13 وrollback +2، كسر ظاهري واحد، 0/19 golden، round-trip وتصفية القطع في SQLite يعملان (مقاسان في `/tmp`).
- **المخاطر:** يمرر تسلسلاً ثانياً عبر كل باب؛ باب ينسى تمريره يفشل مقفولاً (لا خطأ دلالي) لكن الشرط لا يُحسم فيه أبداً. وتعدد سجلات التحقق لنفس الحدث غير محسوم بعد (أيها يفوز؟ يجب قاعدة: الأحدث `recorded_at` أو تعارض مقفول).

### 4.3 (ج) حدث تحقق append-only (المتغير `V4`)

```python
fulfills_event_id: str | None = None   # على CommencementEvent
```

- **توقيع البوابة:** بلا تغيير؛ الحدث الذي يحمل `fulfills_event_id` هو سجل تحقق لا مصدر تاريخ.
- **السلوك:** تُبنى مجموعة `fulfilled_ids` من أحداث التحقق المعروفة بالقطع التي تحمل `evidence_id`؛ الحدث المشروط الموجود فيها يُعامل كتاريخه العادي. سجل التحقق نفسه لا يساهم بتاريخ، وحتى وقت تسجيله المجهول لا يخفض البوابة (أُصلح ذلك أثناء القياس: قبل الإصلاح كان سجل تحقق بلا `recorded_at` يحوّل الحالة إلى `UNKNOWN_COMMENCEMENT`).
- **التخزين:** عمود واحد `fulfills_event_id` + ALTER وmigration.
- **الاسترجاع:** نفس استعلام الأحداث؛ سجلات التحقق تصل معها.
- **القياس:** 4 ملفات `src`، +59/−7، migration +2/−1، كسران ظاهران، 0/19 golden.
- **المخاطر:** `CommencementEvent` تحمل دورين متناقضين (مصدر نفاذ وسجل حسم)، وكل مستهلك مستقبلي يجب أن يتعلم أن `fulfills_event_id` ليس حدث نفاذ، وإلا دخل تاريخه في الترتيب/التعارض. لا يوجد تمثيل للتعارض بين سجلين، و"أي تاريخ يوضع في سجل التحقق" غير محدد (تاريخ التحقق القانوني أم تاريخ النفاذ؟).

### 4.4 بلا سجل (الخيار ج في §6)، ويقابله (د) إبقاء التجاهل (`V0`)

البوابة fail-closed فقط (المتغير `V1`). الحدث المشروط يبقى `CONDITIONAL` إلى الأبد، وعملية النص تُرفض دائماً في `amendments.py:1927-1935`، ولا يمكن تمثيل تحقق شرط وقع فعلاً إلا بتعديل الحدث (`UPDATE`) أو تجاهل الشرط، وكلاهما مرفوض. الكلفة التشغيلية: تعديل مشروط واحد يبقى غير قابل للتطبيق نهائياً. هذا هو اليوم الذي يرفضه Instinct، ويُعرض هنا للقياس فقط: 2 ملفات، +12/−1، بلا migration، كسر واحد. الخيار (د) إبقاء التجاهل (`V0`): صفر تغيير، لكن الخرم يبقى كما هو مقاساً في §5.

### 4.5 التوصية بينها

**(ب) `ConditionFulfillment` المنفصل (`V3`).** هو الوحيد الذي يبقي الحسم سجلاً منفصلاً حقيقياً (كما نصّ الحكم)، append-only، بوقت تسجيل خاص يُقطع، وبلا توسيع نوع الحدث. تكلفته المطلقة صغيرة (154 سطراً، 6 ملفات، جدول واحد)، والفارق عن الخيار بلا سجل يقابله خطر تحميل الحدث دورين. (أ) مستبعدة بعيب الـ`UPDATE`، و(د) مرفوضة بالحكم.

## 5. التفاعلات المقاسة

العمود "اليوم" من الشجرة الحالية، و"بعد V1" من نسخة `/tmp` المعدلة، على هدف `p1` وعملية نص `a1` وتاريخ قانوني 2023-06-01 وقطع T3.

| الحالة | اليوم | بعد V1 |
|---|---|---|
| مشروط + تاريخ معروف | gate `KNOWN_COMMENCED 2023-01-01`، `commencement_of KNOWN_COMMENCED`، replay `EXACT`، المنتقي `EXACT` | gate `CONDITIONAL`، `commencement_of CONDITIONAL` + `CONDITION_UNRESOLVED`، replay/المنتقي `UNRESOLVED_AMENDMENT` |
| مشروط + `unknown_date` | gate `UNKNOWN_COMMENCEMENT`، `commencement_of CONDITIONAL` (`EVENT_UNKNOWN`) | gate `CONDITIONAL` (بترتيب الشرط أولاً)، `commencement_of CONDITIONAL` (`CONDITION_UNRESOLVED`, `EVENT_UNKNOWN`) |
| مشروط + `recorded_at=None` | gate `UNKNOWN_COMMENCEMENT`، `commencement_of MISSING_COMMENCEMENT` (`EVENT_UNKNOWN`) | كما هو، أو `CONDITIONAL` بترتيب الشرط أولاً (متغير `V1c`) |
| مشروط بعد القطع | يُستبعد تماماً، replay/المنتقي `EXACT` | كما هو (لا يعرفه القطع، وهذا صحيح) |
| مشروط + حدث معروف آخر | gate `KNOWN_COMMENCED`، `commencement_of CONFLICTING` (تاريخان مختلفان) | gate `CONDITIONAL`، `commencement_of KNOWN_WITH_UNKNOWN_COMMENCEMENT` بتاريخ المعروف + السبب |
| مشروط + حدث متعارض | gate `CONFLICTING`، المنتقي `CONFLICTING_SOURCES` | كما هو + سبب الشرط |
| مشروطان لهدف واحد | gate `KNOWN_COMMENCED` بأحدث تاريخ، `commencement_of CONFLICTING` | gate `CONDITIONAL`، `commencement_of CONDITIONAL` + السبب |
| مشروط + عملية تأجيل معروفة | gate `KNOWN_COMMENCED` | gate `CONDITIONAL` |
| مشروط محفوظ في التخزين ثم replay | `EXACT` والتطبيق `APPLIED` | `UNRESOLVED_AMENDMENT` والتطبيق `UNRESOLVED` |
| مشروط محفوظ في التخزين ثم المنتقي | `EXACT` | `UNRESOLVED_AMENDMENT` |
| سجل تحقق مسجّل T3 (داخل القطع) | لا يوجد تمثيل | `KNOWN_COMMENCED` و`APPLIED`/`EXACT` (V2/V3/V4) |
| سجل تحقق مسجّل T4 (بعد القطع) | لا يوجد تمثيل | يبقى `CONDITIONAL` و`UNRESOLVED` (V2/V3/V4) |
| سجل تحقق `recorded_at=None` | لا يوجد تمثيل | يبقى `CONDITIONAL` (V2/V3/V4) |
| مشروطان أحدهما متحقق | لا يوجد تمثيل | `commencement_of` مختلط بتاريخ المتحقق + سبب غير المتحقق؛ البوابة `CONDITIONAL` |
| سجل تحقق بلا دليل (V2/V3/V4) أو بتاريخ تحقق غير معروف (V2/V3) | لا يوجد تمثيل | لا تحقق، يبقى `CONDITIONAL` |

**STEP10 wiring:** الحدث المشروط من التخزين يصل البوابة كما هو (فك الترميز ينقل `condition` حرفياً)، وهذا مُقاس أعلاه. لا تُفلتر SQL على `condition` (`test_no_semantic_filtering_in_sql` يمنع ذلك)، فالفلترة الجديدة في Python داخل البوابة فقط.

## 6. مصفوفة الخيارات والتوصية

| الخيار | ملفات `src` | السطور (مقاس) | Migration | اختبارات مكسورة ظاهرياً | أحداث مشروطة متأثرة | golden |
|---|---|---|---|---|---|---|
| (أ) بوابة + سجل على الحدث | 4 | +78/−3 | 001: +4/−1 (3 أعمدة) | 2 | 75 + صف legacy | 0/19 |
| (ب) بوابة + سجل منفصل | 6 | +154/−9 | 001: +13، rollback: +2 (جدول + فهرس) | 1 | 75 + صف legacy | 0/19 |
| (ج) بوابة فقط بلا سجل | 2 | +12/−1 | لا شيء | 1 | 75 + صف legacy | 0/19 |
| (د) إبقاء التجاهل | 0 | 0 | لا شيء | 0 | 0 | 0/19 |

**التوصية للمدير:**

1. إصلاح البوابة fail-closed بـ`CONDITIONAL` والسبب `CONDITION_UNRESOLVED`، بترتيب الشرط قبل `recorded_at=None` (`V1c`). هذا الجزء إلزامي ومستقل عن اختيار السجل.
2. سجل الحسم: **(ب)** كائن `ConditionFulfillment` منفصل. إن أراد المدير أصغر سطح تخزين ممكن، فـ(ج) هو البديل الأرخص مع اعتراف صريح بأن الحدث يحمل دورين.
3. إضافة اختبارات تحرس الخرم: حدث مشروط بتاريخ معروف لا يمنح `EXACT` في البابين، وسجل تحقق بعد القطع لا يحسم، وسجل تحقق داخل القطع يحسم.

## 7. الحدود وما لم يُقَس

- لا بيانات حقيقية ولا قاعدة إنتاج: كل القياس على SQLite مؤقتة وبيانات اصطناعية.
- الحزمة في نسخة `/tmp` تُظهر skip واحداً لغياب وثائق `TASK_003_A`؛ في المستودع 595 OK.
- لم أُعد توليد الـgolden في المستودع؛ قارنت الإسقاط المحسوب في `/tmp` مع الملف المحفوظ، والفرق 0/19.
- تمرير `fulfillments` عبر `query.py` نُفِّذ في (ب) أي `V3` فقط؛ في (أ) `V2` و(ج) `V4` لا يحتاج تسلسلاً ثانياً لأن السجل يسافر داخل الحدث نفسه.
- قرار مفتوح لم يُحسم هنا: هل يأخذ الحدث المشروط عند التحقق تاريخه المؤقت (`commencement_date`) أم تاريخ التحقق إن كان لاحقاً؟ كل التصاميم المقاسة استخدمت التاريخ المؤقت، التزاماً بنص الحكم ("التاريخ اللي هياخده لو الشرط اتحقق")، لكن الحسم القانوني قد يفضّل الأحدث. هذا قرار المدير.
- قرار مفتوح آخر: عند تعدد سجلات التحقق لنفس الحدث (في (ب)/(ج)) لا قاعدة فوز بعد؛ يجب حسمها (الأحدث `recorded_at` أو تعارض مقفول) قبل التنفيذ.

## ملحق: إعادة إنتاج المحاكاة

```bash
# الأساس (المستودع)
PYTHONPATH=temporal-engine/src python3 -m unittest discover -s temporal-engine/tests   # Ran 595 tests, OK

# نسخ المحاكاة (لا تُمس المستودع)
/tmp/step12_sim/pristine        # نسخة الحزمة الأصلية
/tmp/step12_sim/v1_gate         # بوابة fail-closed + commencement_of
/tmp/step12_sim/v1b_no_cause    # بلا سبب CONDITION_UNRESOLVED
/tmp/step12_sim/v1c_cond_first  # CONDITIONAL قبل recorded_at=None
/tmp/step12_sim/v2_fields       # (أ) حقول على الحدث
/tmp/step12_sim/v3_separate     # (ب) ConditionFulfillment + جدول
/tmp/step12_sim/v4_append       # (ج) حدث تحقق append-only
/tmp/step12_sim/probe.py        # مصفوفة البوابة/commencement_of/البابين
/tmp/step12_sim/storage_probe.py
/tmp/step12_sim/selector_storage_probe.py
```
