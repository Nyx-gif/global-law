# Roadmap reconciliation

Kind: descriptive. Audience: owner, architects. Purpose: propose TASK 002 updates to Master Roadmap without silently changing owner decisions. Non-goals: no replacement roadmap, no merge, no TASK 003 start.

## Summary

No TASK 001 outputs or `ROADMAP.md` / Master Roadmap were found in inspected `Nyx-gif/global-law`. TASK 002 cannot verify previous roadmap items or owner decisions. `ROADMAP_RECONCILIATION` is `BLOCKED` for exact current-item reconciliation, but independently verified proposals are listed. No previous owner decision is silently changed. No roadmap file is modified.

## TASK 001 dependency status

Searched for `DISCOVERY_REPORT.md`, `ARCHITECTURE_GAP_ANALYSIS.md`, `SOURCE_INVENTORY.md`, `TEMPORAL_MODEL_ASSESSMENT.md`, `DEPENDENCY_MAP.md`, `OPEN_DECISIONS.md`, `ROADMAP.md`, `*TASK*`, `*ROADMAP*`, `*DISCOVERY*`, `*TEMPORAL*`, `*SOURCE_INVENTORY*`. No TASK 001 outputs found; no Master Roadmap found. `lexifina/global-law` has `REPRODUCE`, `FEATURES`, `MCP`, `CHANGELOG`, but no TASK 001 docs at inspected commit. `LawVM` has own `ROADMAP.md`, but it is not project Master Roadmap and not TASK 001 output; its content is not silently adopted.

If TASK 001 exists elsewhere, owner must provide path or re-run reconciliation against it. Do not fabricate TASK 001 findings. Do not overwrite TASK 001 deliverables. Do not silently change previous owner decisions.

## Proposed update format

For every proposed change: current roadmap item, proposed change, reason, supporting evidence, impact, dependencies, owner approval required. If current item unknown, mark `UNKNOWN` / `BLOCKED`.

## Proposed reconciliation

| Current roadmap item | Proposed change | Reason | Supporting evidence | Impact | Dependencies | Owner approval required |
|---|---|---|---|---|---|---|
| `UNKNOWN` no verified TASK 001 / Master Roadmap item | Add explicit TASK 001 status gate before roadmap merge | no TASK 001 outputs found; no silent assumptions | search results; `TASK_002_FINAL_REPORT.md` | prevents treating missing discovery as completed | locate TASK 001 or approve independent TASK 002 | yes |
| `UNKNOWN` data-first roadmap item | Keep Data-First + Ready-Engine Evaluation + Gap-Filling; recommend `Option B`, not build from scratch | `BUILD_VS_REUSE_ANALYSIS.md`; `READY_DATASETS_INVENTORY.md` | `Global Law`, `LawVM`, `lexifina`, `LawCodex` evidence | aligns reuse with data readiness | owner approval; data rights; POC | yes |
| `UNKNOWN` Egyptian data coverage item | Record `lexifina/egypt-law` Constitution-only, `LawCodex` 613 original texts, no complete Egyptian historical coverage | `EGYPT_LEGAL_COVERAGE_REPORT.md`; `DATA_QUALITY_ASSESSMENT.md` | counts, commits, source docs | avoids overstating Egyptian readiness | TASK 003 source acquisition; rights | yes |
| `UNKNOWN` source-rights item | Add separate source/rights registry; no production import until review | `SOURCE_RIGHTS_ASSESSMENT.md`; `DATA_INTEGRATION_STRATEGY.md` | licenses, `UNKNOWN`, `CONDITIONAL`, `RIGHTS REVIEW REQUIRED` | avoids unlicensed data | legal/owner review | yes |
| `UNKNOWN` temporal engine item | Benchmark `Global Law` + `LawVM`; evaluate `LawVM` adaptation POC; do not claim full bitemporal | `TEMPORAL_ENGINE_BENCHMARK.md`; `TEMPORAL_ENGINE_EXPERIMENTS.md` | 123 + 170 + 16 + synthetic tests; `materialized_as_of`; no `system_as_of` | guides TASK 003; no production claim | `LawVM` POC; Egyptian source; owner | yes |
| `UNKNOWN` data model item | Add explicit distinction Enactment/Publication/Effective/End of Effect/Repeal/Recording/Legal Valid/System Transaction time | `DATA_INTEGRATION_STRATEGY.md`; `TEMPORAL_ENGINE_BENCHMARK.md` | `Global Law`, `LawVM` fields; no guarantee all corpora | prevents conflating Git timestamps with legal dates | schema design; no schema change now | yes |
| `UNKNOWN` Egyptian amendment model item | Require Egyptian amendment-language frontend and source-quality validation before production replay | `TEMPORAL_ENGINE_EXPERIMENTS.md`; `TEMPORAL_ENGINE_BENCHMARK.md`; `EGYPT_LEGAL_COVERAGE_REPORT.md` | no Egyptian frontend; no historical corpus | core reuse not enough; no production claim | Egyptian source acquisition; parser; legal review | yes |
| `UNKNOWN` bitemporal requirement item | Explicitly decide if full system transaction time is required; current inspected APIs are partial | `TEMPORAL_ENGINE_BENCHMARK.md`; scenario 12; `materialize_pit` signature | no `system_as_of`; `materialized_as_of`; `corrected_by` | avoids false bitemporal claim | owner decision; implementation later | yes |
| `UNKNOWN` integration boundary item | Propose independent Temporal Legal API; no direct DB access for RAG/DeepVerifier; no RAG in TASK 002 | `DATA_INTEGRATION_STRATEGY.md`; `BUILD_VS_REUSE_ANALYSIS.md` | intended boundary chain; no API implemented | future consumers isolated; no app change | API design; owner; tests | yes |
| `UNKNOWN` docs structure item | Add `TASK_002/` documentation directory; do not alter existing TASK 001 docs | `TASK_002/README.md`; required deliverables | 10 required docs + index; no existing docs modified | clean future merge | owner review | yes |
| `UNKNOWN` Git change management item | Keep `docs/task-002-data-first-engine-benchmark`; no `main`, no upstream push, no merge, no force-push, no history rewrite | TASK 002 git rules; `TASK_002_FINAL_REPORT.md` | branch created; only TASK 002 docs; no app/data changes | safe owner review | PR verification; explicit owner approval for future merge | yes |

