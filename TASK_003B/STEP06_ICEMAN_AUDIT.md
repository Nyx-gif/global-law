PROJECT: Temporal Legal Intelligence Engine (global-law / temporal-engine)
AGENT: Iceman Contributor (Security/Architecture Audit, STEP06 R1/D7)
STATUS: تم — تدقيق أمني/معماري مستقل للشرائح STEP06 فقط (قراءة + تشغيل تحقق)؛ لا تعديل كود/اختبارات
NEED: لا شيء من المالك

# STEP06_ICEMAN_AUDIT.md

## 0) النطاق والمنهج (دليل)

- تدقيق قراءة فقط على شجرة العمل غير الملتزمة في `/media/shehab/DATA/Temporal/global-law` (الفرع `fix/task-003b-temporal-integrity` @ `3dbc3ebe9e4` + تغييرات STEP01–STEP05 غير ملتزمة). لم أعدّل أي ملف مصدر/اختبار، ولم أنشئ commit/push/PR.
- مرجع القرار/البحث/QA المقروءة: `TASK_003B/STEP06_DIRECTOR_DECISION.md` (§1-§8)، `TASK_003B/STEP06_R1_RESEARCH_REPORT.md` (§5/§9 خصوصاً)، `TASK_003B/STEP06_BEAM_QA_REPORT.md`، `TASK_003B/STEP05_CLOSURE.md`.
- فصل الطبقات (STEP06 مقابل STEP01–05) مبني على diff الفعلي من HEAD:
  - `amendments.py` إجمالي delta = 203+/136- مقابل HEAD (يشمل STEP01–STEP05 + STEP06). دلائل STEP06 الوحيدة داخل `src/` هي `missing_causes`/`known_picked`/رموز الأسباب الأربعة وكلها في `amendments.py` فقط (`grep` أدناه).
  - `domain.py` (+10) و`query.py` (+36/-) و`temporal.py` (+160/-) و`test_task003b_temporal_integrity.py` (+399، tracked-modified) هي طبقة STEP01–STEP05 (لا أي علامة STEP06).
  - `commencement.py` ملف غير متعقَّب (??) بلا علامات STEP06 (فقط سطرا `KNOWN_WITH_UNKNOWN_COMMENCEMENT` = تعريف enum + جملة docstring للبوابة كما في STEP05).
- تأكيد غياب علامات STEP06 خارج `amendments.py` (أعدته بنفسي):
  - `grep -rn "missing_causes" temporal-engine/src/temporal_engine --include='*.py'` → 18 إصابة، كلها `temporal-engine/src/temporal_engine/amendments.py` (تعريف الحقل 281، set 1222، 7 إضافات سبب، تجميع 1343، 7 kwargs، مفتاح dedup 2977).
  - `grep -rn "known_picked" ...` → 4 إصابات داخل `amendments.py` فقط (1296/1300/1302/1306).
  - `grep -rn "INSTRUMENT_UNKNOWN|MISSING_AMENDMENT|EVENT_UNKNOWN|OPERATION_UNKNOWN" ...` → داخل `amendments.py` فقط (تعليق الحقل + 7 مواضع `.add`).
  - `grep -n "commencement_of" temporal-engine/src/temporal_engine/query.py` → لا شيء.

## 1) إعادة تشغيل الأساس والبصمات (نفّذتها بنفسي)

- الحزمة الكاملة: `PYTHONPATH=temporal-engine/src python3 -m unittest discover -s temporal-engine/tests` → `Ran 516 tests in 1.603s` / `OK`.
- خطوة STEP06 فقط: `PYTHONPATH=temporal-engine/src:temporal-engine/tests python3 -m unittest -v test_step06_instrument_unknown test_step06_symmetry test_step06_property test_step06_caller_audit` → `Ran 20 tests in 0.278s` / `OK` (الأسماء العشرون كلها ok).
- `python3 -m compileall -q temporal-engine/src` → exit 0. `git diff --check` → exit 0.
- بصمات ما بعد الشريحة (مطابقة لقيم Beam حرفياً):
  - `git hash-object` للملفات المحمية: `commencement.py=4d55190f…`, `query.py=a0f1e695…`, `temporal.py=922eb539…`, `domain.py=3c43aaee…`, `api.py=2201d55b…`, `storage.py=935e5d36…`, `openapi.json=a21bbd95…`.
  - `_merge_correction` sha256 (`inspect.getsource`) = `67011eec05231f1e8545e3cb538854814a67633ba9120e4d5cb4c9bcd622f6a6` (يطابق Beam).
  - digest اختبارات tracked (`git ls-files ... | git hash-object | sha256sum`) = `aba578e2942c7eb978cbaec7c20986e26e43509baf8936d8badfa01ca36a96aa`.
