PROJECT: Temporal Legal Intelligence Engine (global-law / temporal-engine)
AGENT: Iceman Contributor (Security/Architecture Audit, STEP08-D9)
STATUS: DONE — read-only audit only; no source, test, fixture, or commit modified
NEED: لا شيء من المالك

# STEP08_ICEMAN_AUDIT.md

تدقيق أمني/معماري مستقل لشريحة STEP08 (النقل النقي D9: نقل إغلاق التصحيح `apply_corrections` + golden fixtures) فوق الحالة المسلمة كما هي في شجرة العمل. لم يُعد تشغيل التحقيق ولم تُعدل أي شيفرة/اختبار/fixture؛ التقرير فقط.

- المستودع: `/media/shehab/DATA/Temporal/global-law` (git worktree) على فرع `fix/task-003b-temporal-integrity` @ `3dbc3ebe9e42`، مع تغييرات STEP01–STEP07 غير مُلتزم بها كما هي (لم تُمس).
- الأساس القَبلي (CP0 snapshot): `/tmp/step08_cp0_tree` + بصمات `/tmp/step08_cp0_sha256.txt`, `/tmp/step08_cp0_symbol_hashes.txt`, `/tmp/step08_cp0_forbidden_sha256.txt`, `/tmp/step08_cp0_forbidden_git_hashes.txt` (موجودة ومقروءة).
- التحقق المباشر المُعاد تشغيله على الشجرة الحالية (وليس اعتماداً على ادعاء):
  - `PYTHONPATH=temporal-engine/src python3 -m unittest discover -s temporal-engine/tests` => `Ran 550 tests in 4.433s` / `OK` (من `global-law/`).

## 1) سجل النتائج المصنّف (Classified Findings)

لا توجد نتائج CRITICAL/HIGH/MEDIUM. السجل أدناه LOW/INFORMATIONAL فقط (لا شيء يحجب الإغلاق بذاته):

| ID | Severity | العنوان | الدليل | الأثر / التوصية |
|---|---|---|---|---|
| ICM-S08-001 | LOW | قاعدة co-change الخاصة بـ STEP03 أصبحت مرجعها النصي قديماً بعد النقل (الدين ICM-S03-005 ما زال قائماً) | `global-law/TASK_003B/STEP03_CLOSURE.md:42` تنص حرفياً على "any change to `_merge_correction` merge logic (amendments.py) must re-verify `_correction_gate_relevant` (temporal.py)..."؛ بعد STEP08 أصبح تعريف `_merge_correction` في `temporal-engine/src/temporal_engine/corrections.py:121` (ولم يبقَ في amendments إلا الاستيراد والاستخدام: `temporal-engine/src/temporal_engine/amendments.py:87,2232,2281`). محتوى `_merge_correction` لم يتغير (مطابقة AST SHA256 مع cp0، انظر §2) والبوابة `_correction_gate_relevant` في `temporal-engine/src/temporal_engine/temporal.py:712-775` لم تُلمس (diff Hunks للـ temporal = 5 Hunks كلها imports/__all__/REPLAY_EPOCH/إلحاق الدوال المنقولة فقط). لا يوجد تعليق/رابط صيانة متبادل في الكود بين `temporal.py` و`corrections.py`. | الشرط غير مفعّل الآن (لا تغيير منطق دمج). لكن من يتبع قاعدة STEP03 حرفياً سيبحث في amendments.py عن منطق الدمج ولن يجده. الدين المحجوز في STEP03 ("duplicated _merge_correction knowledge..." ICM-S03-005) ما زال قائماً كما كان (الحارس ما زال يحاكي مسارات الدمج محافظاً). توصية غير حاجبة: عند أول شريحة تمس منطق الدمج/التصحيح، حدّث مرجع القاعدة النصي (أو أضف تعليق co-change متبادل قصير عند `_merge_correction` في corrections.py وعند `_correction_gate_relevant` في temporal.py) ضمن نفس الشريحة؛ لا تعديل مطلوب داخل STEP08 نفسه. |
| ICM-S08-002 | INFORMATIONAL | رقم allowlist الفعلي 1666 (صحيح) يختلف عن تقدير القرار 1707 | القرار §3.5/§7.3 توقع 2157→2103→1707، لكن القيمة الفعلية = 1666. الدليل: `grep -n "res = commencement_of(" temporal-engine/src/temporal_engine/amendments.py` => `1666:        res = commencement_of(`، و`temporal-engine/tests/test_step06_caller_audit.py:31` يثبّت `1666`، والاختبار يمر. الفارق 41 سطراً = فرق حذف فعلي 491 سطر (2157-1666) مقابل تقدير 450؛ وهو مُفسَّر بسطور التعليقات المرافقة المنقولة (تعليقا `REPLAY_EPOCH` سطران + كتلة تعليق `_CORRECTION_FIELDS` 10 أسطر) وتطبيع الأسطر الفارغة أثناء الحذف (حجم الملف 3951→3460 = -491). القرار نفسه نصّ على "pin is always the grepped value... never write a pin that does not match the grep" (§3.5/§5 risk 6/§6.3). | لا خلل سلوكي؛ المنفذ اتبع القاعدة الصحيحة. الهشاشة (تغير أي سطر فوق الموقع يكسر الاختبار) مقصودة fail-loud بحسب تصميم test_step06_caller_audit نفسه (تعليق الاختبار: "recomputed with grep... after this slice's source edits and written in the same change; never copy it from the decision document"). |
| ICM-S08-003 | INFORMATIONAL | تغيّر `__module__`/repr/pickle للرموز المنقولة (معلن كـ residual) | تأكيد وقت التشغيل: `Conflict/Correction/CorrectionResolution/_merge_correction/apply_corrections/resolve_corrections/correct_operation` أصبح `__module__=temporal_engine.corrections`؛ دوال/رموز temporal المنقولة أصبحت `temporal_engine.temporal`. المحتوى مطابق بايتياً (انظر §2). لا يوجد استخدام pickle/`__module__` معتمد على هذه الرموز في src/tests (النتائج الوحيدة في الشجرة تشير لسياسة الأمان في `security.py`/`test_security_phase06.py` ومنع pickle بشكل عام). | متوقع ومذكور في القرار §3.6. لا أثر داخل المستودع. |
| ICM-S08-004 | INFORMATIONAL | `tests/fixtures/` يحتوي `__pycache__`/`.pyc` غير متعقّب (ضجيج بيئة، ليس مصدر STEP08) | `git status --short` لا يُظهره (غير متعقّب/متجاهل)، لكنه موجود فعلياً تحت `temporal-engine/tests/fixtures/__pycache__/` و`temporal-engine/tests/__pycache__` و`src/temporal_engine/__pycache__`. ليس ضمن ملفات STEP08 المصدرية المطلوبة بالمقرر. | لا أثر على السلوك/الاختبارات؛ ضجيج محلي. خارج نطاق STEP08 ولا يستوجب تعديل. |

