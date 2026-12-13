PROJECT: Temporal Legal Intelligence Engine (global-law / temporal-engine)
AGENT: Iceman Contributor (Security / Architecture Audit, STEP10-D11)
STATUS: DONE — تدقيق قراءة فقط (لا تعديل كود/اختبارات/ترحيلات/commits)
NEED: لا شيء من المالك. لا حظر إغلاق شريحة STEP10-D11 على أساس هذا التدقيق (ملاحظتان INFORMATIONAL؛ لا CRITICAL/HIGH/MEDIUM).

## 0) نطاق التدقيق والأدلة المُعاد تشغيلها

- مرجع القرار: `TASK_003B/STEP10_DIRECTOR_DECISION.md` (§1–§7، Q1–Q6، C1–C7 كما ورثها STEP10).
- مرجع البحث: `TASK_003B/STEP10_WIRING_RESEARCH_REPORT.md` (قُرئ للسياق؛ لم أُعد تشغيل محاكاة `/tmp` الأصلية للبحث، لكنني شغّلت مسابير `/tmp`/shell مستقلة للأدلة أدناه).
- الـdiff الفعلي المقروء: `git diff` (مخزون 2318 سطر) + `git diff --unified` لكل من `storage.py`/`temporal.py`/`query.py`/`amendments.py`/`domain.py`/الترحيلين/اختبارات `test_task003b_temporal_integrity.py` و`test_final_closure_regressions.py` و`test_owner_decisions.py`؛ وقراءة كاملة/مقطعية للملفات الحالية (`storage.py` 1–120، `temporal.py` 640–820/980–1065/1285–1325، `query.py` 1–120/200–245، `amendments.py` 1–60/1435–1495/1640–1695، `commencement.py` 1–180، `corrections.py` موقع `_merge_correction`).
- طبقة STEP10 المميّزة (ضمن شجرة عمل متسخة فوق STEP01–09): `storage.py` يضيف `commencement_events_for` (مساعد وحيد)؛ `temporal.py` يضيف `_require_commencement_sources` فقط؛ `query.py` يمدّد الأسطر 24/91/93 في مكانها ويضيف كتلة storage في `_from_selection` أسفل line 99 مع import محلي؛ `amendments.py` يضيف import المساعد + حارسي `temporal` + بارامتر `storage` + سطري docstring + حارسي الدخول + جلب مفتوح مرة واحدة `commem_events = list(commencement_events_for(storage)) ...`؛ `tests/test_step10_wiring.py` ملف جديد (11 اختبار)؛ pin الـcaller-audit في `tests/test_step06_caller_audit.py` (ملف untracked من STEP06) مضبوط على 1668 ومطابق لـgrep. بقية التغييرات الظاهرة في `git diff --name-only` تعود لطبقات STEP01–09 التراكمية (انظر §6).
- لم أعدّل أي ملف في المستودع عدا هذا التقرير.

### تشغيل الأساس (أُعيد بنفس هذا التدقيق)

| الأمر | النتيجة |
|---|---|
| `cd global-law/temporal-engine && PYTHONPATH=src python3 -m pytest -q` | `582 passed, 9236 subtests passed in 3.03s` (يطابق المتوقع) |
| `cd global-law && python3 -m unittest discover -s tests -q` | `Ran 638 tests in 164.506s` — `OK (skipped=159, expected failures=2)` |
| `cd global-law/temporal-engine && PYTHONPATH=src python3 -m pytest -q tests/test_task003b_temporal_integrity.py -k a12` | `7 passed, 76 deselected` |
| `cd global-law/temporal-engine && PYTHONPATH=src python3 -m pytest -q tests/test_step10_wiring.py` | `11 passed` |

## 1) صفر منطق دلالي (Instinct 2 / Q1,Q3)

**الحكم:** PASS — لا منطق دلالي جديد في المساعد/التوصيل؛ الفلترة الدلالية بقيت في البوابة.

