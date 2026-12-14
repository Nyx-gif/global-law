PROJECT: Temporal Legal Intelligence Engine (global-law / temporal-engine)
AGENT: Iceman Contributor (Security / Architecture Audit, STEP05 mixed commencement D6)
STATUS: تم — تدقيق قراءة فقط؛ لا تعديل كود/اختبارات؛ لا commit/push/PR
NEED: لا شيء من المالك (القرار يبقى للمدير بشأن إغلاق الشريحة)

# STEP05_ICEMAN_AUDIT.md

## 0) النطاق والأدلة

- المرجع المقروء: `TASK_003B/STEP05_DIRECTOR_DECISION.md` (§1–§7)، `TASK_003B/STEP05_MIXED_RESEARCH_REPORT.md`.
- أساس العمل: `/media/shehab/DATA/Temporal/global-law` على الفرع `fix/task-003b-temporal-integrity` @ `3dbc3ebe9e4` مع تغييرات غير مـcommitted فوق STEP01–04 (`git status --short`، `git diff --stat`).
- طبقة STEP05 (المميّزة عن STEP01–04 ضمن نفس الشجرة غير المـcommitted): إضافة عضو enum + جملة docstring للبوابة في `temporal-engine/src/temporal_engine/commencement.py:42` و`temporal-engine/src/temporal_engine/commencement.py:85-91`، إضافة جملة docstring + فرع `missing_flag` داخل `commencement_of` في `temporal-engine/src/temporal_engine/amendments.py:1199-1206` و`temporal-engine/src/temporal_engine/amendments.py:1344-1365`، وملف الاختبار الجديد غير المتعقب `temporal-engine/tests/test_step05_mixed_commencement.py` (263 سطر). بقية الـdiff (إضافة `commencement.py` كاملة كملف غير متعقب من نقل STEP02 + recorded_at gating من STEP04، تغييرات `domain.py`/`temporal.py`/`query.py`/`amendments.py` الأخرى، واختبارات STEP01-04) ليست طبقة STEP05.
- تحقق الأساس الذي أعدته بنفسي: `PYTHONPATH=temporal-engine/src python3 -m unittest discover -s temporal-engine/tests` => `Ran 496 tests in 0.757s` / `OK` (يطابق المتوقع 496).

## 1) خريطة المستهلكين الفعلية لـ `CommencementStatus` (src)

| المستهلك | الموضع | كيف يتعامل مع القيم | أثر `KNOWN_WITH_UNKNOWN_COMMENCEMENT` |
|---|---|---|---|
| تعريف enum | `commencement.py:36-48` | يعرّف القيم فقط | يضيف العضو الجديد (الموضع الوحيد في `src` لتعريفه) |
| `legal_date_kind` | `commencement.py:51-64` | يُرجع KNOWN/UNKNOWN/NOT_APPLICABLE/CONFLICTING/CONDITIONAL فقط؛ fallback `UNKNOWN_COMMENCEMENT` | لا يُرجع العضو الجديد أبداً |
| `commencement_gate` rank/bad_status | `commencement.py:92-116` | rank يحوي UNKNOWN/CONDITIONAL/CONFLICTING فقط؛ `_consider` يحدّث bad_status فقط لقيم في rank أو KNOWN_COMMENCED | لا ينتج العضو الجديد؛ لو أُدخلت قيمة خارجة عن rank إلى `_consider` فلن تُحدّث bad_status (تجاهل صامت) — لكنه مسار غير قابل للوصول لأن `legal_date_kind` لا تُنتجها |
| `commencement_gate` return | `commencement.py:143-146` | يُرجع bad_status أو `KNOWN_COMMENCED` أو `None` | لا يمكنه إرجاع العضو الجديد (مؤكد grep: لا ذكر له إلا التعريف + docstring) |
| `CommencementResult.missing` | `amendments.py:280-285` | `True` فقط لـ `MISSING_COMMENCEMENT`/`UNKNOWN_COMMENCEMENT` | يُرجع `False` للعضو الجديد (له تاريخ) — لا callers حالياً |
| `commencement_of` البناء/المنطق | `amendments.py:1178-1440` | checks متعددة على أعضاء محددة؛ else/fallbacks للمسارات الأخرى | الموضع البنائي الوحيد للعضو الجديد: `amendments.py:1352` داخل `if known_dates and missing_flag` |
| replay gate clamp | `amendments.py:1895-1903` | يمرّر فقط عند `gate_status == CommencementStatus.KNOWN_COMMENCED` | fail-closed (أي قيمة أخرى لا تُمرَّر) |
| replay gate block | `amendments.py:2040-2055` | يحجب أي `_gate_status is not None and != KNOWN_COMMENCED`؛ يصنّف CONFLICTING كـ CONFLICTING_SOURCES وإلا NONE | fail-closed للحجب؛ لكن سبب النص يقول "conditional/conflicting/unknown" (سيكون مضللاً لو وُجدت قيمة جديدة — غير ممكن حالياً) |
| selector bad set | `temporal.py:699-703` | frozenset فيه CONDITIONAL/CONFLICTING/UNKNOWN_COMMENCEMENT فقط | العضو الجديد غير موجود في المجموعة |
| `commencement_uncertainty` | `temporal.py:758-771` | CONFLICTING => UNRESOLVED+CONFLICTING_SOURCES؛ غير ذلك إن كان في `_BAD_COMMENCEMENT` => UNRESOLVED+NONE؛ ثم correction gate؛ ثم `None` | **fail-open لو وصل العضو الجديد من البوابة** (سيسقط إلى `return None` = لا uncertainty) — لكن البوابة لا تُنتجه حالياً |
| query/api/storage/openapi | `query.py` (يستورد/يستدعي `commencement_uncertainty` فقط)، `api.py`، `storage.py`، `openapi.json` | لا يوجد أي مرجع لـ `CommencementStatus` أو للعضو الجديد | لا أثر |

