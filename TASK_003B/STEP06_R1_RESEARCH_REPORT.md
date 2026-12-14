PROJECT: Temporal Legal Intelligence Engine
AGENT: SubQ Savant (Research — design evidence, STEP06 R1)
STATUS: تم — بحث تصميمي بمحاكاة كاملة في /tmp؛ لا قرار ولا تعديل في المستودع
NEED: لا شيء من المالك؛ المدير يقرر بعد التقرير

# STEP06_R1_RESEARCH_REPORT.md

## 1. الخلاصة

R1 حقيقي ومقيس: اليوم في `commencement_of` (‏`amendments.py:1180-1435`) قسم instrument لا يضبط `missing_flag` أبداً. على مولد تركيبات شامل للقيم المحدودة (9072 تركيبة) وجدت **798 تركيبة** تنتهي `KNOWN_COMMENCED` ومصدرها المجهول الوحيد هو `INSTRUMENT_UNKNOWN`. إصلاح الحد الأدنى المقترح في الطلب (`else: missing_flag = True` داخل الحلقة مع `break` كما هو) يصلح **فقط** ترتيب (unknown, known): بقيت **320 تركيبة** منتهكة، كلها من شكل (known, unknown) لأن الحلقة تتوقف عند أول تاريخ معروف. الفحص المتماثل للتاريخين (دون `break`) يزيل كل الانتهاكات (0/9072) لكنه يوسّع أعلاماً أخرى: (known, conflicting) صار `CONFLICTING` بدل `KNOWN_COMMENCED`. صيغة وسطى (`sym_uo`: لا `break`، أول تاريخ معروف يفوز، والتاريخ الثاني يُفحص للمجهول فقط) تسد الحالتين بلا توسيع: **11 سطراً مضافاً، 496/496 OK، 0 انتهاكات**.

للسبب: صيغة reason موحّدة تحمل رموز الأسباب تكسر **6 اختبارات STEP05** (AC1-AC5، AC11) لأنها تثبت النصوص الحالية حرفياً؛ حقل جديد على `CommencementResult` يكسر **0**. التوصية: **الخيار (ج)** — `missing_causes: tuple[str, ...]` تُبنى من رموز `INSTRUMENT_UNKNOWN`/`MISSING_AMENDMENT`/`EVENT_UNKNOWN`/`OPERATION_UNKNOWN`، مع `sym_uo`، وإبقاء نصوص reason الحالية. إن أراد المدير حرفياً أن يسمّي reason الـinstrument، فإضافة لاحقة نصية للـinstrument وحده تكسر **AC4** تحت الفحص المتماثل (لأن `effective_date` الافتراضي مجهول) ويجب أن تكون قراراً صريحاً بتحديث التوقع.

## 2. خط الأساس والمنهج

- الفرع `fix/task-003b-temporal-integrity` @ `3dbc3ebe9e4` مع STEP01–STEP05 غير مـcommitted. لم أعدّل أي كود/اختبار في المستودع؛ الملف الوحيد المضاف في المستودع هو هذا التقرير.
- أعدت تشغيل الأساس بنفسي في المستودع: `PYTHONPATH=temporal-engine/src python3 -m unittest discover -s temporal-engine/tests` → `Ran 496 tests ... OK`.
- المحاكاة: نسخة كاملة من `temporal-engine` إلى `/tmp/step06_r1/base`، ونسخت `TASK_003_A` إلى جذر `/tmp/step06_r1` كي لا يتخطى `test_phase_docs_make_no_performance_claims`؛ فصار أساس /tmp مطابقاً: `Ran 496 tests ... OK`.
- كل متغير أُنشئ بنسخ كامل + استبدال نصي دقيق (anchors فريدة)، ثم شغّلت الحزمة الكاملة: `PYTHONPATH=src python3 -m unittest discover -s tests`. كل الأرقام أدناه إعادة تشغيل فعلية، لا استنتاج من الكود.
- مجسات جانبية: `probe.py` (حالات القبول الحرفية)، `probe2.py` (أعلام التاريخ الثاني)، `property.py` (المولد التركيبي)، `test_step06_symmetry.py`، `test_step06_caller_audit.py`، `replay_probe.py`، `collapse_probe.py` — كلها في `/tmp/step06_r1`.

