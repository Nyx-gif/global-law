PROJECT: Temporal Legal Intelligence Engine (global-law / temporal-engine)
AGENT: Beam Contributor (QA & Integration)
STATUS: تم — STEP04 (الأحداث، D5) QA مستقل؛ لم أعدّل أي كود أو اختبار
NEED: لا شيء من المالك

# STEP04_BEAM_QA_REPORT.md

QA مستقل لشريحة STEP04 (الأحداث، D5). لم أعدّل أي ملف عدا هذا التقرير. كل الأوامر أدناه نُفّذت من `/media/shehab/DATA/Temporal/global-law`. المراجع: `TASK_003B/STEP04_DIRECTOR_DECISION.md` (§4.5 A-E1..A-E10، §6، §7) و`STEP04_EVENTS_RESEARCH_REPORT.md`.

## 1. أوامر §7 حرفية ونتائجها

1. الحزمة الكاملة:
```
PYTHONPATH=temporal-engine/src python3 -m unittest discover -s temporal-engine/tests
```
النتيجة: `Ran 485 tests in 0.777s` / `OK` (الخطّ الأساسي قبل التغيير 473).

2. الاختبارات الجديدة (12):
```
PYTHONPATH=temporal-engine/src:temporal-engine/tests python3 -m unittest -v test_step04_events_recorded_at
```
النتيجة: `Ran 12 tests in 0.003s` / `OK` (12 طريقة، كلّها `ok`).

3. تدقيق CASE12:
```
PYTHONPATH=temporal-engine/src:temporal-engine/tests python3 -m unittest -v \
  test_task003b_temporal_integrity.F6Case12AuditV2 \
  test_task003b_temporal_integrity.F6DirectVersionAtLegacyDowngrade.test_case12_production_selector_calls_must_pass_operations
```
النتيجة: `Ran 8 tests in 0.236s` / `OK` (a12_6/a12_7/CASE12 خضراء؛ `query.py:99` يبقى الإعفاء الوحيد).

4. تجميع:
```
python3 -m compileall temporal-engine/src temporal-engine/tests
```
النتيجة: exit 0، بدون أخطاء.

5. فحص الفراغ/التنسيق:
```
git diff --check
```
النتيجة: exit 0 (لا whitespace errors).

6. `git diff --stat`:
```
 temporal-engine/src/temporal_engine/amendments.py  | 128 +------
 temporal-engine/src/temporal_engine/domain.py      |  10 +
 temporal-engine/src/temporal_engine/query.py       |  36 +-
 temporal-engine/src/temporal_engine/temporal.py    | 160 +++++++++
 .../tests/test_task003b_temporal_integrity.py     | 399 +++++++++++++++++++++
```

7. `git status --short`:
```
 M temporal-engine/src/temporal_engine/amendments.py
 M temporal-engine/src/temporal_engine/domain.py
 M temporal-engine/src/temporal_engine/query.py
 M temporal-engine/src/temporal_engine/temporal.py
 M temporal-engine/src/temporal_engine/tests/test_task003b_temporal_integrity.py
?? TASK_003B/STEP01B_DIRECTOR_DECISION.md
?? TASK_003B/STEP01_BEAM_QA_REPORT.md
?? TASK_003B/STEP01_CLOSURE.md
?? TASK_003B/STEP01_DIRECTOR_DECISION.md
?? TASK_003B/STEP01_ICEMAN_AUDIT.md
?? TASK_003B/STEP01_RESEARCH_REPORT.md
?? TASK_003B/STEP02_BEAM_QA_REPORT.md
?? TASK_003B/STEP02_CLOSURE.md
?? TASK_003B/STEP02_DIRECTOR_DECISION.md
?? TASK_003B/STEP02_H1_RESEARCH_REPORT.md
?? TASK_003B/STEP02_ICEMAN_AUDIT.md
?? TASK_003B/STEP03_BEAM_QA_REPORT.md
?? TASK_003B/STEP03_CLOSURE.md
?? TASK_003B/STEP03_DIRECTOR_DECISION.md
?? TASK_003B/STEP03_H1S2_RESEARCH_REPORT.md
?? TASK_003B/STEP03_ICEMAN_AUDIT.md
?? TASK_003B/STEP04_DIRECTOR_DECISION.md
?? TASK_003B/STEP04_EVENTS_RESEARCH_REPORT.md
?? temporal-engine/src/temporal_engine/commencement.py
?? temporal-engine/tests/test_step02_h1_uncertainty.py
?? temporal-engine/tests/test_step03_h1s2_correction_parity.py
?? temporal-engine/tests/test_step04_events_recorded_at.py
```

