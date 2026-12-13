PROJECT: Temporal Legal Intelligence Engine
AGENT: SubQ Savant (Research — STEP11 structural slot)
STATUS: تم — بحث تصميمي وقياس كامل في /tmp؛ لا قرار ملزم ولا تعديل في المستودع
NEED: لا شيء من المالك؛ المدير يقرر بعد التقرير

# STEP11_SLOT_RESEARCH_REPORT.md

## 0. الملخص والنتيجة الواحدة الموصى بها

هوية الخانة الحالية نصية: `_position_slot` ترجع `old_text`/`insert_text` و`_positions_overlap` تقارن بالتساوي أو الاحتواء الحرفي. هذا يجعل هوية الموضع مشتقة من نص مستخرج من PDF، والاتجاه الخطير هو التعارض الفائت عند اختلاف طفيف في النص (OCR/مسافة/تطبيع حرف).

قياسي في نسخة /tmp كاملة (وليس تقديرًا): حذف الخانة النصية دون بديل يجعل 17 وحدة اختبار تفشل (منها 1 خط تثبيت caller-audit، و12 في `tests/test_step07_conflicts_v2.py`، و4 سيناريوهات golden)، لأن الاختبارات الحالية كلها عمليات بلا عنوان بنصوص `old_text` فقط. وأي fallback نصي يحافظ على الحزمة الخضراء لكنه يُبقي البج: تحت الهوية النصية زوج OCR (نفس الفقرة بنص مختلف قليلاً) لا يتعارض، وزوجان مختلفان بنص متطابق يتعارضان.

**التوصية الواحدة (تفصيلها في §7):** الخيار (أ) مع تعديل واحد مقاس: هوية بنيوية صريحة (`slot_address` + `address_source`)، وحالة ثالثة `SLOT_UNKNOWN` تُعرض ولا تُطبّق ولا تُعلن تعارضًا (`ConflictStatus.POSSIBLE_CONFLICT` + `ExecutionStatus.UNRESOLVED`)، وعنوان `DERIVED` موسوم `_PROVISIONAL`، وحذف الخانة النصية. literal «غير حاجبة» مرفوض بالقياس: عند عدم الحجب تُطبَّق عمليتا `INSERT_TEXT` و`REPLACE_TEXT` كاملتان بصمت في نفس الموضع (مقاس).

## 1. المنهج والخط الأساس

- المستودع: `global-law/` فرع `fix/task-003b-temporal-integrity` عند `3dbc3ebe9e4`، مع STEP01–10 غير الملتزمة.
- النسخة القابلة للقياس: `cp -a temporal-engine /tmp/step11/temporal-engine`، والحزمة تعاد: `PYTHONPATH=src python3 -m pytest -q` ← **`581 passed, 1 skipped, 9236 subtests passed`** (أي 582 اختبارًا مجمّعًا: 581 ناجح + 1 متخطى) في 2.18s.
- كل التجارب على نسخة `/tmp/step11/variant` بترقيع في /tmp فقط. لم أعدّل أي ملف في المستودع، ولم ألتزم أو أدفع أي شيء.
- قست كل بديل مرتين: الحزمة الكاملة (pytest) و19 سيناريو STEP08 عبر `project()` (الـgolden المسجّل). الفرق بين البدائل يظهر في: عدد الوحدات الفاشلة، السيناريوهات الـ19 المتغيرة، وهل تتغير الحالة القانونية (provisions/versions) أم التسميات فقط (applications/conflicts).

## 2. خريطة الخانة الحالية واستعمالاتها

### 2.1 `_position_slot` و`_positions_overlap`