## 3. الخريطة الدقيقة لـ`commencement_of` (المستودع الحالي)

الأعلام: `known_dates/missing_flag/conditional_flag/conflicting_flag/npa_flag` عند `amendments.py:1216-1220`.

| القسم | الأسطر | ما يضبط `missing_flag` اليوم | أعلام أخرى | حلقة/`break` |
|---|---|---|---|---|
| أحداث | 1222-1253 | `recorded_at is None` (1227-1229)؛ `unknown_date` (1240-1242)؛ kind غير معروف من `_legal_date_kind` (1252-1253) | NPA/CONFLICTING/CONDITIONAL لكل حالة | لا |
| عمليات | 1255-1275 | `new_effective_date is None` (1262-1264) بمعزل عن التنفيذ/التحقق/التعارض؛ kind غير معروف (1274-1275) | KNOWN/COND/CONF/NPA | لا |
| instrument | 1277-1294 | **لا شيء** | KNOWN (1285-1287) ثم `break`؛ NPA (1288-1289)؛ CONFLICTING (1290-1291)؛ CONDITIONAL (1292-1293) | **`break` عند أول KNOWN** |
| amendment | 1295-1312 | `else` للمجهول (1311-1312) | KNOWN/CONF/COND/NPA | لا |
| retroactive | 1314-1317 | — | `retroactive` | لا |
| الحسم | 1319-1435 | CONFLICTING أولاً (1325-1339)؛ `known_dates` (1341-1381) وفيه فرع mixed (1346-1365) ثم as_of (1366-1369)؛ NPA (1383-1394)؛ CONDITIONAL (1396-1408)؛ MISSING (1410-1422)؛ لا معلومات (1424-1435) | | |

نقطة الحلقة المؤكدة بالقياس: إذا كان `commencement_date` معروفاً، لا يُفحص `effective_date` إطلاقاً. وبما أن `LegalInstrument.effective_date` افتراضيه `LegalDate.unknown()` (`domain.py:458-459`)، فإن أي instrument فيه تاريخ commencement معروف فقط يكون "التاريخ الثاني مجهولاً" بنموذج البيانات.

## 4. نصوص reason الحالية والمستهلكون

المنتِجون: `"known commencement date"` و`"commencement after as_of_legal"` (1380)؛ `"known commencement date; unknown commencement sources present"` و`"commencement after as_of_legal; unknown commencement sources present"` (1360-1364)؛ `"commencement date unknown"` (1421)؛ `"no commencement information found; missing commencement is not 'in force'"` (1434)؛ `"conflicting commencement information"` (1338).

المستهلكون/المثبتون (grep على `src` و`tests` و`openapi.json`):

- الاختبارات الوحيدة التي تثبت نصوص `CommencementResult.reason` هي STEP05: `tests/test_step05_mixed_commencement.py:155,162,169,175,181,187,193,199,252` — 9 تثبيتات: 6 على mixed (155,162,169,175,181,252)، و1 على conflicting (187)، و2 على known (193,199).
- لا اختبار يثبت `"commencement date unknown"` ولا `"no commencement information found..."`.
- في `src` لا مستهلك دلالي لـ`reason` إلا مفتاح إزالة التكرار في replay: `amendments.py:2949-2951` (يشمل `c.reason`). `query.py`/`api.py`/`storage.py`/`openapi.json` لا تتعامل مع `CommencementResult` إطلاقاً.
- السلسلة `"commencement date unknown/conflicting/conditional; commencement not applied"` في `amendments.py:3440` ليست `CommencementResult.reason` بل reason لـ`OperationApplication`؛ لا تتأثر بأي خيار هنا.

## 5. المحاكاة: الإصلاح الأساسي (أ)

المتغيرات (كلها فوق `base`، والفرق بالأسطر المضافة في `amendments.py` فقط):

