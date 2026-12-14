# ARCHITECTURE_BLUEPRINT_V1_EXECUTION_ROADMAP.md
## خارطة طريق التنفيذ — Temporal Legal Intelligence

## قواعد عامة
- مسارات متوازية بملفات غير متداخلة؛ لا وكيلان يعدّلان نفس الملف معًا.
- كل مرحلة تنتهي بأدلة: أوامر اختبار، SHA، ملفات متغيرة، حالة بوابات.
- بوابات المالك لا توقف العمل المستقل الآمن؛ تتوقف فقط الإجراءات المحجوزة.

## Phase 0 — Baseline Verification
**الخطوات:** تثبيت branch وHEAD الكامل، remotes، working tree، PR #1/#2، CI المرتبط بكل SHA، قراءة التقارير والمراجعات، تشغيل baseline tests، توثيق الفروق بين local وCI.  
**المخرج:** Baseline Verification موثق.  
**البوابة:** لا تعديل كود قبل اكتمالها.

## Phase 1 — Launch Parallel Workstreams
- **A:** تصميم وإصلاح C2.
- **B:** إعادة إنتاج H1–H10 وإصلاحها تباعًا.
- **C:** Rights revalidation read-only ثم إصلاح عند ثبوت خلل فقط.
- **D:** Egyptian data discovery read-only.
- **E:** Rights/licensing research بدون أي اعتماد حقيقي.
- **F:** Data quality framework على synthetic/authorized samples فقط.
- **G:** Synthetic golden expansion.
- **H:** Engineering/API/security residuals بعد التحقق أنها ما زالت مفتوحة.

## Phase 2 — Temporal Design Review
إكمال `TASK_003B_TEMPORAL_DESIGN` والإجابة عن: النموذج الحالي، سبب فقدان النسخ الوسطى، إعادة كتابة التاريخ، كفاية الـ schema، أصغر تغيير متماسك، توافق السجلات القديمة، snapshot، الترتيب الحتمي، توافق API، migrations، واختبارات الإثبات.  
**البوابة:** لا refactor واسع قبل اعتماد التصميم داخليًا.

## Phase 3 — C2 Remediation
Reproduction tests فاشلة أولًا، ثم تنفيذ append-only، ثم C1 regression، ثم integration tests.

## Phase 4 — H1–H10 Remediation
لكل Finding: reproduction مستقل، root cause، أقل إصلاح، regression test، فحص أثره على C2 والبقية. ترتيب مقترح: H3/N1 بعد تثبيت النموذج، ثم H1/H2/H7، ثم H4/H5/H6، ثم H8/H9/H10 المرتبطة بالتصحيح والحالة.

## Phase 5 — Integration Testing
Full temporal-engine suite، اختبارات rights، snapshot/reload، SQLite reopen، deterministic replay، OpenAPI validation، compile checks، `git diff --check`.

## Phase 6 — Independent Reviews
- Reviewer A: C1/C2/H1–H10/N1 على exact SHA.
- Reviewer B: Rights/security/ingestion على نفس الـ SHA.
أي Critical/High جديد يعود لمسار الإصلاح ثم إعادة مراجعة.

## Phase 7 — Egyptian Research Consolidation
توحيد B/C/F في حزمة اكتشاف: authority matrix، coverage، missing documents، accessibility، inventory، rights assessment، evidence register. **بدون import وبدون تغيير حقوق.**

## Phase 8 — Engineering and Operations Completion
Residuals الموثقة فقط بعد إعادة التحقق: typed Language/SourceType، applicable period، audit، API/OpenAPI، pagination، error models، backup/restore synthetic، safe file handling، secrets hygiene، runbook drafts.

## Phase 9 — Release Readiness Package
13-stage roadmap status + 17-point readiness + executive status، مع فصل صريح بين: engineering، data، rights، legal validation، production، integration readiness. لا دمج score واحد مضلل.

## Phase 10 — Owner Handoff
حزمة قرارات: ما هو جاهز للمراجعة، ما يحتاج push/CI/merge، ما يحتاج بيانات/حقوق/مراجع قانوني/إنتاج. إيقاف الإجراءات المحجوزة فقط.

## مخرجات كل مرحلة
`branch + full SHA + changed files + test commands/results + reviewer findings + remaining blockers`.