- `_position_slot` في `src/temporal_engine/amendments.py:781-790`، ومستدعيها الوحيد `detect_conflicts` عند `:834`؛ لا اختبار يستوردها (خاصة).
- القيم:
  - `REPLACE_TEXT`/`DELETE_TEXT`/`RETROACTIVE_EFFECT` ← `old_text` (وقد يكون `None`).
  - `INSERT_TEXT` ← `insert_text` وإلا `new_text`.
  - `REPEAL_PROVISION`/`REPEAL_INSTRUMENT` ← `None`.
  - `RENUMBER_PROVISION`/`MOVE_PROVISION`/`MODIFY_SCOPE` ← علامات `_METADATA_SLOT_LABELS` = `"\x00renumber"`/`"\x00move"`/`"\x00scope"`.
- `_positions_overlap` (`:793-796`): `None` في أي طرف يعني «المادة كاملة» فيتقاطع مع أي خانة؛ وإلا `a == b or a in b or b in a` (احتواء حرفي).

### 2.2 المستهلكون

- إعادة التشغيل (الـpre-pass): `detect_conflicts(effective_ops, ADJUSTED, ...)` عند `amendments.py:1682-1691`.
- الحجب: `conflicted_op_ids` يجمع `c.operation_ids` من كل التعارضات (`:1692-1694`)، والبوابة عند `:1938-1950` تعطي العملية `ExecutionStatus.CONFLICT` + `ConflictStatus.CONFLICTING_SOURCES` + `NEEDS_OWNER_REVIEW`، وتعلّم الهدف `UncertaintyStatus.CONFLICTING_SOURCES`.
- `Conflict.conflict_status` **لا يُقرأ في هذه البوابة إطلاقًا**؛ الحجب بالعضوية في `operation_ids` فقط. لذلك `POSSIBLE_CONFLICT` اليوم «يحجب» لو أنتجته القاعدة، رغم عدم إنتاجه في أي مكان.
- `api.py`/`openapi.json`: لا يعرّضان `Conflict` ولا حقول `AmendmentOperation`؛ `retrieve_uncertainty_and_conflict_details` يعيد `QueryResult` بـ`conflict_status` فقط (`api.py:222-225`، `query.py:237-243`). لا تغيير API مطلوب لنموذج العنوان.
- التخزين: `storage.py:437-492` يكتب 35 عمودًا، و`:603-654` يعيد البناء. لا شيء يعتمد على الخانة نصيًا هناك.
- الاختبارات المباشرة: `tests/test_step07_conflicts_v2.py` (تؤكد الأنواع والـids)، `tests/test_task003b_temporal_integrity.py:647-655`، `tests/test_owner_decisions.py:247-256`، و`tests/step08_scenarios.py:298-300` عبر الـgolden.

### 2.3 دلالات `None` وعلامات METADATA

`None` اليوم تعني شيئين مختلفين معًا: «المادة كاملة» (repeal، وreplace بلا old_text) و«غير معروف». هذا الخلط نفسه هو أصل المشكلة: لا يمكن التمييز بين «أغطي كل المواضع» و«لا أعرف موضعي». في النموذج البنيوي يجب فصلهما: `SlotAddress(())` = الهدف كامل، و`None` = مجهول.

علامات METADATA ليست مواضع في المستند بل حقول وصفية (رقم المادة/الحاوية/النطاق)؛ أبقيتها خانة حقلية تتقاطع فقط مع نفس العلامة، وتتقاطع مع الهدف الكامل (كما اليوم `None` مقابل العلامة)، ولا تتقاطع مع عنوان مستندي محدد. لم تنكسر أي اختبار بسبب هذا التمييز.

### 2.4 تفاعل H6

H6 (`amendments.py:862-892`) تجمّع `REPLACE_TEXT` بالمفتاح `(target_id, legal_order, old_text)` وتنتج `CONFLICTING_EFFECTIVE_DATES` حتى لو قرر الترتيب (BEFORE/AFTER). أي أن هوية نصية تعيش داخل قاعدة منفصلة: إذا أزال التصميم الخانة النصية من `detect_conflicts` وظل H6 على `old_text`، يبقى «الاحتواء الحرفي» بابًا خلفيًا لهوية الموضع.

### 2.5 من يعتمد على النص حرفيًا (قياس)

