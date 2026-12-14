# Temporal engine experiments

Kind: descriptive. Audience: engineers, reviewers. Purpose: record actual safe experiment inputs, outputs, results, limitations, and reproduction. Non-goals: no production claim, no Egyptian legal data, no upstream modification.

## Summary

All synthetic fixtures are labeled synthetic and are not Egyptian legal data. Real-data checks used only `lexifina/egypt-law` Constitution article 1. `LawVM` temporal tests passed in isolated environment; custom synthetic scenario harness produced outputs recorded below. Unknown effective date remains `pending_external_resolution`; conflicting source evidence is detected; later correction is `PARTIAL_NO_FULL_BITEMPORAL_SYSTEM_TIME`, not full bitemporal proof.

## Environment

- Working folder: `/media/shehab/DATA/Temporal`
- Target clone: `/media/shehab/DATA/Temporal/global-law` (actual local working folder has trailing space in parent `Temporal `; shell commands quote it)
- `LawVM` clone: `.research/lawvm` inside working folder; external repository not modified; no upstream push
- `git version 2.43.0`
- `uv 0.13.7`
- `uv sync --python 3.14` in `.research/lawvm` succeeded; `uv run lawvm --help` succeeded
- `uv run pytest -n 0 -q -m 'not network and not slow' tests/test_fi_bitemporal.py tests/test_fi_temporal.py tests/test_fi_future_repeal.py tests/test_fi_temporal_activation.py tests/test_fi_duplicate_repeal_suppression.py tests/test_timeline_invariants.py`: `170 passed in 2.39s`
- `uv run pytest -n 0 -q tests/test_legal_operation_text_patch.py`: `16 passed in 0.24s`
- `python3 -m unittest tests.test_law_fixtures` in `global-law`: `Ran 123 tests`, `OK`, `83.540s`
- Real `lexifina/egypt-law` tests: `python3 tools/on.py 2024-01-01 dustur art-001`, `python3 tools/on.py 2019-04-22 dustur art-001`, `python3 global-law/tools/law.py show ...`
- `python3 tools/check_repo.py` in `lexifina/egypt-law` could not run: required `--corpus CORPUS`; original corpus not included. No successful full check claimed.
- No `network`, no `slow`, no full `scripts/ci.sh`, no full `tools/verify.py`, no upstream test suite, no production database test

## Synthetic fixture

Common synthetic `ProvisionTimeline` fixture for LawVM scenario harness:

- statute ID `synthetic-task-002`
- title `Synthetic TASK 002 fixture (not Egyptian law)`
- address `section:1`
- base section `original`
- versions added as listed per scenario
- output `section_texts` from `materialize_pit(...).body.children`
- `metadata.materialized_as_of`
- `query_type=governing` unless stated
- no source rights needed because data is synthetic; not evidence about Egyptian law

## LawVM synthetic scenario results

Command form:

```sh
cd /media/shehab/DATA/Temporal/.research/lawvm
uv sync --python 3.14
uv run python /media/shehab/DATA/Temporal/.research/task002_synthetic_lawvm.py
```

The harness is not committed; actual outputs are recorded. Stable repository checks are reproducible with the `uv run pytest` commands above. Synthetic outputs are not committed as test artifacts.