ملاحظة تحقق: `grep -rn "KNOWN_WITH_UNKNOWN_COMMENCEMENT" temporal-engine/src` يُرجع سطرين فقط (تعريف + بناء)؛ ولا يوجد في `temporal.py`/`query.py`/`api.py`/`storage.py`.

## 2) السجل المصنّف

### ICM-STEP05-01 — LOW
- **الموضع:** `temporal-engine/src/temporal_engine/temporal.py:699-703` (`_BAD_COMMENCEMENT`) + `temporal-engine/src/temporal_engine/temporal.py:764-771` (`commencement_uncertainty`).
- **الدليل:** `_BAD_COMMENCEMENT` يحوي `{CONDITIONAL, CONFLICTING, UNKNOWN_COMMENCEMENT}` فقط. `commencement_uncertainty` يُرجع `None` (يسمح بـ EXACT) عندما `status` ليس CONFLICTING وليس ضمن `_BAD_COMMENCEMENT` وبعد فشل فحص correction gate.
- **السيناريو:** لو عدّل تغيير مستقبلي `commencement_gate` ليُرجع `KNOWN_WITH_UNKNOWN_COMMENCEMENT` (أو أي عضو غير مدرج)، فإن selector سيتعامل معه كأنه آمن ويُعيد `None` (fail-open على مسار EXACT). هذا لا يحدث اليوم لأن البوابة لا تُنشئه (`commencement.py:94-146` لا ترجع إلا bad_status من UNKNOWN/CONDITIONAL/CONFLICTING أو KNOWN_COMMENCED أو None)، و`legal_date_kind` لا تُرجعه (`commencement.py:51-64`)، وAC10 يثبّت أن مخرجات البوابة ضمن `{None, KNOWN_COMMENCED, UNKNOWN_COMMENCEMENT, CONDITIONAL, CONFLICTING}` (`test_step05_mixed_commencement.py:206-241`).
- **لماذا ليس أعلى:** المسار غير قابل للوصول حالياً + AC10 يكشفه على fixtures المغطاة + مستهلك replay المقابل fail-closed (`amendments.py:2040` يحجب أي non-KNOWN_COMMENCED/non-None). الخطر كامن/مستقبلي (foot-gun) لا حالي.
- **توصية:** إبقاء قرار "لا تضفه إلى _BAD_COMMENCEMENT/rank" كما هو؛ إن فُرض لاحقاً أن تُنتجه البوابة فيجب تحديث `_BAD_COMMENCEMENT` و`commencement_uncertainty` وAC10 معاً (co-change موثق في القرار §3.1/§6.4، لكنه غير مُنفَّذ ككود).

