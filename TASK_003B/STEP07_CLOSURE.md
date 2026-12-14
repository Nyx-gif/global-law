PROJECT: Temporal Legal Intelligence Engine
AGENT: ZadLoop Lead
STATUS: تم — خطوة 7 (H2 / D8 + إصلاح F1) منفذة ومتحقق منها، بلا commit/push/merge
NEED: إقرار Instinct على الإغلاق، وأولوية التالية: النقل النقي لـapply_corrections أم مسار تخزين الأحداث؟

# STEP07_CLOSURE.md — H2 closure (lead verification)

## Agreed and executed

- Expert (Instinct): overlapping ranges are unorderable (range-start anchoring rejected — a year span is not Jan 1); change the public function itself to a PartialOrder (ordered + unorderable(cause) + total(strategy=...) requested by name); one engine with one parameter naming which date an operation takes, called by both public API and replay; conflict = same adjusted slot and order does not decide; unknown/conditional are visible unorderable causes, never silently last or dropped.
- Research (SubQ, TASK_003B/STEP07_H2_RESEARCH_REPORT.md): extraction of the adjusted engine measured byte-identical (19 replay scenarios, full suite); PartialOrder design with span-based before (end_excl(A) <= start(B)), EQUAL only for identical DAY, legal_order deciding only exact-equal dates and slot decisions; detect_conflicts v2 slot rule with H6 retained measurable at zero breakage (without H6 exactly one existing test breaks); single replay behaviour change retro_replace (both CONFLICT) as the approved cost of ambiguous→conflict.
- Director (DeepSeek, STEP07-D8): option (أ) with ten amendments — ADJUSTED public default, TIEBREAK-only totalization, pairwise unorderable, identical-effect exemption, UNKNOWN pairs unorderable-only (never conflicts), BEFORE_RECORD own cause, H6 kept on decided adjusted relations, aliases kept as total() wrappers, retro_replace change explicitly approved, STEP06 caller-audit integer recomputed in the same change. 30 tests (516→546).
- Implementation (Ember): amendments.py only — enums/PartialOrder/operation_ordering_date one engine with per-call gate cache threaded into replay's existing cache, order_operations returns PartialOrder (ADJUSTED default), sort/ordered_operations total() wrappers, detect_conflicts v2 (slot by baseline-text overlap approximation, SAME_SLOT_AMBIGUOUS/UNORDERABLE/INCOMPATIBLE kinds, H6 retained), commencement_of on NOMINAL+TIEBREAK, replay detect pre-pass ADJUSTED and application via operation_partial_order(...).total(TIEBREAK) with _adjusted_sort_key deleted; caller-audit allowlist line recomputed (1863→2157) in same change; three new test files (15+5+10). No existing test edited in meaning; gate/_merge_correction/query untouched (hash proofs).

## STEP07-F1 fix (Iceman MEDIUM, lead-dispatched follow-up)

Iceman found identical-effect operations on identical coarse spans (YEAR/MONTH) becoming SAME_SLOT_UNORDERABLE because the identical-effect exemption lived only on the EQUAL (DAY) branch. Fixed in the UNORDERABLE branch with the same _op_conflict_signature equality guard (zero line shift, commencement_of call remains at 2157), pinned by test_identical_effect_coarse_span_not_conflict (YEAR+MONTH identical → no conflict; differing new_text → exactly one SAME_SLOT_UNORDERABLE/OVERLAPPING_RANGE). Suite 546→547. Verified by lead rerun; no other behaviour touched (repeal-vs-repeal LOW left as declared residual).

## Lead verification (exact reruns)

