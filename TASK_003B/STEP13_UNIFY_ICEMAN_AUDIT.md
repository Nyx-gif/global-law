PROJECT: Temporal Legal Intelligence Engine
AGENT: Iceman Contributor (Security Audit)
STATUS: مكتمل (تدقيق دلتا STEP13 «سقف واحد لكل استدعاء replay» فقط؛ بلا تعديل كود)
NEED: لا شيء من المالك؛ قرار مدير/خبير على الالتزام/الدفع لـ PR #3

# STEP13_UNIFY_ICEMAN_AUDIT — توحيد سقف القطع داخل replay (حكم الخبير: سقف واحد لكل استدعاء)

> **ملاحظة أسبقية (أضافتها القيادة، 2026-12-13):** عند أي تعارض بين متن هذا المستند وملحقه الختامي أو الكود الحالي، الملحق والكود يحكمان. تحديداً: فقرة INFO-1 في المتن (أربع فحوص على as_of_t) وعدّ `operations_after_ceiling` غير المقيد بالهدف كلاهما متجاوَزان بالملحق الختامي وبكوميتات التوحيد اللاحقة على نفس الفرع؛ لا تقرأ المتن وحده على أنه الحالة الحالية.

## النطاق (دلتا فقط)
- الفرع/HEAD وقت التدقيق: `fix/task-003b-temporal-integrity` @ `e86972a8e54 STEP12 follow-up (b)...` (غير ملتزم فوقه).
- الدلتا غير الملتزمة المدققة (`git diff --name-only`): `temporal-engine/src/temporal_engine/amendments.py` (+106/-12)، `temporal-engine/tests/test_step06_caller_audit.py` (pin سطر فقط)، `temporal-engine/tests/test_step13_cutoff_parity.py` (+176). لا ملفات أخرى.
- لم يُمسّ: `temporal_engine/temporal.py`, `temporal_engine/query.py`, `temporal_engine/commencement.py`, `temporal_engine/storage.py` (كلها خارج diff). الموضعان (ii-1 تصحيح selector) و(ii-2 downgrade legacy) من `STEP13_CUTOFF_CLASSIFICATION_REPORT.md` §3.2 غير ممسوسَين. لا SQL/شبكة/أسرار.

## الدليل المنفّذ
- `cd global-law && PYTHONPATH=temporal-engine/src:temporal-engine/tests python3 -m unittest tests.test_step13_cutoff_parity tests.test_step06_caller_audit tests.test_step07_ordering_engine tests.test_step07_ordering_api` → `Ran 50 tests ... OK`.
- `cd global-law && PYTHONPATH=temporal-engine/src:temporal-engine/tests python3 -m unittest discover -s tests` (الحزمة الكاملة) → `Ran 648 tests in 1.791s OK`.
- `sha256sum temporal-engine/tests/fixtures/step08_replay_golden.json` → `4865a153f4418ea8266bbae60366bb3183e3cade95985d8cae2f32c9b3dab7fb` (ثابت).
- `git diff --name-only` يؤكد 3 ملفات فقط. `grep -n "_replay_known_at" temporal-engine/src/temporal_engine/amendments.py` → لا نتائج.
- أثر حي (قراءة فقط، PYTHONPATH=src:tests): `replay_amendments(..., as_of_transaction=T3, recorded_at=T2, op.recorded_at=T25, bad_event@T25)` ⇒ `status=APPLIED, comm.status=KNOWN_COMMENCED, known_at_ceiling=2024-02-01T00:00:00+00:00, operations_after_ceiling=1` (العملية بعد السقف طُبّقت لكنها حُوسبت تحت سقف T2؛ انظر ملاحظة 1-ج).

## سجل مصنّف

### 1) سقف واحد فعلاً داخل replay_amendments — [PASS مع ملاحظة غير حاجبة]

