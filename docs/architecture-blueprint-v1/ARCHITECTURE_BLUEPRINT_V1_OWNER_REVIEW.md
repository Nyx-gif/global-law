# ARCHITECTURE_BLUEPRINT_V1_OWNER_REVIEW.md
## حزمة مراجعة وقرار المالك

> هذا المستند لا يطلب موافقة ضمنية. أي إجراء محجوز يبقى متوقفًا حتى قرار صريح.

## 1. القرار المطلوب لاحقًا — لا الآن افتراضيًا
| القرار | لماذا يلزم | الخيارات | التوصية عند اكتمال الأدلة |
|---|---|---|---|
| اعتماد التصميم الزمني لـ C2 | يثبت نموذج append-only والتوافق | اعتماد / تعديل / رفض | الاعتماد بعد POC واختبارات فشل ناجحة |
| Push branch للـ CI | CI على exact SHA مستحيل بدون دفع مُرخّص | عدم الدفع / دفع working branch فقط | الدفع للفرع العامل فقط عند اكتمال ما قبل CI |
| Merge PR | قرار مالك وحده | عدم الدمج / دمج بعد كل البوابات | لا دمج ما بقي Critical/High |
| بيانات مصرية حقيقية | تحتاج أصولًا وسلطة وحقوقًا مثبتة | تأجيل / discovery فقط / import مُرخّص لاحقًا | Discovery read-only أولًا |
| حقوق وتجاري | كل مصدر مستقل ويحتاج دليلًا | بقاء UNKNOWN/DENY / review مُرخّص | لا اعتماد بلا evidence + authorized review |
| مراجع قانوني | التعارضات والتفسيرات النهائية | تعيين مراجع / تأجيل | أي conflict حقيقي يبقى unresolved حتى المراجع |
| Production/external provider | auth/tenant/DB/ops والتزامات | تأجيل / بوابة إنتاج منفصلة | لا إنتاج من نجاح synthetic |

## 2. الأدلة التي يجب أن تُرفق قبل طلب أي قرار
- Full SHA والفرع.
- ملفات متغيرة وdiff ملخص.
- أوامر الاختبار ونتائجها على نفس الـ SHA.
- تقريرا Reviewer A وReviewer B على نفس الـ SHA.
- بقايا Critical/High صراحة، بلا تجميل.
- للبيانات/الحقوق: URL أصلي، ناشر، تاريخ استرجاع، دليل ترخيص/شروط، وتصنيف ثقة.

## 3. أثر الانتظار
- العمل المستقل الآمن يستمر: إصلاحات synthetic، اختبارات، discovery read-only، وتوثيق.
- ما يتوقف فقط: push/CI/merge/production/real import/real rights/legal resolution.
- الانتظار لا يضعف الأدلة؛ التعجيل بلا أدلة يضعف البوابات.

## 4. صيغة قرار المالك المتوقعة
```text
Decision:
Scope/SHA:
Approved actions:
Not approved:
Conditions:
Expiry/Review point:
```

## 5. الحالة الافتراضية
`OWNER_APPROVAL_REQUIRED` + `OWNER_DATA_AND_EVIDENCE_GATE` للمسارات المحجوزة. الحالة العامة للمشروع تبقى `NOT_READY_BLOCKED` ما دامت بوابات C2/H1–H10/N1 أو CI/merge مفتوحة.