| # | Scenario | Input | Expected output | Actual output | Test result | Failure details | Reproducibility instructions | Relevant code/test references |
|---|---|---|---|---|---|---|---|---|
| 1 | Original provision with no amendments | base `original`, one version `effective=2020-01-01`, `enacted=2020-01-01`, query `2024-01-01` | `original` | `section_texts=["original"]`, `metadata.materialized_as_of="2024-01-01"` | PASS | none | run harness; scenario 1 | `materialize_pit`, `ProvisionTimeline`, `ProvisionVersion`; `test_timeline_invariants.py` |
| 2 | One complete replacement | `original` `2020-01-01`; `replacement` `2022-01-01`; query `2024-01-01` | `replacement` | `section_texts=["replacement"]` | PASS | none | run harness; scenario 2 | `StructuralAction.REPLACE`; `materialize_pit`; `test_fi_apply_ir_ops.py` |
| 3 | Partial provision amendment | `alpha beta` `2020-01-01`; `alpha gamma` `2022-01-01`; query `2024-01-01`; synthetic partial text change | `alpha gamma` | `section_texts=["alpha gamma"]` | PASS for synthetic text version; `PARTIAL` for operation-level proof | no Egyptian amendment-language parsing; scenario uses version content, not only `TEXT_PATCH` in custom harness | run harness; scenario 3; `uv run pytest -n 0 -q tests/test_legal_operation_text_patch.py` | `TEXT_PATCH`, `TextPatchSpec`, `TextSelector`, `TextPatchKindEnum.REPLACE`; `test_legal_operation_text_patch.py` 16 passed |
| 4 | Multiple amendments in chronological order | `original` 2020; `v1` 2021; `v2` 2022; `v3` 2023; query `2024-01-01` | latest `v3` | `section_texts=["v3"]` | PASS | none in synthetic harness | run harness; scenario 4 | `materialize_pit`; `test_fi_replay_fold_timeline_backfill.py`, `test_core_op_ordering.py`, `test_fi_temporal.py` |
| 5 | Full repeal | `original` 2020; repeal `content=None` `2022-01-01`; query `2024-01-01` | no section | `section_texts=[]` | PASS | no Egyptian repeal source tested | run harness; scenario 5 | `StructuralAction.REPEAL`; `content=None`; `test_fi_future_repeal.py`, `test_fi_duplicate_repeal_suppression.py`, `test_fi_repeal_payload_invariant.py` |
| 6 | Partial repeal | `alpha beta` 2020; `alpha` 2022; query `2024-01-01`; synthetic removal of `beta` | `alpha` | `section_texts=["alpha"]` | PASS for synthetic text version; `PARTIAL` for operation-level proof | no Egyptian partial repeal parser; custom scenario not `TEXT_PATCH` operation; repository supports `TEXT_PATCH` delete | run harness; scenario 6; text patch tests | `TextPatchKindEnum.DELETE`, `TEXT_PATCH`, subnode `REPEAL`; `test_legal_operation_text_patch.py`, `test_fi_repeal_payload_invariant.py` |
| 7 | Delayed commencement | `original` 2020; `delayed` `effective=2023-01-01`, `enacted=2022-01-01`; query `2022-06-01` before effective; then `2023-01-02` after effective | before `original`; after `delayed` | before: `section_texts=["original"]`; `query_type=in_force` before also `original`; after `in_force`: `section_texts=["delayed"]` | PASS | no Egyptian commencement parser tested | run harness; scenario 7 | `fixed_date`, `pending_decree`, `pending_condition`, `TemporalEvent`, `query_type=in_force`; `test_fi_temporal_activation.py`, `test_fi_future_repeal.py`, `test_fi_temporal.py` |
| 8 | Retroactive effect | `original` `effective=2020-01-01`, `enacted=2020-01-01`; `retroactive` `effective=2020-06-01`, `enacted=2023-01-01`; query `2022-01-01` | `governing` applies retroactive text; `in_force` excludes not-yet-enacted at query time | `governing`: `["retroactive"]`; `in_force`: `["original"]` | PASS for temporal distinction | no Egyptian retroactivity legal semantics tested | run harness; scenario 8 | `effective` vs `enacted`, `query_type`, `OperationSource`; `notes/CANONICAL_OP_SEMANTICS.md`, `test_fi_temporal.py`, `test_fi_bitemporal.py` |
| 9 | Transitional provision | permanent `permanent`; temporary `transitional` `effective=2020-01-01`, `expires=2023-01-01`, `variant_kind=temporary`; query `2022-01-01` and `2024-01-01` | temporary active before expiry; permanent after expiry | active `["transitional"]`; expired `["permanent"]` | PASS for temporary overlay; `PARTIAL` for full transitional/saving-rule reconstruction | synthetic temporary overlay; no Egyptian transitional clauses tested; saving rules may require manual claims | run harness; scenario 9 | `variant_kind=temporary`, `expires`, `TemporalEvent`, `UNTRIGGERED`, `TRIGGER_COVERAGE`, `MANUAL_COMPILATION_CLAIMS`; `test_fi_temporal_fixed_term_expiry.py`, `test_timeline_invariants.py` |
| 10 | Unknown effective date | `ActivationRule(kind="pending_decree", raw_text="synthetic unknown commencement")`, `resolution=None`, query `2024-01-01` | not active; pending external resolution | `status="pending_external_resolution"`, result `PENDING_EXTERNAL_RESOLUTION_NOT_ACTIVE` | PASS | no effective date invented; no `ProvisionVersion` with empty `effective` created | run harness; scenario 10 | `derive_temporal_status`, `pending_decree`, `pending_condition`, `ResolutionFact`, `TRIGGER_COVERAGE`, `UNTRIGGERED`; `test_fi_temporal.py`, `test_fi_temporal_activation.py`, `test_dangling_temporal_cause.py` |
| 11 | Conflicting source evidence | two permanent versions same `effective=2020-01-01`, same `enacted=2020-01-01`, content `version-a` vs `version-b` | conflict/ambiguity not silently resolved | `violations=["section:1: 2 permanent versions with same effective='2020-01-01' and overlapping enacted dates (ambiguous precedence)"]`, result `CONFLICT_DETECTED` | PASS for detection; `PARTIAL` because conflict not resolved to correct legal source | no legal source authority resolution; no Egyptian conflict rule tested | run harness; scenario 11 | `check_no_overlapping_permanent_versions`, `DUPLICATE_PERMANENT_VERSION_ROW`, `TimelineIssue`, `FailedOp`, `ExecutionAuthorization`; `test_timeline_invariants.py`, `test_fi_bitemporal.py` |
| 12 | Later correction of previously recorded information | same `effective=2020-01-01`; `original` `enacted=2020-01-01`; `corrected` `enacted=2023-01-01`; query `2024-01-01`; `OperationSource.corrected_by` supported | no silent erasure; system-time reconstruction should be checked; no full bitemporal claim | `violations=[]`, `section_texts=["corrected"]`, `materialized_as_of="2024-01-01"`, result `PARTIAL_NO_FULL_BITEMPORAL_SYSTEM_TIME`, `system_time_query_parameter_in_materialize_pit=false` | `PARTIAL` | no `system_as_of` parameter in inspected `materialize_pit`; no full system-time history query; no Egyptian correction data tested | run harness; scenario 12; inspect `materialize_pit` signature | `OperationSource.corrected_by`, `corrigendum`, `SourceAnchor`, `materialized_as_of`, `Finding`, `MigrationEvent`, `test_fi_corrigendum*`, `test_fi_bitemporal.py`; `notes/CERTIFICATE_SCHEMA_V0.md` |

