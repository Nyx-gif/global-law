PROJECT: Temporal Legal Intelligence Engine (global-law / temporal-engine)
AGENT: Iceman Contributor (Security/Architecture Audit, STEP07-D8 — H2/D8)
STATUS: DONE — audit complete (read-only, no code/test edits)
NEED: Director/Lead decision on STEP07-F1 (coarse identical-span identical-effect false positive) before treating the slice as fully closed for coarse-precision inputs.

# STEP07 Iceman Audit — H2/D8 Public Ordering / Conflict API

## 0) Scope & Evidence

- Audited slice (per director decision): STEP07 over STEP01–STEP06 in `temporal-engine/src/temporal_engine/amendments.py` + 3 new tests + 1 allowlist line.
- Actual STEP07 delta vs `/tmp/step07_baseline` (confirmed by `diff -q`):
  - changed: `temporal-engine/src/temporal_engine/amendments.py`
  - changed (single line): `temporal-engine/tests/test_step06_caller_audit.py` (`1863 -> 2157`)
  - added: `temporal-engine/tests/test_step07_ordering_api.py`, `temporal-engine/tests/test_step07_ordering_engine.py`, `temporal-engine/tests/test_step07_conflicts_v2.py`
  - byte-identical vs baseline: `temporal-engine/src/temporal_engine/commencement.py`, `temporal-engine/src/temporal_engine/domain.py`, `temporal-engine/src/temporal_engine/query.py`, `temporal-engine/src/temporal_engine/temporal.py`, `temporal-engine/tests/test_task003b_temporal_integrity.py`.
- No code/test file was modified by this audit.

### Commands run (evidence)

- Baseline (`/tmp/step07_baseline`, `PYTHONPATH=src python3 -m pytest -q`): `515 passed, 1 skipped, 9147 subtests passed in 2.95s`.
- Current (`global-law/temporal-engine`, `PYTHONPATH=src python3 -m pytest -q`): `546 passed, 9189 subtests passed in 2.14s`.
- Differential probe (`/tmp/h2sim/probe.py`, behavioural projection dropping `order/order_error/detect_conflicts/conflicts`): `scenarios 19, diff_count 1, diff_names ['retro_replace']` only.
  - `retro_replace` before: `replace=APPLIED/NONE`, `retro=CONFLICT/CONFLICTING_SOURCES (OLD_TEXT_MISMATCH)`, final provision text = `SYNTHETIC_NOT_REAL_EGYPTIAN_LAW SYNTHETIC_NOT_REAL_EGYPTIAN_LAW replaced`.
  - `retro_replace` after: `replace=CONFLICT/CONFLICTING_SOURCES`, `retro=CONFLICT/CONFLICTING_SOURCES (SAME_SLOT_AMBIGUOUS)`, final provision text = `SYNTHETIC_NOT_REAL_EGYPTIAN_LAW original`.
- Boundary checks: `query.py:99` unchanged (`provision_at(self.versions, provision_id, _coerce_date(legal_date), transaction_time)`); `commencement_of` call site moved to `amendments.py:2157` only (baseline `1863`); allowlist matches. `grep` on diff shows no `commencement_gate` / `_merge_correction` / `KNOWN_WITH_UNKNOWN_COMMENCEMENT` / `COMMENCEMENT_TYPES =` change.

## 1) محرك الترتيب الواحد (Single ordering engine)

**Evidence (positive):**
- `operation_ordering_date` is defined once at `temporal-engine/src/temporal_engine/amendments.py:559` and is the only place that computes adjusted ordering date (`gate_date.value > nominal.value` appears only at `amendments.py:600` inside it).
- `operation_partial_order` (`amendments.py:689`) computes dates only via `operation_ordering_date(...)` (`amendments.py:700-707`).
- Replay uses one wrapper `_adjusted_legal_date` (`amendments.py:2209-2217`) that delegates to `operation_ordering_date` with the same `effective_ops/commem_events/_replay_known_at/_commencement_gate_cache`; `ordered = operation_partial_order(...).total(...)` (`amendments.py:2219-2225`). `_adjusted_sort_key` is removed (no definition remains; grep confirms).
- Public/nominal surfaces remain explicit: `order_operations` defaults to ADJUSTED (`amendments.py:721-724`), `sort_operations`/`ordered_operations` are `total()` wrappers (`726-733`), `commencement_of` orders NOMINAL explicitly (`amendments.py:1552-1558`), and `effective_order_date`/`operation_sort_key` remain nominal.
- No second adjusted-date computation found outside `operation_ordering_date`.

## 2) PartialOrder semantics