### ICM-STEP05-02 — LOW
- **الموضع:** `temporal-engine/src/temporal_engine/amendments.py:280-285` (`CommencementResult.missing`).
- **الدليل:** الخاصية تُرجع `True` فقط لـ `MISSING_COMMENCEMENT` و`UNKNOWN_COMMENCEMENT`. الحالة الجديدة `KNOWN_WITH_UNKNOWN_COMMENCEMENT` تحمل تاريخاً معروفاً لكنها "غير مكتملة"؛ الخاصية ستُرجع `False`.
- **السيناريو:** أي مستهلك مستقبلي يفسّر `result.missing == False` على أنه "مكتمل/يقين" سيفوّت حالة مختلطة (false-negative على عدم الاكتمال). اليوم لا يوجد أي مستدعي في `src` أو `tests` (`grep -rn "\.missing" temporal-engine/src/temporal_engine temporal-engine/tests` لا يعطي callers؛ المطابقة الوحيدة كانت في `__pycache__`).
- **لماذا ليس أعلى:** لا مستهلك حالي؛ دلالة الاسم ("missing commencement") تتسق حرفياً مع وجود تاريخ؛ القرار وثّقها صراحة (R6).
- **توصية:** إن ظهر مستهلك، يجب أن يميّز بين "missing date" و"incomplete/uncertain determination" بدل الاعتماد على `missing` وحدها.

### ICM-STEP05-03 — MEDIUM
- **الموضع:** `temporal-engine/src/temporal_engine/amendments.py:1281-1295` (قسم instrument في `commencement_of`).
- **الدليل:** عند instrument معروف، الكود يعالج KNOWN_COMMENCED (append+break) وNOT_APPLICABLE/CONFLICTING/CONDITIONAL (ضبط flags)، لكنه لا يضبط `missing_flag` لحالة UNKNOWN. التعليق يقول `# unknown instrument dates -> missing only if nothing else known` لكن لا يوجد كود يحقق أيّاً من الحالتين. بالمقابل قسم amendment يضبط `missing_flag=True` في فرع unknown (`amendments.py:1312`).
- **السيناريو:** instrument تاريخُه UNKNOWN + حدث/عملية تمنح تاريخاً معروفاً => `known_dates` غير فارغة، `missing_flag` يبقى False => `commencement_of` تُرجع `KNOWN_COMMENCED` (يقين كاذب من نفس صنف المشكلة التي عالجها STEP05، لكن مصدره instrument). هذا موصوف في البحث كـ R1 ومقبول قرارياً كتباعد مُعلن؛ لكنه يبقى فجوة صدق محلية لأن التعليق يوحي بسياسة غير منفذة.
- **لماذا MEDIUM (لا أعلى):** Pre-existing residual مُعلن (قرار §3.6 R1، بحث §10 بند 1)؛ خارج scope STEP05 المصرّح؛ لا يلمس مسار البوابة (البوابة لا تنظر إلى instrument أصلاً)؛ لا يغيّر ضمان "لا EXACT كاذب من جهة البوابة".
- **لماذا ليس INFO:** هو تحديداً نوع "false certainty" الذي يستهدفه STEP05، والتعليق الحالي قد يُقرأ كأنه يبرّر السلوك بينما لا يطابقه بدقة.

### ICM-STEP05-04 — LOW
- **الموضع:** `temporal-engine/src/temporal_engine/amendments.py:1225-1239` (قسم الأحداث في `commencement_of`).
- **الدليل:** حدث `recorded_at is None` ينفّذ `missing_flag = True; continue` قبل `event_ids.append(...)`/جمع evidence/source/condition (`amendments.py:1225-1228`). أما حدث `unknown_date=True` فيُجمَع أولاً ثم يُعلَّم مفقوداً (`amendments.py:1234-1243`). حدث بعد cutoff يُتخطى قبل الجمع أيضاً (`amendments.py:1229-1230`) لكنه لا يضبط missing_flag.
- **السيناريو:** AC1 (`test_step05_mixed_commencement.py:151-156`) ينتج `KNOWN_WITH_UNKNOWN_COMMENCEMENT` مع `event_ids=("e1",)` فقط؛ الحدث e2 (المسبب للـmissing) لا يظهر في `event_ids` ولا evidence_ids ولا source_amendment_ids. المستدعي يرى "هناك مصدر مجهول" من status/reason لكنه لا يستطيع تتبعه من نتيجة `commencement_of`.
- **لماذا LOW:** السلوك مقصود ومثبّت باختبار (AC1) وموثق في القرار §3.3/بحث §5؛ لا يؤثر على السلامة (الاتجاه محافظ)؛ `missing_sources` مؤجل صراحة. لكنه فقدان تتبع فعلي، والوثيقة الوحيدة التي تشرحه هي القرار/البحث لا الكود.

