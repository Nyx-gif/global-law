PROJECT: Temporal Legal Intelligence Engine (global-law / temporal-engine)
AGENT: Iceman Contributor (Security / Architecture Audit, STEP11-D12)
STATUS: DONE — تدقيق قراءة فقط (لا تعديل كود/اختبارات/ترحيلات/commits)
NEED: لا شيء من المالك. لا حظر إغلاق شريحة STEP11-D12 على أساس هذا التدقيق (لا CRITICAL/HIGH/MEDIUM؛ ملاحظات LOW/INFORMATIONAL موثقة أدناه).

## 0) نطاق التدقيق والأدلة المُعاد تشغيلها

- مرجع القرار: `TASK_003B/STEP11_DIRECTOR_DECISION.md` (§1–§8، Q1–Q6، C7/وقفات §6.3).
- مرجع البحث: `TASK_003B/STEP11_SLOT_RESEARCH_REPORT.md` (سياق V1–V11؛ لم أُعد تشغيل محاكاة `/tmp` الأصلية للبحث، لكنني شغّلت مسابير قراءة فقط مستقلة للأدلة أدناه).
- الـdiff الفعلي المقروء: `git diff` الكامل (3457 سطر، حُفظ في `/tmp/step11_full.diff`) + diffs مركزة لكل ملف (`domain.py`/`storage.py`/`amendments.py`/`query.py`/الترحيلين/الاختبارات الثلاثة المعدّلة) + قراءة مصدر مباشرة بالأسطر المذكورة.
- تمييز طبقة STEP11 داخل شجرة عمل متسخة فوق STEP01–10 (كلها uncommitted فوق `3dbc3ebe9e4`): طبقة STEP11 الظاهرة في الكود هي `domain.py` (نوع/تطبيع/تحقق SlotAddress)، `amendments.py` (حذف الهوية النصية + `_slot_relation`/H6 الهجينة/`detect_conflicts` v3 + بوابة الانقسام decided/possible + تجميع uncertainty)، `storage.py` (codec + عمودان + ALTER قديم-DB)، `001_initial.sql` (عمودان فقط في `amendment_operations`)، `tests/test_step07_conflicts_v2.py` (ترحيل عناوين)، `tests/test_step11_slot_address.py` (جديد)، `tests/fixtures/step08_replay_golden.json` (إعادة توليد)، وpin `tests/test_step06_caller_audit.py`. تغييرات `query.py`/`temporal.py`/`amendments.py` الأخرى و`001_initial.rollback.sql` (إسقاط indexes commencement) وملفات الاختبارات الثلاثة المعدّلة (`test_final_closure_regressions.py`, `test_owner_decisions.py`, `test_task003b_temporal_integrity.py`) هي طبقة STEP01–10 التراكمية (نقل imports لـ`corrections`/إضافة ماسح A12/توصيل storage/commencement) وليست منطق خانة STEP11.
- لم أعدّل أي ملف في المستودع عدا هذا التقرير.

### تشغيل الأساس (أُعيد بنفس هذا التدقيق)

| الأمر | النتيجة |
|---|---|
| `cd global-law/temporal-engine && PYTHONPATH=src python3 -m pytest -q` | `595 passed, 9236 subtests passed in 8.40s` (يطابق العدد المتوقع 595 وsubtests 9236؛ القرار نصّ على `594 passed, 1 skipped` لكن الجمع الفعلي = 595 ناجح و0 متخطى) |
| `cd global-law && python3 -m unittest discover -q` | `Ran 0 tests in 0.000s` / `NO TESTS RAN` (لا سطح unittest قابل للاكتشاف من جذر global-law؛ السطح الفعلي هو pytest تحت `temporal-engine/`) |

ملاحظة انضباط: شغّلتُ أيضاً مسابير Python قراءة فقط من `temporal-engine/` (`PYTHONPATH=src:tests python3 - <<'PY' ...`) لسيناريو مختلط decided/provisional وسيناريو UNKNOWN+BEFORE/AFTER؛ لم تُنشئ هذه المسابير ملفات مستودع.

## 1) بوابة واحدة فعلاً / لا تطبيق صامت لمسار مجهول الخانة

**الحكم:** PASS.