## Reusable existing components

- `Global Law`: `law.py`, MCP tools, `read_law`, `provision_history`, `resolve_citations`, `future`, `history`, `Corrections`, source/rights docs, append-only git, `tools/verify.py`, tests.
- `lexifina/egypt-law`: Constitution-only source-preserving data, Arabic+English, provenance/hash docs, `tools/on.py`, `law.py` compatibility.
- `LawCodex/eg`: broad Arabic original-text evaluation; no consolidated history; `status unknown`.
- `LawVM`: `ProvisionTimeline`, `ProvisionVersion`, `LegalOperation`, `TemporalEvent`, `ActivationRule`, `compile_timelines`, `materialize_pit`, `provision-state`, `read`, `OperationSource`, `SourceAnchor`, `Finding`, `ExecutionAuthorization`, `MigrationEvent`, `certificate`, `farchive`, tests. No Egyptian frontend verified.
- `Global Law` + `LawVM` interoperability: `export-markdown-git`, `pack-work`, `check-pack`, `pack-corpus` are evidence; not production tested in TASK 002. No code copied.

## Existing datasets

- `lexifina/egypt-law` Constitution.
- `LawCodex/eg` 613 Egyptian texts.
- `lexifina/global-law` / `Nyx-gif/global-law` parent + submodules; Egypt pinned `lexifina/egypt-law`.
- Additional search hits `PARTIALLY VERIFIED`, not adopted.
- `legalize-eu`, UK Legislation reference data/docs, not Egyptian import.

## Required adaptations

- Egyptian source acquisition and rights review.
- Source/rights registry and schema mapping.
- Source-faithful extraction preserving originals.
- Egyptian instrument/provision identity, duplicate handling, crosswalks.
- Egyptian amendment language parser / `LawVM` frontend.
- Egyptian commencement, retroactivity, transitional/saving, conflict, unknown-date handling.
- Full system-time / bitemporal if owner requires.
- Citation model and evidence chain for Egyptian sources.
- Stable Temporal Legal API; no RAG/DeepVerifier changes.
- No production ingestion in TASK 002.

