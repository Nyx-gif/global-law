PROJECT: Temporal Legal Intelligence Engine
AGENT: Beam Contributor (QA & Integration)
STATUS: شغال — QA complete, report only
NEED: لا شيء من المالك

# STEP01_BEAM_QA_REPORT.md — F6 independent verification (step 1)

Independent QA re-run of Ember's F6 change on branch `fix/task-003b-temporal-integrity` @ current working tree.
No code, test, or other repository file was modified. Only this report file was created. All probes synthetic in `/tmp`.

## 1. Scope and method

- Read `TASK_003B/STEP01_DIRECTOR_DECISION.md` (§§4–5) as the binding spec.
- Inspected full `git diff` of the 3 changed files; confirmed test diff is additions-only (0 deletions).
- Ran every §9 verification command verbatim plus `compileall`.
- Re-read `F6DirectVersionAtLegacyDowngrade` in `temporal-engine/tests/test_task003b_temporal_integrity.py` line by line.
- Reproduced the original defect with `/tmp/repro_f6.py` (imports the test helpers).
- Probed edge cases not in Ember's CASE list with `/tmp/edge_f6.py`.
- Replicated CASE 12's AST audit on a copy of the tree in `/tmp/tmptest` with a planted fake caller (and an aliased caller) without touching the repository.

## 2. Commands run and literal results

Run from `global-law/`:

```
$ PYTHONPATH=temporal-engine/src python3 -m unittest discover -s temporal-engine/tests
Ran 425 tests in 0.505s
OK

$ PYTHONPATH=temporal-engine/src python3 -m unittest discover -s temporal-engine/tests -p 'test_task003b_temporal_integrity.py'
Ran 69 tests in 0.135s
OK

$ PYTHONPATH=temporal-engine/src python3 -m unittest discover -s temporal-engine/tests -p 'test_query_api.py'
Ran 9 tests in 0.001s
OK

$ python3 -m compileall -q temporal-engine/src temporal-engine/tests
(exit code 0, no output)
```

Baseline delta: decision §1 records 409 tests; current run is 425 = 409 + 16 new F6 cases. Matches Ember's claim.

`git diff -- temporal-engine/tests/test_task003b_temporal_integrity.py`: 0 deletions, 170 insertions (additions only). `src` changes: `query.py` 12 insertions/10 deletions (inline `any(...)` → shared helper, as §4.3 requires), `temporal.py` 40 insertions/0 deletions.

## 3. CASE verdicts (F6DirectVersionAtLegacyDowngrade)

| CASE | Test name | Verdict |
|---|---|---|
| 1 | `test_case01_legacy_preceding_downgrades_direct` | PASS |
| 2 | `test_case02_known_recorded_time_stays_exact` | PASS |
| 3 | `test_case03_legacy_not_preceding_stays_exact` | PASS |
| 4 | `test_case04_no_operations_pin_exact` | PASS (compatibility pin; docstring carries §4.1 wording) |
| 5 | `test_case05_target_isolation_stays_exact` | PASS |
| 6 | `test_case06_unknown_effective_date_stays_exact` | PASS |
| 7 | `test_case07_engine_parity_stays_partially_reconstructed` | PASS |
| 9a | `test_case09a_differential_parity_all_fields` | PASS (all listed fields: uncertainty, version_id, original_text, conflict_status, legal_date, transaction_time, candidates, unknown_candidates) |
| 9b | `test_case09b_polarity_known_recorded_exact_both` | PASS |
| 9c | `test_case09c_reason_per_path_exact` | PASS (direct `"PARTIALLY_RECONSTRUCTED"`, engine `"ok"`) |
| 10a | `test_case10a_unknown_recorded_with_transaction_time_downgrades_both` | PASS (R1) |
| 10b | `test_case10b_recorded_after_query_time_exact_both` | PASS (R2) |
| 10c | `test_case10c_recorded_before_query_time_exact_both` | PASS (R3 boundary, pinned) |
| 11a | `test_case11a_evidence_insufficiency_precedes_legacy_direct` | PASS (guard inserted after evidence block) |
| 11b | `test_case11b_engine_evidence_precedes_legacy` | PASS (engine does not forward operations) |
| 12 | `test_case12_production_selector_calls_must_pass_operations` | PASS (see §5) |

Additional reproduction (`/tmp/repro_f6.py`): direct → `PARTIALLY_RECONSTRUCTED`, engine → `PARTIALLY_RECONSTRUCTED`, version_id `v2`, original_text equal, known `recorded_at` (T1) → `EXACT`. `_version_target_id(v2)` → `"p1"` (provision path) and `InstrumentVersion` → `"inst"` (verified separately). All match §4.2/§4.4.

## 4. Edge-case findings (not covered by Ember)

