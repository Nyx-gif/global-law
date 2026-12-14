PROJECT: Temporal Legal Intelligence Engine
AGENT: Iceman Contributor (Security Audit)
STATUS: مكتمل (تدقيق دلتا STEP13 option (b) + ceiling display فقط؛ بلا تعديل كود)
NEED: لا شيء من المالك؛ قرار الخبير/المدير على الالتزام/الدفع لـ PR #3

# STEP13 Iceman Audit — option (b) ceiling display delta

## النطاق (دلتا فقط)
- الفرع: `fix/task-003b-temporal-integrity` (HEAD المحلي `6040cb09509 STEP13: classify replay/selector cutoff mismatch cause (research)`).
- التغييرات غير الملتزمة وقت التدقيق (الدلتا المدققة): `temporal-engine/src/temporal_engine/temporal.py` (+25)، `temporal-engine/src/temporal_engine/query.py` (+15/-1)، وملف اختبار جديد غير متعقّب `temporal-engine/tests/test_step13_cutoff_parity.py` (474 سطر، 17 اختبار). لا ملفات أخرى في `git diff --name-only`.
- الأساس المرجعي: `TASK_003B/STEP13_CUTOFF_CLASSIFICATION_REPORT.md` (تصنيف (i): اختلاف مدخلات؛ بوابتان بسؤالين مختلفين) + حكم الخبير على PR #3 (منع تقييد cutoff العملية بسقف الاستعلام؛ إظهار السقف؛ تست تطابق دائم؛ حالات أحادية البعد).

## الدليل المنفذ (أوامر فعلية)
- `PYTHONPATH=src:tests python3 -m pytest tests/test_step13_cutoff_parity.py -v` → `17 passed, 18 subtests passed in 0.08s`.
- `PYTHONPATH=src:tests python3 -m pytest -q` (الحزمة كاملة) → `642 passed, 9254 subtests passed in 3.31s`.
- `PYTHONPATH=src:tests python3 -m pytest tests/test_step08_replay_golden.py -v` → `1 passed, 19 subtests passed`.
- `sha256sum tests/fixtures/step08_replay_golden.json` → `4865a153f4418ea8266bbae60366bb3183e3cade95985d8cae2f32c9b3dab7fb` (ثابت).
- A12: `tests/test_task003b_temporal_integrity.py::F6Case12AuditV2::test_a12_{1..7}_*` كلها PASSED ضمن تشغيل الملف (`83 passed in 0.46s`)، و`test_a12_6_exactly_one_exemption_on_real_tree` يثبّت إعفاء `provision_at` الوحيد.
- mutantان في `/tmp` (نسخة src+tests+Migrations معزولة، بلا لمس المستودع):
  - Mutant-M1 (`temporal.py` count: `> t` → `>= t`, مسار واحد): `2 failed, 15 passed, 18 subtests`؛ الفاشلان `Step13Increment1CeilingDisplay.test_version_at_ceiling_on_every_return_branch` و`...test_version_at_ceiling_present_counts_only_strictly_after` (`AssertionError: 2 != 1`). (فشل ثالث `T3 storage` كان أثر إعداد نسخة /tmp بلا migrations في النسخة الأولى؛ بعد نسخ migrations لم يعد هذا الفشل يظهر في mutant-M2، والفاشلان الحقيقيان ثابتان).
  - Mutant-M2 (`query.py` fallback مُزال): `2 failed, 15 passed, 18 subtests`؛ الفاشلان `Step13T4TwoQuestionsByDesign.test_t4a_replay_knows_more_than_selector_by_design` و`Step13Increment1CeilingDisplay.test_query_result_ceiling_and_count` (`AssertionError: 0 != 1`).

## سجل تدقيق مصنّف

### 1) إظهار بلا تغيير حكم (الحقلان عرض فقط) — [PASS]
- مواضع `known_at_ceiling/operations_after_ceiling` في `src` (grep كامل): تعريفان فقط + حساب + نسخ/إرجاع.
  - `temporal_engine/temporal.py:630-631` تعريف حقلي `VersionSelection` مع تعليق صريح "display only, never a verdict input".
  - `temporal_engine/temporal.py:1107-1117` حساب مرة واحدة (`_known_at_ceiling = t` وعداد `sum` بعد `_require_*` وقبل أي قرار/إرجاع).
  - `temporal_engine/temporal.py:1154-1155`, `1211-1212`, `1392-1393` تمرير الحقلين في كل مسارات إرجاع `VersionSelection` الثلاثة (فرع legal_unknown/LEGAL axis، فرع لا تطابق، وفرع الاختيار النهائي).
  - `temporal_engine/query.py:46` تعريف حقلي `QueryResult` (افتراضيان).
  - `temporal_engine/query.py:252-259` قراءة/احتياط للعرض فقط، ثم `query.py:281-282` تمريرهما إلى `QueryResult`.
