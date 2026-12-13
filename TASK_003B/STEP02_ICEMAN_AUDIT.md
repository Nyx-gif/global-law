PROJECT: Temporal Legal Intelligence Engine (global-law / temporal-engine)
AGENT: Iceman Contributor (Security / Architecture Audit, STEP02 H1/D3)
STATUS: تم — مراجعة مستقلة read-only مكتملة؛ لا تعديل كود/اختبارات
NEED: لا شيء من المالك

# STEP02_ICEMAN_AUDIT.md — H1/D3 commencement uncertainty (independent audit)

## النطاق والحدود

- مراجعة أدلة فقط (قراءة + أوامر تحقق). لم أعدّل أي ملف مصدر/اختبار/وثيقة قائمة، ولم أنشئ commit/push/PR.
- الملف الوحيد المُنشأ هو هذا التقرير: `global-law/TASK_003B/STEP02_ICEMAN_AUDIT.md`.
- مرجع القرار: `TASK_003B/STEP02_DIRECTOR_DECISION.md` (§4.1 نقل البوابة، §4.3 قيم/أسبقية، §4.4 بابان وبقايا R-H1-EVENTS/R-H1-INPUTS، §7 مخاطر، §8 تحقق).
- سياق STEP01 غير committed موجود في نفس الـdiff مقابل HEAD (F6/D2/D2b: `operations`/`_require_operations`/`_legacy_operation_precedes`/F6 blocks/اختبارات F6 في `test_task003b_temporal_integrity.py`). هذا التقرير يميّز طبقة STEP02 ويذكر تفاعلها مع STEP01 فقط حيث يؤثر على السلامة.

## أوامر التحقق المُعاد تشغيلها (حرفياً)

| الأمر | النتيجة |
|---|---|
| `PYTHONPATH=temporal-engine/src python3 -m unittest discover -s temporal-engine/tests` | `Ran 454 tests in 0.675s` / `OK` |
| `PYTHONPATH=temporal-engine/src python3 -m unittest discover -s temporal-engine/tests -p 'test_step02_h1_uncertainty.py' -v` | `Ran 15 tests in 0.007s` / `OK` (15/15) |
| §8.1 cycle proof `commencement` | `commencement: domain-only OK` (`temporal_engine.temporal` و`temporal_engine.amendments` غير محمّلين) |
| §8.1 cycle proof `temporal` | `temporal: no amendments import OK` |
| §8.1 alias identity | `amendments aliases: single implementation OK` (`_commencement_gate is commencement_gate`, `_legal_date_kind is legal_date_kind`, `CommencementStatus is CommencementStatus`) |
| probe هوية alias الرابعة | `COMMENCEMENT_TYPES alias: True` أيضاً (بالإضافة للأربعة المطلوبة ضمنياً) |
| `test_a12_6_exactly_one_exemption_on_real_tree` (ضمن baseline) | PASS ضمن الحزمة الكاملة؛ و`query.py:99` ثابت (انظر أدناه) |

## تمييز طبقة STEP02 عن STEP01 (داخل نفس diff)

- STEP02 المؤكد: `temporal-engine/src/temporal_engine/commencement.py` (جديد، 131 سطر)، نقل/alias في `amendments.py`، `commencement_uncertainty` + `_BAD_COMMENCEMENT` + كتلة H1 في `temporal.py` + import `CommencementEvent`/`commencement` في `temporal.py`، كتلة H1 + توسيع import line 24 في `query.py`، و`tests/test_step02_h1_uncertainty.py` (جديد).
- STEP01 (غير committed، خارج حكم STEP02): `operations` parameter + `_require_operations` + `_legacy_operation_precedes` + F6 blocks في `temporal.py`/`query.py`، وتعديلات `tests/test_task003b_temporal_integrity.py` (+399، أصناف `F6DirectVersionAtLegacyDowngrade`/`F6Case12AuditV2`/`F6D2bOperationsNone` فقط).
- تداخل سطري متوقع: `query.py:24` يجمع رموز STEP01 (`_legacy_operation_precedes`, `_require_operations`) ورموز STEP02 (`commencement_uncertainty`, `ensure_system_time`) في سطر import واحد بديل (لا إضافة أسطر فوق 99).