- **[PASS] المساعد جملتان بلا فلترة/ترتيب معنى.** `storage.py:68-87` (`commencement_events_for`): جسم الدالة = docstring + إسناد `events = storage.list_commencement_events(target_id=target_id, known_at=known_at)` + `return events.known + events.undated`. فحص AST (من `inspect.getsource`): `stmts=['Assign','Return']`, `calls=['list_commencement_events']`, الأسماء المحظورة المستخدمة خارج البارامترات (`condition/commencement_knowledge/unknown_date/precision/recorded_at/legal_date_kind/commencement_gate/ensure_utc`) = `[]`.
- **[PASS] جلب المحرك بقطع SQL على target/recorded فقط.** `query.py:219-235`: يحسب `known_at` مرة واحدة (`ensure_system_time` عند وجود `transaction_time`) ثم يستدعي المساعد بـ`(self.storage, provision_id, known_at)`. تتبع SQL فعلي (set_trace_callback) على استعلام واحد أظهر بالضبط SELECTين على `commencement_events`: المعروف `WHERE recorded_at IS NOT NULL AND target_id = 'p1' AND recorded_at <= '2024-02-01T00:00:00+00:00' ORDER BY recorded_at, event_id` والـundated `WHERE recorded_at IS NULL AND target_id = 'p1' ORDER BY event_id`. لا شرط دلالي.
- **[PASS] جلب replay مفتوح مرة واحدة بدون فلترة إضافية.** `amendments.py:1665-1666`: `commem_events = list(commencement_events_for(storage)) if storage is not None else list(commencements)` (بدون target/known_at). تتبع SQL فعلي على replay أعطى SELECTين فقط (مفتوحان: لا target ولا cutoff): `... WHERE recorded_at IS NOT NULL ORDER BY recorded_at, event_id` و`... WHERE recorded_at IS NULL ORDER BY event_id`. نفس القائمة تُمرَّر إلى `commencement_of` (`amendments.py:1668-1681`) و`detect_conflicts` (`amendments.py:1690-1697`) و`operation_partial_order` لاحقاً — بلا جلب مكرر.
- **[PASS] لا تغيير ترتيب/اختيار قبل البوابة خارج الاستبدال المقصود.** وضع storage في المحرك يستبدل `self.commencements` بنتيجة المساعد المقيّدة بالهدف/القطع (مقصود)؛ وضع الذاكرة يبقي `self.commencements`. replay يستبدل `list(commencements)` بجلب المساعد المفتوح عند وجود storage. selector (`version_at`, `temporal.py:1042-1310`) لم يتغيّر ولم يأخذ storage.
- **[PASS] لا اعتماد ترتيبي خفي على known+undated.** المساعد يدمج `known ثم undated` (ترتيب حتمي من التخزين)؛ البوابة (`commencement.py:84-170`) لا تُقصّر: تجمع `known_dates` وتأخذ `max(...)` وتجمع `bad_status` بترتيب رتبة (unknown < conditional < conflicting) ثم تُرجع bad dominating أو max known date. `commencement_of` (`amendments.py:1022-1027`) يُعيد فرز الأحداث بـ`event_id` بنفسه. مسبار حدودي (/tmp، synthetic): تبديل ترتيب knownين مختلفي التاريخ أبقى gate = KNOWN_COMMENCED(max) وanalysis كما هو؛ known+undated وundated+known أعطيا نفس النتيجة (gate UNKNOWN_COMMENCEMENT بلا تاريخ، analysis KNOWN_WITH_UNKNOWN_COMMENCEMENT)؛ known+conditional/known+conflicting حافظا على bad-status dominance بغض النظر عن الترتيب؛ كل تباديل (known, undated, known@T2) أعطت نتيجة واحدة فقط. لا ترتيب خفي.

## 2) الحارسان وسلوك الحالات الحدّية

**الحكم:** PASS مع ملاحظة INFORMATIONAL حول كائن storage كاذب غير Storage.