- لا يوجد أي فرع قرار (uncertainty/conflict/version/reason/candidates) يعتمد على هذين الحقلين. الشرط الوحيد الذي يلمسهما هو `query.py:254` (`if _known_at_ceiling is not None and not _operations_after_ceiling:`) وهو يؤثر على قيمة حقل العرض نفسه فقط، ويأتي بعد اكتمال منطق البوابة/الحكم (`query.py:220-250`) وقبل بناء الناتج.
- العدّ بعدي وغير مُحوِّل: `sum(1 for ... )` لا يفلتر ولا يحجب ولا يغيّر `operations/versions/candidates`; هو قيمة مشتقة فقط. [PASS]
- السقف يُشتق من `t` الذي تم تطبيعه مسبقاً: `temporal.py:1095-1099` يحسب `t = ensure_system_time(transaction_time)` (يرفض naive عبر `ensure_system_time`→`ensure_utc`، `temporal.py:299-319` / `domain.py:279-282`) ثم يرفع `UnknownSystemTimeError` لمسار `SYSTEM_TRANSACTION_TIME` بلا `transaction_time`. الحساب عند `1107-1117` يستخدم `t` المطبّع؛ لذلك naive transaction_time يفشل قبل أي حساب (نفس بوابة الزمن الصريح). [PASS]
- عمليات `recorded_at is None` لا تُعدّ (`if _op.recorded_at is not None ...`) فلا تُحسب بعد السقف كذباً ولا تكسر. كائن `AmendmentOperation` الصحيح يفرض تطبيع/رفض naive عند البناء (`domain.py:717-721` يستدعي `ensure_utc` ويرفض غير الـtz-aware)، لذا مسار العدّ لا يوسّع سطح القبول. [PASS]

### 2) احتياط المحرك عند صفر selection — [PASS مع ملاحظة تصميم غير حاجبة]
- المسار الفعلي الوحيد إلى `_from_selection`: `query.py:99-100` (`retrieve_provision_as_of` يستدعي `provision_at(self.versions, provision_id, _coerce_date(legal_date), transaction_time)` بدون `operations/commencements/fulfillments` ثم يمرر النتيجة إلى `_from_selection`). لا مستدعٍ آخر (`grep` يُظهر 99/100/192/241 فقط).
- لأن `provision_at` يمرّر افتراضياً `operations=()` إلى `version_at` (`temporal.py:1456-1475` توقيع/تمرير)، فإن عدّ selector داخل `version_at` يكون 0 دائماً على هذا المسار عندما يوجد سقف؛ لذلك الاحتياط في `query.py:252-259` ضروري ليُظهر عدّ عمليات المحرك الفعلية (وليس لأن selector "أخفى" عمليات رآها).
- خطر "الكذب الصامت" الذي طُلب فحصه (selection.count==0 حقيقي بينما عمليات المحرك بعد السقف موجودة عبر مسار آخر): **غير متحقق اليوم** على الشجرة الحية لأن (أ) المستدعي الوحيد لا يمرر operations للـselector، و(ب) إعادة الحساب مقيّدة بـ`ceiling present AND count==0`. إعادة الحساب لا تغيّر الحكم، وتُحسب فوق `self.operations` كاملة بنفس دلالة "supplied operations" غير المقيّدة بالهدف (مطابقة لأسلوب العدّ في `version_at:1108-1116`).
- الملاحظة (غير حاجبة): الشرط حارس بالنتيجة (`==0`) لا بهوية السبب ("selector لم يُعطَ سياق operations"). التعليق (`query.py:241-245`) يصرّح بالسبب الحقيقي (إعفاء line-99 بلا سياق operations) ويصرّح بالانحراف عن النسخ الحرفي ("fall back... so QueryResult reports a true count")؛ هو لا يخفيه، لكنه يصفه كتصحيح للعرض لا كقيد بنيوي. هذا آمن حالياً لأنه المسار الوحيد، لكنه سيصبح كاذباً لو أُضيف مستدعٍ مستقبلي يمرّر selection محسوبة على مجموعة operations مختلفة ثم يصل إلى `_from_selection` ويحصل count==0 حقيقي. التصنيف: **خطر كامن/نطاق مستقبلي، ليس كذباً صامتاً في الدلتا الحالية**. Mutant-M2 يُثبت أن الاختبار يحرس حالة المسار الحالية.
- اتساق طفيف غير حاجب: `version_at` يطبع `recorded_at` بـ`ensure_utc()` قبل المقارنة (`temporal.py:1112`)، بينما fallback المحرك يقارن مباشرة (`query.py:258`). كلاهما آمن لأن المجال يضمن tz-aware UTC؛ الفرق أسلوبي فقط.