- 19 سيناريو STEP08 = 35 عملية؛ `insert_text` غير مستخدم إطلاقًا، و`payload={}` في كل عملية، و`old_text` موجود في 30 عملية (5 عمليات delay/set بلا old_text).
- في شجرة الاختبارات: ~136 سطر إنشاء `old_text` (بعد استبعاد plumbing)، و3 أسطر `insert_text` (إنشاء واحد فقط)، و22 إنشاء `payload` حرفيًا.
- لا يوجد أي fixture/golden JSON يحتوي كائنات `AmendmentOperation`؛ الـgolden إسقاطات فقط.
- لا يوجد أي marker بنيوي («المادة»، «Article»، «§»، «بند»، «حرف») في أي قيمة نصية لعملية أو payload أو `original_text_reference`؛ الـ§ في الشجرة كلها إحالات توثيقية في docstrings. `original_text_reference` يحمل قيمًا مثل `"synthetic-original"` و`"o"` فقط.

## 3. نموذج العنوان: الخيارات والقياس

### 3.1 (أ) `slot_address` + `address_source` على `AmendmentOperation` (الموصى به)

```python
class AddressSource(str, Enum):
    EXPLICIT = "EXPLICIT"
    DERIVED = "DERIVED"

@dataclass(frozen=True)
class SlotAddress:
    segments: tuple[tuple[str, str], ...] = ()   # ((level, label), ...) level ∈ article/paragraph/item/letter
    # relation(other) -> EQUAL | CONTAINS | CONTAINED | DISJOINT | UNKNOWN

# AmendmentOperation (حقول جديدة في النهاية، افتراضية):
slot_address: SlotAddress | None = None
address_source: AddressSource | None = None
```

- `__post_init__`: يرفض مستوى مجهولًا أو ترتيبًا مكررًا/غير تصاعدي أو label فارغًا، ويرفض `slot_address` بلا `address_source` أو العكس (المصدر لا يُترك ضمنيًا أبدًا). `None/None` = لا عنوان.
- التوافق الرجعي: الحقول في النهاية بقيم افتراضية؛ الحزمة في وضع «النص كما هو» تعطي 580 ناجحًا + 1 متخطى + فشل caller-audit واحد فقط (تثبيت سطر `commencement_of` الذي يتحرك عند إضافة كود، ويُعاد حسابه في نفس التغيير كما في كل خطوة سابقة). لم ينكسر أي إنشاء قائم.
- الحجم المقاس في النموذج الأولي: `domain.py` +70 سطرًا، `storage.py` +27، والـmigration عمودان (+4 أسطر). جزء كبير من +225 في `amendments.py` هو مفاتيح محاكاة/مسار قديم للقياس، لا كود إنتاجي.

### 3.2 (ب) حقول مفصولة `paragraph/item/letter` كسلاسل اختيارية

- التوقيع: ثلاثة حقول نصية + `address_source` = 4 حقول و4 أعمدة بدل 2.
- `target_id` يحمل المادة؟ ليس دائمًا: `target_id` حقل واحد غير مُصنّف يقبل provision أو instrument (تحقق: `_target_exists` عند `amendments.py:2888-2896`، والتخزين `target_id TEXT NOT NULL` بلا FK نوعي). فحين يكون الهدف instrument تضيع المادة تمامًا، وحين يكون provision لا يمكن التحقق من تطابق «المادة» المذكورة في النص مع الـprovision.
- لا يستطيع تمثيل فجوة في المنتصف (بند بلا فقرة) كحالة صريحة، ولا تمييز «فقرة 2 من أي مادة» عن «مادة 5 فقرة 2».
- التوافق الرجعي والحجم: نفس صفر كسور إضافية على الحزمة (حقول افتراضية)، لكن 4 أعمدة بدل 2 ودلالات أضعف.

### 3.3 (ج) داخل `payload`

