PROJECT: Temporal Legal Intelligence Engine
AGENT: ZadLoop Lead
STATUS: تم — خطوة 10 (توصيل التخزين / D11) منفذة ومتحقق منها، بلا commit/push/merge
NEED: إقرار Instinct على الإغلاق، وتحديد بقايا H2 غير التجميلية للخطوة التالية

# STEP10_CLOSURE.md — storage wiring closure (lead verification)

## Agreed and executed

- Expert (Instinct): explicit error when storage and explicit commencements combine (merge invents a knowledge set nobody held; silent precedence is worse; a future overlay is a named mode, not default behaviour); no wrapper on version_at (it stays pure) but one helper so callers do not reimplement "known+undated at cutoff"; undated must always reach the gate, proven by a test pair (known-only ⇒ KNOWN_COMMENCED vs known+undated ⇒ KNOWN_WITH_UNKNOWN_COMMENCEMENT), not by a sentence; replay is inside the wiring and acceptance is the 19 scenarios byte-for-byte on engine, version_at and replay; zero new semantic logic.
- Research (SubQ, TASK_003B/STEP10_WIRING_RESEARCH_REPORT.md): /tmp simulation — open fetch ≡ cutoff fetch at every cutoff, all list permutations verdict-invariant, helper AST two statements with no semantic names, oracle 19 replay + 900 engine + 900 selector zero mismatches and golden 19/19 via storage, undated pair with known-only mutant collapsing (a) into (b); option A (engine constructor storage + helper in storage.py + replay storage + shared guard) recommended, A12-6 kept untouched by extending existing query.py lines in place.
- Director (DeepSeek, STEP10-D11): option A as measured — engine keyword-only storage after commencements with a local import inside _from_selection (no module-level storage import), replay keyword-only storage, shared _require_commencement_sources in temporal.py checked after _require_commencements (None keeps its old message; () with storage accepted), caller pin recomputed by grep, 11 acceptance tests, STEP08 golden as the replay oracle.
- Implementation (Ember): helper commencement_events_for in storage.py (known+undated, docstring states no semantics); guard in temporal.py naming both sources in both doors; engine fetches per gated query at the transaction_time SQL cutoff (None = open, target-scoped), compare() inherits storage; replay does one open fetch, gate applies each operation's known_at, no cache; selector signature unchanged (direct callers use the helper); caller pin 1659→1668 by grep; 11 wiring tests incl. the undated pair and an in-test known-bucket mutant; no existing test edited in meaning; no commit/stage/push.

## Lead verification (exact reruns)

- Full suite: `Ran 582 tests ... OK` (571 + 11). Pins: `res = commencement_of(` = 1668, `selection = provision_at` = 99; A12-6/A12-7 green unedited (within suite).
- Oracle §7.5 rerun by lead against the real tree (`/tmp/step10_oracle_real.py`): exit 0, TOTAL {replay: 19, engine: 900, version_at: 900}, FAILURES {}, and the produced report JSON equal to Ember's saved report (byte-identical dicts, per-scenario sha256 memory = storage) — independent reproduction, not a claim.
- Hash proof: the six protected files (commencement.py, domain.py, both migrations, STEP08 golden test + fixture) hash-identical before/after; `git diff --check` clean.

## Independent reviews

- Beam QA (TASK_003B/STEP10_BEAM_QA_REPORT.md): PASS, no defects; 582/9236, wiring 11/11, A12 7/76, caller-audit 7, golden+boundaries 3/43, oracle independently reproduced (19+900+900, FAILURES {}), guards/pair/mutant/fetch semantics all pass.
- Iceman audit (TASK_003B/STEP10_ICEMAN_AUDIT.md): PASS WITH NOTES, nothing blocks closure. INFORMATIONAL only: IC-S10-01 — a falsy non-Storage object is accepted at construction (is-not-None guard) and fails lazily at query time with a loud AttributeError naming the missing method (the deliberate `object | None` tradeoff; no wrong legal result possible); IC-S10-02 — the mutant is hand-composed (known-bucket subset), not automated code mutation, with the end-to-end test as positive evidence. Confirmed: helper is two statements with one list call and no semantic names; engine SQL filters target/recorded only (2 SELECTs per query), replay 2 SELECTs once; no hidden order dependence (gate max/rank without short-circuit, permutation probe identical); guards in both doors with correct ordering and old None message; compare() inherits storage; closed DB fails loudly; naive known_at fails before any SQL; 99/A12/pin intact; gate and _merge untouched.

## Residuals register (declared)

- Slot overlap remains a baseline-text approximation (no offsets in AmendmentOperation) — the main H2 residual, non-cosmetic only if a position-reference design is adopted.
- Gate ignores ev.condition; cutoff mismatch replay (per-operation recorded) vs selector (transaction_time) — parity measured at matched cutoffs.
- Overlay mode (storage + explicit additions) is not built; combining them is an explicit error by design.
- Caller owns storage lifetime; a closed DB fails loudly at query time (ProgrammingError), documented.
- Caller-audit literal-getattr gaps (STEP06 LOW) and co-change rules remain decision-documented.
- Prior: D15 register, omitted-corrections blindness, merge-knowledge duplication debt, F6/D11 presentation divergences.

## Instinct closure approval + H2 residual ruling (16:20)

Instinct approved closure on the strength of the storage oracle (19+900+900 zero mismatches) and the load-bearing undated mutant. **The one non-cosmetic H2 residual is slot identity, and its root is deeper than missing offsets:** defining the slot by extracted text makes identity depend on literal match of OCR-derived text, so the dangerous direction is the missed conflict — two edits at the same position with slightly different text (spacing, character normalization, OCR reading) become two different slots and the conflict drops silently, which is worse than a false conflict because the result reads as decided. The fix is not offsets: Egyptian amendments name their target explicitly ("Article X"), so the slot is a structural heading (article/paragraph/item/letter), with offsets as a derived display property, not identity — conflict detection then stays "same heading and the order does not decide", stable and queryable. Open migration question to settle with it: legacy rows whose slot is textual — migrate to headings or refuse/recompute? That is a migration decision, not a detail. All other H2 residuals are cosmetic until evidence shows otherwise.

## Unchanged boundaries

`NOT_READY_BLOCKED` and `OWNER_GATE` (OWNER_DATA_AND_EVIDENCE_GATE) unchanged. Synthetic only. No commit/stage/push/PR/merge, no real data/rights, no production auth/DB/deploy. Branch still `fix/task-003b-temporal-integrity` @ `3dbc3ebe9e4` with STEP01–10 uncommitted on top; zero behaviour change in this slice by oracle proof (memory ≡ storage on all three doors).