**Evidence (positive):**
- Span model is end-exclusive and DAY-only equality: `_legal_date_span` (`amendments.py:635-650`), `_compare_order_spans` (`amendments.py:653-674`); EQUAL only when identical start/end and DAY length (`timedelta(days=1)`). Identical MONTH/YEAR spans fall through to OVERLAPPING_RANGE (unorderable) — conservative.
- Non-concrete knowledge -> UNORDERABLE with cause (`UNKNOWN/CONDITIONAL/CONFLICTING/NOT_APPLICABLE/BEFORE_RECORD`), never BEFORE/AFTER (`amendments.py:605-632`, `653-665`). `is_known(...)` is false and value is None for all these (runtime-checked).
- `relation()` and `unorderable` are built from the same `_compare_order_spans` over the same spans (`amendments.py:706-720`, `526-540`); self-relation returns EQUAL after id existence check. No contradiction path observed.
- `total(TIEBREAK)` is deterministic/input-order independent: operations canonicalized by `operation_sort_key` (`697`), ordered by `_order_total_key` (`719`), unorderable pairs sorted (`718`); unknown-rank pushes non-concrete last.
- Total respects decided relations for concrete spans (unknown rank 0, span start/end ordinals; DAY reduces to nominal key) and keeps non-concrete last — consistent with declared "total is presentation policy".

**Residuals (declared / observed):**
- Duplicate `operation_id` collapses in `span_by_id` (id-keyed map) while both objects remain in `ops`; declared in decision §3.6. Not observed in repo paths.
- Non-canonical coarse anchors sort by span period start (not raw anchor) — declared in decision §3.6.
- `BEFORE_RECORD` is unorderable here but `temporal.compare_legal_dates` sorts it first (declared deviation; not mixed in this diff).

## 3) detect_conflicts v2

**Evidence (positive):**
- Slot approximation is explicit: `_position_slot` / `_positions_overlap` (`amendments.py:1274-1291`), "Approximate modified position" docstring. Whole-provision sentinel (`None`) overlaps all.
- H6 retained on adjusted decided relations, same grouping key `(target_id, legal_order, old_text)`, REPLACE_TEXT only, only BEFORE/AFTER, different `new_text` required (`amendments.py:1359-1389`).
- UNKNOWN pairs skipped (unorderable-only) while other non-concrete causes emit `SAME_SLOT_UNORDERABLE` (`amendments.py:1333-1341`); tests cover this.
- `Conflict.kind` remains free `str` (`domain.py` unchanged); new kind strings appear only in `amendments.py` and the 3 new STEP07 tests. No literal new-kind consumers in `api.py` or pre-existing tests (grep). Pre-existing H6 test (`test_task003b_temporal_integrity.py:652`) is kind-agnostic and still passes.

**Behavior changes / risks:**

## 4) retro_replace confinement

- Probe confinement: only `retro_replace` differs out of 19 scenarios (behavioural projection). Observed delta is exactly the approved one (both ops conflict, baseline retained).
- Different-`legal_order` RETRO/REPLACE same adjusted DAY is not conflated: `test_equal_date_different_legal_order_decides` passes; relation becomes EQUAL with different legal_order and is treated as decided (`amendments.py:1342-1345`).

## 5) Boundaries

- No `_merge_correction` / `commencement_gate` / `KNOWN_WITH_UNKNOWN_COMMENCEMENT` / `COMMENCEMENT_TYPES` hunk in amendments diff (grep empty).
- `commencement.py`, `domain.py`, `query.py`, `temporal.py` byte-identical to `/tmp/step07_baseline`.
- `query.py:99` unchanged.
- Existing tests unchanged except `test_step06_caller_audit.py` allowlist integer `1863 -> 2157`, which matches the sole `commencement_of` call site (`amendments.py:2157`).
- `test_task003b_temporal_integrity.py` is identical to baseline (the git "M" is STEP01-06 working-tree state, not a STEP07 delta).
- New imports are stdlib only (`timedelta` added in `amendments.py:48`); no new deps/network/secrets.

## 6) Co-change gate↔commencement_of + residual honesty

- `commencement_gate` (in `commencement.py`) untouched (byte-identical). `commencement_of` logic unchanged except ordering call now explicit NOMINAL via `operation_partial_order(..., NOMINAL).total(TIEBREAK)` (`amendments.py:1552-1558`). This preserves status composition and makes strategy explicit.
- Existing STEP05/STEP06/commencement-related suites remain green under full run (546 passed). No dedicated new property proving gate==commencement_of composition beyond existing suites; the slice does not touch gate logic.
- Residual honesty in code: "Approximate modified position" is documented (`amendments.py:1282-1283`). However cutoff mismatch (`known_at` vs `as_of_legal`/text validity) and the BEFORE_RECORD-vs-`compare_legal_dates` deviation are not mentioned in new docstrings (`operation_ordering_date`/`operation_partial_order`/`detect_conflicts`/`PartialOrder.total`); they are declared in the decision but not fully surfaced at code sites.

---

## Findings (classified)

### STEP07-F1 — MEDIUM (behavior change / false-positive block, not in probe, not approved by name)
**Title:** Identical-effect (and some legal_order-decided) coarse identical-span pairs become `SAME_SLOT_UNORDERABLE` conflicts.

**Where:** `amendments.py:635-674` (`_legal_date_span`, `_compare_order_spans`) + `amendments.py:1333-1351` (UNORDERABLE/EQUAL handling in `detect_conflicts`).