- لا مخطط ولا تحقق ولا فهرس: `payload` يُتحقق فقط أنه `Mapping`، ويُخزن JSON (`storage.py:488,651`).
- `payload` يدخل في `_op_conflict_signature` (`amendments.py:761`) فتصبح عمليتان مختلفتان في العنوان «مختلفتي الأثر» حتى لو كان أثرهما واحدًا — ربط غير مقصود بين العنوان وحكم التعارض.
- إعادة التشغيل تقبل تغييرات correction على مفاتيح payload فقط `{"position", "partial", "affected_text_reference"}` (`amendments.py:2494-2504`)؛ تصحيح يغيّر `payload.slot_address` يصبح `UNRESOLVED` «لا يمكن تمثيله append-only». أي أن العنوان في payload غير قابل للتصحيح.
- مرفوض، والحجم صفر أعمدة لا يعوّض هذه القيود.

### 3.4 قواعد الاحتواء (تعريف دقيق)

كل عنوان سلسلة مقاطع مرتبة بترتيب المستويات الثابت `article < paragraph < item < letter`، وقد تغيب مستويات.

1. **التساوي**: السلسلتان متطابقتان مقطعًا بمقطع.
2. **الاحتواء**: عنوان أقصر (أو مساوٍ في البادئة) يحوي عنوانًا أطول إذا كان كل مقطع من الأقصر يطابق مقطع الأطول في نفس المستوى (بادئة). العنوان الفارغ `()` يحوي كل عنوان، فهو الهدف الكامل.
3. **التنافر**: إذا اختلف مقطعان في مستوى مشترك (مثل `paragraph=2` مقابل `paragraph=3`) ← `DISJOINT` قطعًا.
4. **مستويات غائبة في المنتصف (فجوة)**: إذا تطابقت كل المستويات المشتركة لكن لا أحدهما بادئة للآخر (مثل `article=5/item=3` مقابل `article=5/paragraph=2/item=3`) ← `UNKNOWN`، لا احتواء ولا تنافر. الفجوة عنوان ناقص، وليست wildcard.

مصفوفة القياس الفعلية:

| a | b | relationship |
|---|---|---|
| `article=5/paragraph=2` | `article=5/paragraph=2` | EQUAL |
| `article=5` | `article=5/paragraph=2/item=3` | CONTAINS |
| `article=5/paragraph=2` | `article=5/paragraph=2/item=3` | CONTAINS |
| `article=5/paragraph=2` | `article=5/paragraph=3` | DISJOINT |
| `article=5/paragraph=2` | `article=6/paragraph=2` | DISJOINT |
| `article=5/item=3` | `article=5/paragraph=2/item=3` | UNKNOWN (فجوة) |
| `article=5/item=3` | `article=5/letter=b` | UNKNOWN (فجوة) |
| `()` | `article=5/paragraph=2` | CONTAINS |
| `paragraph=2` | `article=5/paragraph=2` | UNKNOWN (لا مادة في الأول) |

**نتيجة إضافية لم تكن في حكم Instinct:** العناوين نفسها نصوص (labels). `article=٥` مقابل `article=5` يعطي `DISJOINT` بالقياس — أي أن اتجاه OCR يمكن أن يعود داخل الـlabel إذا لم يُطبّع. التوصية: تطبيع واحد للـlabels عند الإنشاء (NFKC + قلب الأرقام العربية-الهندية إلى ASCII + trim + casefold للاتين)، مع اختبارات، لأن هذا جزء من مفردات العنوان البنيوي لا من مطابقة النص الحر.

## 4. قاعدة التعارض v3 والقياس

### 4.1 القاعدة

لكل زوج على نفس `target_id`:

1. `relation(a,b)` من فضاء العنوان: `EQUAL`/`CONTAINS`/`CONTAINED` ← «نفس الخانة»؛ `DISJOINT` ← لا شيء.
2. `UNKNOWN` (عنوان غائب أو فجوة) ← **الحالة الثالثة**، وليس تعارضًا ولا «لا تعارض»: سجل `SLOT_UNKNOWN` بحالة `POSSIBLE_CONFLICT`.
3. بعد ثبوت «نفس الخانة» تُطبَّق قاعدة الترتيب الحالية كما هي: `UNORDERABLE` ← تعارض (مع إعفاء UNKNOWN-cause والأثر المتطابق)، `EQUAL` ← `legal_order` يحسم أو تعارض، `BEFORE/AFTER` ← تعارض فقط إذا كان repeal يسبق تعديل نص.
4. الإلغاء (repeal) عنوانه الهدف الكامل، لذا يحوي أي عنوان آخر على نفس الهدف، حتى لو كان عنوان الطرف الآخر مجهولًا (قاعدة امتصاص قستها: أزالت فشل اختبار واحد، `test_repeal_and_replace_same_slot_ambiguous` عاد أخضر).

### 4.2 جدول القياس الكامل (الحزمة + الـ19)

| البديل | فشل الحزمة (582) | سيناريوهات golden متغيرة | تغير الحالة القانونية (provisions/versions) |
|---|---|---|---|
| V0 الخط الأساس في المستودع | 0 | 0/19 | — |
| V1 حقول عنوان + خانة نصية (fallback) | 1 (pin فقط) | 0/19 | لا |
| V2 mutant: يتجاهل العنوان ويطابق النص | 1 (pin) | 0/19 | OCR لا يتعارض، والعكس يتعارض كذبًا |
| V3 الخانة الكلية fallback | 2 | 0/19 | لا |
| V4 بنيوي، المجهول = لا تعارض | 17 | 4/19 | نعم: 4 سيناريوهات تُطبَّق |
| V5 بنيوي، المجهول = تعارض حاجب | 17 | 4/19 | لا |
| V6 بنيوي، المجهول = hold موسوم (`UNRESOLVED`/`POSSIBLE_CONFLICT`) | 19 | 4/19 | لا |
| V7 بنيوي، المجهول = غير حاجب (`POSSIBLE_CONFLICT` + بوابة تفلترة) | 17 | 4/19 | نعم: 4 سيناريوهات تُطبَّق |
| V8 اشتقاق وقت التشغيل فقط (بلا حقل مخزن) | 17 | 4/19 | نفس V7 (0 عنوان مشتق من 35 عملية) |
| V9 H6 مجمعة بالعنوان | 4 | +1 (h6_baseline) | H6 تضيع على البيانات القديمة |
| V10 H6 هجينة (عنوان إن وُجد وإلا old_text) | 1 (pin) | 0/19 إضافي | لا تفقد شيئًا |
| V11 نتيجة موسعة NamedTuple | 162 | غير قابل للمقارنة | كسر API |

تفصيل الفشل في V5/V7 (بعد استبعاد pin): 6 اختبارات في `tests/test_step07_conflicts_v2.py` + 2 subcases في `test_identical_effect_coarse_span_not_conflict` + 4 subcases في `test_unknown_pair_not_conflict_other_causes_are` + 4 سيناريوهات golden (retro_replace, year_precision, same_slot, recorded_order). V6 يزيد 2 subcases (تصريح `retro_replace_replay_cost_approved`). V9 يضيف فشلين حقيقيين: `test_h6_retained_on_adjusted_dates` و`H6Conflicts::test_cross_slot_same_baseline_replacements_conflict`.

### 4.3 مصير الخانة النصية

