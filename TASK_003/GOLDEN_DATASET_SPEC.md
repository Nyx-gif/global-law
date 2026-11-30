# Golden temporal dataset specification

Kind: normative. Audience: testers. Purpose: synthetic golden cases + future real golden. Non-goals: no real Egyptian legal correctness, no production.

## Status

`SYNTHETIC`. `IMPLEMENTED_BUT_NOT_FULLY_VERIFIED`. `temporal-engine/golden_synthetic_dataset.json`, `temporal_engine.golden`, `test_golden.py`. `VERIFIED` 20 synthetic cases. Real Golden `BLOCKED_BY_DATA`. No fabricated real cases. No numerical score. No `SYNTHETIC` presented as real Egyptian law. No `production`. No `legal opinion`.

## Required label

`SYNTHETIC_NOT_REAL_EGYPTIAN_LAW`; notice `Every record is synthetic. Not real Egyptian law. Not evidence of actual Egyptian legal correctness.`. `SYNTHETIC_LABEL`. `load_golden_dataset`. No real. `SYNTHETIC`.

## `GoldenCase`

`case_id`, `scenario`, `synthetic_label`, `input_legal_events`, `expected_legal_state`, `expected_bitemporal_state`, `expected_uncertainty`, `expected_provenance`, `expected_failure_behavior`, `legal_valid_time_scenario`, `system_transaction_time_scenario`. `golden_dataset_json_schema`. `input`, `expected output`, `test result`, `failure`, `reproducibility`. `SYNTHETIC`.

## 20 scenarios

1 Unchanged provision.
2 Single amendment.
3 Multiple amendments.
4 Partial text replacement.
5 Text insertion.
6 Text deletion.
7 Full repeal.
8 Partial repeal.
9 Delayed commencement.
10 Retroactive effect.
11 Transitional provision.
12 Unknown effective date.
13 Conflicting sources.
14 Corrected historical record.
15 Renumbered provision.
16 Moved provision.
17 Multiple provisions affected by one amendment.
18 Amendment to already amended provision.
19 Conflicting legal event dates.
20 Incomplete historical baseline.

Master 12-scenario minimum covered: 1 unchanged, 2 single, 3 multiple, 4 partial, 5 partial repeal, 6 full repeal, 7 delayed, 8 retroactive, 9 transitional, 10 unknown, 11 conflicting, 12 corrected. `SYNTHETIC`. `legal valid time` + `system transaction time`. `original`, `replacement`, `partial`, `multiple`, `full repeal`, `partial repeal`, `delayed`, `retroactive`, `transitional`, `unknown`, `conflict`, `later correction`, `renumber`, `move`, `multi-target`, `already amended`, `conflicting dates`, `missing baseline`. `VERIFIED`.

## Expected fields

`expected_legal_state`, `expected_bitemporal_state`, `expected_uncertainty`, `expected_provenance`, `expected_failure_behavior`. `UncertaintyStatus`. `EXACT`, `PARTIALLY_RECONSTRUCTED`, `UNKNOWN_EFFECTIVE_DATE`, `CONFLICTING_SOURCES`, `MISSING_BASELINE_TEXT`, `UNRESOLVED_AMENDMENT`, `INSUFFICIENT_EVIDENCE`. Correct results + correct refusal. `SYNTHETIC`. no invented. `NOT_APPLIED`. `UNKNOWN`. `NOT_DETERMINED`. `PARTIALLY_RECONSTRUCTED`. no production.

## Synthetic vs real Golden

- `SYNTHETIC`: generated fixtures, no rights, no real Egyptian data, no legal authority; `SYNTHETIC_NOT_REAL_EGYPTIAN_LAW`.
- `Golden Cases verified by real evidence`: `BLOCKED_BY_DATA`; require owner official sources, original text, dates, amendments, commencement, repeal, transitional, evidence, rights, human legal review. No claim.
- `NOT APPLIED` if evidence insufficient. `CONFLICTING_SOURCES`. `MISSING_BASELINE_TEXT`. `UNKNOWN_EFFECTIVE_DATE`. `UNRESOLVED_AMENDMENT`. `INSUFFICIENT_EVIDENCE`. `PARTIALLY_RECONSTRUCTED`. `SYNTHETIC`.
- no `real Egyptian` generated. no `actual Egyptian legal correctness`. no production readiness. no `LEGAL OPINION`. `OWNER_DATA_AND_EVIDENCE_GATE`.

## Automated test suite

`unittest`. `test_golden`, `test_amendments_golden`, `test_synthetic_ingestion`, `test_query_api`, `test_storage`, `test_domain_and_temporal`, `test_ingestion_security`, `test_evidence_source_rights`. `PYTHONPATH=temporal-engine/src python3 -m unittest discover -s temporal-engine/tests`. `VERIFIED` actual output `TEST_AND_QUALITY_REPORT`. `no network`. `no slow` distinction not in own suite; no full external. `SYNTHETIC`. `NOT PRODUCTION`. `NO REAL DATA`.