- **[PASS] الحارس يرفض الجمع برسالة تسمي المصدرين في البابين.** `temporal.py:695-709` (`_require_commencement_sources`): يرفع `ValueError("storage and commencements are two commencement authorities; pass exactly one. Got storage={type(storage).__name__!r} and {len(commencements)} explicit commencement event(s).")` عندما `storage is not None and commencements`. الاستدعاءان: constructor `query.py:93` وreplay entry `amendments.py:1477`. الاختباران 1 و2 يثبتان الرسالة تحتوي `storage` و`commencements`.
- **[PASS] `None` يبقى مرفوضاً برسالة `_require_commencements` القديمة والترتيب صحيح.** constructor: `_require_commencements(commencements); _require_commencement_sources(storage, commencements); ...` (`query.py:93`). replay: `_require_commencements(commencements)` ثم `_require_commencement_sources(storage, commencements)` (`amendments.py:1476-1477`) قبل أي عمل. نتيجة ذلك: `commencements=None` ترفع رسالة الحارس القديم (`None` / `commencements=()`) كما يثبت test 4 (engine + replay). ملاحظة سياقية: replay لم يكن يستدعي `_require_commencements` قبل STEP10 وكان سيفشل لاحقاً بـ`TypeError` على `list(None)`؛ الاستدعاء الجديد تحسين تحقق مقصود ومنصوص عليه في القرار Q2.
- **[PASS] `()` + storage مقبول (authority واحدة).** الحارس يستخدم truthiness لـ`commencements` (`and commencements`)، لذا `()`/`[]` لا تُعد مصدرًا ثانيًا. test 3 يثبت `storage + commencements=()` مقبولاً.
- **[PASS] `storage=None` لا يغيّر أي مسار قائم.** البارامتر افتراضي `None` في `query.py:91` و`amendments.py:1456`؛ المحرك يخزن `self.storage` ويأخذ فرع الذاكرة عندما `self.storage is not None` (`query.py:221-224`)؛ replay يأخذ فرع الذاكرة عندما `storage is None` (`amendments.py:1666`). المسارات القديمة بلا storage تبقى كما هي.
- **[INFORMATIONAL — IC-S10-01] كائن falsy غير-Storage (ليس `None`) يمرّ من الحارس ثم يفشل Lazy برسالة AttributeError واضحة (ليست صامتة ولا NoneType غامضة).** لأن الحارس يفحص `storage is not None` (وليس truthiness)، كائن مثل `FalsyStorage()` حيث `__bool__` ترجع `False`، أو `False`، أو `""` يُخزَّن عند غياب commencements غير فارغة (construction ينجح) ثم عند الاستخدام يأخذ فرع storage (`self.storage is not None` صحيح) ويفشل عند استدعاء `commencement_events_for` بـ`AttributeError: '<type>' object has no attribute 'list_commencement_events'` (مُثبت بمسبار engine/replay/compare). هذا فشل fail-loud وليس نتيجة قانونية خاطئة، لكنه رسالة عامة وتأخير الفشل إلى وقت الاستعلام/الـreplay (وليس construction). عندما يُمرَّر نفس الكائن falsy مع `commencements` غير فارغة، الحارس يمسكه برسالة domain النظيفة (مُثبت). هذا أثر جانبي مقبول لتصميم `object | None` المتعمّد (Q1.3) ولا يبرر تغيير نوع/سطح الآن.

## 3) انضباط الأسطر والـpin

**الحكم:** PASS.

