PROJECT: Temporal Legal Intelligence Engine (global-law / temporal-engine)
AGENT: Iceman Contributor (Security / Architecture Audit, STEP09-D10)
STATUS: DONE — تدقيق قراءة فقط (لا تعديل كود/اختبارات/ترحيلات/commits)
NEED: لا شيء من المالك. لا حظر إغلاق شريحة STEP09 على أساس هذا التدقيق (مع ملاحظات INFORMATIONAL أدناه).

## 0) نطاق التدقيق والأدلة المُعاد تشغيلها

- مرجع القرار: `TASK_003B/STEP09_DIRECTOR_DECISION.md` (§1–§8، C1–C7، §3.1–§3.6، §5، §6.1–§6.6، §7).
- مرجع البحث: `TASK_003B/STEP09_STORAGE_RESEARCH_REPORT.md` (قُرئ للسياق؛ لم أُعد قياس الـsimulation).
- الـdiff الفعلي المقروء: `git diff` على `temporal-engine/src/temporal_engine/{domain,amendments,storage,temporal,query,commencement}.py` + `temporal-engine/migrations/001_initial.{sql,rollback.sql}` + اختبارات STEP09/التعديلات المرتبطة (2318 سطر diff محفوظ/مقروء على دفعات).
- طبقة STEP09 المميّزة عن STEP01–08 (العمل غير المُلتزم): STEP09 يضيف فعلياً `storage.py` (مسار append/list/init + نوع النتيجة + helpers)، `domain.py` (`timedelta` + `legal_date_span`)، `amendments.py` (تفويض `_legal_date_span` + import فقط)، `001_initial.sql` (5 أعمدة + فهرسين)، `001_initial.rollback.sql` (سطرَي DROP INDEX)، `tests/test_step06_caller_audit.py` (pin فقط)، والملفات الجديدة `tests/test_step09_commencement_storage.py`, `tests/test_step09_legal_date_span.py`, `tests/fixtures/step09_legacy_schema_001.sql`. تغييرات `query.py/temporal.py/test_final_closure_regressions.py/test_owner_decisions.py/test_task003b_temporal_integrity.py/corrections.py` موجودة في الـdiff لكنها تحمل بصمة STEP01–08 (انظر §5).
- لم أعدّل أي ملف في المستودع عدا هذا التقرير.

### تشغيل الأساس (أُعيد بنفس هذا التدقيق)

| الأمر | النتيجة |
|---|---|
| `cd global-law/temporal-engine && PYTHONPATH=src python3 -m pytest -q` | `571 passed, 9236 subtests passed in 2.17s` (مطابق للتوقع) |
| `cd global-law && python3 -m unittest discover -s tests -p 'test_*.py'` | `Ran 638 tests in 160.050s` — `OK (skipped=159, expected failures=2)` |

ملاحظة صدق: لم أستطع إعادة تشغيل "قبل STEP09" (550) لأن شجرة العمل متسخة مسبقاً (STEP01–08 غير مُلتزمة)؛ الرقم المُعاد تشغيله هو الحالة الحالية = 571.

## 1) سلامة SQL والهجرة

**الحكم المحوري:** لا حقن SQL مُثبت في مسار STEP09؛ الاستعلامات parameterized والـALTER/INDEX حرفية.