**الأسطح الأربعة المصرّح بها موحّدة على `ceiling`:**
- حساب السقف مرة واحدة: `amendments.py:1678-1690` (`ceiling = min(as_of_t, recorded_sys explicit) أو None`؛ التعليق يصرّح «one cutoff for the whole replay call… binds the pre-pass, the gate, ordering and `commencement_of` alike»).
- `record_commencement` → `commencement_of(..., known_at=ceiling, ...)` (`amendments.py:1805-1818`, خصوصاً 1816).
- pre-pass: `detect_conflicts(..., known_at=ceiling, ...)` (`amendments.py:1821-1829`, خصوصاً 1826).
- البوابة: `_gate_for` يحسب `_op_known_at = _operation_known_at(op, ceiling)` ثم `known_at = min(_op_known_at, ceiling) إذا وُجدا وإلا _op_known_at`، ويستعمله كمفتاح كاش وكـ`known_at` للبوابة (`amendments.py:1910-1929`). الكاش keyed بـ`(op.target_id, known_at.isoformat() أو None)` على القيمة الفعّالة المقيدة (`1923-1929`).
- الترتيب/التاريخ المعدّل: `_adjusted_legal_date` و`operation_partial_order(...).total(...)` يمرّران `known_at=ceiling` (`1931-1948`).
- `commencement_of` نفسه يحفظ السقف ويعدّ العمليات بعده (`amendments.py:1109-1121`) ويحمله في كل مسارات الإرجاع.

**استهلاك ceiling داخل ordering API (التناسق مع الكاش المشترك):** `operation_ordering_date` يقيّد الآن `op_known_at` بـ`min(op_known_at, known_at)` عندما يكون كلاهما موجوداً (`amendments.py:503-514`)، ويستخدم القيمة المقيّدة للمفتاح ولنداء البوابة. الحساب مطابق حرفياً لمنطق `_gate_for` (نفس الصيغة/الحالات)، فيتحقق شرط «لا حكميْن مختلفين لنفس (target, effective known_at) داخل كاش مشترك».

**غياب السقف (`known_at=None`):** الشرط `if op_known_at is not None and known_at is not None:` لا يعمل، فيبقى `op_known_at = _operation_known_at(op, None)` كما قبل (وقت العملية المسجّل أو None). لا تغيير سلوك. مؤكد أيضاً باختبار `test_c_no_ceiling_or_distant_recorded_at_keeps_per_operation_behaviour` (أخضر) وبثبات اختبارات step07 (`test_gate_cache_reused` ما زال يتوقع المفتاح `[("p1", T1.isoformat())]` لأن العملية تحمل recorded_at=T1 ولا known_at مُمرَّر).

**تصادم كاش مقيد/غير مقيد:** لا تصادم خاطئ. المفتاح هو القيمة الفعّالة بعد التقعيد؛ حالتان تصلان إلى نفس المفتاح تعنيان نفس السؤال (نفس الهدف ونفس known_at الفعّال) ⇒ نفس جواب البوابة، فالمشاركة آمنة. داخل استدعاء replay واحد يُمرَّر دائماً نفس `ceiling` (لا خلط constrained/unconstrained). `gate_cache` يبقى Scoped لاستدعاء واحد كما هو موثّق سابقاً.

**مستدعو `operation_ordering_date`/`operation_partial_order` الخارجيون:** لا كسر رُصد. الاستدعاءات خارج replay_amendments في tests/step07 ما زالت خضراء (50/50، ثم 648/648). التغير السلوكي الوحيد: مستدعٍ خارجي يمرر `known_at` أصغر من `op.recorded_at` سيُقيَّد الآن إلى `known_at` (كان يستخدم op.recorded_at). هذا هو الإصلاح المقصود بالموقع 5/سقف موحّد، وليس تراجعاً؛ لا اختبار قائم كسره.

**[INFO/NON-BLOCKING 1-أ — استعمالات known_at/recorded_sys متبقية بلا سقف]:** `grep _replay_known_at` = صفر. لكن بقيت 4 فحوص «رؤية/معروفة للنظام» تقارن بـ`as_of_t` (وليس `ceiling`) وتحسب known_at احتياطياً من `recorded_sys if _recorded_sys_explicit else None` (وليس `ceiling`):
- `amendments.py:1837-1843` (فلتر تصحيح مُسجَّل بعد as_of_transaction ضمن بناء `corrections_by_target`).
- `amendments.py:1965-1967, 2027-2028` (رؤية العملية الرئيسية: «not yet known to the system at as_of_transaction»).
- `amendments.py:2233-2236` (رؤية DELAY overlay).
- `amendments.py:2389-2390, 2448-2449` (رؤية تطبيق التصحيح).
هذه ليست أسطح الحكم الأربعة التي سمّاها تعليق الدلتا (pre-pass/gate/ordering/commencement_of)؛ وهي أيضاً نفس نمط ما قبل الدلتا (كانت تقارن بـ`as_of_t` فقط). لا تباين عندما `as_of_t is None` أو عندما `ceiling == as_of_t` (الحالة المعتادة). التباين يظهر فقط عندما يكون كلاهما explicit و`recorded_at(explicit) < as_of_transaction` ⇒ `ceiling=recorded_at` لكن هذه الفحوص تستخدم `as_of_t`: عملية بينهما تُطبَّق (تمر فحص as_of_t) بينما البوابة/commencement_of/ordering تحكمها بسقف recorded_at. الدليل الحي أعلاه يثبّت ذلك (`APPLIED` + `known_at_ceiling=T2` + `operations_after_ceiling=1` + حكم commencement محسوب على T2). الأثر محدود/غير معتاد، ولا يكسر اختباراً قائماً ولا نصّ الدلتا نفسه، لكنه يعني أن «سقف واحد لكل مستهلك known_at» أوسع من المُنفَّذ فعلياً؛ يستحق قرار خبير إن كان زوج (as_of_transaction, explicit recorded_at) المدعوم يجب أن يخضع فيه فلتر الرؤية أيضاً للـ`ceiling`.