- **[PASS] `query.py:99` ثابت فعلاً.** `query.py:99` = `        selection = provision_at(self.versions, provision_id, _coerce_date(legal_date), transaction_time)` (مقروءة من الملف). A12-6 تتوقع `query.py:99` + `provision_at`؛ A12-7 تتوقع الشجرة خضراء.
- **[PASS] A12-6/A12-7 خضراء؛ لا تعديل STEP10 عليهما.** تشغيل `-k a12` => `7 passed, 76 deselected`. محتوى A12-6/7 في الملف ما زال يثبت pin 99/provision_at (`test_task003b_temporal_integrity.py:1186-1201`). ملف `test_task003b_temporal_integrity.py` نفسه يظهر في diff التراكمي من HEAD لأنه جزء من طبقات STEP01–09 (إضافات A12 موجودة كـ`+` في ذلك diff)، لكن STEP10 لم يلمس A12-6/7.
- **[PASS] تمديدات الأسطر 24/91/93 فقط فوق line 99.** `query.py:24` (import ممتد يضيف `commencement_uncertainty/ensure_system_time/_require_commencements/_require_commencement_sources` و`CommencementEvent`)؛ `query.py:91` (توقيع constructor ممتد بـ`commencements` + `*, storage: object | None = None`)؛ `query.py:93` (حراس + تخزين الممتلكات في سطر واحد). لا أسطر جديدة فوق 99. تغيير `_from_selection` يبدأ عند 219 أسفل الـpin كما قرر Q4.
- **[PASS] الاستيراد المحلي داخل `_from_selection` وليس على مستوى الوحدة.** `grep` على مستوى `query.py`: لا `^from .storage`؛ الاستيراد الوحيد `from .storage import commencement_events_for` عند `query.py:222` داخل فرع `if self.storage is not None:`.
- **[PASS] pin الـcaller-audit = grep الفعلي وملف التدقيق سليم.** `grep -n "res = commencement_of(" temporal-engine/src/temporal_engine/amendments.py` => `1668:        res = commencement_of(`. `tests/test_step06_caller_audit.py:31` يثبّت `("amendments.py", 1668, "commencement_of", ...)` (الفرق الوحيد المطلوب عن baseline STEP06 هو الرقم 1659→1668 كما في القرار). الملف untracked (موروث من STEP06) ومحتواه هو بنية audit STEP06 نفسها.
- **[PASS] `commencement.py` و`_merge_correction` (corrections.py) بلا مساس دلالي.** `git diff --name-only` لا يذكر `commencement.py` ولا `corrections.py`؛ كلاهما `??` (untracked من طبقات سابقة) وبصمة `commencement.py` تطابق المحمي (`6b85db1e...`). `_merge_correction` ما زال في `corrections.py:121` ولم يُلمس.

## 4) undated والبوابة، ووزن الاختبارات

**الحكم:** PASS — لا إسقاط صامت مثبت ينتج EXACT كاذب؛ الزوج (a)/(b) + التخزين يُثبت الوزن.