- **[PASS] Parameterization فعلي في list/append.** `storage.py:487-552`: `append_commencement_event` يبني INSERT ثابتاً بـ13 `?` ويمرر القيم كـtuple (لا f-string/concat لقيم). `list_commencement_events` يبني WHERE من fragments ثابتة فقط (`"recorded_at IS NOT NULL"`, `"recorded_at IS NULL"`, `"target_id = ?"`, `"recorded_at <= ?"`) ويجمعها بـ`" AND ".join(...)` ثم يمرر القيم في `known_params/undated_params` (`storage.py:522-552`). لا قيمة مستخدم مُسلسلة في SQL.
- **[PASS] الفحص الثابت.** `tests/test_security_phase06.py:237-252` (`test_sql_is_parameterized`) يمشي كل `ast.Call` لـ`.execute` داخل `src/temporal_engine/*.py` ويرفض أي `ast.JoinedStr` (f-string). يغطي `storage.py` لأنه ضمن `SRC.glob("*.py")` (`test_security_phase06.py:193-199`). نجح ضمن الـ571.
- **[PASS/إيجابي] حقن target_id/known_at/event_id (سيناريو Runtime).** تشغيل Python synthetic داخل `temporal-engine` (بدون تعديل ملفات): target_ids خبيثة `"t1' OR '1'='1"`, `"t1; DROP TABLE commencement_events;--"`, `"t1\" OR 1=1 --"`, `"t1\\x00"`, `"t1' UNION SELECT * FROM commencement_events--"`, `"'; ATTACH DATABASE '/tmp/pwn.db' AS pwn;--"` أعادت كلها `known=0 undated=0` بدون استثناء/تجاوز. إدراج `event_id="e2' OR '1'='1"` خُزن كقيمة حرفية (لا كسر/لا توسيع نتيجة). جدول `commencement_events` بقي سليماً (count=2 بعد المحاولات).
- **[PASS] known_at naive يُرفض قبل أي SQL.** `storage.py:520` يحسب `cutoff = _iso_dt(known_at)` أولاً؛ `_iso_dt` (`storage.py:641-643`) يستدعي `ensure_utc(value)` الذي يرفع `ValueError("datetime must be timezone-aware")` للـnaive (`domain.py:223-226`). التحقق Runtime: `list_commencement_events(known_at=datetime(2024,1,1))` ⇒ `ValueError datetime must be timezone-aware`. لا يوجد execute قبل هذا السطر.
- **[PASS] recorded_at naive مرفوض على طبقتين.** Domain: `CommencementEvent.__post_init__` يطبّع/يرفض عبر `ensure_utc` (`domain.py:651-659`) — Runtime: بناء حدث naive ⇒ `ValueError CommencementEvent.recorded_at must be a timezone-aware datetime`. Storage: `_iso_dt` يطبّع أيضاً. كلاهما قبل SQL.
- **[PASS] ALTER/CREATE INDEX حرفية وداخل معاملة.** `storage.py:325-353`: يقرأ `PRAGMA table_info(commencement_events)` (read) ثم يفتح `with self.connection:` (معاملة واحدة) وينفذ 5 ALTERs حرفية + 2 `CREATE INDEX IF NOT EXISTS` حرفية. لا f-string ولا concat.
- **[PASS] الهجرة idempotent وفتح ثانٍ آمن.** `test_old_database_migrates_idempotently_and_keeps_rows` (`test_step09_commencement_storage.py:454-548`) يبني DB من fixture قديم `tests/fixtures/step09_legacy_schema_001.sql` (الـfixture بلا الأعمدة/الفهارس الجديدة؛ مثبت بالفحص `NotIn("idx_commencement_events", legacy_sql)`)، يفتح بـ`SQLiteStorage`، يتحقق من الأعمدة/الفهارس/عدم تغيّر الصفوف القديمة، ثم يعيد الفتح ويؤكد تطابق الأعمدة/الفهارس وعدد الصفوف. نجح.
- **[PASS] FK مرفوض عند غياب evidence.** `test_foreign_key_rejects_missing_evidence` يثبت `sqlite3.IntegrityError` وعدم إدراج صف (`count==0`).
- **[LOW/INFORMATIONAL — IC-S9-01] الحارس الثابت أضيق من العبارة المطلقة.** الحارس يرفض `ast.JoinedStr` فقط؛ لا يرفض concat. كود STEP09 يبني SQL بالـconcat لكن من ثوابت فقط (`storage.py:540-552`) — آمن حالياً ومؤكد بالقراءة + الاختبار Runtime. الخطر نظري/مستقبلي: تعديل لاحق قد يُسلسل قيمة مستخدم ويمرّ من هذا الحارس. (لا أثر حالي على الإغلاق.)

## 2) دلالة الفلترة (اختبار الشكل)

**الحكم:** SQL يفلتر `target_id` و`recorded_at` فقط؛ لا شرط دلالي في WHERE. ترتيب/undated/future-rows موثقة في الكود ومتوافقة.