## 2) فحص النقاء (نقل مطابق دلالياً)

### 2.1 تطابق أجسام الرموز الـ17 (AST segment SHA256)

مقارنة مباشرة بين `/tmp/step08_cp0_tree/src/temporal_engine/amendments.py` وبين المواضع الحالية (باستخراج AST spans فعلي):
- كل الرموز الـ17 متطابقة تماماً (`MATCH=True`) بنفس SHA256 للجسم:
  - `REPLAY_EPOCH` cp0:147-147 sha=e09df1ab0f329d7e == temporal:179-179
  - `effective_order_date` cp0:375-385 sha=5a5121a2fc395fe5 == temporal:1598-1608
  - `operation_sort_key` cp0:393-411 sha=87a6ea640ec97004 == temporal:1611-1629
  - `_operation_recorded_at` cp0:458-462 sha=fed525a469c1a006 == temporal:1632-1636
  - `_operation_dedup_key` cp0:736-749 sha=59e7ff20c9632b04 == temporal:1639-1652
  - `_op_evidence` cp0:1136-1142 sha=b4f3eeeeae462079 == temporal:1655-1661
  - `Conflict` cp0:229-241 sha=bf803957c4c28c03 == corrections:34-46
  - `Correction` cp0:244-259 sha=006612b2193bddcf == corrections:49-64
  - `CorrectionResolution` cp0:262-269 sha=3d223137d0c96e85 == corrections:67-74
  - `_CORRECTION_FIELDS` cp0:423-434 sha=b9bdc034bb88d397 == corrections:86-97
  - `_OPERATION_FIELD_NAMES` cp0:436-436 sha=0eea861a7f1f8b38 == corrections:100-100
  - `_field_str` cp0:440-447 sha=fcfd172a470cfabe == corrections:103-110
  - `_correction_sort_key` cp0:450-455 sha=8b61373926d884f9 == corrections:113-118
  - `_merge_correction` cp0:787-852 sha=67011eec05231f1e == corrections:121-186
  - `apply_corrections` cp0:855-1097 sha=5d6a841b0e507f36 == corrections:189-431
  - `resolve_corrections` cp0:1100-1101 sha=ee3b8b95dbf354e9 == corrections:434-435
  - `correct_operation` cp0:1104-1124 sha=dddad2d62f09466e == corrections:438-458