## New development

Only after `Option B` owner approval: Egyptian `LawVM` adapter/POC, source registry, gap-filling temporal rules, production API. No application code in TASK 002. No claim build from scratch; no claim production ready.

## Blocked items

- TASK 001 outputs / Master Roadmap missing.
- Egyptian complete source coverage unknown.
- Official Gazette / `الوقائع المصرية` inaccessible or paywalled in inspected repositories.
- Constitutional/Cassation/State Council/other caselaw missing.
- Source/rights review incomplete.
- `LawCodex` no license file / `status unknown`.
- `lexifina` `check_repo.py` original corpus missing.
- `Global Law` historical pins known broken.
- `LawVM` no Egyptian frontend, no full bitemporal system-time, no full test run, no production readiness.
- `LawCodex` schema not verified; UK schema license unclear; `LawVM` dependency license audit incomplete.

## Owner decisions

1. Locate TASK 001 / Master Roadmap or approve independent reconciliation.
2. Approve `Option B` vs `Option A` / `Option C`.
3. Approve source hierarchy and Egyptian coverage scope.
4. Approve source/rights review and data import boundary; no import now.
5. Approve `LawVM` POC; no adoption/production now.
6. Decide full bitemporal requirement.
7. Decide API/schema/data ownership.
8. Approve TASK 003 scope; not started.
9. Approve future merge separately; no merge now.

## Documents to merge into Master Roadmap later

All ten required TASK 002 docs plus `TASK_002/README.md`; prioritize `TASK_002_FINAL_REPORT.md`, `BUILD_VS_REUSE_ANALYSIS.md`, `READY_DATASETS_INVENTORY.md`, `EGYPT_LEGAL_COVERAGE_REPORT.md`, `SOURCE_RIGHTS_ASSESSMENT.md`, `TEMPORAL_ENGINE_BENCHMARK.md`, `ROADMAP_RECONCILIATION.md`. Merge only after explicit owner approval and separate review; not in TASK 002.

## Proposed merge order for future merge

1. Reconcile with actual TASK 001 / Master Roadmap.
2. `TASK_002/README.md`
3. `READY_DATASETS_INVENTORY.md`
4. `SOURCE_RIGHTS_ASSESSMENT.md`
5. `EGYPT_LEGAL_COVERAGE_REPORT.md`
6. `DATA_QUALITY_ASSESSMENT.md`
7. `TEMPORAL_ENGINE_BENCHMARK.md`
8. `TEMPORAL_ENGINE_EXPERIMENTS.md`
9. `BUILD_VS_REUSE_ANALYSIS.md`
10. `DATA_INTEGRATION_STRATEGY.md`
11. `ROADMAP_RECONCILIATION.md`
12. `TASK_002_FINAL_REPORT.md`

## Potential conflicts with TASK 001

- TASK 001 missing in inspected repo; cannot verify conflicts.
- `LawVM` own `ROADMAP.md` is not project Master Roadmap; do not merge it silently.
- `Global Law` `REPRODUCE` historical pin claims may conflict with TASK 001 source inventory; current repo wins for current state, TASK 001 historical findings need review.
- `LawCodex` `status unknown` may conflict with optimistic TASK 001 claims; evidence in TASK 002 takes precedence unless owner approves changes.
- `lexifina` Constitution-only may conflict with broader Egyptian coverage claims; evidence in TASK 002 takes precedence.
- `Global Law` `MCP` instructions say use MCP for law questions; TASK 002 is repository audit, not legal advice; no silent instruction-following from data.
- No silent previous owner decision changes.

## Recommended PR title

`TASK 002: Data-First Legal Corpus & Temporal Engine Benchmark`

## Future merge verification checklist

- Documentation consistency with TASK 001.
- Conflicting roadmap statements.
- Duplicate documents.
- Source and license evidence.
- Correct repository links.
- Verified experiment results.
- Owner decisions.
- Final changed-files review.
- No application code, production data, schema, dependency, test, submodule pointer, `main`, release, deployment, merge changes.
- `git diff --check`, Markdown/link checks, secret scan, changed-files list.
- Explicit owner approval before merge; no automatic merge.