- **[PASS] WHERE مقصور على target/recorded.** `storage.py:522-552`: فرع `known` = `recorded_at IS NOT NULL` (+ `target_id = ?` اختياري + `recorded_at <= ?` اختياري). فرع `undated` = `recorded_at IS NULL` (+ `target_id = ?` اختياري) بدون cutoff. لا `condition/knowledge/unknown_date/precision_kind/commencement_lower/upper/commencement_date_json` في WHERE.
- **[PASS] دليل SQL ملتقط قراءةً/تشغيلاً.** `test_no_semantic_filtering_in_sql` (`test_step09_commencement_storage.py:358-397`) يلتقط SQL الفعلي عبر `set_trace_callback` من `list_commencement_events` نفسه (4 أشكال: بلا فلتر، target، known_at، target+known_at)، يؤكد وجود `recorded_at` في كل SELECT، وينفي الكلمات المحظورة (`condition`, `commencement_knowledge`, `unknown_date`, `precision_kind`, `commencement_lower`, `commencement_upper`, `commencement_date_json`, `knowledge`)، ويؤكد `target_id` حيث طُلب. نجح.
- **[PASS] صفوف مستقبلية (>T) غير مرئية في أي bucket — موثقة في docstring الكود.** `storage.py:510-519` (docstring `list_commencement_events`): "With `known_at`, `known` is limited to `recorded_at <= known_at` (inclusive); rows recorded after the cutoff are in neither bucket." هذا في الكود لا القرار فقط. اختبار `test_cutoff_inclusive_and_excludes_later` يثبت `after` غير موجود في `known ∪ undated` (`test_step09_commencement_storage.py:325-337`).
- **[PASS] undated مرئية دائماً تحت cutoff.** `test_undated_always_visible_under_cutoff` (`test_step09_commencement_storage.py:339-349`): مع `known_at=T0` وحدث مستقبل + حدثين undated، النتيجة `known == ()` و`undated == [u-a,u-b]` (مرتبة). لا اختفاء صامت.
- **[PASS] ترتيب حتمي مستقر.** `known` يُرتب بـ`ORDER BY recorded_at, event_id` (`storage.py:540-545`) و`undated` بـ`ORDER BY event_id` (`storage.py:546-552`). `test_no_cutoff_known_order_and_undated_order` و`test_deterministic_order_with_microseconds` يثبتان الترتيب (بما فيه tie على نفس microsecond ⇒ event_id). إعادة الفتح في test 18 تعيد نفس القراءة.
- **[PASS] تطبيع cutoff offset إلى UTC.** `test_cutoff_offset_is_normalized_to_utc` يثبت أن `+02:00` المكافئ لـUTC يُعامل مساواة، وقبلها بدقيقة لا يطابق. هذا يتسق مع `_iso_dt`→`ensure_utc().isoformat()`.

## 3) ملكية المدى (Range Ownership)

**الحكم:** تنفيذ واحد فقط في domain؛ الغلاف في amendments تفويض صرف بلا منطق مدى متبقٍ؛ year-9999 يفشل قبل أي كتابة.

- **[PASS] مصدر الحقيقة الوحيد `domain.legal_date_span`.** `domain.py:280-307`: الدالة الوحيدة التي تحسب half-open `[lower,upper)` (DAY/MONTH/YEAR) وترجع `(None,None)` لغير KNOWN / بلا value / precision UNKNOWN. تستورد `timedelta` في domain (`domain.py:10`) ولا تستورد من temporal (لا دورة).
- **[PASS] غلاف amendments مفوّض حرفياً بلا نسخ منطق.** `amendments.py:530-537`:
  - `lower, upper = legal_date_span(d)`
  - إن `lower is None` ⇒ `return (None, None, _ordering_cause(d))`
  - وإلا ⇒ `return (lower, upper, None)`
  لا حساب حدود/شهور/سنوات متبقٍ. الاستيراد من domain موجود (`amendments.py:70-80` يضم `legal_date_span`).
- **[PASS] اختبار Golden + wiring + year-9999 (C4).** `tests/test_step09_legal_date_span.py` يثبت جدول الحدود (DAY/MONTH/YEAR/UNKNOWN/NOT_APPLICABLE/BEFORE_RECORD/CONDITIONAL±value/CONFLICTING±value) على `legal_date_span` مباشرةً ويثبت أن wrapper يطابقه ويعيد cause الصحيح. كما يثبت DAY `9999-12-31` ⇒ `OverflowError` وMONTH/YEAR 9999 ⇒ `ValueError` على كل من helper وwrapper (لا catch/clamp). نجح.
- **[PASS] year-9999 لا يترك صفاً جزئياً.** `storage.py:487-489` يحسب `lower, upper = legal_date_span(event.commencement_date)` **قبل** `with self.connection:` (سطر 490) وقبل أي `execute`. أي OverflowError/ValueError يخرج قبل فتح المعاملة/الكتابة. (استدلال مباشر من ترتيب الكود + C4.)
- **[PASS] BEFORE_RECORD/CONDITIONAL/CONFLICTING ⇒ مدى NULL مع JSON دقيق.** الدالة تُرجع `(None,None)` لأن المعرفة ليست KNOWN (domain.py:294-300). لكن JSON يُكتب كاملاً عبر `_legal_date_json` (`storage.py:115-125`, يُستخدم في append سطر 515) ويحتفظ بـ`value/precision/knowledge/uncertainty/original_text`. `precision_kind` يُخزن دائماً `event.commencement_date.precision.value` (`storage.py:514`) حتى لو المدى NULL — مثبت بـ`test_conditional_with_value_has_precision_but_no_range` و`test_non_known_dates_have_no_range`.