## سجل الملاحظات (مصنّف)

### ICM-S02-001 — INFORMATIONAL
**الموضوع:** استبدال `ensure_system_time` بـ`ensure_utc` في وقوعين داخل `commencement_gate` المنقول (مطابق سلوكياً للمدخلات الصالحة؛ اختلاف نوع الاستثناء للمدخلات المشوهة فقط).
**الدليل:**
- HEAD (`git show HEAD:.../amendments.py`) كان يستدعي `ensure_system_time(op_recorded)` في موقعين: شرط `known_at` (سطر 1268 في HEAD) وإضافة `known_recorded` (سطر 1271 في HEAD).
- النسخة المنقولة `temporal-engine/src/temporal_engine/commencement.py:114,117` تستدعي `ensure_utc(op_recorded)` في الموقعين كليهما. لا وقوع ثالث.
- `domain.ensure_utc` (`domain.py:64-67`) ترفض naive بـ`ValueError("datetime must be timezone-aware")` وتُطبّع aware إلى UTC. `temporal.ensure_system_time` (`temporal.py:150-166`) ترفض naive بـ`NaiveDatetimeError` (يغلف `ValueError`) وتُطبّع aware إلى UTC؛ كما ترفض `None`/non-datetime. سلوك القيم datetime الصحيحة (aware UTC/offset) متطابق.
- `AmendmentOperation.__post_init__` يفرض `recorded_at` timezone-aware (`domain.py`): بناء/`replace` بـnaive يرفع `ValueError: AmendmentOperation.recorded_at must be a timezone-aware datetime` (مُثبت بprobe).
- البوابة تحرس `op_recorded is not None` قبل الاستدعاء (`commencement.py:114`)، لذلك مسار `None -> UnknownSystemTimeError/AttributeError` غير قابل للوصول.
- delta المتبقي (مشوه/duck-typed فقط): naive recorded_at يعطي الآن `ValueError` بدل `NaiveDatetimeError`; non-datetime يعطي `AttributeError` بدل `TypeError` (مُثبت بprobe على `SimpleNamespace`). كلاهما fail-loud. لا يوجد التقاط `NaiveDatetimeError/UnknownSystemTimeError` داخل `amendments.py` أو `commencement.py` (`grep` = لا نتائج).
**الأثر:** لا انحراف سلوكي لأي `AmendmentOperation` صالح/مُنشأ. الفرق محصور بنوع استثناء على مدخلات غير صالحة لا يمررها مسار البناء الطبيعي.
**الحكم:** INFORMATIONAL (لا يمنع الإغلاق).

### ICM-S02-002 — INFORMATIONAL
**الموضوع:** نص قرار §4.1 ذكر "edit واحد" وسمّى سطر 1268 فقط، بينما التغيير الصحيح كان في وقوعين.
**الدليل:** قرار §4.1: "The one edit inside the moved body..." مع ذكر 1268؛ HEAD يظهر وقوعين (1268 و1271). التنفيذ غيّر الاثنين (`commencement.py:114,117`). ملاحظة المهمة نفسها مُبلّغة في سياق المهمة ("Ember وثّق الثاني").
**الأثر:** لا أثر كودي؛ القرار النصي أقل دقة من التنفيذ الصحيح.
**الحكم:** INFORMATIONAL.

### ICM-S02-003 — INFORMATIONAL
**الموضوع:** `CommencementEvent` مستورد في `temporal.py` لكنه غير مستخدم.
**الدليل:** `temporal.py:40` يستورد `CommencementEvent` من `.domain`؛ لا استخدام آخر للاسم في الملف (`grep` يُرجع السطر 40 فقط). قرار §5.3 طلب هذه الإضافة صراحة.
**الأثر:** لا دورة/لا سلوك/لا API؛ import زائد ميت فقط.
**الحكم:** INFORMATIONAL.

