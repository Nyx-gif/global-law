# ARCHITECTURE_BLUEPRINT_V1_TRACEABILITY_MATRIX.md
## مصفوفة التتبع — Traceability Matrix

| Req ID | المتطلب / Finding | التصميم | الكود المستهدف | اختبار الإثبات | المراجعة | Gate / الحالة |
|---|---|---|---|---|---|---|
| REQ-T01 | C1: intermediate transaction versions لا تختفي | Contracts §2 + Design | `amendments.py`, `temporal.py`, `domain.py` | C1 regression + query قبل/عند/بعد | Reviewer A | يُعاد اختباره بعد C2 |
| REQ-T02 | C2: تصحيحات لا تمحو المعتقد السابق | Contracts §3 + Slice 1 | `amendments.py`, `domain.py`, `temporal.py`, `storage.py` | `C2CorrectionHistory` (21 tests) + SQLite reopen | Reviewer A PASS WITH DOCUMENTED LIMITATIONS على `a9e4132` | `READY_WITH_DOCUMENTED_NONBLOCKING_LIMITATIONS` للبوابة الفرعية؛ العام ما زال `NOT_READY_BLOCKED` بسبب H1–H10/N1 وبوابات المالك |
| REQ-T03 | H1 Deferred commencement | Contracts §1 + Decision D-T05 | `amendments.py` | commencement reproduction/regression | Reviewer A | مفتوح |
| REQ-T04 | H2 Retroactive amendments | Contracts §1/§3 + D-T06 | `amendments.py`, `temporal.py` | retroactive combined-ops test | Reviewer A | مفتوح |
| REQ-T05 | H3 Inverted intervals | Contracts §4 + D-T07 | `domain.py`, `amendments.py` | invalid interval tests | Reviewer A | مفتوح |
| REQ-T06 | H4 Date precision | Contracts §1 + D-T04 | `domain.py`, `temporal.py`, `storage.py`, `api.py` | precision semantics + round-trip | Reviewer A | مفتوح |
| REQ-T07 | H5 Deterministic ordering | Contracts §2/§4 + D-T03 | `temporal.py`, `amendments.py` | tie-break/conflict-order tests | Reviewer A | مفتوح |
| REQ-T08 | H6 Conflicting versions | Contracts §4 + D-T09 | `amendments.py`, `temporal.py` | cross-source conflict tests | Reviewer A | مفتوح |
| REQ-T09 | H7 Partial repeal | Contracts §3 + D-T08 | `amendments.py`, `domain.py` | partial vs full tests | Reviewer A | مفتوح |
| REQ-T10 | H8 APPLIED honesty | Contracts §4 + D-T10 | `amendments.py` | applied-requires-mutation tests | Reviewer A | مفتوح |
| REQ-T11 | H9 Input status/idempotency | Contracts §4 + D-T10 | `amendments.py`, `storage.py` | invalid/already-applied tests | Reviewer A | مفتوح |
| REQ-T12 | H10 Correction linkage | Contracts §3 + D-T02 | `domain.py`, `amendments.py`, `temporal.py`, `storage.py`, `api.py` | persistence/snapshot/API tests | Reviewer A | مفتوح |
| REQ-T13 | N1 System-axis query correctness | Contracts §2 | `temporal.py` | legal=None system-time test | Reviewer A | مفتوح |
| REQ-R01 | No-grant ⇒ DENY | Contracts §5 | `source_registry.py` | rights grant invariant negative tests | Reviewer B | يحتاج تصديق SHA نهائي |
| REQ-R02 | Generic Approval لا يغني عن Grant | Contracts §5 | `source_registry.py`, `security.py` | approval bypass attempts | Reviewer B | يحتاج تصديق SHA نهائي |
| REQ-R03 | Import preview/commit recheck | Contracts §6 | `ingestion.py`, `evidence.py` | forged preview/quarantine/SHA tests | Reviewer B | يحتاج تصديق SHA نهائي |
| REQ-D01 | Source authority classification | Roadmap Phase 7 | docs/research فقط | evidence-backed matrix | Reviewer مناسب | `OWNER_DATA_AND_EVIDENCE_GATE` |
| REQ-D02 | Rights/licensing per source | Roadmap Phase 7 | research فقط | evidence register | Owner/authorized reviewer | بدون أي اعتماد حقيقي |
| REQ-Q01 | Data quality stages بلا قفزات صامتة | DQ framework | docs + synthetic checks | stage checklist | Reviewer حسب البوابة | لا import حقيقي |

## قاعدة التحديث
كل صف لا يصبح VERIFIED إلا عندما توجد في نفس الـ SHA: كود، اختبار ناجح، ومراجعة مطلوبة. أي تغيير لاحق يعيد فتح الصفوف المتأثرة.