- `REPLAY_EPOCH` بتعليقَي `#:` السابقين: مطابق أيضاً (sha=a9c9ecf87d8521f7 cp0:145-147 == temporal:177-179).
- كتلة تعليق `_CORRECTION_FIELDS` السابقة للجسم (10 أسطر) محفوظة حرفياً في `corrections.py:76-85` (مطابقة للنص في cp0:413-422).
- لا يوجد `ensure_utc` داخل `corrections.py` ولا داخل المقطع المنقول في `temporal.py` (grep => NONE). لا إعادة ترتيب/تغيير أسماء داخل الأجسام.

### 2.2 بصمات cp0 المسجلة
- `/tmp/step08_cp0_symbol_hashes.txt` يطابق مرجع القرار لـ `_merge_correction` (`6969eb946a45...`) كما يحتوي سطر inspect `67011eec05231f1e8545e3cb538854814a67633ba9120e4d5cb4c9bcd622f6a6` الذي يطابق حسابي.
- manifest `/tmp/step08_cp0_sha256.txt` (45 ملف): 38 مطابق، 7 اختلافات — كلها الملفات السبعة المسموح لمسها في STEP08 فقط (`amendments.py`, `temporal.py`, `test_step07_ordering_engine.py`, `test_step07_ordering_api.py`, `test_final_closure_regressions.py`, `test_owner_decisions.py`, `test_step06_caller_audit.py`) ولا اختلاف غير متوقع ولا ملف مفقود.

## 3) DAG والحدود (لا استيراد عكسي / لا shim)

- `corrections.py` لا يستورد `amendments` بأي شكل (فحص AST: لا Import/ImportFrom amendments، لا `importlib.import_module/__import__` بحرفي amendments، لا `getattr(...,"amendments")`؛ المطابقات النصية الوحيدة هي docstring مصدر السطر 9 وتعليق docstring داخل `apply_corrections` يذكر اسم `replay_amendments` حرفياً — ليس استيراداً). هذا يحقق شرط القرار "AST-based, never text-based" لمراقبة الاتجاه.
- `temporal.py` لا يستورد `corrections` ولا `amendments` (فحص AST = لا نتائج). Hunks الـ5 كلها إضافات STEP08 المصرّح بها فقط؛ `_correction_gate_relevant` (712-755) لم يتغير.
- `amendments.py` يستورد من corrections داخلياً فقط: `from .corrections import Conflict, Correction, _merge_correction, apply_corrections` (بالضبط كما القرار §3.1) ويستخدمها داخلياً (استدعاءات `_merge_correction` عند 2232 و2281). لا re-export عام: `__all__` لا يحتوي أي رمز منقول (الـ9 المزالة مؤكدة)، ولا يوجد alias assignment ولا `__getattr__`.
- `corrections.py` يستورد من temporal فقط الرموز الثلاثة المقررة (A1): `_op_evidence, _operation_dedup_key, operation_sort_key`؛ و`__all__` = الستة العامة فقط (`Conflict, Correction, CorrectionResolution, apply_corrections, resolve_corrections, correct_operation`) و`_merge_correction` خاص خارج `__all__`.
- لا shim/duplicate تعريف: لا تعريف لأي رمز منقول متبقٍ في `amendments.py` (فحص AST). `resolve_corrections`/`correct_operation` غير مستوردين وغير معرّفين في amendments وغير موجودين في `__all__`.

## 4) اختبارا الهيكل (§3.4)