### 3) اختبارات التطابق حارسة فعلاً — [PASS مع دقة صياغة]
- T1 (`test_t1_matrix_gate_engine_and_commencement_of_agree_at_equal_k`, `test_step13_cutoff_parity.py:221-243`): يقارن عند نفس K وعلى نفس المدخلات (`_T1_MATRIX` يمرر نفس operations/events/fulfillments) مخرجات كل الأبواب: `commencement_gate` (status, known_date) (`:231-232`)، `commencement_uncertainty` المترجم لحالة engine (`:233-236`)، `QueryResult.uncertainty` (`:236-237`)، `commencement_of` (status, date, missing_causes) (`:238`)، وحالة تطبيق replay (`:239-240`)، ثم علاقات التكافؤ (clean على باب = clean على كل باب) (`:242-246`) ومساواة replay/commencement_of عند الوجود (`:247-251`). يغطي الحالات الحساسة لـ`verified_ids` ضمنياً عبر صفوف `conditional_verified_at_or_before_cutoff` / `conditional_*unverified*` (تغيّر fulfillment يغيّر status/causes) لكنه **لا يطبع/يُقارن verified_ids حرفياً** كحقل مستقل؛ الحراسة عملية (outcome-complete على هذه المصفوفة) لا نصّية على تمثيل المدخل الكامل. [PASS للدلالة، مع ملاحظة دقة]
- T4 موثّق كتصميم (b) لا كعطل مؤجل: اسم/توثيق الصنف `Step13T4TwoQuestionsByDesign` (`:330-339`) يصرّح صراحة "INTENTIONAL / not bugs / neither door is capped by the other's cutoff"؛ T4a/T4b (`:340-373`) يثبّتان الاتجاهين مع تأكيد ceiling/count. [PASS]
- Mutant /tmp (منفذ): M1 أسقط حارسين لحدّ السقف (`> t` → `>= t`)؛ M2 أسقط حارسين لمسار fallback. هذا يثبت أن الاختبارات تحرس السلوك المدّعى عليه في النقطتين 1/2. [PASS]

### 4) الحدود المطلوبة — [PASS]
- `query.py:99` ثابت (خارج الدلتا؛ السطر: `selection = provision_at(self.versions, provision_id, _coerce_date(legal_date), transaction_time)`)، وA12-6/A12-7 خضراء (إعفاء واحد فقط على الشجرة الحية). [PASS]
- `temporal_engine/src/temporal_engine/amendments.py` غير ممسوس في الدلتا (`git diff --name-only` لا يضمّه؛ HEAD يلمسه آخر مرة عند `d8c63244dfa`؛ SHA256 الحالي `1fa3eed42af1b792…`). [PASS]
- golden fixture ثابت: `tests/fixtures/step08_replay_golden.json` SHA256 = `4865a153f4418ea8266bbae60366bb3183e3cade95985d8cae2f32c9b3dab7fb` واختبار golden أخضر. [PASS]
- لا SQL/شبكة/أسرار جديدة: الدلتا ملفا Python فقط + test Python. [PASS]
- توافق رجعي: الحقلان جديدان ولهما افتراضات (`None`, `0`) في `VersionSelection` و`QueryResult` (`temporal.py:630-631`, `query.py:46`)؛ لا كسر لبناءات/مستهلكين قائمين، والحزمة الكاملة الخضراء (642) دليل عملي. [PASS]

## حكم
**دلتا STEP13 (option b + ceiling display) سليمة تقنياً وجاهزة للالتزام والدفع على PR #3** من منظور هذا التدقيق الأمني/السلامة الدلالية، مع ملاحظة غير حاجبة واحدة:

- [INFO/NON-BLOCKING] احتياط `query.py:252-259` صحيح للمسار الحي الوحيد (line-99 بلا سياق operations) والتعليق يصرّح به، لكن شرطه (`count==0`) أوسع من سببَه ("لا سياق operations"). إن أُضيف مستقبلاً مسار يمرّر selection مبنية على operations إلى `_from_selection`، قد يُعيد الاحتياط كتابة count==0 الحقيقي بعدّ مجموعة محرك مختلفة. التوصية المستقبلية (غير مطلوبة الآن): تقييد الاحتياط بعلامة/مصدر صريح أو بتوثيق العقد على `_from_selection`.

لا عيوب blocking، لا تغيير حكم، لا كذب صامت مُثبت في الدلتا الحالية. الحزمة 642 خضراء، golden ثابت، A12 خضر.

## Addendum (lead, 2026-12-13) — historical snapshot

This audit describes the tree at its writing time (642 tests, amendments.py then untouched by the STEP13 delta). It is superseded as a description of the current tree by STEP13_UNIFY_ICEMAN_AUDIT.md plus the visibility-unification commit that followed it: amendments.py has since changed (unified ceiling), the suite is 651, and the four visibility checks plus the DELAY overlay check now compare against `ceiling`. Where this document and the current code disagree, the code and the later audit govern; this file remains as the dated record of the (b)+display delta review.