### 2) الموقع 3 — مرآة صادقة (قطع العملية في commencement_of) — [PASS مع ملاحظة دقة لفظية]

- المرآة المضافة: `amendments.py:1210-1218` داخل حلقة عمليات commencement: تحسب `_op_known_at = _operation_known_at(op, known_at)` ثم `continue` إذا `known_at is not None and _op_known_at is not None and _op_known_at > known_at`، قبل أي `append`/تأثير جانبي. لذلك عملية مسجلة بعد known_at لا تساهم في `known_dates` ولا `missing_causes` ولا `source_amendments` ولا `evidence_ids` ولا `delayed` (لا missing كاذب). مطابق لنية «skip exactly as the gate skips it».
- شرط الحدود: `>` صارم في المرآة (`1215`) وفي بوابة commencement (`commencement.py:223-225`) وفي قطع الأحداث (`amendments.py:1160-1166` يطابق `commencement.py:183-188`). مساواة `== known_at` لا تُقطع (مدرَجة). [PASS]
- حالة `recorded_at is None` مع سقف موجود: `_operation_known_at` يعيد fallback=`known_at` (`amendments.py:375-388`) ⇒ الشرط `known_at > known_at` كاذب ⇒ لا قطع (تبقى مرئية كما اليوم). البوابة تفعل الشيء نفسه لأن شرطها يتطلب `op_recorded is not None`. مطابق. [PASS]
- حالة لا سقف (`known_at is None`): الشرط الخارجي `known_at is not None` يفشل ⇒ لا قطع. [PASS]
- **دقة لفظية (غير حاجبة):** التعليق يقول «mirror of the gate's operation cut» وهذا دقيق (قطع الزمن فقط). لكنه ليس مطابقاً حرفياً لـ«فلتر البوابة الكامل»: بوابة `commencement.py:223-231` تستبعد أيضاً عمليات غير PENDING/INVALID/CONFLICTING قبل قطع الزمن؛ `commencement_of` لا يطبّق هذه الحواجز (سلوك ما قبل الدلتا). لذلك «القطع الزمني» متطابق في النتيجة/الحد، أما «الفلتر الكامل» فليس حرفياً مطابقاً — فرق سابق خارج نطاق هذه الدلتا. التوثيق في التعليق أدق من ادعاء «تطابق حرفي كامل».

### 3) إظهار بلا تغيير حكم — [PASS مع ملاحظة دلالة العدّ]

- الحقلان الجديدان على `CommencementResult`: `known_at_ceiling: datetime | None = None` و`operations_after_ceiling: int = 0` مع تعليق «Display only; the verdict above already reflects the cut» (`amendments.py:276-282`). لا تغيير على نوع/منطق `commencement_date` ولا على فرع الشرط (ما زال `commencement_date=None` + `provisional_date` عرض فقط كما في STEP12 C1). إضافة الحقلين فقط في نهاية dataclass وفي نهايات الإرجاع.
- **قراءات إنتاجية = بناء/تمرير فقط:** grep في `src` يُظهر تعريف/حساب/تمرير/إرجاع في `amendments.py` و`temporal.py` ونسخ/إعادة حساب عرض في `query.py:244-268` (لا فرع يغيّر uncertainty/conflict/version/reason/candidates؛ إعادة الحساب في query تؤثر فقط على قيمة حقل العرض وتستخدم `self.operations` لنفس دلالة «supplied operations»). لا قراءة قرارية.
- **دلالة العدّ:** العداد يحصي كل العمليات المُمرَّرة (`for _op in operations` بلا فلتر target) (`amendments.py:1112-1121`)، والوثيقة تقول «how many of the operations passed in…». هذا صادق حرفياً. لكنه يُخزَّن على `CommencementResult` (لكل هدف) بينما `replay_amendments` يمرر `effective_ops` كلها، فتتقاسم نتائج الأهداف نفس العدد الإجمالي (وليس عدد عمليات الهدف). الاختبار `test_d_commencement_result_shows_ceiling_and_late_operation_count` يثبّت «passed in» لا «target-scoped». التسمية/الوثيقة صادقتان؛ الموضع per-target قد يُفهم خطأً كعدد خاص بالهدف — [INFO/NON-BLOCKING 3-أ].
- `Selection`/`QueryResult` يحملان نفس الحقلين للعرض (`temporal.py:628-632,1107-1117,1392-1393`؛ `query.py:45,267-268`) دون تأثير على الحكم.