| المتغير | التصحيح | أسطر مضافة | الحزمة الكاملة | C1 (unknown,known) | C2 (known,unknown) | انتهاكات الخاصية |
|---|---|---|---|---|---|---|
| base | لا شيء | 0 | 496 OK | KNOWN_COMMENCED | KNOWN_COMMENCED | 798 |
| min | `else: missing_flag=True` مع `break` القائم | 2 | 496 OK | KNOWN_WITH_UNKNOWN | **KNOWN_COMMENCED** | 320 |
| sym | لا `break`؛ أول معروف يفوز؛ كل kind يضبط علمه/الغياب | 7 | 496 OK | KNOWN_WITH_UNKNOWN | KNOWN_WITH_UNKNOWN | 0 |
| sym_uo | لا `break`؛ أول معروف يفوز؛ الثاني يُفحص للمجهول فقط | 11 | 496 OK | KNOWN_WITH_UNKNOWN | KNOWN_WITH_UNKNOWN | 0 |
| a2 | sym + كل kind غير معروف (NPA/COND/CONF أيضاً) يضبط `missing_flag` | 6 | 496 OK | KNOWN_WITH_UNKNOWN | KNOWN_WITH_UNKNOWN | 0 |

قراءة النتائج:

- `min` ينتهك شرط القبول "instrument تاريخ معروف والتاني مجهول ← نفس الحالة": 320 انتهاكاً متبقياً = 160 لشكل `known` (commencement معروف، effective افتراضي مجهول) + 160 لشكل `known_then_unk`.
- `sym` يصلح الكل لكنه يوسّع الأعلام: قِست (known, conflicting): base `KNOWN_COMMENCED` → sym `CONFLICTING`. هذا خارج نطاق R1 (ليس مجهولاً بل متعارض) ويجب ألا يُدخل صامتاً.
- `sym_uo` يحقق شرط القبول بلا توسيع: (known, conflicting) بقي `KNOWN_COMMENCED`، (known, NPA/COND) بقي `KNOWN_COMMENCED`.
- `a2` يخلط "مجهول" بـ"مشروط/غير منطبق": C12 (NPA أولاً + تاريخ ثانٍ مجهول + حدث معروف) وC13 (known + conditional ثانٍ) يصيران mixed، مع أن `_legal_date_kind` تميّزها صراحةً. لا أوصي به؛ النص الملزم يقول "المجهول مجهول من أي باب جاء" ولا يقول إن المشروط/غير المنطبق مجهول.
- كل الحزم أعلاه بلا كسر اختبار قائم. الأثر الحقيقي لـ`sym`/`sym_uo` هو سلوكي: في replay، instrument فيه commencement معروف وeffective افتراضي مجهول ينتقل من `KNOWN_COMMENCED` إلى `KNOWN_WITH_UNKNOWN_COMMENCEMENT` (أثبتّه بمجس replay مباشر: نفس المدخلات، النتيجة تتغير بين base وsym؛ `min` بقي `KNOWN_COMMENCED`). لا اختبار قائم يثبّت هذا، لذا الحزمة لا تكشفه.

## 6. تصميم السبب: reason-only مقابل حقل

رموز الأسباب المقترحة: `INSTRUMENT_UNKNOWN`, `MISSING_AMENDMENT`, `EVENT_UNKNOWN`, `OPERATION_UNKNOWN` (تُجمع من المواضع السبعة التي تضبط `missing_flag`).

الصيغ الحرفية المقترحة:

- M0 (اليوم، بلا رموز): mixed = `"known commencement date; unknown commencement sources present"` / not-yet = `"commencement after as_of_legal; unknown commencement sources present"`؛ missing = `"commencement date unknown"`؛ لا معلومات = النص الحالي.
- M1 (reason موحّد بالرموز): mixed = `"known commencement date; unknown commencement sources present [EVENT_UNKNOWN,MISSING_AMENDMENT]"`؛ missing = `"commencement date unknown [INSTRUMENT_UNKNOWN]"`.
- M2 (reason للـinstrument فقط): mixed = `"...unknown commencement sources present; instrument commencement date unknown"`؛ missing = `"commencement date unknown; instrument commencement date unknown"`.
- F (حقل): `missing_causes: tuple[str, ...] = ()` على `CommencementResult`، مثل `('EVENT_UNKNOWN','INSTRUMENT_UNKNOWN')` مفروزة ومنزوعة التكرار؛ النصوص تبقى M0.