## Real `lexifina/egypt-law` checks

### Real-data scenario 1 original provision with no amendments

- Input: `dustur/art-001.md`, `as_of=2024-01-01`, pinned `a9a9f...`
- Expected: article text if record covers date; limitations shown
- Actual `python3 tools/on.py 2024-01-01 dustur art-001`: `# مادة 1` plus article text
- Actual `python3 global-law/tools/law.py show 2024-01-01 egypt/national/acts/dustur/art-001.md`: article text plus notes `current text only as publisher gave it`, `record starts`, `current-only`, no `Modifies`, `Applies`, commencement/conditions, transitional/saving rules
- Test result: PASS for as-of read on real source; not proof of complete temporal replay

### Real-data unknown historical record start

- Input: `as_of=2019-04-22`, record starts `2019-04-23`
- Expected: no claim pre-record law; no fabricated earlier version
- Actual `python3 tools/on.py 2019-04-22 dustur art-001`: exit 1 `dustur is not in the record on 2019-04-22`
- Actual `python3 global-law/tools/law.py show 2019-04-22 egypt/national/acts/dustur/art-001.md`: exit 1 `not in the record`, `record starts on 2019-04-23`, not day in force
- Test result: PASS for unknown/record-start handling; no original 2014 version

### Global Law test suite

- Command `python3 -m unittest tests.test_law_fixtures`
- Actual `Ran 123 tests`, `OK`
- Test result: PASS for `Global Law` tools on fixtures; not corpus completeness

## LawVM test suite evidence

Commands actually run in `.research/lawvm`:

```sh
uv run pytest -n 0 -q -m 'not network and not slow' \
  tests/test_fi_bitemporal.py \
  tests/test_fi_temporal.py \
  tests/test_fi_future_repeal.py \
  tests/test_fi_temporal_activation.py \
  tests/test_fi_duplicate_repeal_suppression.py \
  tests/test_timeline_invariants.py
# 170 passed in 2.39s

uv run pytest -n 0 -q tests/test_legal_operation_text_patch.py
# 16 passed in 0.24s
```

No network/slow tests, no full `scripts/ci.sh`, no full `tools/verify.py`, no production data, no upstream modification.

## Limitations

- Synthetic fixtures prove code paths, not Egyptian legal correctness.
- Real Egypt data is Constitution-only; no complete Egyptian replay.
- No Egyptian amendment-language parser was verified.
- No production data or production database was touched.
- No external repository was modified; external clones are isolated.
- No full test suite was run for every additional dataset candidate.
- No legal advice, no production readiness, no source/rights clearance.