### ICM-S02-004 — INFORMATIONAL
**الموضوع:** `commencement_uncertainty` دالة عامة بالاسم (غير `_`)، غير مُصدّرة في `temporal.__all__`، وبدون تحقق `None`/عناصر داخلي.
**الدليل:** `temporal.py:695-726` تعريف عام؛ `__all__` لا يحتويها (`probe: False/[]`). استدعاء مباشر بـ`operations=None` يعطي `TypeError: 'NoneType' object is not iterable`؛ عنصر مشوه يعطي `AttributeError` من البوابة. الحدود الفعلية (`version_at` يستدعي `_require_operations` عند `temporal.py:971` قبل H1؛ `TemporalQueryEngine.__init__` يستدعي `_require_operations` عند `query.py:93`) تمنع `None` في المسارين المدققين.
**الأثر:** fail-loud لكن برسالة أقل تحديداً عند إساءة استخدام مباشرة خارج الحدود؛ نفس نمط `_legacy_operation_precedes` غير المصدّر أيضاً.
**الحكم:** INFORMATIONAL.

### ICM-S02-005 — INFORMATIONAL
**الموضوع:** residual R-H1-EVENTS مسمّى صراحة في الكود؛ R-H1-INPUTS موصوف بالعقد لكن بدون اسم الـresidual في الكود.
**الدليل:** `temporal.py:708-710` يذكر "No `commencements` argument in slice 1..." و"see R-H1-EVENTS" ويمرر `()` للبوابة. `temporal.py:965-969` و`version_at` docstring يذكران "operations should be the *effective* (post-correction) set..." (عقد R-H1-INPUTS) لكن لا يذكران المعرّف `R-H1-INPUTS`. القرار §4.4 يعرّف الاثنين.
**الأثر:** الصدق السلوكي موجود (fail-safe direction موصوف)؛ قابلية التتبع النصي لـR-H1-INPUTS أضعف قليلاً داخل الكود.
**الحكم:** INFORMATIONAL.

### ICM-S02-006 — INFORMATIONAL (pre-existing / STEP01 context, not STEP02 regression)
**الموضوع:** عدم اتساق `reason` بين البابين في حالات F6/أدلة (موجود قبل STEP02).
**الدليل:** probe مستقل: حالة F6 (`legacy recorded_at=None`) تعطي `direct.reason='PARTIALLY_RECONSTRUCTED'` و`engine.reason='ok'` مع أن كلاهما `uncertainty=PARTIALLY_RECONSTRUCTED`. السبب: `temporal.py:1256` يشتق reason من uncertainty النهائي؛ `query.py:195-196,227` يحدّث reason فقط في فرع H1 ولا يحدّثه في فروع F6/الأدلة. قرار STEP01 §2.5 وثّق هذه المفارقة صراحة واعتبرها خارج النطاق.
**الأثر:** STEP02 لم يُفاقمها؛ STEP02 ضبط reason لـH1 في البابين بشكل صحيح (CASE 1 يثبت `reason == UNRESOLVED_AMENDMENT` على البابين).
**الحكم:** INFORMATIONAL / pre-existing.

## إجابات أسئلة التدقيق الستة (بالدليل)

### 1) سلامة النقل (التحويل الحرفي + ensure_utc)

- **مطابقة حرفية للجسم:** التعريفات الأربعة (`_COMMENCEMENT_TYPES/COMMENCEMENT_TYPES`, `CommencementStatus`, `_legal_date_kind/legal_date_kind`, `_commencement_gate/commencement_gate`) منقولة حرفياً مع إعادة التسمية الخاصة→عامة داخل الوحدة الجديدة فقط، واستبدال الاستدعائين الداخليين للاسم الخاص إلى العام. لا منطق إضافي. (مقارنة `git show HEAD:...` مع `commencement.py`.)
- **الوقوعان:** كلا استدعاءَي `ensure_system_time(op_recorded)` في HEAD (1268، 1271) أصبحا `ensure_utc(op_recorded)` (`commencement.py:114,117`). لا ثالث. (ICM-S02-001)
- **سلوك recorded_at naive:** على `AmendmentOperation` صالح غير قابل للوصول لأن `__post_init__`/`replace` يرفضان naive. على مدخل مشوه fail-loud (نوع استثناء مختلف فقط). 
- **عناصر ليست AmendmentOperation تمر للبوابة؟** البوابة/selector لا يفحصان النوع؛ أي عنصر يمر ويُفحص بالسمات. نقص سمة => `AttributeError` fail-loud (probe: `CommencementEvent` كعملية => `AttributeError 'CommencementEvent' object has no attribute 'operation_type'`؛ object() => `AttributeError`). لا مسار صامت.