### ICM-STEP05-05 — INFORMATIONAL
- **الموضع:** قسم العمليات في `commencement_of` `temporal-engine/src/temporal_engine/amendments.py:1257-1277` مقابل فلترة البوابة `temporal-engine/src/temporal_engine/commencement.py:120-141`.
- **الدليل:** `commencement_of` يمر على عمليات commencement للهدف بلا فلترة execution/validation/conflict/known_at (فقط target+type). البوابة تتخطى non-PENDING وINVALID وCONFLICTING_SOURCES/UNRESOLVED وتطبق known_at على recorded_at.
- **السيناريو (المثبت بـ AC11):** عملية صالحة بتاريخ معروف + عملية INVALID بلا `new_effective_date` => `commencement_of` تُرجع `KNOWN_WITH_UNKNOWN_COMMENCEMENT` (لأن missing_flag=True من العملية الفارغة) بينما `commencement_gate` تُرجع `KNOWN_COMMENCED` (لأنها تتجاهل INVALID). الاتجاه محافظ: `commencement_of` لا تدّعي يقيناً، والبوابة لا تنتج EXACT كاذباً ناتجاً عن هذا التباعد في هذه الحالة.
- **حدود هذا الحكم:** التباعد ليس محافظاً "في كل الاتجاهات" بشكل عام؛ للحالات ذات تاريخ معروف على عملية INVALID/غير pending (R3)، `commencement_of` قد يعتبر تاريخ عملية ترفضها البوابة. هذا Pre-existing ومعلن (قرار §3.6 R3، §4.4) وخارج STEP05. جواب السؤال المحدد: "لا EXACT كاذب من جهة البوابة" في حالة AC11/الموضع الجديد — نعم، مؤكد.

### ICM-STEP05-06 — INFORMATIONAL
- **الموضع:** قاعدة co-change (gate ↔ commencement_of) موثقة في `TASK_003B/STEP04_DIRECTOR_DECISION.md:56,473` و`TASK_003B/STEP05_DIRECTOR_DECISION.md:47,322,329` فقط؛ لا يوجد شرط مماثل في كود/اختبار/CI.
- **الدليل:** `git diff --unified=5 -- temporal-engine/src/temporal_engine/amendments.py | grep -n "_gate_for\|_merge_correction"` لا مخرجات (لا لمس لهاتين الدالتين في diff). تعريفاهما موجودتان (`amendments.py:533` `_merge_correction`, `amendments.py:1871` `_gate_for`) لكن غير متغيرتين.
- **السيناريو:** تعديل مستقبلي لمنطق gate قد يغيّر دلالة UNKNOWN/KNOWN بدون تذكير بإعادة تحقق `commencement_of` (أو العكس) لأن القاعدة عملية/وثائقية فقط.
- **الحكم:** فجوة توثيق/إنفاذ خفيفة مقبولة حالياً (المشروع يحكمه قرارات STEP موثقة وسلسلة اختبارات)، لكنها تبرر بقاءها INFORMATIONAL لأن STEP05 نفسه يعتمد على "co-change remedy satisfied by re-verification" كحكم قرار لا كقيد آلي.

## 3) إجابات مباشرة على أسئلة التدقيق