القياس:

| الشكل | أسطر مضافة | الحزمة | الكسور |
|---|---|---|---|
| M1 + min | 15 | FAILED | 6: AC1, AC2, AC3, AC4, AC5, AC11 (تثبيتات النص في STEP05) |
| M1 + sym | 20 | FAILED | نفس الستة |
| M2 + min | 19 | OK | 0 |
| M2 + sym | 24 | FAILED | 1: AC4 — `'...present; instrument commencement date unknown' != '...present'` |
| F + min (mixed+missing فقط) | 13 | OK | 0 |
| F + sym (mixed+missing فقط) | 18 | OK | 0 |
| F + sym (كل مواضع البناء السبعة) | 23 | OK | 0 |
| F + sym + مفتاح الإزالة | 19 | OK | 0 |

- M2 يكسر AC4 تحت sym لأنه في AC4 الـinstrument له commencement معروف وeffective افتراضي مجهول؛ أي أن "التاريخ الثاني مجهول" ليس حالة نادرة بل الافتراضي. هذا هو الثمن النصي الوحيد المقاس.
- هل reason وحده "reason code يُقاس"؟ لا بشكل موثوق: النص حر، وأي اختبار يقيسه سيقيس substring أو نصاً كاملاً؛ والرموز في M1/M2 تعيش داخل جملة إنجليزية قابلة للتغيير. الحقل F يعطي مساواة بنيوية مباشرة (`res.missing_causes == ("INSTRUMENT_UNKNOWN",)`) ويفصل التمييز عن العرض. أضف أن M1 مستحيل بلا كسر تثبيتات STEP05 القائمة، لأنها تثبت النصوص الحالية حرفياً.
- أسبقيات reason: CONFLICTING يبقى نصه الحالي (1338) بلا رموز حتى لو وُجد مصدر مجهول (C11: الحقل الفارغ على فرع CONFLICTING إذا عُمر في mixed/missing فقط). NPA/conditional يبقون نصوصهم الحالية بلا reason خاص (NPA بلا reason، conditional = `"commencement conditional"`). إن أُريد الرموز على كل الفروع فالتكلفة 23 سطراً (F + sym، كل المواضع) و0 كسور.
- `CommencementResult.missing` (279-285) لا يتغير، وR6 قائم: الحالة الجديدة لها تاريخ.

## 7. حالات القبول من Instinct (قيم حرفية من `sym_field`)

| الحالة | status | date | event_ids | reason | missing_causes |
|---|---|---|---|---|---|
| instrument (unknown, known) + حدث معروف | `KNOWN_WITH_UNKNOWN_COMMENCEMENT` | 2023-01-01 | `('e1',)` | `known commencement date; unknown commencement sources present` | `('INSTRUMENT_UNKNOWN',)` |
| instrument (known, unknown) + حدث معروف | `KNOWN_WITH_UNKNOWN_COMMENCEMENT` | 2023-01-01 | `('e1',)` | نفس النص | `('INSTRUMENT_UNKNOWN',)` |
| instrument (unknown, unknown) بلا شيء آخر | `MISSING_COMMENCEMENT` | None | `()` | `commencement date unknown` | `('INSTRUMENT_UNKNOWN',)` |
| instrument (unknown, unknown) + حدث مجهول | `MISSING_COMMENCEMENT` | None | `('e1',)` | `commencement date unknown` | `('EVENT_UNKNOWN', 'INSTRUMENT_UNKNOWN')` |
| NOT_YET + instrument مجهول (as_of_legal قبل التاريخ المعروف) | `KNOWN_WITH_UNKNOWN_COMMENCEMENT` | 2025-01-01 | `('e1',)` | `commencement after as_of_legal; unknown commencement sources present` | `('INSTRUMENT_UNKNOWN',)` |
| نظير amendment: (آخر مذكور) | | | | | |
| amendment unknown + حدث معروف | `KNOWN_WITH_UNKNOWN_COMMENCEMENT` | 2023-01-01 | `('e1',)` | نفس نص mixed | `('MISSING_AMENDMENT',)` |
| amendment unknown بلا شيء آخر | `MISSING_COMMENCEMENT` | None | `()` | `commencement date unknown` | `('MISSING_AMENDMENT',)` |