- **حذفها كليًا**: هو V4–V8. لا يمكن أن تمر الاختبارات الحالية بلا تعديل لأن كل عملياتها بلا عنوان؛ كل بديل بنيوي يدفع ثمن 17–19 وحدة فاشلة. إصلاحها ليس تخفيفًا للقاعدة بل ترحيل الاختبارات نفسها: إعطاء العمليات عنوانًا صريحًا (نفس العنوان حيث يقصد الاختبار نفس الموضع، ومختلفًا حيث يقصد مواقع مختلفة) وإعادة توليد الـgolden للسيناريوهات الأربعة. الـgolden يمكن أن يُرحَّل بأمان جزئي: في V6 لا تتغير provisions/versions إطلاقًا، بل يتغير عمودا status/conflict_status فقط.
- **إبقاء fallback نصي عندما الغائبان معًا**: هو V1. صفر كسر حقيقي في الحزمة و0/19 golden، لكنه يبقي البج على أقدم البيانات (كل البيانات اليوم بلا عنوان، والاشتقاق يعطي 0/35) وهو ما رفضه Instinct صراحة. التكلفة والميزة معروضتان للمدير كما هي.
- **الخانة الكلية المحافظة**: V3. مفاجأة مقاسة: على المجموعة الحالية لا يغيّر أي سيناريو من الـ19، ويُسقط اختبارًا واحدًا فقط (`test_different_baseline_same_date_no_conflict`). أي أن رفضه يستند إلى المبدأ والبيانات المستقبلية لا إلى كسر حاضر. وهذا لأن كل عمليات نفس الهدف في الـ19 تحمل نفس `old_text` أصلًا.
- **اشتقاق runtime موسوم من الحقول القائمة**: V8. قست مصادر الاشتقاق الواقعية: `old_text` بعلامات مادة/فقرة/بند/حرف = 0/35؛ `original_text_reference` لا يحمل عنوانًا؛ `payload` مفاتيحه `position/partial/affected_text_reference` وحقول تصحيح فقط؛ `new_container`/`new_scope` ليست عناوين مواضع. لذلك لا شيء يُشتق اليوم، وV8 ≡ V7 بالضبط. لا يوجد ما يبرر اشتقاقًا دائمًا بلا حقل مخزن.

### 4.4 مصير H6

H6 قاعدة نصية بطبعها. الخيارات المقاسة:
- إبقاؤها كما هي: باب خلفي لهوية النص، لكن صفر كسر إضافي.
- نقلها إلى العنوان: V9، تفقد h6_baseline وكسر اختبارين إضافيين؛ ولا تعود تغطي العمليات القديمة بلا عنوان.
- الهجينة V10: تجمع بالعنوان عند وجوده وبـ`old_text` عند غيابه — صفر كسر إضافي، وتحسن اتجاه OCR للعمليات المعنونة مستقبلًا. أوصي بها كبقية معلنة (residual) لا كإغلاق كامل لهوية النص.

## 5. شكل SLOT_UNKNOWN المرئي

| الشكل | القياس | الحكم |
|---|---|---|
| (أ) `Conflict.kind="SLOT_UNKNOWN"` بلا حجب | V7: 4 سيناريوهات تُطبَّق. في زوج `INSERT_TEXT` كلا العمليتين `APPLIED`، وفي `REPLACE_TEXT` بلا old_text الأخيرة تكتب فوق الأولى | مرفوض: «بلا حجب» = تطبيق صامت |
| (أ′) نفس النوع لكن hold موسوم `UNRESOLVED`/`POSSIBLE_CONFLICT` | V6: 0 تغير قانوني، 4 سيناريوهات تتغير تسمياتها فقط | **موصى به** |
| (ب) نتيجة موسعة `(conflicts, unknown_slots)` | V11: 162 فشلًا (161 إضافيًا) — كل مستدعي يتعامل مع tuple | مرفوض |
| (ج) `Conflict` بحالة `POSSIBLE_CONFLICT` مع تمييز kind | نفس (أ)؛ الحالة وحدها لا تحجب اليوم لأن البوابة تتجاهل الحالة تمامًا. مع بوابة حالة تصبح (أ′) | مقبول فقط كجزء من (أ′) |
| (د) حالة ثالثة في API أعلى (`relation(slot) → UNKNOWN`) | لا أثر على replay/golden؛ سطح استعلام نقي بلا تسجيل في سجلات replay | مفيد كواجهة مساعدة، لا كبديل |

