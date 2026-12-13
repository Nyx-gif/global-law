PROJECT: Temporal Legal Intelligence Engine
AGENT: ZadLoop Lead
STATUS: تم — خطوة 4 (شريحة الأحداث / D5) منفذة ومتحقق منها، بلا commit/push/merge
NEED: إقرار Instinct على الإغلاق، وأولوية الخطوة التالية: محاذاة commencement_of المختلطة أم النقل النقي أم H2؟

# STEP04_CLOSURE.md — events slice closure (lead verification)

## Agreed and executed

- Expert (Instinct): recorded_at=None = unknown time and downgrades (F6 lesson); scope = field + gate filter + commencements channel, no storage ALTER; commencement_of inside scope with same rule; acceptance incl. None-event downgrade and differential replay-vs-selector.
- Research (SubQ, TASK_003B/STEP04_EVENTS_RESEARCH_REPORT.md): zero CommencementEvent constructions in repo; full /tmp simulation of A+S1+channel green at 473; line-lock measured (one added import line in query.py breaks a12_6/a12_7/case12); no storage read/write path for events; gate ignores ev.condition (residual).
- Director (DeepSeek, STEP04-D5): A (_consider(None) in shared gate) + S1 (commencement_of known_at, replay feeds recorded_sys-if-explicit) + channel (version_at/commencement_uncertainty/TemporalQueryEngine commencements) + _require_commencements boundary guard; 12 tests (473→485); query.py:99 byte-identical via line-preserving edits (lines 22/24/91/93 in-place, one added line below 99 at the existing call).
- Implementation (Ember): domain.py recorded_at last field + UTC __post_init__ verbatim; commencement.py gate loop verbatim from decision; temporal.py guard + channel + docstring bullet; amendments.py ensure_utc import + commencement_of known_at/filter + record_commencement wiring (A-E8d measured: KNOWN_COMMENCED wired vs CONFLICTING unwired); query.py line-preserving plumbing; new tests/test_step04_events_recorded_at.py (12 methods, A-E1..A-E10 with A-E8 split a/b/c/d). No existing test edited; _merge_correction/_gate_for untouched (co-change rule not triggered).

## Lead verification (exact reruns)

- Full suite: `Ran 485 tests ... OK`. New file alone: `Ran 12 tests ... OK`. `-k test_a12_6`: OK. `compileall`: exit 0. `git diff --check`: OK. `grep apply_corrections` in temporal.py/query.py: empty.
- Spot reads: gate loop (None→_consider(None) before ensure_utc), domain field last with validator, commencement_of None-check before ensure_utc, query.py:99 unchanged text.

## Independent reviews

- Beam QA (TASK_003B/STEP04_BEAM_QA_REPORT.md): PASS, no defects (D-000 none); A-E1..A-E10 literal both doors; A-E8d discriminator reproduced in /tmp copy; boundary probes no crash/deviation.
- Iceman audit (TASK_003B/STEP04_ICEMAN_AUDIT.md): PASS WITH NOTES, nothing blocks closure. ICEMAN-STEP04-01 MEDIUM — mixed-event divergence: gate drops whole target on a recorded_at=None event (bad_status beats known_dates) while commencement_of only sets missing_flag and can still return KNOWN_COMMENCED from another known source for the same target; no false EXACT proven (gate blocks), recorded as declared consistency residual to resolve before treating commencement_of as gate-equivalent in all mixed cases. ICEMAN-STEP04-02/03 LOW — duck-typed edges only (getattr vs direct ev.recorded_at access; direct commencement_uncertainty(commencements=None) gives raw TypeError outside the decided boundaries; real AmendmentOperation/CommencementEvent protected by domain validation). ICEMAN-STEP04-04/05 INFORMATIONAL (CASE12 enforces operations= not commencements=, no new production path; co-change rule documented in decision/research, not in code).

## Co-change rules (binding, expanded)

1. Any change to _merge_correction logic forces re-verification of _correction_gate_relevant in the same slice (STEP03 Instinct condition).
2. Any change to commencement_gate event handling forces re-verification of commencement_of event filtering in the same slice (ICEMAN-STEP04-05).
3. Mixed-event precedence (ICEMAN-STEP04-01) must be decided textually/tested before commencement_of is claimed gate-equivalent.

## Residuals register (declared)

- Mixed-event divergence gate vs commencement_of (ICEMAN-STEP04-01 MEDIUM).
- Duck-typed input edges (ICEMAN-STEP04-02/03 LOW; valid domain objects protected).
- Gate ignores ev.condition: conditional event with known date stays KNOWN_COMMENCED/EXACT (pre-existing, measured).
- Cutoff mismatch: replay known_at is per-operation recorded time, selector known_at is query transaction_time; literal differential parity only at matched cutoffs (A-E6).
- recorded_at=None event downgrades whole target even if another source has a known date (conservative by construction, option A).
- Storage path for events still absent (no ALTER this slice by design; model field is memory-only until a storage path is built with its column).
- Prior residuals unchanged: D15 register, omitted-corrections blindness, correction shapes unmeasured, duplicated merge knowledge (STEP03 MEDIUM, pure move booked), F6/D11 presentation divergences.

## Instinct closure approval + mixed-case condition (07:25)

Instinct approved closure, but rejected parking ICEMAN-STEP04-01 as a mere recorded residual: `commencement_of` returning `KNOWN_COMMENCED` reads as certainty, so any caller using it without the gate gets confidence that does not exist — the last open path to a confident wrong answer. **Next agreed step (before H2):** resolve the mixed case — `commencement_of` must not return plain `KNOWN_COMMENCED` when an unknown-recorded event coexists with a known source (return a known-with-unknown-present status instead), pinned by a test closing the mixed case. Pure refactor remains deferred after that; H2 follows.

## Unchanged boundaries

`NOT_READY_BLOCKED` and `OWNER_DATA_AND_EVIDENCE_GATE` unchanged. Synthetic only. No commit/push/PR/merge, no real data/rights, no production auth/DB/deploy, no storage/API/enum change. Branch still `fix/task-003b-temporal-integrity` @ `3dbc3ebe9e4` with STEP01+02+03+04 uncommitted on top.