| Probe | Result |
|---|---|
| `operations=[]` (empty list) | EXACT — no crash (matches CASE 4 semantics) |
| `operations=None` | **CRASH** — `TypeError: 'NoneType' object is not iterable` on both direct and engine paths (see D-01) |
| operation with different `target_id` | EXACT (CASE 5) |
| `effective_date` UNKNOWN (`LegalDate.unknown()`) | EXACT (CASE 6) |
| operation `recorded_at` after `transaction_time` (R2) | EXACT both paths |
| operation `recorded_at` before `transaction_time` (R3) | EXACT both paths (pinned) |
| `InstrumentVersion` as target via `version_at`/`_version_target_id` | PARTIALLY_RECONSTRUCTED — helper uses instrument id correctly |
| duplicate identical operation | PARTIALLY_RECONSTRUCTED (no double effect) |
| mixed ordering (known then unknown, and reverse) | PARTIALLY_RECONSTRUCTED both orders (predicate is `any`, order-independent) |
| `legal_date=None` (no legal date) | guard does not fire (R4: `legal_date is None` → `False`); uncertainty `UNKNOWN_EFFECTIVE_DATE` |
| system axis (`at_system_time`) with known legal date | PARTIALLY_RECONSTRUCTED (R4 holds) |
| `operations` as tuple | accepted (Sequence) |
| `version_at` raw (non-wrapper) with `operations=` | PARTIALLY_RECONSTRUCTED |

No unexpected crash beyond D-01.

## 5. CASE 12 audit verification (independent experiment)

Replicated the audit logic in `/tmp/tmptest/tests/test_audit_copy.py` against a copy of `temporal-engine` at `/tmp/tmptest` (repo untouched).

- Planted a plain caller `provision_at([], 'p1', None)` in the copy's `query.py` (line 262): audit **FAILED** with `/tmp/tmptest/src/temporal_engine/query.py:262: call to provision_at without operations=`. Detection works for direct name calls.
- Planted an aliased caller `from temporal_engine.temporal import version_at as _va_alias` then `_va_alias([], None)`: audit **PASSED** (no failure). The audit does **not** detect aliased imports (see D-02).
- Also not detected: calls via `getattr(temporal, "version_at")(...)`, and any call whose `operations` value arrives through `**kwargs` (arg is `None` in the AST). These are exotic but are the same class of evasion.

Conclusion: CASE 12 passes its own stated scope (bare `Name`/`Attribute` calls) and catches a newly added plain production caller. It does not catch import aliases, which is a residual robustness gap, not a crash.

## 6. Defect log

### D-01 — `operations=None` crashes instead of being treated as "no context"

- Severity: Low
- Reproduction: `provision_at([v2], "p1", date(2023,1,1), operations=None)` (and `TemporalQueryEngine(versions=[v2], operations=None)`).
- Expected (per type contract robustness, common convention): either coerce `None` to `()` or raise a clean `ValueError`. The decision specifies default `()` but does not mandate `None` handling.
- Actual: `TypeError: 'NoneType' object is not iterable` (trace originates in `_legacy_operation_precedes` / engine init path).
- Real output: see `/tmp/edge_f6.py` run ("operations=None: CRASH -> TypeError...").
- Note: not triggered by any existing call site (all use the default or a list/tuple); no current test passes `None`. Documented for awareness; not blocking issuance.

### D-02 — CASE 12 audit is evadable via import aliases and indirect calls

- Severity: Medium
- Reproduction (in `/tmp/tmptest`, repo untouched):
  1. Copy `temporal-engine` to `/tmp/tmptest`.
  2. Append `from temporal_engine.temporal import version_at as _va_alias` and a function calling `_va_alias([], None)` to `src/temporal_engine/query.py`.
  3. Run the replicated audit test (`/tmp/tmptest/tests/test_audit_copy.py`).
- Expected (per decision §5 CASE 12 intent: "A new production caller cannot appear without stating its operation context"): the audit should flag the aliased call.
- Actual: audit reports no failures (`Ran 1 test … OK`).
- Real output: see §5 above.
- Note: the decision's literal CASE 12 only requires detection of bare `Name`/`Attribute` calls, so the current implementation satisfies the written spec; this defect records that the *intent* (fail-loud for all production callers) is not fully enforced. Also note the audit's single exception is pinned by line number (`query.py:99`), so a future edit moving that call would break the audit on a legitimate site.

No other defects found. In particular: no over/under-downgrade drift between the two doors, evidence precedence holds, `InstrumentVersion` target id is correct, mixed operation ordering is stable, and R1/R2/R3/R4 boundaries behave as specified.

## 7. Recommendation

**PASS — recommend issuing the step** (D2/C2 as implemented). All 425 tests green, both targeted suites green, `compileall` clean, all 16 CASES pass including the mandatory differential-parity CASE 9a–9c and CASE 12 audit. Two low/medium robustness gaps are documented (D-01, D-02) but neither affects correctness of the F6 predicate, neither is triggered by any existing call site, and neither is in scope of §7. D-02 is the more relevant for the "fail-loud" property and should be considered for a follow-up hardening (resolve imports / use a name-resolution pass) without changing F6 semantics. D-01 is a one-line coercion candidate (`operations or ()`) if the owner wants `None` tolerated. No code or test changes were made by this QA pass.
