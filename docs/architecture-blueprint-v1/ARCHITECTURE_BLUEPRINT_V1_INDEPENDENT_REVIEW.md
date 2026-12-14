# ARCHITECTURE_BLUEPRINT_V1_INDEPENDENT_REVIEW.md
## المراجعة المستقلة — Independent Review Protocol

## قواعد عامة ملزمة
- المراجع read-only: لا يعدّل كودًا أو اختبارات أو مستندات أثناء المراجعة.
- المراجعة تكون على **exact SHA** مذكور كاملًا، مع branch وdiff scope.
- لا اعتماد على تقرير المنفّذ وحده؛ يجب إعادة التشغيل ومحاولة كسر الادعاءات.
- لا يُقال «Approved» إلا بعد تفتيش فعلي لـ SHA محدد.

## Reviewer A — Temporal Integrity
يُعيد إنتاج/فحص: C1، C2، H1–H10، N1/H3، bitemporal semantics، historical reconstruction، correction/replay، date precision، conflicts، interval integrity، snapshot/SQLite، API serialization.  
يقدّم لكل invariant: pass/fail، severity، file:line، reproduction، expected/actual، impact، required fix، verification evidence، residual risk، توصية نهائية.

## Reviewer B — Rights and Security
يُعيد فحص: no-grant DENY، generic Approval، direct transitions، authoritative gate، REUSE_PROHIBITED، snapshot/reload، legacy fail-closed، preview/commit recheck، artifact integrity، quarantine/allowed_formats/SHA/byte_length، scope matching، revocation/expiry، conflicting grants، audit، file safety، Git/CI integrity.  
يجرّب bypass attempts فعليًا، لا يكتفي بقراءة التوثيق.

## قالب كل Finding
```markdown
### [ID] العنوان
- Severity: CRITICAL/HIGH/MEDIUM/LOW/INFO
- File:line:
- Reproduction:
- Expected:
- Actual:
- Impact:
- Required fix:
- Verification test/evidence:
- Status: open/fixed-and-retested/accepted-limitation
```

## قواعد الإغلاق
- لا Critical/High مفتوح عند إعلان بوابة جاهزة.
- لو قُبل قيد، يُذكر rationale والخطر المتبقي صراحة.
- لو وُجد خلل: regression test أولًا، إصلاح منفصل، ثم إعادة مراجعة على SHA جديد.
- نجاح محلي لا يعني CI، وCI قديم لا يعني قبول SHA جديد.