ملاحظات مقاسة: base كان يعطي للحالة الأولى والثانية `KNOWN_COMMENCED`، وللثالثة `"no commencement information found..."` (لأن `missing_flag` لم يُضبط أصلاً)، وللخامسة `NOT_YET_COMMENCED` (بلا missing). في `sym_field` الخامسة تحفظ التاريخ/النص لكن status يفقد `NOT_YET` (سلوك STEP05 المعلن، §3.4). الحالة الرابعة تبقى `MISSING_COMMENCEMENT` بلا حالة مخترعة، مع رمزي سبب معاً.

## 8. اختبار التناظر instrument ↔ amendment (تصميم قابل للتنفيذ)

الجدول الصادق للتماثل الممكن (amendment له تاريخ واحد فقط):

| الشكل | amendment | instrument | متوقع |
|---|---|---|---|
| مجهول وحده | effective unknown | (unknown, unknown) | MISSING (السبب يختلف: MISSING_AMENDMENT vs INSTRUMENT_UNKNOWN — وهذا هو المقصود من شرط Instinct 2) |
| معروف وحده | known | (known, known) | KNOWN_COMMENCED |
| مجهول + حدث معروف | unknown + known event | (unknown, unknown) + known event | KNOWN_WITH_UNKNOWN بنفس التاريخ/event_ids |
| معروف + حدث مجهول | known + unknown event | (known, known) + unknown event | KNOWN_WITH_UNKNOWN |
| NPA | not applicable | (NPA, unknown) | NOT_APPLICABLE |
| CONDITIONAL | conditional | (conditional, unknown) | CONDITIONAL |

ما لا يُدّعى تماثله: instrument (unknown, known) و(known, unknown) — لا نظير لهما لأن amendment لا يملك تاريخين؛ يُختبران كحالتين instrument-only للترتيب. أيضاً `missing_causes` يجب أن يختلف بين الجانبين (مصدر التسمية)، فلا يصح `assertEqual` على النتيجة كاملة إن أُضيف الحقل؛ التماثل على status/date/event_ids والسبب "نفس الفئة" مع اختلاف رمز المصدر المتوقع.

القياس: كتبت الملف وطبقته على `sym_field` و`base`: `sym_field` → `Ran 2 tests ... OK` (بما فيها الحالتان instrument-only)؛ `base` → 4 إخفاقات فرعية: `both_unknown` (status متساوٍ لكن `commencement_date` يختلف لأن base يذهب لفرع "لا معلومات" بنص original_text مختلف)، `unknown_plus_known_event` (base يعيد KNOWN_COMMENCED مقابل mixed للـamendment)، وحالتا الترتيب instrument-only. الملف في `/tmp/step06_r1/test_step06_symmetry.py`.

## 9. اختبار الخاصية (تصميم + قياس)

الخاصية المقترحة: **لكل مدخلات، إذا كان حاضراً مصدر مجهول (غير مفلتر بـ`known_at`) فإن `status ∉ {KNOWN_COMMENCED, NOT_YET_COMMENCED}`.**

المولد: جداء ديكارتي محدود (9072 تركيبة):

- instrument: `none, known=(known,unknown), both_known, unknown=(unknown,unknown), unk_then_known, known_then_unk, npa=(NPA,unknown), cond=(COND,unknown), conf=(CONF,unknown)`
- amendment: `none, known, unknown, npa, cond, conf`
- event: `none, known, unknown_date, recorded_none, unknown_kind, after_cutoff_unknown`
- operation: `none, known, missing_date, unknown_kind, npa, cond, conf`
- `known_at`: `None, T3` و`as_of_legal`: `None, 2024-06-01`