- **[PASS] بوابة واحدة، نفس جمع `operation_ids`.** `amendments.py:1751-1759` يبني `conflicted_op_ids` (كل `operation_ids` من كل تعارض)، و`decided_op_ids`/`possible_op_ids` للتفريق فقط؛ لا حذف/فلترة من `conflicted_op_ids`. البوابة الوحيدة هي `amendments.py:2004-2035` داخل حلقة التطبيقات: فرع واحد `if op.operation_id in conflicted_op_ids:` ثم تفريع داخلي (hold vs conflict) — لا بوابة ثانية ولا تمرير replay ثانٍ.
- **[PASS] لا تغيير pre-pass.** استدعاء `detect_conflicts(...)` ما زال في موضعه `amendments.py:1744-1750` بنفس الشكل (يمرر `strategy/commencements/known_at`) ويُضاف الناتج إلى `conflicts` قبل التجميع؛ لا فرع حجب إضافي.
- **[PASS] POSSIBLE_CONFLICT لا يُطبق.** فرع الـhold (`amendments.py:2005-2021`) يُنتج `ExecutionStatus.UNRESOLVED` + `ValidationStatus.NEEDS_OWNER_REVIEW` + `ConflictStatus.POSSIBLE_CONFLICT` ويضع الهدف `UncertaintyStatus.UNRESOLVED_AMENDMENT` بـ`conflicted=False` ثم `continue`؛ لا إنشاء نسخة/تطبيق نص.
- **[PASS] التجميع يُميّز decided عن possible.** `amendments.py:2887-2896`: `decided_conflicts` تستبعد `POSSIBLE_CONFLICT`، `possible_conflicts` تحصره؛ `CONFLICTING_SOURCES` يُرفع فقط عند وجود decided، و`UNRESOLVED_AMENDMENT` يُرفع عند وجود possible فقط وagg لا يزال EXACT. التعارضات كلها تبقى في `conflicts_sorted` (مرئية).
- **[PASS] القرار الفاصل يفوز عند اجتماعهما (مسبار مختلط).** الكود `amendments.py:2005`: `if op.operation_id in possible_op_ids and op.operation_id not in decided_op_ids:` ← hold، وإلا decided. مسبار مستقل (قراءة فقط): ثلاث عمليات على نفس `article=5/paragraph=2` وتاريخ واحد (`X` EXPLICIT، `Y` EXPLICIT، `Z` DERIVED) ⇒ `detect_conflicts` أنتج `SAME_SLOT_AMBIGUOUS(CONFLICTING_SOURCES,x/y)` + `SAME_SLOT_AMBIGUOUS_PROVISIONAL(POSSIBLE_CONFLICT,x/z)` + `SAME_SLOT_AMBIGUOUS_PROVISIONAL(POSSIBLE_CONFLICT,y/z)`؛ replay أعطى `x=CONFLICT/CONFLICTING_SOURCES`, `y=CONFLICT/CONFLICTING_SOURCES`, `z=UNRESOLVED/POSSIBLE_CONFLICT`, uncertainty=`CONFLICTING_SOURCES`, versions=`['base-p1']`, النص الأصلي بلا تغيير. إذن decided يفوز لـX/Y وZ لا يُطبَّق (held) — آمن.
- **[PASS/مُصمَّم] UNKNOWN + BEFORE/AFTER لا يُنشئ سطح تعارض لكنه آمن بنيوياً (ليس V7).** `amendments.py:891-896`: عند `SlotRelation.UNKNOWN` يُنشأ `SLOT_UNKNOWN` فقط إذا كان relation UNORDERABLE/EQUAL، ثم `continue` بدون تعارض لحالة BEFORE/AFTER (تعليق الكود يطابق القرار). هذا ليس V7 (V7 كان يسجل تعارضاً ولا يحجب): هنا لا تعارض مسجل، لكن الحالة الخطرة الوحيدة في جدول BEFORE/AFTER هي repeal-before-text (`amendments.py:912-917`)؛ و`_slot_relation` (`amendments.py:802-814`) يجعل أي repeal/whole-target يُنتج CONTAINS/CONTAINED/EQUAL لا UNKNOWN، كما أن metadata مقابل unaddressed ترجع DISJOINT (`:795-801`). لذلك لا يمكن لـrepeal-before-text أن تقع في فرع UNKNOWN. مسبار مستقل: زوج REPLACE_TEXT غير معنّون بترتيب BEFORE/AFTER ⇒ لا conflicts وكلاهما APPLIED (ناتج ترتيب طبيعي)؛ نفس الزوج بتاريخ EQUAL ⇒ `SLOT_UNKNOWN` وكلاهما UNRESOLVED والنص الأصلي ثابت.
- **[PASS] V7 مستحيل بنيوياً.** لا مسار "يسجل POSSIBLE_CONFLICT ثم لا يحجب": كل conflict يضيف operation_ids إلى `conflicted_op_ids` (1755) والبوابة تحجب كل عضو (2004). الفرع الداخلي يحدد *صفة* الحجب لا *وجوده*.
- **[PASS] لا مسار API/Query يطبّق نتيجة قانونية خاطئة.** `api.py`/`openapi.json` خارج diff. `query.py` تغييره STEP01-10 فقط (storage/commencement wiring) بلا منطق slot؛ السطر 99 (`selection = provision_at(...)`) ثابت؛ `query.py:126` يحسب مقارنة التعارض كـCONFLICTING_SOURCES/NONE فقط (سلوك سابق لـSTEP11، لا يُنتج POSSIBLE_CONFLICT لكنه أيضاً لا يطبّق عمليات). مسار replay هو الذي يحمل SLOT_UNKNOWN/POSSIBLE_CONFLICT، وهو لا يُطبّق العملية.