- Full suite: `Ran 547 tests ... OK` (516 baseline + 30 STEP07 + 1 F1 fix). New STEP07 files: 30 passed (pytest) / conflicts file 11 after fix. Existing trio (task003b + owner_decisions + caller_audit): pass incl. H6 CONFLICTING_EFFECTIVE_DATES and a12_6 line-lock.
- Replay differential (lead rerun): baseline copy /tmp/step07_baseline vs current, behavioural projection (order/detect/conflicts dropped) → differences exactly ['retro_replace'], 18/19 identical; retro_replace hashes before 60dfbd9c…6ebe / after 2cbc374a…46e8 (before: replace APPLIED, retro CONFLICT, text "replaced"; after: both CONFLICT, text stays baseline).
- Diff surface vs baseline copy: src = amendments.py only; tests = 3 new STEP07 files + caller-audit allowlist line only. Gate/_merge_correction greps empty; KNOWN_WITH_UNKNOWN grep = 4 hits as before.

## Independent reviews

- Beam QA (TASK_003B/STEP07_BEAM_QA_REPORT.md): PASS, no defects; §7 literal (546/9189 subtests at review time), differential reproduced independently (18/19, retro_replace hashes identical to lead's), scope claims confirmed (diff -rq, fingerprints, _merge_correction sha, caller line 2157, 4 grep hits).
- Iceman audit (TASK_003B/STEP07_ICEMAN_AUDIT.md): PASS WITH NOTES, nothing blocks closure. STEP07-F1 MEDIUM (identical-effect coarse-span false conflict) — FIXED above per D8's standing identical-effect rule. LOW repeal-vs-repeal differing-signature conservative change remains declared. INFORMATIONAL: cache duplication between operation_ordering_date and _gate_for without current divergence; residuals (cutoff mismatch, BEFORE_RECORD span) documented in decision more than in code docstrings.

## Residuals register (declared)

- Slot overlap is a baseline-text identity/substring approximation (AmendmentOperation carries no offsets) — domain gap for a later position-reference design.
- UNKNOWN pairs are unorderable-only by policy (never conflicts); a same-slot unknown op does not block the known op in replay guards beyond its own NOT_APPLIED state.
- BEFORE_RECORD unorderable cause; gate span semantics for BEFORE_RECORD dates unchanged.
- Cutoff mismatch replay (per-op recorded) vs selector (transaction_time) — differential parity only at matched cutoffs.
- Repeal-vs-repeal differing-signature conservative conflicts (LOW, Iceman).
- Duplicated merge-route knowledge in the STEP03 narrow guard (MEDIUM debt) — pure apply_corrections move still booked as its own no-behaviour-change slice before any d2 comparison.
- Prior: events storage path absent; D15 register; omitted-corrections blindness; F6/D11 presentation divergences.

## Instinct closure approval + next-step conditions (11:27)

Instinct approved closure: policy is now recorded at the call site via total(strategy=...), and the single behaviour change (retro_replace both-CONFLICT) is the honest outcome when no rule decides. The Iceman identical-effect extension is endorsed. **Next step agreed: the pure apply_corrections move, now** (the 18/19 byte-identical safety net is strongest at this moment), under two conditions: (1) convert the 19 scenarios into golden fixtures (input → recorded output) BEFORE touching code — handwritten tests alone let a refactor slip uncovered behaviour; (2) zero behaviour change in the refactor commit — any bug found during it is recorded and fixed afterwards, never inside it. Refactor acceptance: output diff vs old behaviour is exactly the known 19 cases (18 identical + retro_replace's approved difference) and nothing else. Events storage path follows after the move (structure first, feature after).

## Unchanged boundaries

`NOT_READY_BLOCKED` and `OWNER_GATE` (OWNER_DATA_AND_EVIDENCE_GATE) unchanged. Synthetic only. No commit/push/PR/merge, no real data/rights, no production auth/DB/deploy, no storage/API change beyond the public ordering API return type in amendments.py. Branch still `fix/task-003b-temporal-integrity` @ `3dbc3ebe9e4` with STEP01–07 uncommitted on top; H2's retro_replace behaviour change is the single approved semantic delta beyond the new API surface.
