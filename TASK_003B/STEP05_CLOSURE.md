PROJECT: Temporal Legal Intelligence Engine
AGENT: ZadLoop Lead
STATUS: تم — خطوة 5 (الحالة المختلطة / D6) منفذة ومتحقق منها، بلا commit/push/merge
NEED: إقرار Instinct على الإغلاق، وتأكيد أولوية H2 التالية بعد إغلاق آخر باب للرد الواثق الخاطئ

# STEP05_CLOSURE.md — mixed commencement closure (lead verification)

## Agreed and executed

- Expert (Instinct): new enum value (never reuse UNKNOWN_COMMENCEMENT), triggered by ANY missing_flag, known date stays visible, NOT_YET+unknown takes the new status too, events recorded after the cutoff never count as unknown.
- Research (SubQ, TASK_003B/STEP05_MIXED_RESEARCH_REPORT.md): full /tmp simulation — enum line + ~20-line branch keeps 485/485 green, zero existing tests pin the mixed case, gate never produces the new value (grep + return-set proof), missing_sources costed (18 lines) and judged diagnostic deferrable, side observations (instrument-unknown never sets missing_flag; INVALID commencement op divergence; NPA-over-missing) flagged for the director.
- Director (DeepSeek, STEP05-D6): single value KNOWN_WITH_UNKNOWN_COMMENCEMENT after COMMENCED alias; trigger = today's missing_flag unchanged (events recorded_at=None/unknown_date/unknown-kind, commencement ops without new_effective_date any status, amendment section; instrument unknown does NOT trigger — R1); earliest known date retained; reasons literal; CONFLICTING unchanged first; missing_sources deferred; 11 tests (AC1–AC11 incl. INVALID divergence pin and gate-never-emits invariant).
- Implementation (Ember): commencement.py enum + gate docstring sentence verbatim; amendments.py missing_flag branch inside `if known_dates:` after chosen/assert and before as_of_legal, verbatim from D6 §6.2, + commencement_of docstring sentence; new tests/test_step05_mixed_commencement.py (11 methods, literal values, oracle discipline from prior slices). No _merge_correction/_gate_for/gate-logic touch (co-change rules not triggered); no other file touched.

## Lead verification (exact reruns)

- Full suite: `Ran 496 tests ... OK` (485 + 11). New file alone: `Ran 11 tests ... OK`. `-k test_a12_6`: OK. `compileall`: exit 0. `git diff --check`: OK.
- Spot reads: branch block (missing_flag → new status with chosen date, conditional reason; as_of_legal branch after), enum placement, grep proof (single construction site amendments.py:1352; definition commencement.py:42; two mandated docstring mentions).

## Independent reviews

- Beam QA (TASK_003B/STEP05_BEAM_QA_REPORT.md): PASS, no defects; AC1–AC11 literal both-status reads, edge probes (missing target, retarget-only, empty payload, chains) no crash/deviation; gate byte-identical logic except docstring; a12_6 green.
- Iceman audit (TASK_003B/STEP05_ICEMAN_AUDIT.md): PASS WITH NOTES, nothing blocks closure. ICM-STEP05-03 MEDIUM (pre-existing R1, not a STEP05 regression): instrument-unknown never sets missing_flag (comment promises missing-only-if-nothing-known, code sets nothing) while amendment-unknown does — instrument-unknown + known source still returns KNOWN_COMMENCED in commencement_of; gate does not see instrument fields so no selector false EXACT is proven, but commencement_of alone can still read as certainty from this adjacent source. ICM-STEP05-01 LOW (latent): if the gate ever emitted the new status, _BAD_COMMENCEMENT/commencement_uncertainty would fail open (allow EXACT-side pass-through) — unreachable today (single construction site + AC10 invariant); replay side is fail-closed. ICM-STEP05-02 LOW: CommencementResult.missing does not include the new status (returns False; no callers today — semantic trap for future consumers). ICM-STEP05-04 LOW: recorded_at=None events are skipped before provenance collection (event_ids/evidence/source/condition not gathered) — the new status carries no trace of the causing event; intended/documented decision-side, undocumented in code. INFORMATIONAL: R3 ops-filter divergence (conservative only in AC11 direction), co-change rule documented in decisions/research only.

## Practical closure condition discharged here (Iceman)

R1 (instrument-unknown never triggers), R3 (ops status/validation/conflict filtering divergence vs gate), and R6 (CommencementResult.missing excludes the new status) remain DECLARED residuals, and the following warning is binding on future slices: **do not add KNOWN_WITH_UNKNOWN_COMMENCEMENT to the gate's return set, its bad-status rank, or _BAD_COMMENCEMENT** — today it is a commencement_of analysis status only; adding it gate-side without a fail-closed AUDIT of both consumers (commencement_uncertainty fail-open today, replay fail-closed) converts these latent notes into a live defect. Breaking any of R1/R3/R6 or this warning in a later slice requires its own decision + tests.

## Co-change rules (current register)

1. Any _merge_correction change forces _correction_gate_relevant re-verification in the same slice (STEP03).
2. Any commencement_gate change forces commencement_of re-verification in the same slice (STEP04/STEP05, ICM-STEP05-06 — documented in decisions, not yet code-enforced).
3. Any change to missing_flag sources in commencement_of forces re-check of the KNOWN_WITH_UNKNOWN branch and AC1–AC11.

## Residuals register (declared)

- R1 instrument-unknown never triggers (ICM-STEP05-03 MEDIUM, pre-existing).
- R2 NPA beats missing with no known date (pre-existing).
- R3 ops filtering divergence incl. INVALID-op conservative case AC11 (ICM-STEP05-05 INFORMATIONAL).
- R4 conditional knowledge + known date still KNOWN_COMMENCED (gate more conservative); condition preserved in field.
- R5 date semantics differ by design (gate latest safe vs commencement_of earliest known).
- R6 CommencementResult.missing excludes new status (ICM-STEP05-02 LOW); event_ids omit recorded_at=None events (ICM-STEP05-04 LOW).
- Latent fail-open if gate ever emits new status (ICM-STEP05-01 LOW) — warning above.
- Prior: D15 register, omitted-corrections blindness, merge-knowledge duplication (STEP03 MEDIUM, pure move booked), events storage path absent, cutoff mismatch.

## Instinct closure approval + R1 condition (08:16)

Instinct approved closure, but rejected parking R1 as a mere residual: instrument-unknown is the same false certainty from another door (missing_flag never set → KNOWN_COMMENCED on a law whose starting instrument is unknown; age does not make it acceptable). **Step 6 (binding, before H2):** close R1 at the instrument resolution point — unknown ⇒ missing_flag (or a dedicated INSTRUMENT_UNKNOWN status if cleaner) — with one pinning test, approximately STEP05-sized. H2 follows only after R1, because H2 is ordering/conflict logic that reads commencement dates, and a date built on an unknown instrument entering ordering as certainty would corrupt ordering silently. Warning direction corrected by Instinct: the danger is not adding the new status to the gate, it is a consumer reading commencement_of without knowing the instrument may be unknown — convert to a test: inventory commencement_of callers, and any new consumer must pass through the gate or handle the unknown statuses (CI-guarded, CASE12-style).

## Unchanged boundaries

`NOT_READY_BLOCKED` and `OWNER_DATA_AND_EVIDENCE_GATE` unchanged. Synthetic only. No commit/push/PR/merge, no real data/rights, no production auth/DB/deploy, no storage/API/enum-beyond-one-value change. Branch still `fix/task-003b-temporal-integrity` @ `3dbc3ebe9e4` with STEP01–05 uncommitted on top.