### 2) الدورة والحدود

- `commencement.py` يستورد `domain` + stdlib فقط (`commencement.py:10-24`). §8.1 يثبت عدم تحميل `temporal`/`amendments` عند import commencement.
- `temporal.py` يستورد `domain` و`commencement` فقط في هذا الشأن (`temporal.py:38-66`)، ولا يستورد `amendments`. §8.1 يثبت ذلك.
- `amendments.py` يحتفظ بالأسماء الداخلية عبر aliases الأربعة (`amendments.py:75-85`) وكلها `is` لنفس الكائن. لا استيراد عكسي.
- لا I/O/شبكة/حالة عالمية قابلة للتغيير: فقط `frozenset` وثوابت Enum وتعريفات دوال.

### 3) سلامة القرار

- **لا يرفع EXACT أبداً:** H1 يُطبّق فقط تحت `uncertainty == UncertaintyStatus.EXACT` (`temporal.py:1235`, `query.py:219`) ولا يعيّن إلا `UNRESOLVED_AMENDMENT` (عبر `commencement_uncertainty` الذي لا يعيد إلا UNRESOLVED_AMENDMENT أو None).
- **لا يتجاوز F6/الأدلة:** direct door: evidence/unknown-boundary/conflict تُعيّن non-EXACT قبل F6؛ F6 عند 1228-1233 يسبق H1 عند 1235-1242؛ H1 مشروط بـEXACT. engine: evidence كـelif ثم F6 كـelif ثم H1 كـ`if` مستقل مشروط بـEXACT (`query.py:197-229`).
- **conflict_status لا يُرفع إلا عند CONFLICTING gate:** `commencement_uncertainty` يعيد `(UNRESOLVED_AMENDMENT, CONFLICTING_SOURCES)` فقط عندما `status is CONFLICTING` (`temporal.py:723-726`)؛ البوابات الأخرى السيئة تُعيد `NONE`. البوابة نفسها لا تُنتج حالات سيئة غير `{UNKNOWN_COMMENCEMENT, CONDITIONAL, CONFLICTING}`.
- **reason override محدود بفرع H1 (engine):** `query.py:227` داخل `if _gate_uncertainty is not None`. direct door يشتق reason من uncertainty النهائي (`temporal.py:1256`) فيُعكس H1 تلقائياً.
- **winner=None:** direct door محمي بـ`winner is not None` (`temporal.py:1235`)؛ engine بـ`version is not None` (`query.py:219`). كما أن مسار no-winner يعطي uncertainty non-EXACT أصلاً.

### 4) تسرب معرفة زمنية / R-H1-EVENTS / R-H1-INPUTS

- **known_at في البابين:** direct door يمرر `known_at=t` حيث `t` هو `ensure_system_time(transaction_time)` أو `None` عند غياب transaction_time (`temporal.py:978-981,1237`). engine يمرر `ensure_system_time(transaction_time) if transaction_time is not None else None` (`query.py:223-224`). كلاهما يطابق "لا فلتر عند None" الموثّق.
- **لا تسرب T2→T3:** إذا transaction_time=T2 مقيد، known_at=T2 (لا None)؛ البوابة تستبعد عمليات recorded_at>T2 (`commencement.py:114-116`). CASE 6 يثبت ذلك (direct+engine @T2 يبقيان EXACT). إذا transaction_time=None فذلك يعني "لا قيد زمني" وليس "قيد T2"؛ النتيجة محافظة (قد تُنزل EXACT) وليست تسريباً.
- **wrappers:** `provision_at`/`at_legal_time`/`at_system_time`/`version_at_legal_time`/`version_at_transaction_time` تمرر `transaction_time` و`**kwargs` (بما فيها operations) إلى `version_at` (`temporal.py:1267-1335`). لا إسقاط.
- **engine line 99:** لا يزال يمرر transaction_time خاماً لـ`provision_at` بدون operations (`query.py:99`)؛ H1 في engine يعمل على `self.operations` منفصلاً (مطابق لنمط F6).
- **R-H1-EVENTS:** مذكور صراحة في `commencement_uncertainty` docstring ويمرر `()` للبوابة (`temporal.py:708-716`)؛ البوابة تحتفظ ببارامتر `commencements` لأن replay يحتاجه. صادق.
- **R-H1-INPUTS:** العقد موصوف ("effective (post-correction) set") في `version_at` docstring (`temporal.py:965-969`)؛ الكود لا يطبق تصحيحاً داخل selector/engine H1 ويمرر القائمة الخام. صادق سلوكياً؛ اسم residual غير مذكور في الكود (ICM-S02-005).

