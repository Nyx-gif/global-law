PROJECT: Temporal Legal Intelligence Engine
AGENT: ZadLoop Lead
STATUS: تم — خطوة 3 (H1 slice 2 / D4) منفذة ومتحقق منها، بلا commit/push/merge
NEED: إقرار Instinct على الإغلاق، وأولوية الخطوة التالية: refactor نقل apply_corrections أم شريحة الأحداث أم H2؟

# STEP03_CLOSURE.md — H1 slice 2 closure (lead verification)

## What was agreed and executed

- Expert (Instinct): preferred (b) move+resolve now; rejected broad guard and ValueError; events separate slice; differential replay-vs-selector acceptance.
- Research (SubQ, TASK_003B/STEP03_H1S2_RESEARCH_REPORT.md): measured D0–D15 — replay maps apply_corrections output back to ORIGINAL ops (merged fields discarded), so (b) as specified creates false EXACT in D3/D4/D5 and loses F6 in D12; broad guard false-downgrades D7/D13; narrow target-scoped known_at guard (d1) is the only measured option with zero false EXACT.
- Director (DeepSeek, STEP03-D4): (d1) now — narrow guard inside commencement_uncertainty AFTER the gate, always (UNRESOLVED_AMENDMENT, NONE), recorded_at=None treated as known at cutoff; (b) rejected as specified on measured counterexamples, move booked as separate pure-refactor slice; literal enum equality rejected for EXACT-parity + register {D15} with ReplayedProvision oracle; zero query.py changes (line-lock test_a12_6).
- Implementation (Ember): temporal.py only — _correction_gate_relevant verbatim from D4 §6.1 + 2 guard lines after the gate/first slice's checks; new tests/test_step03_h1s2_correction_parity.py (19 tests: D0–D15 pins both doors + door parity + no-false-EXACT + register exactly {D15}). No existing test edited; query.py sha256/diff fingerprints unchanged for this slice; no apply_corrections in selector.

## Lead verification (exact reruns)

- New harness: `Ran 19 tests ... OK`. Full suite: `Ran 473 tests ... OK` (454 + 19). `-k test_a12_6`: OK. `compileall`: exit 0. `grep apply_corrections` in temporal.py/query.py: empty.
- Independent lead probes during review: alias/audit probes from STEP02 remain green within the 473.

## Independent reviews

- Beam QA (TASK_003B/STEP03_BEAM_QA_REPORT.md): PASS, no defects; D0–D15 literal both doors, edge probes (missing target, recorded_at=None at T2, retarget-only, empty payload, chains, correction-on-correction) no unexpected crash; D11 pin honest (selection-level conflict before gate, guard EXACT-only).
- Iceman audit (TASK_003B/STEP03_ICEMAN_AUDIT.md): PASS WITH NOTES, nothing blocks closure. ICM-S03-005 MEDIUM — duplicated _merge_correction knowledge without a maintenance link (future divergence risk; booked debt from D4 §5.1, to be removed by the pure-refactor slice before any correction-surface expansion). ICM-S03-001 LOW — D4 decision table §4.3 mis-pins D11 (both doors are CONFLICTING_SOURCES uncertainty+conflict, measured; replay provision UNRESOLVED_AMENDMENT) and mis-attributes its survival to gate-first; corrected by erratum addendum §9 appended to STEP03_DIRECTOR_DECISION.md by lead. ICM-S03-003/004 LOW — duck-typed-only payload/identity edges (protected for real AmendmentOperation by domain __post_init__ coercion); ICM-S03-002 INFORMATIONAL.

## D11 deviation (accepted, documented)

Implementation pins measured D11 values (both doors CONFLICTING_SOURCES uncertainty and conflict) instead of D4 table's UNRESOLVED shorthand. Hard invariants hold (door parity, no false EXACT, register {D15}); fixing the underlying selection-conflict presentation is outside this slice. Erratum recorded in the decision file §9.

## Residuals register (declared)

- D15 sole conservative over-downgrade (register exactly {D15}).
- Omitted-correction blindness (caller must pass the corrections; same class as gate CASE 2).
- recorded_at=None corrections treated as known at cutoff (conservative; replay fallback can differ when its recorded time was not explicit).
- Unmeasured correction shapes (retarget-only without type/date fields, correction-of-correction partial knowledge, invalid/cyclic corrections, multi-provision chains).
- Gate-only conflict status: correction-introduced conflicts report UNRESOLVED_AMENDMENT/NONE.
- Events unguarded: CommencementEvent has no recorded_at in this slice (separate slice).
- Duplicated merge-route knowledge (ICM-S03-005 MEDIUM): pure-refactor move of apply_corrections (454 lines, no behaviour change) booked before any d2 comparison.
- Pre-existing: F6/enum divergences vs replay (D8/D12 PARTIALLY, D11 CONFLICTING), compare_versions_at_dates presentation, engine reason quirk for F6/evidence branches.

## Instinct closure approval + co-change rule (06:09)

Instinct approved closure, accepting the measured override of its (b) preference. **Co-change rule (binding for future slices):** any change to `_merge_correction` merge logic (corrections.py since STEP08; amendments.py before it) must re-verify `_correction_gate_relevant` (temporal.py) in the same commit/slice — the guard mirrors merge-route knowledge and will otherwise decay silently. Next agreed step: **events slice** (recorded_at on CommencementEvent + gate known_at filtering + selector/engine commencements channel), explicitly before H2; the pure apply_corrections move is postponed (moving delicate merge logic now is riskier than deferring it).

## Unchanged boundaries

`NOT_READY_BLOCKED` and `OWNER_DATA_AND_EVIDENCE_GATE` unchanged. Synthetic only. No commit/push/PR/merge, no real data/rights, no production auth/DB/deploy, no storage/API/enum change. Branch still `fix/task-003b-temporal-integrity` @ `3dbc3ebe9e4` with STEP01+02+03 uncommitted on top.
