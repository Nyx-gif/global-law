PROJECT: Temporal Legal Intelligence Engine
AGENT: ZadLoop Lead
STATUS: تم — خطوة 6 (قفل R1 / D7) منفذة ومتحقق منها، بلا commit/push/merge
NEED: إقرار Instinct على الإغلاق، وتأكيد H2 كخطوة تالية

# STEP06_CLOSURE.md — R1 closure (lead verification)

## Agreed and executed

- Expert (Instinct): no new status — any missing_flag from any door refuses certainty; detail goes in the cause (measurable); explicit caller ban via allowlist (gate-passage is not statically testable); acceptance incl. symmetry test and a property test over all inputs.
- Research (SubQ, TASK_003B/STEP06_R1_RESEARCH_REPORT.md): 9072-combination simulation — base has 798 KNOWN_COMMENCED violations all sourced INSTRUMENT_UNKNOWN; minimal else-flag fix leaves 320 (known,unknown) due to the existing break; full-symmetric reaches 0 but widens flags ((known,conflicting)→CONFLICTING); sym_uo (no break, first known wins, second date examined for unknown only) reaches 0 violations at 11 lines with 496 green; unified reason-codes break 6 STEP05 pins, instrument-suffix breaks AC4 under sym, missing_causes field breaks 0; caller-audit prototype green today and catches a planted caller.
- Director (DeepSeek, STEP06-D7): option (ج) amended — sym_uo exact loop; missing_causes tuple field with one code per section populated at all seven returns (no-info deliberately ()); invariant missing_flag ⇔ causes != (); dedup key includes missing_causes; reasons unchanged (M0); symmetry test honest table; property test 9072 combos; caller audit allowlist (file,line,callee,reason) recomputed after edits; N=20 (496→516); commencement.py/temporal.py/query.py/domain.py untouched; pre/post hash proof required.
- Implementation (Ember): amendments.py only — field + set + .add at every missing_flag site + sym_uo instrument block verbatim + causes in all seven returns + dedup key; four new test files (instrument_unknown 10, symmetry 2, property 1×9072 subTests 0.177s, caller_audit 7 with allowlist line 1863 recomputed). No existing test edited; _merge_correction sha256 and all seven forbidden-file hashes identical before/after; query.py:99 unchanged.

## Lead verification (exact reruns)

- Full suite: `Ran 516 tests ... OK` (496 + 20). Four new files alone: `Ran 20 tests ... OK`. `compileall`: exit 0. `git diff --check`: OK.
- Hash-object of the seven forbidden files matches Ember's recorded before/after values exactly; grep commencement_of( in src = def (1184) + allowlisted call (1863) only; query.py grep empty; KNOWN_WITH_UNKNOWN in commencement.py = enum + docstring only.

## Independent reviews

- Beam QA (TASK_003B/STEP06_BEAM_QA_REPORT.md): PASS, no defects; all §7 commands literal; AC/instrument/symmetry/property/audit groups pass; independent probes (/tmp, incl. 2000-combo property sample with a different generator and a planted caller caught by the audit) confirm behaviour; hashes match.
- Iceman audit (TASK_003B/STEP06_ICEMAN_AUDIT.md): PASS WITH NOTES, nothing blocks closure. ICM-STEP06-01 LOW — caller-audit scanner misses two literal-getattr forms (module imported without alias; Attribute object as first argument) although the string is literal; direct Attribute is caught and current impact is zero (no production caller exists). ICM-STEP06-02 INFORMATIONAL — no code-level co-change link between amendments.py:1184 and commencement.py (rule documented in decisions/research only). ICM-STEP06-03 INFORMATIONAL (pre-existing RES-3) — BEFORE_RECORD with value=None classifies KNOWN then trips `assert chosen.value is not None`; reproduced, declared excluded from the property generator. Confirmed: sym_uo loop semantics, causes invariant on all seven returns, dedup key, recursive scanner with stale/duplicate/empty-reason/star failures (line pin 1863 fail-loud by design), property generator independent of production classification code (BEFORE_RECORD exclusion declared), fingerprints identical to Beam's.

## Practical closure condition discharged here (Iceman)

RES-1..RES-8 and the STEP05 warning remain declared and binding: do not add KNOWN_WITH_UNKNOWN_COMMENCEMENT to the gate's return set, rank, or _BAD_COMMENCEMENT without auditing both consumers (commencement_uncertainty would fail open today; replay is fail-closed) — ICM-STEP06-01 is the latent form of that warning on the audit side. Breaking any residual or this warning in a later slice requires its own decision + tests.

## Co-change rules (current register)

1. Any _merge_correction change forces _correction_gate_relevant re-verification in the same slice (STEP03).
2. Any commencement_gate change forces commencement_of re-verification in the same slice (STEP04/05; still decision-documented, not code-enforced — ICM-STEP06-02).
3. Any missing_flag source change in commencement_of forces re-check of the KNOWN_WITH_UNKNOWN branch, missing_causes invariant, symmetry and property tests in the same slice.
4. Any new commencement_of caller in src/ must land its allowlist entry in the same commit or CI fails (STEP06 audit).

## Residuals register (declared)

- ICM-STEP06-01 audit literal-getattr forms missed (LOW, zero current impact).
- ICM-STEP06-02 co-change rule not code-enforced (INFORMATIONAL).
- RES-3 BEFORE_RECORD assert risk (INFORMATIONAL, pre-existing, reproduced by Iceman).
- Prior: gate ignores ev.condition; cutoff mismatch replay-vs-selector; D15 register; omitted-corrections blindness; duplicated merge knowledge awaiting the pure move (STEP03 MEDIUM); F6/D11 presentation divergences; events storage path absent.

## Instinct closure approval + H2 opening condition (09:48)

Instinct approved closure (all six criteria covered; property test over 9072 stronger than the requested symmetry test; caller inventory is now CI with an allowlist line). The getattr LOW is accepted as-is: the scanner need not be complete, it must fail loudly on idiomatic forms — the two missed forms require non-idiomatic writing, there is no production caller, and the audit's value at zero current cost is its existence. **Next step agreed: H2**, opening with one definition question that must be settled before any code: what does "before" mean when dates overlap or one of them is a range rather than a point? A forced total order over partial information is the same disease as false EXACT on another axis (a sorted commencement key yields a deterministic but wrong order, silently). H2 therefore starts from an explicit partial order with a visible unorderable state, not a total order imposed on incomplete data.

## Unchanged boundaries

`NOT_READY_BLOCKED` and `OWNER_GATE` unchanged (OWNER_DATA_AND_EVIDENCE_GATE). Synthetic only. No commit/push/PR/merge, no real data/rights, no production auth/DB/deploy, no storage/API change beyond the one additive result field. Branch still `fix/task-003b-temporal-integrity` @ `3dbc3ebe9e4` with STEP01–06 uncommitted on top.