**هل يُحجب أم يُعرض؟** محسوم بلا بوابة ثانية: تبقى البوابة الوحيدة «العملية موجودة في `operation_ids` لأي تعارض» (كما اليوم)، والاختلاف الثالث في **تسمية سبب الحجب**: `POSSIBLE_CONFLICT` تعني «مش محدد» فتُسجل `UNRESOLVED`، و`CONFLICTING_SOURCES`/`UNRESOLVED` تعني تعارضًا محسومًا فتبقى `CONFLICT`. لا فلترة أنواع ولا فلترة حالة في البوابة. القياس: V6 لا يغيّر provisions/versions عن الـgolden، ويغيّر فقط applications/conflicts/detect_conflicts.

**DERIVED provisional:** كل تعارض مبني على عنوان مصدره `DERIVED` يصبح `kind="..._PROVISIONAL"` و`conflict_status=POSSIBLE_CONFLICT`؛ أي أنه يُمسك بنفس الـhold ولا يُعلن حسمًا. القياس: زوج فقرة واحدة بعنوانين DERIVED يعطي `SAME_SLOT_AMBIGUOUS_PROVISIONAL` + `POSSIBLE_CONFLICT`؛ وبإقرار المدير يمكن جعله حاجبًا (`CONFLICTING_SOURCES`) بدل hold — الفرق في التسمية لا في عدم التطبيق. تحفظ: `_same_slot_conflict` تنتج أيضًا `SAME_SLOT_INCOMPATIBLE`؛ طبقًا لنفس المبدأ وسمُها provisional أيضًا.

## 6. الاشتقاق والهجرة

### 6.1 مصادر الاشتقاق (قياس)

على 35 عملية في الـ19 سيناريو: 0 عنوان مشتق من النص. على كل الشجرة: لا marker بنيوي في أي قيمة تشغيلية، ولا عنوان في `original_text_reference`/`payload`. الخلاصة: **backfill اليوم لا يملأ شيئًا**؛ `DERIVED` هو خطاف لمحلل ingestion مستقبلي، وكل الصفوف القديمة تبقى `NULL` ظاهرة حتى يعاد إدخالها أو تُعنون يدويًا. هذا هو معنى «الفاشل يفضل NULL ظاهر».

### 6.2 التخزين والفتح والـround-trip (محاكاة)

- عمودان جديدان nullable على `amendment_operations`: `slot_address TEXT` (JSON لقائمة أزواج مرتبة) و`address_source TEXT`.
- اتباع نمط `recorded_at`: إضافتهما في `001_initial.sql` + `ALTER TABLE` عند الفتح لقاعدة قديمة (`storage.py:328-338`)، وتحقق `PRAGMA table_info` قبل الإضافة.
- النتيجة المقاسة: قاعدة قديمة كُتبت بالمحرك الأصلي (بلا العمودين) تُفتح بالمحرك المعدل ← الأعمدة تُضاف، والصف القديم يُقرأ `slot_address=None, address_source=None`. وround-trip للعنوان EXPLICIT وDERIVED وNone يعيد القيم حرفيًا.
- لا فهرس مطلوب الآن (لا استعلام بالعنوان)؛ يُذكر كعمل مستقبلي إن احتاج الاستعلام.

### 6.3 سياسة الـbackfill

وظيفة صريحة `backfill_slot_addresses(...)` تعيد إحصاءات (فُحص/اشتُق/فشل/مُسِك لوجود EXPLICIT)، تُشغّل عند الطلب لا عند الفتح. القواعد: لا كتابة فوق `EXPLICIT` إطلاقًا؛ `DERIVED` فقط عند نجاح الاشتقاق؛ الفشل يبقى `NULL`؛ والنتيجة على البيانات الحالية: 0 مشتق. هذا صادق ومحسوس، ويجنب فتح القاعدة أن يكتب بيانات بصمت.

## 7. مصفوفة الخيارات والتوصية