- حدّ الإثبات (صريح): لم يُسجَّل في المستودع snapshot هاشات "قبل STEP06" (نفس ملاحظة Beam). ما يمكن إثباته مباشرة: (أ) الهاشات بعد الشريحة تطابق تقرير QA، (ب) لا علامة STEP06 في الملفات المحمية، (ج) digest الاختبارات المتعقَّبة لم يتغير. أما `commencement.py` فهو غير متعقَّب أساساً فلا يمكن إثبات "قبل/بعد" عبر git object؛ الدليل هنا محتوى فقط (لا missing_causes/لا حلقة instrument جديدة، وفقط سطري KNOWN_WITH_UNKNOWNCommencement الموروثَين من STEP05).

## 2) فحص النقاط المطلوبة

### 2.1 سلامة حلقة instrument (`sym_uo`) — `amendments.py:1291-1312`

الدليل (الكود الفعلي):
- `known_picked = False` (1296) ثم `for d in (inst.commencement_date, inst.effective_date)` (1297).
- فرع KNOWN: يضيف التاريخ ويضبط `known_picked=True` فقط عندما `not known_picked` (1300-1302)؛ التكرار الثاني لـKNOWN لا يُلحق تاريخاً ولا يغيّر علماً. ✅ "أول معروف يفوز" و"لا تاريخ ثانٍ يُلحق".
- فرع UNKNOWN (`elif kind == CommencementStatus.UNKNOWN_COMMENCEMENT`): يضبط `missing_flag=True` + `missing_causes.add("INSTRUMENT_UNKNOWN")` دون شرط على `known_picked` (1303-1305). ✅ UNKNOWN الثاني بعد معروف يُسجَّل كـmissing (يغلق known,unknown).
- فرع NPA/CONFLICTING/CONDITIONAL اللاحق: مشروط بـ`elif not known_picked` (1306-1312). ✅ بعد اختيار معروف تُتجاهل هذه الأصناف المتأخرة.

حالة الحافة التي طلبها السؤال `(unknown, conflicting)` (لم يُختر معروف بعد): تحققتُ بمسبار مستقل (تنفيذ فعلي):
- `(unknown,conflicting) => CONFLICTING / None / ('INSTRUMENT_UNKNOWN',) / reason='conflicting commencement information'`
- `(conflicting,unknown) => CONFLICTING / None / ('INSTRUMENT_UNKNOWN',)`
- `(unknown,npa) => NOT_APPLICABLE / ('INSTRUMENT_UNKNOWN',)` ؛ `(npa,unknown)` متماثلة.
- `(unknown,conditional) => CONDITIONAL / ('INSTRUMENT_UNKNOWN',)` ؛ `(conditional,unknown)` متماثلة.
- `(known,conflicting) => KNOWN_COMMENCED / 2023-01-01 / ()` ؛ `(conflicting,known) => CONFLICTING / None / ()` (سلوك ما قبل STEP06 محفوظ: conflicting_flag يُضبط عند المرور على الحقل المتعارض، ثم known يُلتقط لاحقاً لكن فرع الحسم conflicting يأتي قبل known_dates ويكسب).
- `(unknown,known)` و`(known,unknown)` كلاهما => `KNOWN_WITH_UNKNOWN_COMMENCEMENT / 2023-01-01 / ('INSTRUMENT_UNKNOWN',)`.

الاستنتاج: لا توجد أعلام "زائفة" تغيّر الحالة مقارنة بما قبل STEP06؛ العلم الذي يُضبط في (unknown,conflicting) هو `conflicting_flag` نفسه الذي كان يُضبط قديماً، أما الجديد فهو تسجيل سبب `INSTRUMENT_UNKNOWN` (حقيقي ومقصود بـRES-5: "الحقل يصف حالة المصدر لا سبب الحسم"). الحالة النهائية بقيت CONFLICTING كما قبل.

### 2.2 invariant الأسباب + dedup + أثر الحقل الجديد — `amendments.py:1222,1343,1345-1462,2977`

