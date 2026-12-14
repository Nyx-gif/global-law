PROJECT: Temporal Legal Intelligence Engine (global-law / temporal-engine)
AGENT: Beam Contributor (QA & Integration)
STATUS: تم — STEP03/H1 slice 2 QA complete; no code or test modified
NEED: لا شيء من المالك

# STEP03_BEAM_QA_REPORT.md

QA مستقل لشريحة STEP03 (H1 slice 2، D4). لم أعدّل أي ملف عدا هذا التقرير. كل الأوامر أدناه نُفّذت من `/media/shehab/DATA/Temporal/global-law`.

## 1. أوامر §7 حرفية ونتائجها

1. الحزمة الجديدة:
```
PYTHONPATH=temporal-engine/src python3 -m unittest discover -s temporal-engine/tests -p 'test_step03_h1s2_correction_parity.py'
```
النتيجة: `Ran 19 tests in 0.055s` / `OK`.

2. المجموعة الكاملة:
```
PYTHONPATH=temporal-engine/src python3 -m unittest discover -s temporal-engine/tests
```
النتيجة: `Ran 473 tests in 1.096s` / `OK`.

3. قفل السطر:
```
PYTHONPATH=temporal-engine/src python3 -m unittest discover -s temporal-engine/tests -k test_a12_6
```
النتيجة: `Ran 1 test in 0.079s` / `OK`. (`query.py:99` يبقى الإعفاء الوحيد.)

4. تجميع:
```
python3 -m compileall -q temporal-engine/src temporal-engine/tests
```
النتيجة: exit 0، بدون أخطاء.

5. فراغ `apply_corrections` في temporal/query:
```
grep -n "apply_corrections" temporal-engine/src/temporal_engine/temporal.py temporal-engine/src/temporal_engine/query.py
```
النتيجة: لا تطابق (exit 1). لا توجد استدعاءات.

6. `git diff --stat`:
```
 temporal-engine/src/temporal_engine/amendments.py  | 117 +-----
 temporal-engine/src/temporal_engine/query.py       |  31 +-
 temporal-engine/src/temporal_engine/temporal.py    | 144 ++++++++
 .../tests/test_task003b_temporal_integrity.py     | 399 +++++++++++++++++++++
```
توضيح طبقات: التغييرات في `amendments.py`, `query.py`, `temporal.py`, `test_task003b_temporal_integrity.py` هي طبقات STEP01/STEP02 السابقة (غير ملتزم بها، input). شريحة STEP03 (D4) تضيف في `temporal.py` فقط: دالة `_correction_gate_relevant` (≈49 سطراً) وثلاثة أسطر الحارس داخل `commencement_uncertainty` (بعد البوابة، قبل `return None`). `query.py` لا يضيف أي رمز خاص بـSTEP03: hunk-اته تتعلق بـSTEP02 (`_legacy_operation_precedes`, `_require_operations`, استدعاء `commencement_uncertainty` (موجود سلفاً), `conflict_status`/`reason`). الملف الجديد غير الملتزم `temporal-engine/tests/test_step03_h1s2_correction_parity.py` (19 طريقة) هو أثر STEP03. `git diff temporal.py` يُظهر كلتا الطبقتين معاً؛ STEP03-specific = `_correction_gate_relevant` + guard line.

## 2. فحص ملف الاختبار سطراً سطراً

`test_step03_h1s2_correction_parity.py` (19 طريقة): 16 طريقة `test_d00`…`test_d15` + `test_door_parity_all_cases` + `test_no_false_exact_all_cases` + `test_conservative_register_is_exactly_d15`.

- الأوراكل: `replay.provision("p1").uncertainty` (وليس `replay.uncertainty`). محقق.
- الإدخال للمنتقِيَين: `replay.versions` + العمليات **الخام**. محقق (`provision_at(..., operations=operations)` و`TemporalQueryEngine(..., operations=operations)`).
- لا استيراد/استدعاء `apply_corrections`. محقق (grep فراغ).
- المساعدات imported only من `test_task003b_temporal_integrity`. محقق.
- `recorded_at=T3`, `as_of_transaction` = T2 لـD2/D5 وT3 للباقي. محقق.
- كل طريقة pin literal للقيمة + conflict. محقق.

