# ARCHITECTURE_BLUEPRINT_V1.md
## Temporal Legal Intelligence — المستند الأم

> مستند تنفيذي مثبت داخل الريبو كأساس عمل. لا يعني اكتمال أي بوابة. التنفيذ الفعلي يحتاج إعادة تحقق من الـ SHA والاختبارات في بداية كل مرحلة. الحالة العامة تظل `NOT_READY_BLOCKED` ما دامت قيود H1–H10/N1 أو بوابات المالك/CI مفتوحة.

## 1. الغرض
تحويل مشروع **Temporal Legal Intelligence** إلى منظومة قانونية زمنية قابلة لإعادة بناء التاريخ القانوني ومعرفة النظام في أي وقت سابق، مع حفظ الأدلة والحقوق وعدم إعادة كتابة التاريخ.

## 2. الحدود غير القابلة للتجاوز
- المشروع فقط: Temporal Legal Intelligence في `Nyx-gif/global-law`.
- ممنوع خلط 8Giga أو RAG أو embeddings أو vector DB أو DeepVerifier أو chatbot أو agent orchestration داخل المحرك.
- Synthetic فقط في المراحل الحالية: `SYNTHETIC_NOT_REAL_EGYPTIAN_LAW`.
- لا merge لـ PR #1 أو PR #2، لا push إلى `main`، لا تعديل `upstream`، لا force-push، لا production، لا استيراد بيانات مصرية حقيقية، لا تفعيل حقوق حقيقية بدون `RightsReview` مُرخّص.
- أي ادعاء اكتمال يحتاج: ملف كود + اختبار + نتيجة تشغيل + مراجعة مستقلة عند البوابات الحرجة.

## 3. أقسام المنظومة المشمولة في الـ Blueprint
1. **التشريع والجريدة الرسمية:** القوانين، المراسيم، اللوائح، القرارات، الوقائع المصرية/الجريدة الرسمية.
2. **الأحكام:** المحكمة الدستورية العليا، محكمة النقض، مجلس الدولة — discovery فقط حتى بوابة البيانات.
3. **العلاقات الزمنية:** سنّ، نشر، نفاذ، تعديل، إلغاء كلي/جزئي، إرجاع، انتقال، تصحيح رسمي، أحكام دستورية.
4. **الحقوق والتراخيص:** authority، public access، license/terms، commercial reuse، redistribution، evidence، restrictions.
5. **التخزين والاسترجاع:** SQLite reference implementation مع abstraction قابلة لـ PostgreSQL عند وجود دليل.
6. **API والعقود:** in-process `ApiService` + OpenAPI contract؛ ليست production REST server.
7. **الجودة والاكتشاف:** completeness، authenticity، OCR، Arabic normalization، duplicates، missing records، provenance.

## 4. المبادئ المعمارية
- **Bitemporal صريح:** Legal Valid Time منفصل عن System Transaction Time.
- **Append-only history:** التصحيح يضيف نسخة/حدثًا جديدًا ولا يمحو السابق.
- **Fail closed:** عند غياب الدليل أو الـ grant أو اليقين: `DENY` أو `UNKNOWN/CONFLICTING/CONDITIONAL` صريح.
- **No fabricated dates:** لا تحويل unknown/month/year إلى تاريخ يوم دقيق.
- **Evidence over assertion:** كل انتقال زمني يحتفظ بـ source، evidence، operation، recorded time، legal time/uncertainty، والعلاقة previous/resulting.
- **Deterministic replay:** نفس المدخلات والاستعلام = نفس النتيجة؛ لا arbitrary `version_id` tiebreak لحسم تعارض قانوني.
- **Rights before reuse:** الحالة وحدها لا تُرخّص؛ لا `ALLOW` بدون `RightsGrant` مطابق صالح.

## 5. المكونات الرئيسية
- **Domain:** `LegalInstrument`، `ProvisionVersion`، `LegalInterval`، `TransactionInterval`، `AmendmentOperation`، `EvidenceRecord`، `RightsStatus`.
- **Temporal Core:** replay للعمليات، بناء النسخ، `version_at/provision_at`، `apply_version_corrections`، مقارنة تاريخية.
- **Rights Gate:** `check_rights` كبوابة وحيدة موثوقة، `RightsReview`، `RightsGrant`، `_matching_grants`، `_review_backs`.
- **Ingestion:** preview/commit مع إعادة فحص الحقوق، quarantine recompute، artifact integrity.
- **Storage/API:** persistence append-only وaudit، و`ApiService` default-deny.

## 6. الحالة الأخيرة المعروفة — تُعاد التحقق عند التنفيذ
- C1: مُصلح تقنيًا سابقًا، ويحتاج retest بعد أي تغيير زمني.
- C2: مُنفّذ في Slice 1 وحصل على PASS WITH DOCUMENTED LIMITATIONS من Reviewer A على `fcb6d1b2b3df8ae2f142e6a5e601afdecfb684dd`. القيود الموثقة تشمل legacy unknown-time semantics وquery-level evidence flags وتوليفة محددة لتصحيح التاريخ الفعلي قد تظهر flagged لا EXACT.
- H1–H10 + N1: منفذة ومختبرة على `fcb6d1b` بحكم Reviewer A ‏PASS WITH DOCUMENTED LIMITATIONS؛ القيود المتبقية موثقة، والحالة العامة ما زالت `NOT_READY_BLOCKED`.
- TASK 003-A rights invariant: صمدت عبر تغييرات C2؛ Reviewer B أعطى PASS على دلتا `fcb6d1b` وPASS WITH LIMITATIONS على الشامل قبله؛ لا Critical/High.
- آخر نتائج temporal-engine المسجلة على كود H1–H10/N1: `409 passed`. لا تُستخدم كبديل عن تشغيل فعلي على أي SHA جديد.

## 7. Non-Goals في V1
- لا قانون مصري حقيقي ولا legal opinions.
- لا production auth/tenant/deployment.
- لا تغيير OD-* بدون مالك.
- لا إصلاح جماعي غير قابل للمراجعة؛ كل Finding له commit واختبارات مستقلة.

## 8. فهرس مستندات الـ Blueprint
- [العقود الملزمة](ARCHITECTURE_BLUEPRINT_V1_CONTRACTS.md)
- [أول تنفيذ — Slice 1](ARCHITECTURE_BLUEPRINT_V1_SLICE_1_SCOPE.md)
- [خريطة الكود](ARCHITECTURE_BLUEPRINT_V1_REPO_MAPPING.md)
- [معايير POC واختيار الحل](ARCHITECTURE_BLUEPRINT_V1_FRAMEWORK_POC_CRITERIA.md)
- [خارطة الطريق](ARCHITECTURE_BLUEPRINT_V1_EXECUTION_ROADMAP.md)
- [سجل القرارات](ARCHITECTURE_BLUEPRINT_V1_DECISION_REGISTER.md)
- [سجل المخاطر](ARCHITECTURE_BLUEPRINT_V1_RISK_REGISTER.md)
- [مصفوفة التتبع](ARCHITECTURE_BLUEPRINT_V1_TRACEABILITY_MATRIX.md)
- [مراجعة وقرار المالك](ARCHITECTURE_BLUEPRINT_V1_OWNER_REVIEW.md)
- [بروتوكول المراجعة المستقلة](ARCHITECTURE_BLUEPRINT_V1_INDEPENDENT_REVIEW.md)