- كل موضع يضبط `missing_flag=True` يضيف سبباً في السطر التالي مباشرة (الأحداث 1233-1234/1247-1248/1260-1261، العمليات 1271-1272/1284-1285، instrument 1304-1305، amendment 1330-1331). لا موضع آخر يضبط `missing_flag=True`، ولا موضع يضيف سبباً دون ضبط `missing_flag`. ✅ invariant عملياً: `missing_flag` ⇔ `causes != ()`.
- فرع "لا معلومات" (1450-1462): لا أي علم/سبب يُضبط قبل الوصول إليه (لا أحداث/عمليات/instrument/amendment صالحة)، فيُرجع `MISSING_COMMENCEMENT` مع `missing_causes=()` وreason `"no commencement information found; missing commencement is not 'in force'"`. ✅ الحالة الفارغة الوحيدة مقصودة.
- الفروع السبعة كلها تمرر `missing_causes=causes`: conflicting 1359، mixed 1386، known/not-yet 1403، NPA 1417، conditional 1432، missing 1447، no-info 1461. `causes = tuple(sorted(missing_causes))` محسوبة مرة واحدة قبل فحص التعارض (1343). ✅ sorted+dedup مضمونان (set → sorted tuple).
- مفتاح إزالة التكرار في replay يشمل `c.missing_causes` كآخر عنصر (2977): `sorted({(..., c.reason, c.missing_causes): c ...}.values(), key=lambda c: c.target_id)`. ✅ نتيجتان تختلفان بالأسباب فقط لن تندمجا.
- `CommencementResult` dataclass(frozen=True) (256-291) والحقل الجديد آخر حقل وبقيمة افتراضية `()`؛ كل مواقع البناء السبعة داخل `amendments.py` وحدها (`grep CommencementResult(` في src = هذه المواضع فقط). لا `asdict/astuple` على `CommencementResult` في src (`storage.py` يستخدم asdict عام على dataclasses — سلوك إضافي سليم لكنه يوسّع السطح المُسلسَل إن سُلسلت نتيجة يوماً؛ لا كسر، مجرد سطح جديد متوافق مع RES-5).
- تساوي dataclass صار يشمل `missing_causes` (تغيير دلالي مقصود/مُعلَن): لا كسر اختبارات قائمة (516 OK، digest tracked ثابت)، ولا مستهلك بناء خارجي.

### 2.3 تدقيق المستدعين (`test_step06_caller_audit.py` + إعادة فحص)

- تغطية المستودع الفعلية: `ALLOWED` يحوي إدخالاً واحداً فقط `("amendments.py", 1863, "commencement_of", "replay wiring...")` (الاختبار 34-41). `grep -rn "commencement_of(" src/temporal_engine` يعطي سطرين فقط: التعريف `amendments.py:1184` والاستدعاء `amendments.py:1863`. ✅ مطابق.
- الماسح (`_scan/_audit`, 46-149): يمشي `src/temporal_engine/**/*.py` بشكل تكراري عبر `repo_sources()` (`root.rglob("*.py")`) ويُعيد المسارات نسبية لجذر الحزمة. يكتشف Name/alias المستورد من amendments (`module.endswith("amendments")`، يغطي المطلق أيضاً) وAttribute (`func.attr == CANONICAL`) وliteral `getattr(Name-in-module_aliases, "commencement_of")`. يفشل على: استدعاء غير مُدرج، إدخال stale (عدم تطابق سطر)، duplicate، reason فارغ، و`import *` من وحدة amendments (hard error). هذا كله مثبت باختبارات (6 اختبارات سلبية/حدود + اختبار المستودع).
- الحدود المعلنة مثبتة فعلاً: assignment alias / variable getattr / wrapper indirection = non-detection مقصود (`test_star_import_is_a_hard_error_and_limits_are_pinned`). ✅ الحدود تطابق التنفيذ.

**ICM-STEP06-01 (LOW, audit blind spot خارج الحدود المعلنة):** شكلان لـliteral-getattr لا يلتقطهما الماسح رغم أن سلسلة `"commencement_of"` حرفية فيهما (تحققتُ بمسبار على منطق `_scan` نفسه):
- `from temporal_engine import amendments` ثم `getattr(amendments, "commencement_of")("p1")` → لا يُكتشف. السبب: فرع بناء `module_aliases` لـ`from temporal_engine import amendments` لا يضيف الاسم إلا عندما يكون هناك `asname` (`test_step06_caller_audit.py:61-64`)، بينما فرع Attribute سيلتقط `amendments.commencement_of(...)` لكنه لن يغطي شكل getattr هذا.
- `getattr(temporal_engine.amendments, "commencement_of")("p1")` حيث الكائن Attribute وليس Name → لا يُكتشف لأن فرع literal-getattr يشترط `args[0]` من نوع `Name` (99-110).
الأثر الحالي صفر (لا يوجد أي من الشكلين في الشجرة؛ اختبار المستودع أخضر). القرار نصّ على "literal `getattr(am, \"commencement_of\")`" مغطّى لكنه لم يذكر هذين الشكلين؛ هما فجوة تنفيذية أضيق من "variable getattr" المعلن.