- **[PASS] لا مسار إسقاط صامت ينتج "commenced" كاذب في المحرك.** جلب storage في المحرك مشروط بـ`version is not None and uncertainty == UncertaintyStatus.EXACT` (`query.py:219`). المسارات غير-EXACT سابقاً (missing baseline/source/evidence، legacy operation precedes ⇒ PARTIALLY_RECONSTRUCTED، إلخ) تتخطى الجلب/البوابة: هذا لا يُسقط undated إلى نتيجة صحيحة زيفاً؛ بل يُبقي عدم-اليقين السابق (أكثر عمومية). السبب الأدق UNRESOLVED_AMENDMENT لا يُسطَّح عندما يكون هناك سبب عدم-يقين سابق — سلوك آمن ومقصود (Q3).
- **[PASS] replay بلا أحداث/بلا storage لا يُسقط undated.** مسار storage: المساعد يعيد known+undated (قد تكون فارغة) مرة واحدة؛ البوابة/commencement_of يطبقان معنى "لا أحداث" كالمعتاد. مسار الذاكرة: `list(commencements)` كما قبل. لا تحويل يزيل undated bucket.
- **[PASS] الزوج (a)/(b) يثبت الوزن الدلالي.** `test_b_known_only_is_commenced`: known-only ⇒ engine/selector EXACT + analysis KNOWN_COMMENCED + replay APPLIED. `test_a_known_plus_undated_is_mixed`: known+undated ⇒ engine/selector UNRESOLVED_AMENDMENT + analysis KNOWN_WITH_UNKNOWN_COMMENCEMENT + replay UNRESOLVED.
- **[PASS] مسار storage الحقيقي مُثبت end-to-end.** `test_a_via_storage_matches_memory`: `commencement_events_for(storage)` يعيد الحدثين (known+undated) وبنفس محتوى الذاكرة؛ نتائج engine/selector/analysis تطابق الذاكرة وتعطي UNRESOLVED؛ و`TemporalQueryEngine(..., storage=storage).retrieve_provision_as_of(...)` يعيد UNRESOLVED_AMENDMENT.
- **[INFORMATIONAL — IC-S10-02] mutant اختباري يدوي (self-constructed subset) وليس إطار mutation.** `test_mutant_known_only_fails_the_a_assertions` يأخذ `storage.list_commencement_events().known` (يسقط undated بنفسه) ثم يؤكد أنه يعطي EXACT/KNOWN_COMMENCED. هذا يُظهر أن إسقاط undated يقلب الحكم (وزن حقيقي)، لكنه لا يطفر كود الإنتاج ولا يعيد تشغيل مسار storage-mode عبر helper؛ الدليل الإيجابي الأقوى هو test 10. لا أثر على صحة الشريحة.
- **[PASS] `compare()` يرث storage.** الكود: `compare_versions_at_dates` (`query.py:110-140`) يستدعي `retrieve_provision_as_of` مرتين بدون بارامتر storage؛ التخزين محفوظ في `self.storage` (`query.py:93`) ويُستهلك في `_from_selection`. مسبار: compare على engine مُزوّد storage نفّذ 4 SELECTs commencement (زوجان = استعلامان)؛ compare على storage سيئ أعطى `AttributeError` من مسار storage.

## 5) حدود عقد التخزين

**الحكم:** PASS.

- **[PASS] عمر storage مملوك للـcaller والفشل بعد الإغلاق fail-loud.** مسبار: إغلاق `SQLiteStorage` ثم استدعاء `retrieve_provision_as_of` على engine يحمل نفس storage ⇒ `sqlite3.ProgrammingError: Cannot operate on a closed database.` (واضح).
- **[PASS] لا N+1 جديد في وضع المحرك.** استعلام engine واحد ⇒ 2 SELECTs commencement فقط (known+undated) وكلاهما مقيّد بـ`target_id` و`recorded_at <= cutoff`. `compare_versions_at_dates` ⇒ 4 SELECTs (استدعاءا retrieve). لا حلقة جلب داخل `_from_selection`.
- **[PASS] replay يجلب مرة واحدة مفتوحاً.** replay بـstorage ⇒ 2 SELECTs فقط، بدون target/بدون cutoff. تم التحقق بالعدّ.
- **[PASS] `known_at` naive في وضع المحرك يفشل قبل SQL.** `query.py:220` يستدعي `ensure_system_time(transaction_time)` قبل فرع storage؛ مسبار بـ`transaction_time=datetime(2024,1,1)` naive أعطى `NaiveDatetimeError transaction_time must be timezone-aware: ...` مع `selects before naive error: 0`.

## 6) النطاق والبصمات

**الحكم:** PASS مع توضيح نطاق شجرة العمل.

- **[PASS] البصمات الست المحمية بايت-مطابقة للقيم المطلوبة.** `sha256sum` الحالي:
  - `commencement.py` = `6b85db1e...` ✅
  - `domain.py` = `3256b6e2...` ✅
  - `001_initial.sql` = `1b999ed1...` ✅
  - `001_initial.rollback.sql` = `869c446e...` ✅
  - `test_step08_replay_golden.py` = `79eb7578...` ✅
  - `fixtures/step08_replay_golden.json` = `5354c8c1...` ✅