## 2) تطبيع labels وصحة نموذج SlotAddress

**الحكم:** PASS مع ملاحظة INFORMATIONAL واحدة (ثغرة تجاوز Python-level على invariant التطبيع).

- **[PASS] التطبيع مرة واحدة عند الإنشاء.** `domain.py:122-135` `_normalize_slot_label`: يرفض غير-str والفارغ بعد التطبيع؛ يطبق NFKC + ترجمة أرقام عربية-هندية `٠١٢٣٤٥٦٧٨٩→0123456789` + `strip()` + `casefold()`؛ الاستدعاء الوحيد في مسار البناء `domain.py:174` داخل `SlotAddress.__post_init__`. لا استدعاء في detect/storage read path.
- **[PASS] تحقق البنية/الترتيب/التكرار/الفراغ.** `domain.py:155-175`: يرفض non-tuple، يرفض عنصر ليس زوج (level,label)، يرفض مستوى مجهول (`expected one of _SLOT_LEVELS`)، يرفض عدم تصاعد/تكرار، يطبّع label ويخزن tuple نهائية عبر `object.__setattr__`.
- **[PASS] relation المصفوفة الآمنة.** `domain.py:177-193`: مساواة مباشرة؛ اختلاف label على مستوى مشترك ⇒ DISJOINT؛ بادئة حقيقية فقط ⇒ CONTAINS/CONTAINED؛ غير ذلك ⇒ UNKNOWN (فجوة/مستوى قائد مفقود). هذا يطابق جدول Q2.1.
- **[PASS] WHOLE_TARGET منفصل عن None.** `domain.py:196` `WHOLE_TARGET = SlotAddress(())`؛ storage يميز `None`→SQL NULL و`()→"[]"` (`storage.py:156-173`, `storage.py:691-692`).
- **[PASS] اقتران source/address والتحقق الدلالي على AmendmentOperation.** `domain.py:693-712`: يجب أن يُضبطا معاً؛ النوعان SlotAddress/AddressSource؛ metadata ops ترفض أي slot_address؛ repeal تقبل فقط `None/None` أو `SlotAddress(())+EXPLICIT` وترفض DERIVED.
- **[PASS] اتجاه التطبيع آمن.** التصادم بعد التطبيع (casefold/NFKC/أرقام عربية-هندية) يجعل عنوانين "متساويين" بنيوياً ⇒ EQUAL/احتواء ⇒ تعارض/hold محتمل (اتجاه آمن)، وليس DISJOINT خاطئ. مثال مغطى بالاختبار: `٥` و`5` وfullwidth `５` تتساوى (`test_slot_address_normalizes_arabic_indic_digits_and_case`).
- **[INFORMATIONAL — STEP11-INFO-01] تجاوز invariant التطبيع ممكن فقط عبر حيلة Python على frozen object (ليس عبر storage/replace).** مسبار مستقل: `replace()` يعيد التطبيع (يمر عبر `__init__`/`__post_init__`)؛ `object.__setattr__` بعد الإنشاء و`__new__+setattr` وpickle لشيء مُتجاوز تحفظ الحالة غير المطبّعة. كائن مُتجاوز `article='٥'` يقارن بـ`SlotAddress(('article','5'))` كـ`DISJOINT` (يعيد فجوة OCR). الدفاعات الموجودة: مسار القراءة من storage يعيد البناء عبر `SlotAddress(...)` (`storage.py:169-173`) فيطبّع؛ `AmendmentOperation.__post_init__` يتحقق من النوع فقط (`isinstance`) لا من canonicalization. خطر عملي محدود (in-process/crafted object)، لا مسار IO/SQL يحقنه.