- هشاشة السطر 1863: مقصودة ومعلنة صراحة في القرار (§3.5 "The fragility is accepted deliberately...") والاختبار يفرض رسالة stale تحتوي "line moved" و"same commit" (`test_stale_allowlist_entry_fails`). ✅ fail-loud مقصود، لكنه عبء صيانة حقيقي على أي تعديل لاحق فوق السطر 1863 في `amendments.py`.

### 2.4 اختبار الخاصية (9072) والاستقلالية / BEFORE_RECORD

- المولد (`test_step06_property.py`): `itertools.product` على 9×6×6×7×2×2 مع `count += 1` وتثبيت `self.assertEqual(count, 9072)` (229-271)؛ يُشغَّل كـsubTests داخل test واحد (وليس مختصراً). ✅ 9072 كاملة ومثبّتة بعدّاد.
- الاستقلالية: `_unknown_present` (182-210) مكتوب يدوياً كـpredicate على حقول الدخل (يفحص `knowledge == DateKnowledge.UNKNOWN` في كلا حقلي instrument صراحةً، ويتعامل مع `recorded_at is None`/الفلترة بـ`known_at`/`unknown_date`/op `None|UNKNOWN`) ولا يستورد أو يستدعي `_legal_date_kind` أو أي مصنّف إنتاج. هذا هو النوع الصحيح من الاستقلالية لهذه الخاصية (يصوغ "ماذا يعني مجهول" من spec القرار لا من التنفيذ)، ولذلك كان سيلتقط ثغرة instrument-unknown. ✅ مستقل دلالياً.
- BEFORE_RECORD مستبعد ومُعلَن في docstring الاختبار (20-24) و§3.4/RES-3 من القرار. أكدتُ الخطر الكامن بمسبار فعلي: `LegalDate(value=None, precision=UNKNOWN, knowledge=BEFORE_RECORD)` → `legal_date_kind` يعيده `KNOWN_COMMENCED`، ثم `commencement_of` على instrument يحمل هذا التاريخ يرفع `AssertionError` من `assert chosen.value is not None` (`amendments.py:1366`). هذا عيب كامن ما قبل STEP06 (ليس انحدار STEP06) لكنه حقيقي؛ المولد لا يولّده لذلك الخاصية لا تغطيه.

### 2.5 البصمات / النطاق / منع gate-logic

- لا أي تغيير منطقي للبوابة: `commencement.py` يحتوي فقط تعريف enum + `legal_date_kind` + `commencement_gate`؛ الإشارتان الوحيدتان لـ`KNOWN_WITH_UNKNOWN_COMMENCEMENT` هما العضو (42) وجملة docstring (85). لا `missing_causes`/لا instrument-loop. (hash يطابق Beam).
- لا تعديل على اختبار tracked قائم: `git diff --name-only -- temporal-engine/tests` = `test_task003b_temporal_integrity.py` فقط، وdiffe لا يحتوي علامات STEP06 (`grep` فارغ)؛ digest الـtracked ثابت (`aba578e2…`).
- `query.py` لا يذكر `commencement_of`. `domain.py/query.py/temporal.py` تغييرات STEP01–STEP05 فقط (recorded_at/known_at/gate wiring/correction gate). `api.py/storage.py/openapi.json` هاشاتهم تطابق Beam ولم تُلمس.

### 2.6 قاعدة co-change (gate ↔ commencement_of)

- لا يوجد أي تعليق/وسم co-change متبادل في `amendments.py` أو `commencement.py` (`grep co-change|re-verify` = فارغ). القاعدة موجودة في وثائق STEP04/STEP05/STEP06 فقط.
- التحقق المتبادل المزعوم في §6.3 هو "الحزمة الكاملة (بما فيها AC10) + خاصية"؛ لكن خاصية/تناظر STEP06 تختبران `commencement_of` فقط ولا تمسان البوابة، وAC10 يثبت فقط "البوابة لا تُصدر KNOWN_WITH_UNKNOWN" — لا يثبت تزامن دلالات instrument-unknown بين الجانبين (والبوابة أصلاً لا تفحص حقول instrument، RES-2/ICM-STEP05-03).
- **ICM-STEP06-02 (INFORMATIONAL, فجوة توثيق/عملية):** قاعدة co-change موثقة قرارياً فقط دون رابط كودي متبادل في الملفين؛ الاعتماد الحالي على "الانضباط + الحزمة" لا على ربط fail-loud كودي. (هذا يطابق ما طلبه السؤال تصنيفه كفجوة توثيق إن غاب.)