**تمييز طبقات STEP04 عن STEP01-03 في نفس الملفات.** التغييرات STEP04-محددة (grep على diff) هي:
- `domain.py`: `recorded_at: datetime | None = None` + `__post_init__` (رسالة خطأ حرفية).
- `commencement.py`: فلترة البوابة (None→`_consider(None)`، strict `>` بعد `ensure_utc`).
- `temporal.py`: `_require_commencements` + `commencements` في `commencement_uncertainty`/`version_at` + استدعاء `_require_commencements` + تمرير `commencements` في H1 (1297).
- `amendments.py`: `ensure_utc` import + `known_at` في `commencement_of` + فلتر recorded_at/known_at + توصيل `known_at=recorded_sys if _recorded_sys_explicit else None` في `record_commencement`.
- `query.py`: `CommencementEvent` في import (سطر 22) + `_require_commencements` في import (سطر 24) + `commencements` في `__init__` (91/93) + `self.commencements` في `_from_selection` (أسفل 99).
- ملف اختبار جديد غير ملتزم: `temporal-engine/tests/test_step04_events_recorded_at.py` (12 طريقة).
- `test_task003b_temporal_integrity.py` **لم** يُعدَّل من STEP04: diff-ه لا يحتوي `CommencementEvent`/`commencements=` ( references `recorded_at` فيه تخصّ F6 legacy operations، طبقة STEP02/03). طبقة STEP04 محصورة في الملفات المأذونة.

**قفل `query.py:99`.** `sed -n '99p'` = `        selection = provision_at(self.versions, provision_id, _coerce_date(legal_date), transaction_time)` — byte-identical لـ`HEAD:.../query.py:99`. لا إضافة/حذف سطر at 99. CASE12 يبقى إعفاءً وحيداً.

## 2. فحص ملف الاختبار سطراً سطراً مقابل §4.5

`test_step04_events_recorded_at.py` (12 طريقة): `test_ae1..test_ae5`, `test_ae6`, `test_ae7`, `test_ae8a/b/c/d`, `test_ae10`. A-E9 stays covered by existing CASE12 audit tests (not duplicated) — مطابق §2 amendment 3.

- أوراكل: `replay.provision("p1").uncertainty` (وليس `replay.uncertainty`). محقق في كل طريقة.
- الإدخال للمنتقِيَين: `replay.versions` + العمليات/الأحداث (raw). محقق (`provision_at(..., operations=ops, commencements=events)` و`TemporalQueryEngine(..., operations=ops, commencements=events)`).
- مساعدات imported only من `test_task003b_temporal_integrity` (`SYNTHETIC, T1, T2, T3, T4, base, op, prov`). محقق.
- `recorded_at=T3` للـreplay، `transaction_time=T3` (متطابق cutoff). محقق.
- A-E6 (matched cutoff) يكرّر A-E1/A-E2/A-E3 بـ`subTest` وي asserting `replay.uncertainty == direct.uncertainty == engine.uncertainty`. محقق.
- A-E2 ي asserting `version_chain[-1].legal_interval.start.value == date(2022,1,1)` (proof of exclusion). محقق.
- A-E7: naive → `ValueError` with exact message؛ +02:00 normalized to T3؛ events differing only in `recorded_at` unequal؛ hashable. محقق.
- A-E10: `ValueError` containing `None` and `commencements=()` over 5 endpoints؛ `()`/`[]` accepted. محقق.

### حكم لكل A-E (قيم حرفية §4.5)

| ID | replay | direct | engine | extra | verdict |
|---|---|---|---|---|---|
| A-E1 | `UNRESOLVED_AMENDMENT` | `UNRESOLVED_AMENDMENT`/`NONE` | same, reason `UNRESOLVED_AMENDMENT` | direct reason `UNRESOLVED_AMENDMENT` | PASS |
| A-E2 | `EXACT` | `EXACT`/`NONE`, version `p1@a1` | same | interval start 2022-01-01 both doors | PASS |
| A-E3 | `UNRESOLVED_AMENDMENT` | `UNRESOLVED_AMENDMENT`/`NONE` | same | distinguishes A from B | PASS |
| A-E4 | `EXACT` | `EXACT`/`NONE`, version `p1@a1` | same | p1 unaffected by p2 event | PASS |
| A-E5 | `UNRESOLVED_AMENDMENT` | `UNRESOLVED_AMENDMENT`/`CONFLICTING_SOURCES` | same | — | PASS |
| A-E6 | parity | parity | parity | matched cutoffs T1/T3/T4/None | PASS |
| A-E7 | model | — | — | naive ValueError; +02→T3; inequality; hashable | PASS |
| A-E8a | — | `MISSING_COMMENCEMENT`, date None | — | known_at=None → `KNOWN_COMMENCED` 2023-01-01 | PASS |
| A-E8b | — | `MISSING_COMMENCEMENT` | — | also missing with known_at=None | PASS |
| A-E8c | — | `KNOWN_COMMENCED` 2023-01-01 | — | boundary `>` inclusive (T3 cutoff) | PASS |
| A-E8d | `EXACT` | — | — | all p1 entries `KNOWN_COMMENCED` 2023-01-01; a1 status `KNOWN_COMMENCED` | PASS |
| A-E10 | — | `ValueError` | `ValueError` | message contains `None` and `commencements=()`; `()`/`[]` accepted | PASS |