حكم: الاختبارات تثبت فعلياً الأوراكل `ReplayedProvision.uncertainty` والبابين وقيم §4.3 (باستثناء D11، انظر §3). 19/19 ناجحة.

## 3. انحراف D11 (حكم صريح)

- القياس (probe مستقل): replay provision = `UNRESOLVED_AMENDMENT`; direct/engine uncertainty = `CONFLICTING_SOURCES`؛ conflict_status = `CONFLICTING_SOURCES` لكلا البابين.
- السبب: تعارض **overlap versions** (تأخيران p1 بتواريخ known مختلفة 2023-01-01 و2024-01-01) يُحدد conflict في مرحلة اختيار النسخة (selection-level) قبل أن يُستدعى `commencement_uncertainty`، والأخير يعمل فقط عندما `uncertainty == EXACT`. 따라서 guard لا يطبّق ولا يُخفي التعارض.
- حكم: **التثبيت الحالي صادق للسلوك الفعلي**. D11 ليس عيباً في الحارس؛ conflict_status/uncertainty هنا من مرحلة الاختيار، والحارس (gate-first, EXACT-only) لا يُعيد كتابة تعارض selection-level. جدول §4.3 اختصر D11 بـ"UNRESOLVED" للبابين (بمعنى replay provision) مع ملاحظة conflict؛ الاختبار يثبت `CONFLICTING_SOURCES` uncertainty. لا حاجة لإصلاح. التوثيق (الجدول) أدق لو كُتب `CONFLICTING_SOURCES` للبابين، لكن هذا لا يغير سلوكاً.

## 4. حكم D0–D15 + الثوابت الثلاث (probe مستقل `/tmp/probe_d.py`)

| حالة | T | replay provision | direct | engine | conflict (كلا البابين) |
|---|---|---|---|---|---|
| D0 | T3 | EXACT | EXACT | EXACT | NONE |
| D1 | T3 | UNRESOLVED | UNRESOLVED | UNRESOLVED | NONE |
| D2 | T2 | EXACT | EXACT | EXACT | NONE |
| D3 | T3 | UNRESOLVED | UNRESOLVED | UNRESOLVED | NONE |
| D4 | T3 | UNRESOLVED | UNRESOLVED | UNRESOLVED | NONE |
| D5 | T2 | UNRESOLVED | UNRESOLVED | UNRESOLVED | NONE |
| D6 | T3 | UNRESOLVED | UNRESOLVED | UNRESOLVED | NONE |
| D7 | T3 | EXACT | EXACT | EXACT | NONE |
| D8 | T3 | UNRESOLVED | PARTIALLY | PARTIALLY | NONE |
| D9 | T3 | UNRESOLVED | UNRESOLVED | UNRESOLVED | NONE |
| D10 | T3 | UNRESOLVED | UNRESOLVED | UNRESOLVED | NONE |
| D11 | T3 | UNRESOLVED | CONFLICTING_SOURCES | CONFLICTING_SOURCES | CONFLICTING_SOURCES |
| D12 | T3 | UNRESOLVED | PARTIALLY | PARTIALLY | NONE |
| D13 | T3 | EXACT | EXACT | EXACT | NONE |
| D14 | T3 | UNRESOLVED | UNRESOLVED | UNRESOLVED | NONE |
| D15 | T3 | EXACT | UNRESOLVED | UNRESOLVED | NONE |

- **تكافؤ البابين:** `direct.uncertainty == engine.uncertainty` لجميع 16. (D11 conflict_status أيضاً متكافئ.)
- **لا EXACT كاذب:** كل حالة replay ≠ EXACT ⇒ كلا البابين ≠ EXACT. (D15 replay=EXACT، لذا لا يدخل.)
- **السجل (register):** `{case: replay==EXACT and selector≠EXACT} == {D15}`. D8/D12 غير EXACT على كلا الجانبين (F6) ⇒ لا يدخلان. محقق.
- **زمن المعاملة:** D2/D5 at T2 ينتجان قيم T2 (EXACT / UNRESOLVED). محقق.
- **D11:** replay UNRESOLVED، البابان CONFLICTING_SOURCES (非-EXACT) ⇒ "لا EXACT كاذب" صامد.