## 3) حذف الهوية النصية وبقايا النص

**الحكم:** PASS (البقية النصية المعلنة موجودة ومصرّح بها).

- **[PASS] حذف فعلي لـslot identity النصية.** `grep` على `temporal-engine/src/temporal_engine/amendments.py` لا يُرجع `_position_slot` ولا `_positions_overlap` ولا `_METADATA_SLOT_LABELS`. `detect_conflicts` لا يقرأ `old_text/insert_text/new_text/delete_text` للهوية؛ يستخدم `_slot_relation` فقط.
- **[PASS] H6 هجينة ومعلنة.** `amendments.py:815-819` `_h6_group`: address إن وُجد وإلا `("text", old_text)`. `amendments.py:920-953`: التجميع على `(target_id, legal_order, _h6_group(op))` مع skip عندما `slot_address is None and old_text is None`؛ ترتيب مستقر بـ`repr` للمفتاح؛ الأزواج المختلطة لا تتجمع لأن tag مختلف (`address` vs `text`)؛ provisional يُحسب من DERIVED. التعليق في الكود صريح: "Hybrid grouping: by slot address when present, otherwise by old_text exactly as before; mixed pairs never group." — يطابق القرار/البحث (§5 risk 3).
- **[PASS] باب OCR في H6 ما زال قائماً للبيانات غير المعنونة فقط (بقية معلنة صادقة).** هذا أثر متوقع للـhybrid: مسار unaddressed يظل نصياً. الدليل أنه مقصود: builders golden الأربعة بقيت unaddressed (`step08_scenarios.py` مطابق لنسخة STEP10) والاختبار H6 القديم غير المعدّل `test_task003b_temporal_integrity.py::H6Conflicts::test_cross_slot_same_baseline_replacements_conflict` لا يزال موجوداً ولم يتغير في diff؛ سيناريو `h6_baseline` لم يتغير في golden.
- **[PASS/معلن] `_op_conflict_signature` ما زال نصياً لكنه exemption أثر لا هوية خانة.** `amendments.py:751-767` يقارن توقيع الأثر (type + نصوص + payload مرتب + new_effective_date). القرار Q2.3 يبقيه صراحة قبل حكم الخانة، و§5.5 يصرّح ببقيته (identical INSERT_TEXT double-insert). ليس backdoor لهوية الموضع.
- **[PASS] لا مسار نصي بديل للهوية.** لا fallback نصي عند غياب العنوانين؛ UNKNOWN غير المقرر ترتيبياً يتحول إلى hold، وDISJOINT يُتخطى، وBEFORE/AFTER المقرر لا يُولّد سطح SLOT_UNKNOWN (لكن لا خطر repeal-before-text كما في §1).

## 4) ترحيل الاختبارات والـgolden

**الحكم:** PASS مع انحراف توثيق LOW (ترحيل ثامن غير مُدرج في قائمة القرار السبع).