A-E9: covered by existing `test_a12_6`/`test_a12_7`/`test_case12_production_selector_calls_must_pass_operations` (green). Not duplicated — مطابق §2 amendment 3.

## 3. مسوحات مستقلة (/tmp) — بدون لمس المستودع

أُجريت مسبارات مستقلة (ملفات `/tmp/probe_step04.py` و`/tmp/probe_ae8d*.py`) لتأكيد ما يلي:

- `recorded_at=None` يخفض البابين (A-E3): replay/direct/engine = `UNRESOLVED_AMENDMENT`. محقق.
- حدث بعد `known_at` (T4) مستبعد وEXACT مع فحص start للـchain (A-E2): `legal_interval.start.value == date(2022,1,1)` في replay/direct/engine. محقق.
- `unknown_date` (A-E1): `UNRESOLVED_AMENDMENT`/`NONE`. محقق.
- `conflicting` (A-E5): `UNRESOLVED_AMENDMENT`/`CONFLICTING_SOURCES`. محقق.
- هدف آخر (A-E4): p1 يبقى `EXACT`. محقق.
- حدث شرطي بتاريخ معروف: يبقى `KNOWN_COMMENCED`/`EXACT` في البابين و`commencement_of` (`condition` يبقى معلناً في `CommencementResult.condition`) — كما وُصف في §5 risk 2 (condition ignored by gate)، لا أكثر. محقق.
- `commencements=None` في المنافذ الخمسة (`version_at`, `provision_at`, `at_legal_time`, `instrument_at`, `TemporalQueryEngine`): `ValueError` containing `None` and `commencements=()`. `()` و`[]` مقبولة. محقق.
- `commencement_of` مع `known_at=None`/`T4`/`T3`: 
  - event recorded T4: `KNOWN_COMMENCED` (None/T4 cutoff)، `MISSING_COMMENCEMENT` (T3 cutoff).
  - event recorded None: `MISSING_COMMENCEMENT` في كلا cutoff.
  - event recorded T3 مع `known_at=T3`: `KNOWN_COMMENCED` (boundary `>` inclusive). محقق.

### A-E8d discriminator (توصيل replay)

أُزيل التوصيل مؤقتاً في نسخة `/tmp/step04_nowiring` (حذف `known_at=recorded_sys if _recorded_sys_explicit else None` من `record_commencement`) وأُعيد إنتاج A-E8d:
- نسخة موصولة (المستودع): entries `KNOWN_COMMENCED` 2023-01-01؛ a1 status `KNOWN_COMMENCED`.
- نسخة غير موصولة: entries `CONFLICTING` (None)؛ a1 status `CONFLICTING`.

التمييز مُنْتَج بوضوح: `KNOWN_COMMENCED` موصول مقابل `CONFLICTING` بلا توصيل. مطابق §4.5 A-E8d. (replay uncertainty تبقى `EXACT` في كلا الحالتين؛ المميّز هو status entries، كما في الاختبار.)

## 4. سجل عيوب

لا عيوب. (D-000: none.) كل A-E1..A-E10 (مع A-E8a/b/c/d) تطابق §4.5 حرفياً؛ `_require_commencements` boundary guard يعمل (fail-closed) على 5 منافذ؛ `query.py:99` byte-identical؛ CASE12 green.

ملاحظات (ليست عيوباً — risks §5 من Decision):
- `condition` ignored by gate (pre-existing): conditional event with known date stays `KNOWN_COMMENCED`/`EXACT`؛ conditional with `unknown_date=True` يبقى divergent (`UNKNOWN_COMMENCEMENT` vs `CONDITIONAL`). خارج النطاق، كما وُصف.
- filtered events lose provenance في `CommencementResult` (intended).
- boundary guard unmeasured in researcher simulation but covered now by A-E10.

## 5. توصية إغلاق

توصية: **إغلاق شريحة STEP04 (D5) — accepted**. 485 tests green (12 new)، CASE12 green، compileall OK، diff-check OK، قفل `query.py:99` محفوظ، لا تعديل اختبار قائم من STEP04، لا commit/push/PR. الملفات المعدّلة محصورة في المجموعة المأذونة (domain.py, commencement.py, temporal.py, amendments.py, query.py, test_step04_events_recorded_at.py + هذا التقرير). `NOT_READY_BLOCKED` و`OWNER_DATA_AND_EVIDENCE_GATE` غير مُلمَّسين.