تصنيف "مصدر مجهول حاضر": instrument أي تاريخ knowledge=UNKNOWN؛ amendment effective UNKNOWN؛ event recorded_at=None أو (داخل القطع و: unknown_date أو التاريخ UNKNOWN)؛ operation `new_effective_date is None` أو UNKNOWN.

القياس:

| variant | الانتهاكات | التصنيف |
|---|---|---|
| base | 798 | كلها `KNOWN_COMMENCED` والسبب الوحيد `INSTRUMENT_UNKNOWN` |
| min | 320 | كلها `KNOWN_COMMENCED` والسبب الوحيد `INSTRUMENT_UNKNOWN`، بأشكال (known, unknown) |
| sym | 0 | — |
| sym_uo | 0 | — |
| a2 | 0 | — |
| sym_field | 0 | — |

الاستثناءات المقبولة بحكم الخاصية نفسها (status ليس KNOWN/NOT_YET رغم وجود مجهول): `NOT_APPLICABLE` (أسبقية NPA، مثل instrument NPA + مجهول بلا تاريخ معروف)، `CONDITIONAL`، `CONFLICTING`، `MISSING_COMMENCEMENT`، و`KNOWN_WITH_UNKNOWN_COMMENCEMENT`. وثقتها بالعدد: في `sym` مثلاً 69 صنفاً (status × مجموعة الأسباب) و790 حالة `CONFLICTING` بسبب `INSTRUMENT_UNKNOWN` وحدها. الخاصية تصمد عليها كلها؛ لو أراد المدير خاصية أضيق ("أي مجهول حاضر ⇒ status دائمًا KNOWN_WITH_UNKNOWN أو MISSING") فستسقط NPA/CONDITIONAL/CONFLICTING ويجب استثناؤها صراحة.

حدود: المولد محدود وليس برهاناً على كل `LegalDate` ممكنة؛ لا يشمل `BEFORE_RECORD` ولا الحقن النصي غير الصالح. المعروف أن `_legal_date_kind` ترجع KNOWN لـ`BEFORE_RECORD` حتى لو `value is None`، و`assert chosen.value is not None` قد يسقط على مدخل كهذا؛ لم أضمّنه لأنه خارج R1 لكنه يستحق ملاحظة مستقلة.

## 10. تدقيق المستدعين AST (تصميم CASE12)

التصميم في `/tmp/step06_r1/test_step06_caller_audit.py`:

- `ALLOWED = {("amendments.py", 1836, "commencement_of", "replay wiring: ...")}` — سطر واحد صريح قابل للإضافة بقرار، مع سبب إلزامي.
- الماسح `_call_sites` يغطي: استدعاء `Name`، alias (`from .amendments import commencement_of as _co`)، `Attribute` (`am.commencement_of`)، و`getattr(am, "commencement_of")` الثابت.
- الاختبار يفشل لو ظهر استدعاء غير مسموح (`file:line: call to ... is not allowlisted`) ويفشل أيضاً لو صار سطر allowlist قديماً (stale) لأن السطر تحرك أو اختفى.

القياس: على الشجرة الحالية `Ran 6 tests ... OK` (الاستدعاء الوحيد amendments.py:1836). زرعت مستدعياً في نسخة /tmp داخل `query.py` → `query.py:277: call to commencement_of is not allowlisted` (فشل فعلي). alias/attribute/getattr كلها ممسوكة باختبارات. 

الحدود (موثقة كحدود CASE12 نفسها): لا يمسك الاستدعاء غير المباشر عبر `f = commencement_of; f(...)` (مثبت باختبار يوثق الحد)، ولا `import *`، ولا `getattr(am, name_variable)`، ولا استدعاء عبر دالة غلاف في وحدة أخرى. التدقيق على `src/temporal_engine/*.py` فقط، لا tests ولا حزم أخرى. وتثبيت السطر هشّ بطبيعته: أي إضافة أسطر قبل 1836 تجعل entry قديماً وتفشل CI (لاحظته عملياً عندما تغيرت أرقام الأسطر في متغير D)؛ هذا مقصود لكن يجب أن يُعرف.

