PROJECT: Temporal Legal Intelligence Engine
AGENT: ZadLoop Lead
STATUS: تم — خطوة 11 (الخانة البنيوية / D12) منفذة ومتحقق منها، بلا commit/push/merge
NEED: إقرار Instinct على الإغلاق، وأولوية البقايا التالية

# STEP11_CLOSURE.md — structural slot closure (lead verification)

## Agreed and executed

- Expert (Instinct): slot identity must not depend on literal OCR text (the dangerous direction is the silently missed conflict); separate segments, not one normalized string (a read-time parser becomes a second identity home); containment is a relation, not identity (equal or containing slots with undecided order conflict); unaddressed operation = unknown slot with a visible third state SLOT_UNKNOWN beside conflict/no-conflict — text fallback and whole-slot fallback both rejected with reasons; backfill by attempted derivation with address_source EXPLICIT/DERIVED always recorded, failures visibly NULL, never overwriting EXPLICIT; DERIVED-based conflicts provisional; acceptance includes the OCR pair, a text-matching mutant, the reverse pair, and the containment pair.
- Research (SubQ, TASK_003B/STEP11_SLOT_RESEARCH_REPORT.md): /tmp simulation measured every variant — deleting text identity breaks 17–19 units and 4/19 golden scenarios; the labelled hold (V6) is the only variant with zero legal change (provisions/versions identical, status labels only); non-blocking unknown (V7) proven to apply overlapping INSERT and wholesale REPLACE pairs silently; derivation sources measured empty (0/35 operations, 0 in all fixtures/payload/references); hybrid H6 (V10) zero extra breaks; label normalization itself needed (٥ vs 5 would read DISJOINT).
- Director (DeepSeek, STEP11-D12): V6 shape approved — SlotAddress ordered segments (article<paragraph<item<letter) with construction-time label normalization (NFKC + Arabic-Indic digits→ASCII + trim + casefold), paired AddressSource, () explicit whole-target distinct from None, repeal whole-target by kind; v3 rule (EQUAL/CONTAINS same slot, shared-level mismatch disjoint, gap UNKNOWN not wildcard, existing order table consulted only at its old decision points, repeal absorbs unknown); SLOT_UNKNOWN/*_PROVISIONAL holds as POSSIBLE_CONFLICT + UNRESOLVED through the single existing gate; textual identity deleted; hybrid H6; seven meaning-preserving test migrations; golden regeneration bounded to four enumerated scenarios; two storage columns with NULL/() codec distinction; no derivation engine or DERIVED writer this slice (measured yield 0/35).
- Implementation (Ember, two attempts): first attempt stopped correctly at STEP11-FIND-1 per §6.3 — test_h6_retained_on_adjusted_dates (outside the seven-method migration list) failed its NOMINAL assertion ('SLOT_UNKNOWN' != 'SAME_SLOT_AMBIGUOUS') because the decision's hybrid-H6 preservation claim held only for the ADJUSTED branch; lead reproduced the failure and authorized a bounded eighth migration by erratum (same explicit address on a/b, assertions untouched, delay op untouched); correction attempt completed steps 6–7. Final suite 595.

## Lead verification (exact reruns)

- Full suite: `Ran 595 tests ... OK` (582 + 13; decision expected 594 passed + 1 skipped = same 595 collected, measured repo baseline was 582 passed with no visible skip — count difference is presentation, total identical).
- Golden: compared regenerated fixture against the pre-slice backup — changed scenarios exactly [recorded_order, retro_replace, same_slot, year_precision] (the four enumerated), and the legal projection (provisions/versions/order/renumbered/moved/commencement + applications[0]/[3:]) identical for all 19. Pin grep = 1727 = ALLOWED. `git diff --check` clean.

## Independent reviews

- Beam QA (TASK_003B/STEP11_BEAM_QA_REPORT.md): PASS, no defects (first Beam attempt faulted on upstream_unavailable with no file; redispatch completed cleanly); 595/9236, targeted 32, A12 7, golden four-scenario/five-path diff reproduced, OCR mutant reproduced in /tmp, reverse + containment pairs pass, storage round-trip (NULL/()/segments) and old-DB open verified, scope confined to the eight Q6.1 files.
- Iceman audit (TASK_003B/STEP11_ICEMAN_AUDIT.md): PASS WITH NOTES, nothing blocks closure. STEP11-LOW-01: the eighth migration sits outside the decision's seven-method list without an in-code exception comment — accepted here as a documented exception (semantics and assertions unchanged; unaddressed-H6 coverage remains in test_task003b_temporal_integrity and the unchanged h6_baseline golden scenario; no logic change requested). INFORMATIONAL: normalization invariant bypassable only by frozen-object tricks (storage decode rebuilds and normalizes); UNKNOWN+BEFORE/AFTER is deliberate and structurally safe (repeal-before-text cannot be UNKNOWN); no automated mixed-state test (probed instead — decided beats possible, possible holds without applying); _op_conflict_signature remains textual as effect-exemption, declared; compare() does not flatten POSSIBLE_CONFLICT (pre-existing, causes no wrong application).

## Residuals register (declared)

- Hybrid H6 still groups unaddressed operations by old_text (text residue by design); mixed addressed/unaddressed pairs are never H6-grouped.
- No DERIVED producer exists (measured yield 0/35 today); legacy rows stay NULL-addressed and read as SLOT_UNKNOWN holds until a real derivation source exists. Backfill is a future named slice, never an overwrite of EXPLICIT.
- Label normalization limits: collisions after normalization are fail-safe (same slot ⇒ more holds, never silent disjointness).
- INSERT_TEXT slot semantics use the insertion-point address as anchor (declared); _op_conflict_signature stays textual for identical-effect exemption.
- Gate still ignores ev.condition; replay/selector cutoff mismatch persists at unmatched cutoffs; caller-audit literal-getattr gaps (STEP06 LOW); co-change rules decision-documented.

## Instinct closure approval + golden-label naming (06:19 PM)

Instinct approved closure: stopping at FIND-1 was the correct behaviour, the bounded eighth migration is accepted as a documented exception, and the pair proven in both directions (OCR pair conflicts; identical text on different paragraphs does not) makes this a fix rather than a problem-swap. Condition: the golden label diffs must be named explicitly rather than described generically — done here by name, per scenario (retro_replace, year_precision, same_slot, recorded_order): conflict kind `SAME_SLOT_AMBIGUOUS`/`SAME_SLOT_UNORDERABLE` → `SLOT_UNKNOWN` (conflict ids `same_slot_*` → `slot_unknown:*`, operation-id pairs unchanged), application status `CONFLICT` → `UNRESOLVED`, conflict status `CONFLICTING_SOURCES` → `POSSIBLE_CONFLICT`, scenario uncertainty `CONFLICTING_SOURCES` → `UNRESOLVED_AMENDMENT`. No other leaf changed (36 leaves, 9 per scenario). **Next step agreed: the ignored gate condition, before the cutoff mismatch** — a two-door divergence means one door is wrong, but an ignored gate condition means the gate guarantees something it does not do, and everything else builds on that guarantee; opening question: is the condition ignored by design or by oversight (by oversight ⇒ gate bug, not residual)?

## Unchanged boundaries

`NOT_READY_BLOCKED` and `OWNER_GATE` (OWNER_DATA_AND_EVIDENCE_GATE) unchanged. Synthetic only. No commit/stage/push/PR/merge, no real data/rights, no production auth/DB/deploy. Branch still `fix/task-003b-temporal-integrity` @ `3dbc3ebe9e4` with STEP01–11 uncommitted on top; the only golden changes are the four enumerated scenarios' status labels with zero legal-projection change.
