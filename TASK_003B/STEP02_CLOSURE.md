PROJECT: Temporal Legal Intelligence Engine
AGENT: ZadLoop Lead
STATUS: تم — خطوة 2 (H1 slice 1 / D3) منفذة ومتحقق منها، بلا commit/push/merge
NEED: أولوية Instinct للخطوة التالية: H1 slice 2 (events/inputs) أم H2 أم conditional-from-origin؟

# STEP02_CLOSURE.md — H1 slice 1 closure (lead verification)

## Agreed design and execution

- Expert (Instinct, Telegram): option (c) split — query-time decision from passed operations, same gate function as replay (no copy); first slice = late-delay path only; 5 acceptance criteria; NO_VERSION vs UNVERIFIED_VERSION must stay distinguishable by enum, not bool/float.
- Research (SubQ, TASK_003B/STEP02_H1_RESEARCH_REPORT.md): pinned case reproduced (replay UNRESOLVED_AMENDMENT vs provision_at EXACT); write-time field on ProvisionVersion would stamp EXACT on the lying version (bump happens after write); final-state stamp leaks T3 into T1/T2 queries; gate extraction ~98 lines to a shared home; no NO_VERSION enum exists — existing pair (version, uncertainty) is the carrier.
- Director (DeepSeek, STEP02-D3): option (c) decision-only; gate moved verbatim to new commencement.py (domain-only, DAG domain ← commencement ← temporal ← amendments, query → temporal); R-bad predicate (downgrade only on CONDITIONAL/CONFLICTING/UNKNOWN gate at known_at=transaction_time); downgrade to UNRESOLVED_AMENDMENT (+CONFLICTING_SOURCES iff gate CONFLICTING), only while EXACT and after F6/evidence guards, both doors; Instinct acceptance (4) reinterpreted as CASE 4b only (4a/B known delays stay EXACT — a known late delay is knowledge, not uncertainty); no commencements parameter in slice 1 (CommencementEvent has no recorded_at — residual R-H1-EVENTS); no new enum in slice 1 (pair + 3 serialization/pair tests mandatory; enum costed as deferred derived property).
- Implementation (Ember): commencement.py new (131 lines, verbatim move, ensure_utc in both occurrences — documented deviation from the decision's single mention, necessary to avoid an undefined name/cycle); amendments.py aliases preserve internal names (identity `is` verified); temporal.py commencement_uncertainty + H1 block after F6; query.py H1 block in _from_selection with reason override only in the H1 branch, line 24 extended only (query.py:99 unmoved, test_a12_6 green); new test_step02_h1_uncertainty.py (15 tests: 12 acceptance + 3 pair/serialization). No existing test edited; STEP01 hunks untouched.

## Lead verification (exact reruns)

- §8.1 cycle/identity proofs: `commencement: domain-only OK`, `temporal: no amendments import OK`, `amendments aliases: single implementation OK`.
- `PYTHONPATH=temporal-engine/src python3 -m unittest discover -s temporal-engine/tests -p 'test_step02_h1_uncertainty.py'` → `Ran 15 tests ... OK`.
- `PYTHONPATH=temporal-engine/src python3 -m unittest discover -s temporal-engine/tests` → `Ran 454 tests ... OK` (439 baseline + 15 new).
- `python3 -m compileall -q temporal-engine/src temporal-engine/tests` → exit 0.

## Independent reviews

- Beam QA (TASK_003B/STEP02_BEAM_QA_REPORT.md): PASS, no defects; all CASES pass on both doors with literal values; probes (empty/non-PENDING/INVALID/other-target/tx=None/known_at one second before T3) no crash/deviation; verbatim move, 4 aliases identity, query.py:99 fixed, a12_6 OK.
- Iceman audit (TASK_003B/STEP02_ICEMAN_AUDIT.md): PASS with INFORMATIONAL notes only (ICM-S02-001..006: ensure_utc exception-type delta on malformed input only; decision text named one occurrence, implementation correctly changed both; unused CommencementEvent import mandated by D3 §5.3; commencement_uncertainty public name fail-loud outside boundaries; R-H1-INPUTS described by contract in docstring without the residual name in code; pre-existing engine `reason` quirk for F6/evidence branches, not worsened). First Iceman attempt faulted (server error, no file); re-dispatched clean and completed — recorded as the attempt evidence.

## Residuals register (declared, not hidden)

- R-H1-EVENTS: CommencementEvent-only targets can still be false EXACT in the selector (events have no recorded_at; slice 1 passes () to the gate).
- R-H1-INPUTS: selector receives caller's raw operations, replay receives correction-resolved effective_ops; documented contract requires the effective set; divergence direction is fail-safe (extra uncertainty) except a corrected-away commencement op over-downgrades. **Instinct closure condition (04:40):** this residual is the same defect class as F6 — a fix that only works if the caller cooperates — so the next slice must carry a guard that catches a caller passing raw (unresolved) inputs, or the false EXACT remains reachable. Next agreed step is H1 slice 2 (events/inputs guard), explicitly not H2 and not conditional-from-origin.
- Conditional-from-origin beyond the late path, delay-at-base-start edge, correction-after-delay conflict, R3 boundary: unchanged residuals.
- R4 conservatism: R-bad is target-level and date-insensitive (replay parity), so a conditional delay downgrades queries legally before it could bite.
- compare_versions_at_dates presentation and engine `reason` quirk for F6/evidence branches: pre-existing, unchanged.
- Deferred enum: VersionGap derived property (NO_VERSION / UNVERIFIED_VERSION) costed in D3 §4.5, not implemented in slice 1.
- Record-side field on ProvisionVersion + storage/ALTER: deferred by D3, not rejected forever.

## Unchanged boundaries

`NOT_READY_BLOCKED` and `OWNER_DATA_AND_EVIDENCE_GATE` unchanged. Synthetic only. No commit/push/PR/merge, no real data/rights, no production auth/DB/deploy. Branch still `fix/task-003b-temporal-integrity` @ `3dbc3ebe9e4` with STEP01+STEP02 uncommitted on top.