## 4) الـRound-Trip والتراثي

**الحكم:** round-trip الجديد سليم على مصفوفة 144 وشكل JSON خام؛ fallback التراثي يطابق الخسارة المُعلنة دون فقدان أوسع مُثبت.

- **[PASS] 144 مصفوفة round-trip دلالي كامل.** `test_full_roundtrip_matrix` (`test_step09_commencement_storage.py:129-202`): 12 شكل LegalDate × 3 recorded_at (None / UTC / +02:00) × 2 condition × 2 unknown_date = 144. يُخزن ثم يُقرأ ثم يُقارن `by_id[event.event_id] == event` (مساواة dataclass كاملة) لكل عنصر؛ كما يتحقق توزيع known/undated (96/48) والعضوية.
- **[PASS] JSON الخام يحفظ التعبير الكامل.** `test_raw_json_keeps_the_complete_expression` يثبت dict JSON محفوظ حرفياً بالمفاتيح الخمسة (`value/precision/knowledge/uncertainty/original_text`) لقيمة MONTH+uncertainty+original_text.
- **[PASS] precision/original_text/uncertainty تبقى.** `test_precision_and_original_text_survive` يؤكد بقاء MONTH وoriginal_text وuncertainty والقيمة.
- **[PASS] fallback التراثي كما أُعلن.** `storage.py:128-157` (`_commencement_date_from_row`): يقرأ JSON إن وُجد؛ وإلا يعيد بناء من anchor+knowledge فقط. يفقد `uncertainty/original_text/precision` للصف القديم (لا أعمدة لها في fixture القديم) — هذا مُعلن. يسقط anchor الشارد لـUNKNOWN/BEFORE_RECORD/NOT_APPLICABLE مع حفظ المعرفة (`return LegalDate(value=None, precision=DatePrecision.UNKNOWN, knowledge=knowledge)`). KNOWN بلا anchor ⇒ `LegalDate.unknown()` (مُعلن). CONDITIONAL/CONFLICTING مع anchor ⇒ يعيد anchor + DAY + knowledge (يحفظ المعرفة، يقيّد precision إلى DAY بسبب غيابها). لا إعادة بناء من range columns.
- **[PASS] صف legacy UNKNOWN بلا anchor لا ينهار.** test 18 يزرع `legacy-unknown` (`commencement_date NULL, knowledge UNKNOWN, condition 'cond-x', unknown_date=1`) ويقرأه كـ`LegalDate.unknown()` مع بقاء condition/unknown_date.
- **[PASS] صفوف قديمة تبقى undated بعد الهجرة.** test 18: بعد الفتح على SQLiteStorage، `result.known == ()` وكل الصفوف الثلاثة في `undated`؛ أعمدة STEP09 الجديدة NULL حرفياً للصف القديم (assert على tuple القيم الجديدة = None).
- **[INFORMATIONAL — IC-S9-02] "حرفياً" في سؤال التدقيق أقوى من إثبات المصفوفة وحده.** المصفوفة تثبت مساواة dataclass كاملة (وهي عقد القرار). الحرفية byte-for-byte لكل حقل JSON/SQL غير مثبتة كـstring equality لكل صف، لكن test 3 يثبت بنية JSON الخام؛ لا فجوة دلالية مُثبتة.

## 5) الحدود وعدم وجود مسار دلالي ثانٍ