1. **سلامة البناء الأحادي:** نعم. الموضع البنائي الوحيد للعضو الجديد في `src` هو `amendments.py:1352` داخل فرع `if known_dates: if missing_flag:`. البوابة لا تُنشئه (`commencement.py:143-146` ترجع KNOWN_COMMENCED/bad_status/None فقط). لا مستهلك في `query.py`/`api.py`/`storage.py` يقرأ العضو. الخطر الكامن الوحيد هو fail-open في `temporal.py:771` لو أُنتج مستقبلاً (ICM-STEP05-01).
2. **الأسبقية:** صحيحة. `CONFLICTING` يُرجع مبكراً عند `conflicting_flag or len(distinct_known) > 1` (`amendments.py:1324-1339`) قبل دخول فرع `known_dates`؛ لذا mixed conflict + missing يبقى CONFLICTING (AC6 مثبت). فرع missing_flag جديد داخل `known_dates` ويأتي قبل فرع as_of_legal/NOT_YET (`amendments.py:1344-1381`)؛ لذا not-yet+missing يأخذ الحالة الجديدة ويحفظ reason/date (AC5). فقدان NOT_YET من status موثق في القرار §3.4/§4.3 لكنه **غير مذكور** في docstring (`amendments.py:1199-1206`) — قد يضلل مستدعياً يقرأ status فقط (موثق هنا كجزء من ICM-STEP05-04/السياق، بلا ID منفصل لأنه أثر تصميمي معلن).
3. **نطاق trigger:** `missing_flag` يُضبط من الأحداث (`recorded_at is None`، unknown_date، kind مجهول/fallback)، ومن العمليات (غياب `new_effective_date` أو kind مجهول)، ومن amendment unknown (`amendments.py:1225-1312`). لا يُضبط من instrument unknown (R1) ولا من الأحداث بعد cutoff. هذا التباعد غير موصوف بصدق كامل في الكود: تعليق instrument (`amendments.py:1294`) مضلل جزئياً (ICM-STEP05-03). تباعد INVALID ops محافظ في حالة AC11 (لا EXACT كاذب من جهة البوابة) ومثبت باختبار، لكنه ليس محافظاً عموماً لكل أشكال R3 (ICM-STEP05-05).
4. **co-change:** لا `_merge_correction`/`_gate_for` في diff (مؤكد). غياب شرط آلي = فجوة إنفاذ خفيفة INFORMATIONAL (ICM-STEP05-06).
5. **event_ids / recorded_at=None:** continue قبل append => لا event_id/evidence_id/source_amendment_id/condition للحدث المسبب (ICM-STEP05-04). مقصود ومثبت AC1 وموثق قرارياً، غير موثق في الكود.
6. **missing property / لا تبعيات جديدة:** `CommencementResult.missing` لا تشمل الحالة الجديدة (ICM-STEP05-02) ولا مستهلكين حاليين. لا تغييرات API/storage/openapi/migrations/شبكة/تبعيات؛ grep يؤكد عدم وجود العضو الجديد خارج commencement.py/amendments.py/اختبار STEP05.

## 4) الحكم النهائي (هل يمنع إغلاق الشريحة؟)

**لا يوجد مانع إغلاق (no blocking finding).** لا CRITICAL ولا HIGH.

- سلامة الحالة الجديدة نفسها ضمن STEP05 كما صُممت: بناء أحادي، أسبقية CONFLICTING محفوظة، AC1–AC11 موجودة، والبوابة لا تُنتج القيمة الجديدة.
- الموجود هو LOW/MEDIUM/INFO: واحد MEDIUM حقيقي لكنه **Pre-existing residual معلن** (R1 instrument-unknown false certainty) وليس انحداراً أدخلته STEP05؛ وLOWs مستقبلية/توثيقية (fail-open foot-gun في selector إذا انكسر invariant البوابة مستقبلاً، و`missing` semantics، وفقدان تتبع recorded_at=None)؛ وINFOs للتباعد R3 والقاعدة العملية.

**شرط إغلاق عملي (غير حاجب):** إن أُغلق STEP05 كما هو، يجب أن يبقى R1/R3/R6 و"لا تضف العضو الجديد إلى gate/rank/_BAD_COMMENCEMENT" مُعلنات صراحة في سجل الإغلاق، لأن أي تنفيذ لاحق عليها بدون co-change tests سيحوّل ICM-STEP05-01/03 من ملاحظات كامنة إلى عيوب فعلية.