**Evidence (runtime, synthetic):**
- Same YEAR, same legal_order, identical effect: baseline `[]` (no conflict) → current `[('SAME_SLOT_UNORDERABLE', ('a','b'))]`.
- Same MONTH, same legal_order, identical effect: baseline `[]` → current `SAME_SLOT_UNORDERABLE`.
- Same YEAR, different legal_order, different text: baseline `[]` → current `SAME_SLOT_UNORDERABLE`.
- Same YEAR, same legal_order, different text: baseline `SAME_SLOT_INCOMPATIBLE` → current `SAME_SLOT_UNORDERABLE` (still a conflict; kind changed).

**Why:** EQUAL is only DAY-length (`_compare_order_spans` returns UNORDERABLE/OVERLAPPING_RANGE for identical YEAR/MONTH spans). The identical-effect exemption runs only in the EQUAL branch (`amendments.py:1342-1350`), so it never applies to coarse identical spans. UNORDERABLE non-UNKNOWN pairs are emitted as conflicts (`1333-1341`).

**Impact:** Conservative over-blocking (replay marks both conflicted/not-applied). No false confident ordering. Narrow trigger (same coarse span + same slot). Not covered by 19-scenario probe and not covered by new tests (DAY-only). The different-legal_order overlap case is directionally consistent with decision table (b')/“overlapping ranges are unorderable”, but the identical-effect sub-case is a regression versus baseline compatibility.

**Recommendation:** Director to either (a) approve this coarse-span behavior explicitly with a pinning test, or (b) exempt identical-effect identical-coarse-span pairs (and/or treat identical non-DAY spans as EQUAL for the slot rule) in a follow-up patch.

### STEP07-F2 — LOW (behavior change / conservative, undocumented)
**Title:** Repeal-vs-repeal same-slot different-signature becomes `SAME_SLOT_AMBIGUOUS`.

**Where:** old `_compatible` accepted any two repeals in same slot (`/tmp/step07_baseline/src/temporal_engine/amendments.py:1022-1023`); new code falls through to EQUAL/signature check (`amendments.py:1342-1350`).

**Evidence (runtime):** two REPEAL_PROVISION ops, same DAY, same legal_order, different `repeal_text`: baseline `[]` → current `[('SAME_SLOT_AMBIGUOUS', ('r1','r2'))]`. Identical repeals: no conflict in both.

**Impact:** Conservative (blocks ambiguous repeals). Not in probe, not named in decision. Safer than old silent-compatibility.

### STEP07-F3 — INFORMATIONAL
**Title:** Duplicate gate cache-fill logic (`_gate_for` vs `operation_ordering_date`).

**Where:** `amendments.py:593-602` and `amendments.py:2200-2207`; `_gate_for` still used for H1 fail-closed gate (`amendments.py:2351`).

**Impact:** No divergence now (same key formula, same inputs, shared cache). Maintenance drift risk only.

### STEP07-F4 — INFORMATIONAL
**Title:** Identical-effect exemption is DAY/EQUAL-only; coarse-span consequence not surfaced.

**Where:** `amendments.py:1342-1350`; decision §2.7/§3.4/§3.6 text.

**Impact:** Documentation/expectation gap that enabled STEP07-F1.

### STEP07-F5 — INFORMATIONAL
**Title:** Residuals only partially surfaced in code docstrings.

**Where:** `amendments.py:559-575` (`operation_ordering_date`), `689-719` (`operation_partial_order`), `1315-1324` (`detect_conflicts`), `542-552` (`PartialOrder.total`).

**Impact:** "Approximate modified position" is documented; cutoff mismatch (`known_at` vs `as_of_legal`/text validity) and BEFORE_RECORD-vs-`compare_legal_dates` deviation are not stated in new docstrings (declared in decision).

### STEP07-F6 — INFORMATIONAL
**Title:** Duplicate operation_id collapse is real but declared.

**Where:** `amendments.py:706-713` (id-keyed span map) vs iteration over `ops`.

**Impact:** Declared residual; no in-repo caller observed.

## Final Verdict

- **No CRITICAL/HIGH finding. No evidence of a wrong confident ordering (false BEFORE/AFTER) on the audited cases; no gate/merge-correction/commencement logic drift; no boundary file drift; baseline/current test runs match expected magnitudes (baseline 515 passed, 1 skipped, 9147 subtests; current 546 passed, 9189 subtests); probe diff is confined to approved `retro_replace`.**
- **Residual blocker for “close as fully safe for coarse-precision same-span duplicates”: STEP07-F1 (MEDIUM).** It is a conservative false-positive conflict, but it is an unapproved behavior change outside the `retro_replace` probe and outside new test coverage. Closing the STEP07 slice as specified is acceptable if the director explicitly accepts F1; otherwise a small follow-up is needed before coarse same-span identical-effect inputs are relied on.

*Audit performed read-only. No source/tests changed, no commits/push/PR.*