### 4) حدود وتوافق — [PASS]

- Golden fixture ثابت بدون إعادة توليد: SHA256 = `4865a153f4418ea8266bbae60366bb3183e3cade95985d8cae2f32c9b3dab7fb` (`temporal-engine/tests/fixtures/step08_replay_golden.json`)، والـfixture خارج diff.
- `query.py:99` / A12 exemption سليم: `selection = provision_at(self.versions, provision_id, _coerce_date(legal_date), transaction_time)` (`query.py:99`)؛ الملف خارج diff؛ الحزمة الكاملة خضراء.
- الموضعان 1 و2 من تقرير التصنيف (§3.2: correction-rule في selector، legacy downgrade في query/temporal) غير ممسوسَين (diff لا يلمس temporal.py/query.py).
- لا SQL/شبكة/أسرار جديدة (دلتا Python/tests فقط).
- `as_of_transaction` وحده الآن يقيّد البوابة/commencement_of/pre-pass/ordering (تغير دلالي مقصود، site 4): عندما لا يوجد recorded_at/transaction_time صريح كان `_replay_known_at=None` فكانت `commencement_of` وpre-pass مفتوحين والبوابة بلا سقف استعلام. الآن `ceiling=min(as_of_t)` فيُطبَّق. الأثر المُثبت: `test_a_as_of_transaction_ceiling_unifies_gate_and_commencement_of` يثبّت الحالة التي كانت تعطي تناقض (gate يطبّق بينما commencement_of ي degraded بـEVENT_UNKNOWN) فتصبح متسقة. لا اختبار قائم انكسر (648/648 OK). أي مستهلك خارجي كان يعتمد «open when only as_of_transaction» على هذه الأسطح الأربع سيتغيّر سلوكه — وهذا هو الإصلاح المقصود بالحكم.

## الحكم
**التوحيد سليم وجاهز للالتزام على PR #3** ضمن نطاق الدلتا المُصرَّح به (الأسطح الأربعة: pre-pass / gate / ordering / commencement_of + توحيد مفتاح الكاش + مرآة site 3 + حقلا عرض)، مع ملاحظتَي معلومات غير حاجبتين:

1. **[INFO/NON-BLOCKING]** فحوص الرؤية as_of_transaction-only الأربعة (`amendments.py:1837-1843, 1965-2027, 2233-2236, 2389-2449`) لا تستخدم `ceiling`؛ تتباين فقط في الحالة غير المعتادة `as_of_transaction` صريح و`recorded_at` صريح أصغر منه. ليست ضمن الأسطح الأربعة التي سمّاها التعليق، ولا كاسرة لاختبار قائم، لكن يجب أن يقرّرها الخبير إن أُريد «سقف واحد لكل مستهلك known_at» حرفياً.
2. **[INFO/NON-BLOCKING]** `operations_after_ceiling` يُحسب على كل العمليات المُمرَّرة (صادق مع الوثيقة) لكنه معروض على نتيجة per-target؛ قد يُفهم كعدد خاص بالهدف.

لا توجد مشكلة حاجبة (FAIL) في النطاق المدقّق. الدليل الأخضر: 50 اختباراً مستهدفاً + 648 اختباراً كامل الحزمة، golden hash ثابت، وعدم لمس temporal.py/query.py/commencement.py/storage.py.

## Addendum (lead, 2026-12-13) — INFO-1 discharged

INFO-1 above (four visibility checks still on as_of_t) is discharged by the follow-up commit on this branch: all four checks plus the DELAY overlay check now compare against the unified `ceiling` (expert 4th review, PR #3), with `operations_after_ceiling` in CommencementResult restricted to the target's own operations. Suite at that point: 651. This document otherwise remains the governing audit for the unification delta; the earlier STEP13_ICEMAN_AUDIT.md is a historical snapshot (see its addendum).