`tests/test_step08_module_boundaries.py` (اختباران، AST-based):
- `test_import_direction_is_acyclic`: يمشي `ast.walk` على الشجرة كاملة (يشمل أجسام الدوال => يلتقط الاستيراد المتأخر داخل الدوال) ويرفض ImportFrom/Import المتجه لـ amendments من corrections، ويرفض corrections/amendments من temporal، ويرفض `import *`، ويرفض `.amendments` attribute، ويرفض `getattr(..., "amendments")` الحرفي، ويرفض `importlib.import_module("__amendments__literal")`/`__import__` الحرفي. **حدود معلنة صراحة** في docstring (مطابقة للقرار): لا يرى الأسماء المحسوبة ديناميكياً، ولا exec/eval، ولا monkeypatching، ولا alias متغير للوحدة، ولا getattr باسم محسوب. هذا يغطي النطاق الذي أعلنه القرار حرفياً.
- `test_moved_symbols_are_not_orphaned`: يتحقق بعدم بقاء أي من الـ17 معرّفاً في amendments، وبعدم تعريف corrections لرموز temporal التي يجب أن تبقى (`is_known`, `MIN_TRANSACTION_TIME`, `ensure_system_time`, `known_date`, `unknown_date`, `not_applicable_date`, `normalize_text`)، ثم يجري orphan scan على defs/assignments مستوى الوحدة في amendments (مرجع `Name` Load خارج span التعريف نفسه، مع استثناء `__all__`). مجموعة اليتامى غير العامة يجب أن تساوي بالضبط `{"_NON_TEXT", "_CORRECT_EFFECTIVE_FROM"}`. التحقق اليدوي يؤكد أن الاسمين فعلاً بلا أي Load reference خارج تعريفهما (`_NON_TEXT` amendments:158، `_CORRECT_EFFECTIVE_FROM` amendments:336).
- هشاشة allowlist السطر 1666: مقصودة (fail-loud). الاختبار `test_step06_caller_audit.py` يربط (file,line,callee,reason) حرفياً ويوثق إعادة الحساب بـ grep بعد أي تعديل؛ أي إدراج أسطر فوق الموقع يفشل الاختبار حتى يُعاد تثبيته — وهذا هو هدفه كحارس تغيير.

## 5) الـgolden (§3.2/A3/A4/A5)

- المصدر الحقيقي هو `tests/fixtures/step08_replay_golden.json` فقط (26547 bytes، sha256 `5354c8c1283fcb4c5661330a325ce542b7cbdee9748e9f91a885876b82b1243d`). الاختبار `tests/test_step08_replay_golden.py` يقرأه read-only (`json.loads(FIXTURE.read_text(...))`) ولا يكتب/يعيد توليد.
- المولّد `tests/generate_step08_replay_golden.py` منفصل (اسمه لا يطابق `test*.py` فلا يُجمع) ولا يستورده أي اختبار (المطابقات الوحيدة ذكر نصي في docstring الاختبار/المولّد نفسه).
- الإسقاط (`step08_scenarios.project`) يغطي: `applications`، `conflicts`، `provisions`، `versions`، `uncertainty`، `renumbered`، `moved`، `order` (`ordered`,`spans`,`unorderable`,`relations`)، `detect_conflicts`، `commencement` (`target_id,status,missing_causes`)، `resolver` (`effective`,`corrections`,`invalid`,`conflicts`) — أي يغطي ناتج replay + ordering + detect_conflicts + commencement + apply_corrections. هذا يطابق §3.2/A3.
- فجوة التغطية المعلنة صادقة: `renumbered` و`moved` فارغان في جميع السيناريوهات الـ19 (مفحوص فعلياً). كما أن `unorderable` غير فارغ فقط في `year_precision`؛ وتوجد تغطية conflicts/invalid في 9 سيناريوهات، corrections في `correction_chain`، commencement في 4، relations في 14. الفجوة (لا RENUMBER/MOVE/MODIFY_SCOPE) معلنة في القرار §3.2.
- الحتمية: إعادة توليد المحتوى (دون كتابة للمستودع) تطابق fixture بايت-لـ-بايت؛ وتشغيل مولّد معزول تحت `PYTHONHASHSEED=0` و`PYTHONHASHSEED=12345` أعطى نفس sha256 (`5354c8c1...`) ونفس البايتات. ✅
- اسم/مكان مطابق: fixture تحت `tests/fixtures/` (بلا `__init__.py`، بلا `test*.py`)، والسيناريو/المولّد في `tests/` (A4).

## 6) البصمات والنطاق

- ملفات src غير STEP08 المطابقة بايتياً لـ cp0 (مفحوصة sha256 مقابل manifest/forbidden): `domain.py`, `query.py`, `commencement.py`, `api.py`, `storage.py`, `__init__.py`, `citations.py`, `connectors.py`, `evidence.py`, `golden.py`, `ingestion.py`, `security.py`, `source_registry.py` — كلها مطابقة. (لا يوجد ملف openapi منفصل في src manifest.)
- تغيّر src الفعلي فوق cp0 = `amendments.py`, `temporal.py`, وملف جديد `corrections.py` فقط (مطابق لـ `diff -rq`).
- تغيّر tests الفعلي فوق cp0 = 5 تعديلات قائمة + 4 ملفات اختبار/سيناريو/مولّد جديدة + `fixtures/step08_replay_golden.json` فقط.
- diffs الاختبارات الخمسة القائمة (سطراً بسطر): كلها استيرادات فقط + رقم allowlist:
  - `test_step07_ordering_engine.py`: نقل `effective_order_date` من import amendments إلى `from temporal_engine.temporal import effective_order_date` فقط.
  - `test_step07_ordering_api.py`: نقل `operation_sort_key` من import amendments إلى `from temporal_engine.temporal import operation_sort_key` فقط.
  - `test_final_closure_regressions.py`: نقل `Conflict, _merge_correction` إلى `from temporal_engine.corrections import ...` مع إبقاء `replay_amendments/resolve_conflict_as_authorized_reviewer` من amendments فقط.
  - `test_owner_decisions.py`: نقل `Conflict` إلى `from temporal_engine.corrections import Conflict` فقط.
  - `test_step06_caller_audit.py`: تغيير السطر `2157 -> 1666` فقط (يطابق grep الفعلي).