**الحكم:** لا مسار دلالي ثانٍ داخل STEP09؛ الملفات الثلاثة "غير الملموسة" مطابقة للـhashes المُعلنة؛ `query.py:99` والـpin متسقان. حركة `_merge_correction` سابقة على STEP09 (STEP08) لكنها تعني أن عبارة "بلا مساس" حرفياً غير دقيقة موقعياً.

- **[PASS] hashes للملفات الثلاثة تطابق المعلن.** SHA-256 الحالي (شجرة العمل):
  - `query.py` = `df419a8184b0b59f29dd2e126fb593fa880a57d1758e072a802aa940eed69431` (يطابق المعلن)
  - `temporal.py` = `0593145dab401f02115c66d9090aeef095ba09cad8bd9b5644d903018e1c2b89` (يطابق)
  - `commencement.py` = `6b85db1eebc3d4296db20d06d163399f4b9d7601f7ee68698d183941bf813370` (يطابق)
  ملاحظة صدق: `query.py` و`temporal.py` يظهران في `git diff --stat` لأن شجرة العمل تحمل STEP01–08 غير مُلتزم؛ لكن محتواهما النهائي يطابق hash القرار، أي STEP09 لم يلمسهما. `commencement.py` غير ظاهر في diff أصلًا.
- **[PASS] `query.py:99` ثابت.** `query.py:99` = `self.evidence = dict(evidence or {})` (مؤكد بالقراءة المباشرة).
- **[PASS] pin متسق.** `grep -n "res = commencement_of(" temporal-engine/src/temporal_engine/amendments.py` ⇒ `1659:        res = commencement_of(`. `tests/test_step06_caller_audit.py:31` يثبّت `1659`. متسق (القرار ذكر anchor 1661 لكن نصّه نفسه اشترط "observed value wins"؛ القيمة المطبقة هي 1659).
- **[PASS] لا مسار دلالي ثانٍ في storage.** `storage.py` لا يحسب شبكة/ترتيب/نفاذ/commencement semantics؛ يحسب فقط إسقاط مدى ميكانيكي عبر `legal_date_span` المشتركة من domain (`storage.py:488`) ويخزن/يقرأ. ترتيب القائمة ORDER BY ثابت (recorded_at,event_id / event_id) وليس ترتيباً قانونياً.
- **[PASS] البوابة (gate) بلا مساس.** `commencement.py` hash مطابق وغير معدّل.
- **[INFORMATIONAL — IC-S9-03] `_merge_correction` "بلا مساس" موقعياً غير دقيقة.** `temporal_engine/corrections.py` ملف جديد غير متعقب (`??`) ورأسه يصرّح: "moved verbatim in STEP08 from `temporal_engine.amendments`" ويعرّف `_merge_correction` (`corrections.py:121`). `amendments.py` يستورده (`amendments.py:85-90`) ولم يعد يعرّفه. هذا نقل STEP08 (داخل طبقة STEP01–08 غير المُلتزمة)، وليس تغيير STEP09، والاختبارات (571) تمر. لكنه يجعل عبارة "بلا مساس" حرفياً مضللة لو أُخذت كموقع لا كدلالة.

## 6) بقايا القرار / hygiene (condition، cutoff mismatch، schema_migrations، __pycache__)

- **condition مُتجاهَل في البوابة (residue دلالي، ليس STEP09):** `commencement.py` لا يقرأ `event.condition` (يقرأ target_id/recorded_at/unknown_date/commencement_date فقط؛ `commencement.py:116-141`). التخزين يحفظه ويرجعه، والـlist لا يفلتر به — لكن "تجاهل البوابة" غير موثّق في docstring كود STEP09 الجديد ولا مُسمّى صراحةً في قرار STEP09 كـresidue؛ هو حقيقة قائمة مسبقاً. (لا blocking.)
- **cutoff/المستقبل:** سلوك "rows recorded after cutoff in neither bucket" موثّق بوضوح في docstring `list_commencement_events` (`storage.py:514-519`) وفي القرار (§5/§3.3). لا mismatch داخل STEP09 نفسه؛ المصطلح "cutoff mismatch" غير مذكور نصاً في القرار.
- **schema_migrations بلا سجل:** موثّق في القرار §3.5 ("`schema_migrations` is untouched... declared, not fixed in this slice")، وغير مذكور في كود initialize() (متسق مع سابقة `amendment_operations.recorded_at`). إذن: القرار فقط، ليس docstring كود.
- **__pycache__ noise:** ملفات `tests/__pycache__/test_step09_*` موجودة محلياً لكن غير متعقبة؛ `.gitignore` يتجاهل `__pycache__/`؛ `git ls-files '*.pyc'` فارغ؛ اختبار `test_no_tracked_bytecode` ناجح. لا أثر تتبعي.