الثوابت الثلاث صامدة عبر 16 حالة.

## 5. فحص الحارس بحالات حدية (probe مستقل `/tmp/probe_boundary.py`, `/tmp/probe_malformed2.py`, `/tmp/probe_retarget.py`)

| حالة حدية | النتيجة |
|---|---|
| تصحيح بهدف غير موجود (`corrects_operation_id="nope"`) | guard=False، `commencement_uncertainty=None`، بدون crash. |
| `recorded_at=None` عند `known_at=T2` (تصحيح touches commencement) | guard=True، downgrade. (fallback selector = known at cutoff، كما §2.5.) |
| تصحيح يغيّر `target_id` فقط إلى هدف آخر (commencement op) | p1 وp2 ⇒ guard=True؛ p3 ⇒ False. (target scoping includes old+new target.) |
| تصحيح يغيّر `target_id` فقط (text op غير-commencement) | guard=False (لا commencement-touch). |
| payload فارغ/بدون field على commencement op | guard=True (t.operation_type in types). conservative. |
| payload بدون payload (None) | guard=True. |
| `operation_type` payload غير صالح (`"BOGUS_TYPE"`) | لا match على ذلك الحقل؛ t commencement ⇒ guard=True. invalid string لا يطابق. |
| سلسلة تصحيحات (c1 COND, c2 KNOWN on c1) | guard=True. |
| تصحيح على تصحيح (c2 corrects c1) | guard=True. |
| تصحيحات متناقضة على d1 | guard=True. |
| عمليات فارغة `[]` | guard=False. |
| `corrects_operation_id=None` | guard=False (skip). |
| `operations=None` للحارس/`commencement_uncertainty` | TypeError (غير fail-loud ValueError). الـselectors (version_at/engine) ترفض None قبل الوصول (via `_require_operations`). متسق مع `commencement_gate`. |

لا crash غير متوقع aside from TypeError for None (expected, consistent). لا انحراف عن دلالة §6.1.

## 6. سجل العيوب

**لا عيوب (Defect ID: none).** جميع 19 اختبارات + 473 + compileall + line-lock ناجحة؛ الثوابت الثلاث صامدة؛ D11 مُفسَّر (§3) وليس عيباً. الملاحظات (غير عيوب):
- D11 shorthand في جدول §4.3 ("UNRESOLVED" للبابين) أدق لو كُتب `CONFLICTING_SOURCES` (uncertainty) مع conflict_status. لا تأثير سلوكي.
- `operations=None` للحارس ينتج TypeError وليس ValueError (fail-loud أقل وضوحاً). الـselectors ترفض None مسبقاً، لذا غير reachable في المسارات العادية.
- empty-payload correction على commencement op يُسبّب downgrade (conservative, مُصرَّح في residuals §4.5).
- `merged_target = p.get("target_id") or t.target_id` و`field = p.get("field") or p.get("corrected_field")` يستخدمان `or` (empty string/0 fallback). domain يفرض Mapping/str، لذا غير reachable في المدخلات الصالحة.

## 7. توصية الإغلاق

**إغلاق STEP03 (H1 slice 2) مُوصى به.** 473 tests OK، 19/19 harness OK، compileall OK، line-lock OK، grep فراغ، لا تغيير query.py attributable to STEP03، الثوابت الثلاث صامدة، D15 السجل الوحيد. المتبقي (move apply_corrections، d2/d3، events) مُصرَّح deferred per §4.5 — خارج هذا الشريحة.

## 8. تقرير نهائي مختصر

شريحة STEP03-D4 (H1 slice 2) مُنفَّذة وفق §6.1–§6.2: حارس ضيق target-scoped known_at-filtered داخل `commencement_uncertainty` بعد البوابة. 473 tests OK (19 جدد)، compileall OK، line-lock OK، grep `apply_corrections` فراغ. 16 حالة D0–D15: لا EXACT كاذب، تكافؤ البابين، register={D15}. D11 (replay UNRESOLVED vs بابان CONFLICTING_SOURCES) صادق (conflict من selection-level، الحارس EXACT-only). لا عيوب. توصية: إغلاق STEP03.