- **[PASS] الـ7 طرق المدرجة في القرار Q4.3 مُرحّلة بلا تغيير دلالي في assertions.** مقارنة `diff -u` بين `/tmp/step10/temporal-engine/tests/test_step07_conflicts_v2.py` والنسخة الحالية تُظهر فقط: إضافة imports (`AddressSource/SlotAddress`) + ثوابت `ADDR_5/ADDR_5_2/ADDR_5_3/EXPLICIT` + توسيع helper `_replace` بتمرير `slot_address/address_source` + إضافة تلك الحقول لاستدعاءات الإنشاء في الطرق السبعة المسماة. لا سطر assert/expected/subTest/اسم اختبار تغيّر.
- **[LOW — STEP11-LOW-01] طريقة ثامنة مُرحّلة بصمت خارج قائمة القرار (غير موثقة في الكود كاستثناء).** نفس diff يُظهر أيضاً ترحيل `test_h6_retained_on_adjusted_dates` (`tests/test_step07_conflicts_v2.py:141-171` في النسخة الحالية) إلى `ADDR_5_2/EXPLICIT`، بينما القرار Q4.2 سمّى هذا الاختبار تحديداً ضمن H6 المحفوظة غير المعنونة ("This preserves `h6_baseline`, `test_h6_retained_on_adjusted_dates` ... all unaddressed") وQ4.3 نصّ "Tests that already pass — including all H6 tests... — are **not** edited". لا تعليق/وسم استثناء في ملف الاختبار (`grep` لـSTEP11/migration/exception فارغ). الأثر الدلالي صفري (assertions كما هي، الاختبار ناجح)، وتغطية H6 غير المعنونة ما زالت قائمة عبر `test_task003b_temporal_integrity.py:647` (غير معدّل) وسيناريو golden `h6_baseline` غير المتغير؛ لكنه انحراف قرار/توثيق صامت.
- **[PASS] `_day_known()` helper تغيّر ميكانيكياً فقط.** أُضيف له `slot_address=ADDR_5_2, address_source=EXPLICIT` (`test_step07_conflicts_v2.py:281-284` diff) ليتوافق مع اختبار unknown-pair الذي يستخدمه؛ لا تغيير معنى.
- **[PASS] golden diff محصور تماماً في 4 سيناريوهات و4 مفاتيح تسمية.** مقارنة `/tmp/step08_replay_golden.old.json` بالملف الحالي: المفاتيح الكلية متطابقة (19)، والاختلاف فقط في `retro_replace`, `year_precision`, `same_slot`, `recorded_order` وعلى المفاتيح `applications, conflicts, detect_conflicts, uncertainty` فقط. لا `provisions/versions/order/renumbered/moved/commencement/resolver` تغير.
- **[PASS] محتوى golden يطابق جدول Q4.4 حرفياً.** لكل سيناريو: conflict id/kind تحوّل إلى `slot_unknown:...`/`SLOT_UNKNOWN` مع نفس operation_ids؛ detect_conflicts نفس الشيء؛ uncertainty `CONFLICTING_SOURCES→UNRESOLVED_AMENDMENT`؛ التطبيقات: index 0 مطابق، index 1 `CONFLICT→UNRESOLVED`، index 2 `CONFLICTING_SOURCES→POSSIBLE_CONFLICT`، indices 3+ مطابقة.
- **[PASS] builders golden بلا عنوان.** `diff -u /tmp/step10/temporal-engine/tests/step08_scenarios.py .../step08_scenarios.py` = فارغ.
- **[PASS] generate_step08_replay_golden.py لم يُلمس بـSTEP11.** الملف untracked من STEP08؛ لا فرق دلالي مطلوب (ولم يظهر في diff المعدّل).

## 5) التخزين والهجرة والتوافق الخلفي

**الحكم:** PASS.