## 3) سجل المصنف

| ID | الشدة | الملف:سطر | الدليل / السيناريو | الأثر |
|---|---|---|---|---|
| ICM-STEP06-01 | LOW | `temporal-engine/tests/test_step06_caller_audit.py:61-64,99-110` | `_scan` لا يكتشف literal getattr عندما يكون الكائن اسم module مستورداً بلا asname (`from temporal_engine import amendments; getattr(amendments, "commencement_of")(...)`) أو عندما يكون الكائن Attribute (`getattr(temporal_engine.amendments, "commencement_of")(...)`)؛ كلاهما يحمل السلسلة الحرفية `"commencement_of"` لكنه يسقط من مسار literal-getattr (المسار يطلب Name في `module_aliases`). Attribute المباشر ما زال يُكتشف. | فجوة تدقيق أضيق من الحدود المعلنة (ليست variable-getattr). أثر صفري الآن؛ قد تسمح لمستدعي إنتاجي جديد بالمرور بصمت لو استُخدم هذان الشكلان تحديداً. |
| ICM-STEP06-02 | INFORMATIONAL | `amendments.py` (def 1184) / `commencement.py` (gate 91+) | لا تعليق co-change متبادل؛ القاعدة في وثائق STEP04-06 فقط. خاصية/تناظر STEP06 لا تمس البوابة، وAC10 يغطي انبعاث الحالة فقط لا تزامن دلالات instrument. | فجوة توثيق/عملية (لا كسر سلوكي مقاس). |
| ICM-STEP06-03 | INFORMATIONAL (pre-existing, not STEP06) | `amendments.py:1364-1366`, `_legal_date_kind` ↔ `commencement.py:46-59` | `LegalDate(knowledge=BEFORE_RECORD, value=None)` يُصنَّف KNOWN_COMMENCED ثم `assert chosen.value is not None` يسقط (مُعاد إنتاجه). مستبعد من مولد الخاصية ومصرّح به (RES-3/§9). | خطر كامن خارج نطاق R1؛ لا انحدار STEP06. |

لا يوجد HIGH/CRITICAL مفتوح ضمن نطاق STEP06.

## 4) الحكم النهائي (هل يمنع إغلاق الشريحة؟)

**لا شيء يمنع إغلاق STEP06.**

- شروط القرار §7 متحققة بالأدلة المعاد تشغيلها: 516 OK (baseline 496→516)، 20/20 STEP06 خضراء (بما فيها خاصية 9072 بعدّاد مثبت)، compileall/diff-check نظيفان، grep يُظهر استدعاءَي `commencement_of` فقط (def + call 1863)، `query.py` بلا ذكر، هاشات الملفات المحمية و`_merge_correction` وdigest tracked تطابق QA، ولا علامة STEP06 في src خارج `amendments.py`.
- إصلاح R1 كما طُلِب: حلقة `sym_uo` (amendments.py:1291-1312) تسجل unknown في أي من حقلي instrument وتلتقط تاريخاً معروفاً واحداً فقط دون توسيع NPA/CONFLICTING/CONDITIONAL بعد التقاط المعروف؛ (known,unknown)/(unknown,known) يُنتجان `KNOWN_WITH_UNKNOWN_COMMENCEMENT` مع سبب `INSTRUMENT_UNKNOWN`، و(no-info) تبقى `MISSING` بأسباب فارغة. invariant الأسباب/الإزالة/السطح الجديد متماسك.
- الملاحظتان المفتوحتان ضمن النطاق (ICM-STEP06-01 تدقيق أضيق من الادعاء الحرفي للـliteral-getattr في شكلين نادرين؛ ICM-STEP06-02 توثيق co-change غير مُرمَّز) هما LOW/INFORMATIONAL ولا تكسران شرط القبول ولا السلامة الحالية.

**قيود متبقية (محمولة، ليست من STEP06):** RES-1..RES-8 كما في القرار، تحذير STEP05/ICM-STEP05-01 (عدم إدخال KNOWN_WITH_UNKNOWN_COMMENCEMENT في gate/_BAD_COMMENCEMENT دون تدقيق fail-closed لكلا المستهلكين)، وR1/R3/R6 المعلنة سابقاً تبقى كما هي باستثناء R1 الذي أُغلق ضمن هذا النطاق؛ BEFORE_RECORD assert الكامن (ICM-STEP06-03/RES-3) ما زال قائماً.