### 5) المتانة

- عناصر مشوهة: fail-loud (AttributeError/TypeError/ValueError حسب الحالة)؛ لا تحويل صامت إلى EXACT. فرق نوع الاستثناء عن المسار القديم محصور بمدخلات غير صالحة (ICM-S02-001).
- `commencement_uncertainty` واجهة عامة بالاسم لكنها غير مُصدّرة في `__all__` وتفترض حدوداً صالحة مثل `_legacy_operation_precedes` (ICM-S02-004). استخدامها الفعلي داخل الحدود فقط.

### 6) لا تبعيات/شبكة/أسرار/تخزين/API جديدة؛ هوية CommencementStatus

- لا imports جديدة غير stdlib/domain/commencement داخل الطبقة المعنية؛ لا I/O/شبكة/تخزين/مفاتيح/مسارات API.
- `from temporal_engine.amendments import CommencementStatus` يُعيد نفس كائن `temporal_engine.commencement.CommencementStatus` (`is True`)، و`amendments` ما زال يعرّض `_commencement_gate/_legal_date_kind/_COMMENCEMENT_TYPES/CommencementStatus` كأسماء وحدة.

## مخالفة قرار/تسريب/نقطة كسر محتملة

- **لا مخالفة قرار تمنع الإغلاق.** التنفيذ يطابق D3: نقل حرفي + بديل ensure_utc في الموقعين، H1 بعد F6 وتحت حارس EXACT، known_at=transaction_time، لا بارامتر commencements، لا enum/حقل/تخزين جديد، line 99 ثابت، لا تعديل اختبار قائم.
- **لا تسريب زمني T3→T2 مُثبت** في المسارات المفحوصة.
- **نقطة كسر محتملة (غير مُفعّلة):** استدعاء مباشر خارج الحدود لـ`commencement_uncertainty` بمدخلات مشوهة يعطي fail-loud أقل وصفاً (ICM-S02-004)؛ وR-H1-INPUTS/R-H1-EVENTS يبقيان فجوات معروفة/مصرّح بها (fail-safe أو خارج شريحة 1).

## الحكم النهائي (قابلية إغلاق الشريحة)

**لا يوجد ما يمنع إغلاق STEP02-D3 (H1 slice 1) من منظور هذا التدقيق الأمني/المعماري.**

- لا نتائج CRITICAL / HIGH / MEDIUM / LOW. كل الملاحظات INFORMATIONAL (وملاحظة واحدة pre-existing).
- الأدلة المؤكدة: 454/454 OK، 15/15 STEP02 OK، §8.1 cycle+alias proofs OK، line 99 ثابت، H1 مقيد بـEXACT وبعد F6/الأدلة، known_at مربوط بـtransaction_time بدون مسار تسريب T2 مُقيّد، نقل البوابة مكافئ دلالياً للمدخلات الصالحة.
- البقايا المصرّح بها تبقى كما هي (وليست تراجعاً): R-H1-EVENTS، R-H1-INPUTS، R4 over-downgrade conservatism، compare_versions_at_dates presentation، وquirk reason في engine لفروع F6/أدلة (pre-existing).