- **[PASS/سياق] `git diff --name-only` (tracked) = 10 ملفات، كلها تحت `temporal-engine/` (src/migrations/tests)؛ لا ملف خارج `temporal-engine/`.** القائمة: `migrations/001_initial.rollback.sql`, `migrations/001_initial.sql`, `src/temporal_engine/amendments.py`, `src/temporal_engine/domain.py`, `src/temporal_engine/query.py`, `src/temporal_engine/storage.py`, `src/temporal_engine/temporal.py`, `tests/test_final_closure_regressions.py`, `tests/test_owner_decisions.py`, `tests/test_task003b_temporal_integrity.py`. هذه قائمة تراكمية STEP01–09+STEP10 فوق HEAD متسخ (وليست STEP10 فقط)؛ ملفات STEP10 المضافة/المُثبتة هي `test_step10_wiring.py` (untracked) وpin `test_step06_caller_audit.py` (untracked). لم تُمسّ `commencement.py` ولا `corrections.py` ولا golden test/fixture ولا ملفات خارج `temporal-engine/`.
- **[PASS] لا تبعيات/شبكة/أسرار جديدة.** لا ملفات تبعية في diff؛ الاستيرادات المضافة داخل الحزمة فقط (`.storage.commencement_events_for`, أسماء حراس من `.temporal`).
- **[PASS] بذر الاختبار بلا raw INSERT على جداول append-only.** `tests/test_step10_wiring.py`: raw INSERT فقط لصفوف الوالدين (`jurisdictions/sources/evidence/amendment_instruments/legal_instruments/legal_provisions`, الأسطر 35–57) وهو الاستثناء الموثق STEP09؛ جداول append-only (`provision_versions`, `amendment_operations`, `commencement_events`) تُزرع عبر `storage.append_provision_version/append_amendment_operation/append_commencement_event` (الأسطر 83–86).
- **[INFO] أثر عمل شجرة غير مرتبط بالرصد.** يوجد ملف untracked `global-law/final` (31 بايت) في worktree؛ لم ألمسه ولم أعتمده.

## 7) سجل المصنّف

| ID | الشدة | الملف:سطر | الوصف | الأثر |
|---|---|---|---|---|
| IC-S10-01 | INFORMATIONAL | `temporal.py:701-709`, `query.py:93,221-223`, `amendments.py:1477,1666` | كائن storage falsy غير-`None` وغير-Storage يُقبل بناءً (إذا `commencements` فارغة) لأنه يمر `is not None`، ثم يفشل Lazy بـ`AttributeError` عند أول استخدام (engine/replay/compare). fail-loud/لا نتيجة خاطئة، لكن الرسالة عامة وليست domain-specific. | لا حظر؛ tradeoff مقصود لـ`object \| None` (Q1.3). تحسين اختياري لاحق: تحقق `hasattr(storage, "list_commencement_events")` أو رسالة أوضح عند أول استعمال. |
| IC-S10-02 | INFORMATIONAL | `tests/test_step10_wiring.py:398-418` | اختبار mutant يبني subset يدوياً (`.known`) ويؤكد السلوك السيئ؛ يثبت وزن undated لكنه ليس code-mutation آلي ولا يمر عبر مسار storage-mode للهلبَر. | لا حظر؛ test 10 هو الدليل الإيجابي end-to-end. |

لا توجد نتائج CRITICAL / HIGH / MEDIUM.

## 8) الحكم النهائي

**لا يوجد ما يمنع إغلاق شريحة STEP10-D11.**

الأدلة الداعمة: الأساس المُعاد تشغيله أخضر (582 pytest + 9236 subtests؛ 638 unittest OK؛ A12 7/7؛ STEP10 wiring 11/11)، المساعد بلا منطق دلالي (AST + SQL trace)، الحارسان في البابين بالترتيب الصحيح مع رسالة واضحة، line-99/pin/A12 بلا انزلاق، جلب engine مقطوع SQL على target/recorded فقط وجلب replay مفتوح مرة واحدة بدون N+1، undated لا يُسقط في مسار ينتج EXACT كاذب، والبصمات الست المحمية مطابقة بايتاً. الملاحظتان INFORMATIONAL فقط ولا تبرران إعادة فتح الشريحة.