## 11. مصفوفة الخيارات والتوصية

| الخيار | الملفات/الحجم المقاس | الكسور المقاسة | الحكم |
|---|---|---|---|
| (أ) `missing_flag` فقط بالسبب الحالي | amendments.py: min 2 / sym_uo 11 سطراً | 0 في كل الحزم | لا يلبي شرط Instinct 2: لا شيء يميّز INSTRUMENT_UNKNOWN من MISSING_AMENDMENT؛ reason واحد عام. يصلح كطبقة أولى فقط |
| (ب) `missing_flag` + reason بالسبب | reason موحّد: 15-20 سطراً؛ instrument-only: 19-24 | موحّد: 6 (AC1-5, AC11)؛ instrument-only: 0 مع min و1 مع sym (AC4) | النص الحر ليس قابلاً للقياس موثوقاً؛ والتوحيد مستحيل بلا كسر تثبيتات STEP05 |
| (ج) `missing_flag` + حقل `missing_causes` | 13-19 سطراً (mixed/missing فقط)، 23 سطراً لكل المواضع | 0 في كل الحزم | يلبي Instinct 2 مباشرة (مساواة بنيوية)؛ لا يغيّر أي نص؛ الحد الأدنى المقاس 13 |
| (د) حالة `INSTRUMENT_UNKNOWN` مستقلة | enum +1 في commencement.py + سطران في amendments.py | 0 تحت min؛ 1 تحت sym (AC4 status) | مرفوض بشرط Instinct 1: "مش حالة جديدة… الحالة نتيجة تركيب". الأثر: يعيد هوية المصدر في enum (كل مصدر جديد = عضو جديد)، ويحتاج أسبقية مع CONFLICTING/NPA/CONDITIONAL، ويفقد التركيب (instrument+event معاً لا يمثله عضو واحد)، ويكرر ما يفعله حقل الأسباب بتكلفة أكبر |

**التوصية (واحدة): الخيار (ج)** — `missing_causes: tuple[str, ...] = ()` على `CommencementResult` (اسم مختلف عن `missing_sources` المؤجل في STEP05 لأنه كان مصمماً لمعرّفات المصادر لا لأكواد الأسباب)، تُعبّأ في فرعي mixed وmissing على الأقل، مع `sym_uo` للـinstrument، وبإبقاء نصوص reason الحالية. الحجم: 11 سطراً لـ`sym_uo` + 11 سطراً لحقل الأسباب (قياساً على فرق `sym_field` مقابل `sym`: 18-7)، أي 22 سطراً متوقعاً في amendments.py، 0 كسور، و0/9072 انتهاكاً للخاصية. إضافة الحقل إلى مفتاح الإزالة في replay (سطر واحد) دفاعية وليست لازمة بدليل: حاولت بناء انهيار في الإزالة ولم أستطع (المفتاح يبدأ بـtarget_id والاستدعاءات لنفس الهدف متطابقة المدخلات)، وبقيت الحزمة خضراء معها. إن أراد المدير حرفياً أن يسمّي reason الـinstrument فتُضاف اللاحقة النصية (M2) كقرار منفصل يعرف أنه يكسر AC4 ويحدّث توقعه.

## 12. حدود البحث وما لم يُقَس

- لا قرار ملزم هنا ولا تعديل كود/اختبارات؛ كل التغييرات في `/tmp/step06_r1`.
- الأرقام من هذه الشجرة غير المـcommitted بالذات (496 أساساً)؛ أي تغيير لاحق في STEP01-05 قد يحرك الأسطر.
- المولد التركيبي محدود؛ لا يمثل بيانات حقيقية ولا يغطي كل قيم `LegalDate`.
- لم أقس أثر `missing_causes` على مستهلكين خارج `temporal-engine` (لا يوجدون اليوم: grep).
- البوابة `commencement_gate` لا تقرأ حقول instrument إطلاقاً؛ لذلك لا تغيير مطلوب فيها، والضمانة الوحيدة للمستدعين الجدد هي تدقيق AST المقترح.
