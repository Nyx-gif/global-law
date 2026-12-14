PROJECT: Temporal Legal Intelligence Engine
AGENT: ZadLoop Lead
STATUS: تم — خطوة 8 (النقل النقي / D9) منفذة ومتحقق منها، بلا commit/push/merge
NEED: إقرار Instinct على الإغلاق، وأولوية التالية: مسار تخزين الأحداث كما اتفقنا؟

# STEP08_CLOSURE.md — pure move closure (lead verification)

## Agreed and executed

- Expert (Instinct): two phases (helpers to temporal first, corrections.py second — no inverted dependency, no domain scatter); golden = full recorded JSON committed before any move (test never regenerates); no aliases (change the importing test; dated-removal alias only for a real external consumer); acceptance = import-direction test + orphans test + golden-before-move + zero behaviour diff; events storage path after the move (structure first, feature after).
- Research (SubQ, TASK_003B/STEP08_PUREMOVE_RESEARCH_REPORT.md): 17-symbol/453-line closure hash-identical to HEAD; phase 1 (6 helpers → temporal) and phase 2 variants A/B/C all simulated 547 OK + golden 19/19; golden projection fails on both injected mutants and is byte-identical across seeds; caller-audit prototype catches a planted caller; recommended (أ-B).
- Director (DeepSeek, STEP08-D9): (أ-B) amended — minimal 3-name temporal import in corrections, dataclasses+replace import in temporal (research omission corrected: without replace, _operation_dedup_key raises NameError on the duplicate-id path), golden plus commencement/resolver blocks, counts CP0 547 → CP1 548 → CP2 548 (pin 2103) → CP3 550 (pin 1707 expected from simulation), checkpoints proven by /tmp tree images + sha256 manifests (nothing staged/committed).
- Implementation (Ember, delivered state verified by lead after its final-report fault): CP1 golden fixture+test green pre-move (548); CP2 six helpers to temporal (pin recomputed); CP3 corrections.py owns resolver+types, amendments imports apply_corrections/_merge_correction internally with no __all__ re-export, test imports migrated to true homes, structural tests (import-direction + orphans) added. Final suite 550.

## Lead verification (exact reruns)

- Full suite: `Ran 550 tests ... OK`. STEP08 golden+boundaries alone: `Ran 3 tests ... OK`. Golden determinism: regenerated under PYTHONHASHSEED=12345 → identical sha256 (5354c8c1…) to the recorded fixture.
- Diff surface vs /tmp/step08_cp0_tree: src = amendments.py + temporal.py modified, corrections.py new; tests = 3 new STEP08 files + fixtures/scenarios/generator + import-line edits in the five permitted existing tests (final_closure, owner_decisions, step07 api/engine, step06 caller pin). The actual caller-audit line is 1666, not the simulation-estimated 1707 — the pin equals the grepped value and the audit is green (recorded deviation of estimate, not of rule).
- Direction proofs: corrections.py has no amendments import; amendments.py defines neither apply_corrections nor _merge_correction; query.py:99 unchanged; _merge_correction source sha256 unchanged (67011eec…).

## Independent reviews

- Beam QA (TASK_003B/STEP08_BEAM_QA_REPORT.md): PASS, no functional defects; 550/550, golden read-only and deterministic, fails on planted deviation in /tmp copy, probe byte-identical baseline-vs-current (zero behaviour diff), scope/fingerprints confirmed, orphan scan catches a planted orphan. One accepted finding STEP08-FIND-1 (pin 1666 vs estimated 1707 — pin equals grepped value, no fix).
- Iceman audit (TASK_003B/STEP08_ICEMAN_AUDIT.md): PASS WITH NOTES, nothing blocks closure. All 17 moved symbol bodies byte-identical to CP0 (AST SHA256 per symbol, no ensure_utc substitutions); DAG sound (corrections never loads amendments, temporal never loads corrections/amendments, amendments imports internally with no re-export); golden read-only/deterministic (5354c8c1 under seeds 0/12345, projection covers replay+order+conflicts+commencement+resolver); manifest 45 files: 38 identical + exactly the 7 permitted STEP08 differences. LOW: STEP03_CLOSURE co-change reference still named amendments.py for _merge_correction (content unchanged, gate not triggered) — corrected by lead trivial doc edit at closure time. INFORMATIONAL: __module__/repr/pickle change declared; STEP06 audit literal-getattr gaps (STEP06 LOW) unchanged; co-change rule documented in decisions, not code-enforced.

## Ember attempt fault (recorded honestly)

The implementation attempt faulted (model failed to generate response) during final checks without a final report. The delivered tree was verified directly by the lead (suite, golden, determinism, diff surface, direction greps) and independently by Beam and Iceman above; no claim in this closure rests on the missing Ember report. Checkpoint evidence (CP0 image/manifests in /tmp/step08_cp0*) was produced by Ember before the fault and used by both reviewers.

## Residuals register (declared)

- Golden does not cover renumbered/moved paths (the 19 probe scenarios contain no RENUMBER/MOVE operations; fields present but empty).
- _CORRECT_EFFECTIVE_FROM dead constant left in place (separate change).
- Correction/Conflict __module__ changed (repr/pickle payloads; no in-repo storage path pickles them).
- STEP06 caller-audit literal-getattr gaps (LOW, zero current impact) and line-pin fragility by design (fail-loud).
- Co-change rules remain decision-documented, not code-enforced (ICM-STEP06-02).
- Prior: gate ignores ev.condition; cutoff mismatch; D15 register; omitted-corrections blindness; F6/D11 presentation divergences; events storage path absent (next agreed step).

## Instinct closure approval + recorded gaps (13:10)

Instinct approved closure, endorsing verification on the tree over the implementer's report. **Explicit gap recorded:** the move's completeness and byte-identity are proven, but nothing can prove no observation was made and lost in the implementer crash — there is no record of implementer notes (لا يوجد سجل لملاحظات المنفذ), stated explicitly rather than assumed empty. **Step 9 agreed: events storage path**, with one pre-design condition: `recorded_at` must be a first-class indexed column, because "what did we know at T" is a query, not a filter — without the index every knowledge query becomes a full scan with post-filtering and gate correctness depends on each path filtering correctly, precisely what the gate exists to prevent. Shape test of the refactor: if the events path builds with zero duplicated ordering/commencement logic the refactor was real; if it needs a second path, that is information about the abstraction, not a justification for a second path.

## Unchanged boundaries

`NOT_READY_BLOCKED` and `OWNER_GATE` (OWNER_DATA_AND_EVIDENCE_GATE) unchanged. Synthetic only. No commit/stage/push/PR/merge (per D9 §8 the future commit shape is checkpoint A golden → phase 1 → phase 2, separately reviewable, none authorized here), no real data/rights, no production auth/DB/deploy. Branch still `fix/task-003b-temporal-integrity` @ `3dbc3ebe9e4` with STEP01–08 uncommitted on top; zero behaviour change in this slice by golden proof.