- لا تغيير في `test_task003b_temporal_integrity.py` فوق cp0 (sha256 مطابق). `domain.py`/`query.py` معدّلان في worktree نسبةً إلى HEAD لكنهما ضمن طبقة STEP01–07 ومطابقان لـ cp0 (أي ليسا من STEP08).

## 7) قاعدتا co-change / الحارس

- `_merge_correction`: المحتوى لم يتغير (مطابقة SHA256 cp0==الحالي؛ الشرط غير مفعّل). الموضع تغيّر إلى `corrections.py:121` والوظيفة خاصة (خارج `__all__`) لكنها ما زالت مستوردة/مستخدمة داخلياً من amendments (2232,2281) كما كان مقصوداً.
- `_correction_gate_relevant` (temporal.py:712-775، حارس STEP03) لم يُلمس ولم يتغير؛ وهو ما زال يحاكي مسارات الدمج/إعادة الاستهداف محافظاً (يفحص CORRECT_PREVIOUS_AMENDMENT + payload target_id/field/new_effective_date/operation_type...). لا توجد تبعية استيراد بين الحارس و`_merge_correction`.
- أثر النقل على رابط الصيانة: الفصل بين "الحارس" و"منطق الدمج" كان قائماً قبل STEP08 (temporal.py مقابل amendments.py) وهو قائم بعده (temporal.py مقابل corrections.py) — لم يُخلق فصل جديد. لكن مرجع قاعدة co-change في `TASK_003B/STEP03_CLOSURE.md:42` ما زال يسمي amendments.py صراحةً؛ وهذا المرجع النصي أصبح قديماً بعد النقل (الدين ICM-S03-005 نفسه ما زال مفتوحاً ولم تُزل الازدواجية). هذا LOW موثّق (ICM-S08-001) ولا يحجب إغلاق STEP08 لأن شرط التفعيل (تغيير منطق الدمج) غير حاصل.
- البوابة (gate) لم تُلمس.

## 8) حكم الإغلاق

**لا يوجد ما يحجب إغلاق شريحة STEP08-D9 تقنياً** ضمن نطاقها المعلن.

مبررات الحكم:
- النقل نقي دلالياً: أجسام الـ17 متطابقة بايتياً (AST SHA256) بما في ذلك تعليقات REPLAY_EPOCH وكتلة _CORRECTION_FIELDS؛ لا ensure_utc substitutions؛ لا إعادة ترتيب/تغيير أسماء؛ تغيّر `__module__` معلن وغير مستخدم داخل المستودع.
- DAG سليم: corrections لا يستورد amendments (AST)؛ temporal لا يستورد corrections/amendments؛ amendments يستورد من corrections داخلياً فقط دون re-export/alias/shim؛ `__all__` مطابق للقرار.
- اختبارا الهيكل يحققان اتجاه الاستيراد (بمدى الحرفية المعلن) وجرد اليتامى (baseline مضبوط).
- golden مصدر حقيقة فعلي (read-only test، مولّد منفصل غير مستورد، fixture غير مُعاد توليده، حتمي تحت PYTHONHASHSEED، إسقاط يغطي replay/order/conflicts/commencement/resolver؛ فجوة renumbered/moved فارغة ومعلنة).
- البصمات/النطاق نظيفان: 38/45 ملف manifest مطابقون؛ الاختلافات السبعة هي ملفات STEP08 المسموحة فقط؛ ملفات STEP01–STEP07 الحساسة (domain/query/commencement/api/storage/__init__/اختبارات أخرى) بايت-مطابقة لـ cp0.
- suite الحالية: `Ran 550 tests in 4.433s / OK`.

الملاحظة الوحيدة التي تستحق متابعة لاحقة (غير حاجبة): تحديث مرجع co-change النصي القديم في STEP03_CLOSURE.md عند أول شريحة تمس منطق الدمج/التصحيح (ICM-S08-001 / دين ICM-S03-005).