- **[PASS] عمودان فقط مُضافان لـamendment_operations.** `001_initial.sql` بعد `recorded_at TEXT,` يضيف `slot_address TEXT,` و`address_source TEXT` فقط (`001_initial.sql:181-183` في diff). بقية تغييرات SQL (commencement columns/indexes) هي STEP01-10.
- **[PASS] rollback بلا تغيير دلالي لـSTEP11.** `001_initial.rollback.sql` تغيّر فقط بإضافة DROP INDEX للـcommencement (STEP01-10)؛ لا ذكر لـslot_address/address_source، والجدول `amendment_operations` يُسقط بالكامل (`DROP TABLE IF EXISTS amendment_operations;`) — متوافق مع قرار "rollback unchanged (drops the table)".
- **[PASS] codec يميز NULL/None عن "[]"/().** `storage.py:156-173`: `_encode_slot_address(None)=None` وإلا JSON array؛ `_decode_slot_address(None)=None` وإلا يعيد `SlotAddress(...)` (يطبع). invalid JSON يرفع `ValueError("invalid slot_address JSON")`.
- **[PASS] append/write يكتب المصدر كما هو بدون DERIVED خفي.** `storage.py:521-529/568-569`: يكتب `_encode_slot_address(operation.slot_address)` و`operation.address_source.value if ... else None`؛ لا استنتاج.
- **[PASS] read يعيد البناء بأمان.** `storage.py:691-692`: يقرأ slot عبر codec فقط عند وجود العمود؛ address_source يتحول إلى `AddressSource` فقط عند وجود العمود والقيمة غير None؛ عدم اتساق NULL/غير-NULL سيفشل في `AmendmentOperation.__post_init__` (حماية).
- **[PASS] ترحيل DB قديمة idempotent وآمن.** `storage.py:340-357`: بعد بلوك `recorded_at` يُعاد قراءة `PRAGMA table_info(amendment_operations)` ثم ALTER حرفي لإضافة `slot_address TEXT` ثم `address_source TEXT` عند غيابهما، كلٌ داخل `with self.connection:`. لا f-string. قبل commencement block. مطابق للقرار.
- **[PASS] لا backfill/لا كاتب DERIVED.** grep في `src/` و`tests/` لا يعيد `backfill/derive_slot/slot_derive`. استخدام `AddressSource.DERIVED` في src مقتصر على تعريف enum + رفض repeal DERIVED + فحوص provisional في detect_conflicts؛ لا كتابة DERIVED.

## 6) انضباط وقائي / حدود STEP11

**الحكم:** PASS.

- **[PASS] `query.py:99` ثابت وA12 ضمن الحزمة الخضراء.** `query.py:99` = `selection = provision_at(self.versions, provision_id, _coerce_date(legal_date), transaction_time)`؛ الحزمة الكاملة 595 passed.
- **[PASS] pin caller-audit = grep.** `grep -n "res = commencement_of(" temporal-engine/src/temporal_engine/amendments.py` ⇒ `1727`؛ `tests/test_step06_caller_audit.py:31` يثبت `("amendments.py", 1727, "commencement_of", ...)`.
- **[PASS] `_merge_correction` والبوابة commencement بلا مساس.** `commencement.py` SHA256 = `6b85db1eebc3d4296db20d06d163399f4b9d7601f7ee68698d183941bf813370` (يطابق القيمة المذكورة). `_merge_correction` معرف فقط في `corrections.py` (untracked STEP08، خارج diff STEP11)؛ amendments يستورده (طبقة STEP08) ولا يعرّفه.
- **[PASS] لا تبعيات/شبكة/أسرار جديدة.** imports الجديدة في طبقة STEP11 هي stdlib (`unicodedata`) واستخدام أنواع داخلية (`AddressSource/SlotAddress/SlotRelation/WHOLE_TARGET`). لا شبكات/ملفات سرية.
- **[PASS] لا تعديل ملفات خارج المسموح.** لم أعدّل المستودع؛ هذا التقرير هو الملف الجديد الوحيد الذي أنشأته.
- **[NOTE] ملحوظة توثيق (FIND-1/الترحيل الثامن):** "الترحيل الثامن" الفعلي هو `test_h6_retained_on_adjusted_dates` (خارج قائمة القرار السبع) وهو غير موثق في الكود كاستثناء — موثق هنا في STEP11-LOW-01 فقط.

## 7) سجل النتائج المصنّف