## 7) سجّل النتائج (مصنّف)

| ID | الشدة | الملف:سطر | الدليل / السيناريو | الحكم |
|---|---|---|---|---|
| IC-S9-01 | LOW / INFORMATIONAL | `storage.py:540-552`, `tests/test_security_phase06.py:237-252` | الحارس الثابت يرفض f-string فقط (`ast.JoinedStr`) على `.execute`؛ بناء WHERE في list يستخدم concat لثوابت + params مربوطة. حقن target_id/known_at/event_id لم ينجح Runtime، لكن الحارس لا يغطي concat مستقبلياً. | لا blocking؛ تقوية الحارس (حظر concat غير الثابت) تحسين لاحق اختياري. |
| IC-S9-02 | INFORMATIONAL | `tests/test_step09_commencement_storage.py:129-202`, `:225-247` | مصفوفة 144 تثبت مساواة dataclass كاملة؛ test 3 يثبت JSON خام. عبارة "حرفياً" تحتاج قراءة دقيقة (دلالي = نعم، byte-string لكل حقل = مثبت جزئياً عبر test 3). | لا blocking. |
| IC-S9-03 | INFORMATIONAL | `corrections.py:1-9,121`, `amendments.py:85-90`, hash `commencement.py` | `_merge_correction` نُقل إلى `corrections.py` في STEP08 (غير مُلتزم)؛ البوابة بلا مساس فعلاً. عبارة القرار "بلا مساس" دقيقة للبوابة وغير دقيقة موقعياً لـ`_merge_correction`. | لا blocking؛ دقة صياغة فقط. |
| IC-S9-04 | INFORMATIONAL | `tests/test_step09_commencement_storage.py:399-456` | test 15 يثبت "لا bare scan" لكلا الـSELECTs ويثبت اسم الفهرس المتوقع لـSQL الـknown (`IS NOT NULL`) فقط؛ لا يثبت اسم فهرس undated صراحةً. | لا blocking؛ دليل EXPLAIN لا يزال قوي (no bare scan + known index name). |
| IC-S9-05 | INFORMATIONAL | `TASK_003B/STEP09_DIRECTOR_DECISION.md` (C3/§7.3) مقابل `amendments.py:1659`, `test_step06_caller_audit.py:31` | القرار ذكر anchor 1661 لكنه اشترط اعتماد القيمة المرصودة؛ الكود/الاختبار على 1659 ومتسقان مع grep. | لا blocking؛ رقم anchor في نص القرار قديم. |

**لا يوجد أي finding بدرجة CRITICAL / HIGH / MEDIUM.**

## 8) الحكم النهائي

**لا شيء يمنع إغلاق شريحة STEP09 (D10) من منظور هذا التدقيق الأمني/المعماري.**

مبررات الحكم (مبنية على أدلة لا على assumptions):
- SQL آمن في المسار الجديد (parameterized + literal DDL + ensure_utc قبل SQL + FK enforced) مع تحقق Runtime لحقن/naive.
- هجرة idempotent ومثبتة على fixture قديم فعلي؛ rollback script متسق.
- دلالة الفلترة/الـbuckets/الترتيب مطابقة للقرار ومثبتة باختبارات تلتقط SQL الحقيقي.
- `legal_date_span` مصدر حقيقة واحد؛ wrapper تفويض صرف؛ year-9999 fail-before-write.
- round-trip 144 دلالي كامل + fallback تراثي يطابق الخسارة المُعلنة.
- حدود الشريحة محترمة: query/temporal/commencement مطابقة للهاشات المُعلنة؛ pin 1659 متسق.
- الأساس المُعاد تشغيله: `571 passed, 9236 subtests passed` (pytest) + `638 OK` (unittest global-law).

قيود/بقايا معلنة (غير حاجبة): لا backfill للصفوف التراثية (ranges NULL)، لا trigger append-only على commencement_events، `schema_migrations` بلا سجل (سابق)، الحارس الثابت لا يلتقط concat، ووجود __pycache__ محلي متجاهَل.

(هذا التقرير تدقيق فقط؛ لا commit/push/PR/تعديل كود أو اختبارات.)