| | (أ) بنيوي صريح + SLOT_UNKNOWN ظاهر + DERIVED provisional + حذف النص | (ب) بنيوي مع fallback نصي للغائبين | (ج) اشتقاق runtime دائم بلا حقل |
|---|---|---|---|
| الملفات | `domain.py`, `amendments.py`, `storage.py`, migration | نفسها | `amendments.py` فقط |
| الحجم المقاس/المقدّر | النموذج: +70/+225(منها ~140 قياس)/+27/+4؛ تقدير إنتاجي ~150 سطرًا صافيًا + عمودان | نفسه تقريبًا | ~30-50 سطرًا |
| كسر الحزمة | 17 (V5) / 19 (V6) منها 1 pin | 1 (pin) | 17 |
| golden | 4/19 (تسميات؛ وفي V6 لا تغير قانوني) | 0/19 | 4/19 |
| مخاطر | يتطلب ترحيل الاختبارات والـgolden؛ حتى تُعنون البيانات القديمة تبقى الـhold | يبقي البج الصامت على أقدم البيانات (OCR) — قياس V2 | هوية تتغير بين التشغيلات مع تغير المحلل؛ لا provenance مخزن؛ لا EXPLICIT |
| opaque | 0 (كل شيء صريح في النموذج والسجلات) | fallback ضمني في المسار | مصدر العنوان غير مرئي في البيانات |

**التوصية:** (أ) مع الحالة الثالثة كـhold موسوم. بالتفصيل:

1. `slot_address: SlotAddress | None` + `address_source: AddressSource | None` على `AmendmentOperation`، بقاعدة «الاثنان معًا أو الاثنان لا»، و`SlotAddress` بتطبيع label واحد.
2. `detect_conflicts` v3 بالعلاقة البنيوية (تساوٍ/احتواء/فجوة) وبقاعدة الامتصاص للهدف الكامل.
3. الحالة الثالثة `SLOT_UNKNOWN` (و`*_PROVISIONAL` للمشتق) بحالة `POSSIBLE_CONFLICT`؛ البوابة تبقى بوابة واحدة، لكن التطبيق يصبح `UNRESOLVED`/`POSSIBLE_CONFLICT` بدل `CONFLICT`/`CONFLICTING_SOURCES`. لا تطبيق صامت ولا تعارض مزعوم.
4. حذف الخانة النصية من الهوية؛ H6 هجينة (V10) كبقية معلنة.
5. تخزين العمودين بنمط `recorded_at`، وbackfill صريح لا يكتب فوق EXPLICIT، مع توقع 0 اليوم.
6. ترحيل الاختبارات: 6 اختبارات + 8 subcases في `test_step07_conflicts_v2.py` تُعطى عناوين صريحة، و4 سيناريوهات golden تُعاد توليدها بعد إثبات أن provisions/versions لم تتغير تحت V6 (يتغير عمودا الحالة فقط). خط caller-audit يُعاد حسابه.

## 8. الحدود وما لم يُفحص

- كل القياس على بيانات اصطناعية فقط؛ لا بيانات حقيقية ولا محاكمات حقوق.
- النموذج يستهلك مستويات `article/paragraph/item/letter` فقط؛ الحاوية/النطاق (`new_container`/`new_scope`) خارج فضاء العنوان (موضوع MOVE/SCOPE القائم).
- فجوة معروفة سابقًا وظهرت هنا: مقارنة التعارض تتوقف على تساوي `target_id`، فعملية على instrument (repeal-instrument) لا تلتقي عملية على provision بداخله — قست أنها ترجع `()` حتى لو كان الإلغاء شاملًا. إصلاحها يتطلب تجذير العنوان في instrument_id وحل نوع الهدف، وهو تصميم لاحق لا جزء من هذه الخطوة.
- `_op_conflict_signature` ما زال يحتوي `old_text` و`payload`؛ لم أغيّره. إضافة العنوان إليه أو عدمها قرار لاحق.
- لم أختبر أداءً على أحجام كبيرة، ولا مستويات عنوان أعمق من أربعة، ولا تطبيع label فعليًا في المحرك (مقترح مع اختباراته).
- كل الأرقام في هذا التقرير من `/tmp/step11`؛ لا تعديل على المستودع، والحزمة الأصلية أُعيد تشغيلها قبل البحث: 581 ناجحًا + 1 متخطى.