| ID | Severity | Evidence | Impact | Recommendation |
|---|---|---|---|---|
| STEP11-LOW-01 | LOW | `tests/test_step07_conflicts_v2.py:141-171` (diff مقابل `/tmp/step10/temporal-engine/tests/test_step07_conflicts_v2.py`) يضيف `ADDR_5_2/EXPLICIT` لـ`test_h6_retained_on_adjusted_dates`؛ القرار Q4.2 يسميه محفوظاً unaddressed وQ4.3 يستثني "all H6 tests" من الترحيل؛ لا تعليق استثناء في الملف | انحراف توثيق/نطاق عن القرار (وليس خللاً دلالياً): الاختبار لم يعد يثبت مسار H6 غير المعنونة، رغم بقاء تغطية unaddressed أخرى (`test_task003b_temporal_integrity.py:647` غير معدّل، `h6_baseline` golden/سيناريو غير متغير) | لا يمنع الإغلاق. إن أُريد انضباط حرفي للقرار: أعِد هذا الاختبار لصيغته unaddressed أو وثّق الاستثناء في تقرير الإغلاق/القرار (تغيير توثيقي/اختبار، لا منطق). |
| STEP11-INFO-01 | INFORMATIONAL | `domain.py:151-177,693-697`, `storage.py:169-173`؛ مسبار: `object.__setattr__`/`__new__+setattr`/pickle-crafted يحافظ على label غير مطبّع و`relation()` تعيد DISJOINT مقابل المكافئ المطبّع | تجاوز invariant التطبيع يتطلب حيلة in-process؛ مسار storage يطبّع عند القراءة؛ لا أثر على بيانات مخزنة صحيحة | اختياري دفاعياً: إعادة تحقق canonicalization في `__post_init__` لـAmendmentOperation أو رفض segments غير canonical في SlotAddress عند وجود مسار deserialization غير المُنشئ. |
| STEP11-INFO-02 | INFORMATIONAL | `amendments.py:891-896,802-814,912-917`؛ مسبار BEFORE/AFTER unknown-slot | UNKNOWN+BEFORE/AFTER لا يُسجَّل كـSLOT_UNKNOWN (تصميم Q2.3)؛ آمن لأن repeal-before-text لا يمكن أن يكون UNKNOWN بنيوياً | لا إجراء. إبقاء التبرير في الوثيقة/التعليقات مهم. |
| STEP11-INFO-03 | INFORMATIONAL | `amendments.py:2005-2035`؛ مسبار مختلط | لا اختبار آلي للحالة المختلطة (decided+possible على نفس العملية)؛ السلوك المُلاحظ صحيح | يمكن إضافة اختبار تراجعي مستقبلاً إن فُتحت شريحة slot مجدداً. |
| STEP11-INFO-04 | INFORMATIONAL | `amendments.py:751-767`, قرار Q2.3/§5.5 | `_op_conflict_signature` نصي (إعفاء أثر متطابق) وليس هوية خانة؛ residual معلن | لا إجراء الآن. |
| STEP11-INFO-05 | INFORMATIONAL | `query.py:126` (غير معدّل في STEP11) | compare_versions_at_dates لا يُسطّح POSSIBLE_CONFLICT (يعيد CONFLICTING_SOURCES/NONE فقط)؛ متوافق مع Q3.3 ولا يسبب تطبيقاً خاطئاً | لا إجراء ضمن STEP11. |

## 8) الحكم النهائي

**لا يوجد ما يمنع إغلاق شريحة STEP11-D12.**

- البوابة واحدة وتجمع كل operation_ids وتمنع تطبيق SLOT_UNKNOWN/*_PROVISIONAL فعلياً (hold UNRESOLVED/POSSIBLE_CONFLICT)؛ لا V7، ولا بوابة ثانية، ولا pre-pass مغاير.
- التطبيع/التحقق البنيوي يعملان في المسار الحقيقي (البناء + storage decode) والاتجاه آمن؛ تجاوز object-level نظري فقط.
- الهوية النصية للخانة محذوفة من المسار البنيوي؛ البقية النصية (H6 unaddressed + signature الأثر) معلنة وصادقة ومحدودة.
- golden مقصور على السيناريوهات الأربعة المسماة وبالضبط على مسارات التسمية/الحالة؛ provisions/versions بلا تغيير.
- التخزين/الترحيل متوافقان خلفياً (NULL/"[]" مميزان، ALTERs حرفية idempotent، لا backfill/DERIVED writer).
- الانضباط الوقائي مثبت (query.py:99/A12، pin 1727=grep، commencement hash `6b85db1e...`، لا تبعيات/شبكة/أسرار، لا تعديل مستودع غير هذا التقرير).

الاستثناء الوحيد الجدير بالتسجيل قبل الإغلاق الإداري: **STEP11-LOW-01** (ترحيل `test_h6_retained_on_adjusted_dates` خارج قائمة القرار السبع وبدون تعليق استثناء). لا يغيّر صحة القانون/المنطق ولا يُنتج نتيجة خاطئة، لكنه يخالف نص القرار حرفياً؛ إن كان الإغلاق يتطلب "صفر انحراف عن Q4.3" فهذه نقطة توثيق يجب حسمها صراحة (إما قبولها كاستثناء موثق في الإغلاق أو إعادة الاختبار لحالة unaddressed).
