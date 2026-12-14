# Build vs reuse analysis

Kind: descriptive. Audience: owner, architects, engineers. Purpose: recommend evidence-based strategy among ready data, gap filling, and ready temporal engine. Non-goals: no implementation, no production approval, no claim to build from scratch.

## Summary

Recommended strategy: `Option B - Ready Data + Gap Filling`. Reuse `Global Law` for source-preserving git history, provenance, as-of reads, corrections, and MCP; evaluate `LawVM` for executable replay rather than rebuilding a temporal kernel; use `LawCodex` for Egyptian original-text breadth as an evaluation/cross-check source, not authoritative replacement; use UK Legislation and legalize-eu only as reference architectures. Fill verified gaps: Egyptian source acquisition, rights review, historical corpus, Egyptian amendment-language frontend, Egyptian commencement/retroactivity/transitional rules, citation model, full system-time bitemporal handling if required, and production API. Do not build everything from scratch. Owner approval is required before adopting `LawVM`, importing data, or building a new engine.

## Strategic objective check

- Data-first: `PARTIALLY VERIFIED`. `lexifina/egypt-law` small but complete for Constitution only; `LawCodex` broad but not consolidated; no complete Egyptian official corpus.
- Ready-engine evaluation: `VERIFIED`. `Global Law` and `LawVM` inspected; `LawVM` tests run; no production readiness. Evidence: `eliask/lawvm` at commit `e5f5f696c30ea6dc04e7908a82ac6eb547fa9636`, in an isolated `uv` environment, `uv run pytest -n 0 -q -m 'not network and not slow' tests/test_fi_bitemporal.py tests/test_fi_temporal.py tests/test_fi_future_repeal.py tests/test_fi_temporal_activation.py tests/test_fi_duplicate_repeal_suppression.py tests/test_timeline_invariants.py` -> `170 passed in 2.39s`, and `uv run pytest -n 0 -q tests/test_legal_operation_text_patch.py` -> `16 passed in 0.24s`. Commands, environment and outputs are recorded in `TEMPORAL_ENGINE_EXPERIMENTS.md`; the repository and commit are recorded in `TASK_002_FINAL_REPORT.md`. Not run: full `scripts/ci.sh`, any `network` or `slow` marked test, and any Egyptian test.
- Gap filling: `VERIFIED`. Gaps identified; not implemented.
- Reuse what works: `PARTIALLY VERIFIED`. `Global Law` already reusable; `LawVM` core reusable but Egyptian adaptation unverified.
- Preserve source integrity: `VERIFIED` designs; no data imported.
- Future independent service: `ASSUMED` target architecture in `DATA_INTEGRATION_STRATEGY.md`; not implemented.
- TASK 001 dependency: `BLOCKED`. No TASK 001 files or Master Roadmap found; no TASK 001 findings fabricated.

## Options

### Option A ready data first

Use available datasets as much as possible; implement minimal supporting functionality.

| Dimension | Assessment |
|---|---|
| Data completeness | Weak. `lexifina/egypt-law` only Constitution; `LawCodex` broad but not consolidated; no official gazette/caselaw/ministerial/regulatory data; no complete Egyptian rights clearance |
| Historical correctness | Weak. `lexifina` one version; `LawCodex` original not consolidated; `status unknown`; no complete amendment/repeal reconstruction |
| Legal source quality | Mixed. `lexifina` strong for Constitution; `LawCodex` secondary archived source; no full official source recheck; no production legal authority claim |
| Licensing | `CONDITIONAL`; no production import; rights review required; `LawCodex` no license file; `lexifina` official-text exclusion + CC0 own contributions; no independent legal conclusion |
| Bitemporal capability | Weak for full bitemporal; `Global Law` as-of + corrections; no full system-time; `LawVM` not required in pure Option A |
| Amendment replay | Weak in ready data alone; `Global Law` reads history but does not complete Egyptian replay; `LawCodex` no history; no Egyptian parser |
| Evidence traceability | Strong source/provenance metadata in `lexifina` and `LawCodex`; no complete rights/evidence chain; no production certification |
| Integration complexity | Lowest initially; weak semantics; rework likely later; no engine reuse |
| Maintenance | Low initial; high future legal/data correction burden; unknown source updates; no repeal engine |
| Security | No production data; no secrets; no code execution in Global Law docs; source scanning/provenance still needed |
| Testing | `Global Law` tests; no complete Egyptian corpus tests; no `LawCodex` tests; no production certification |
| Long-term ownership | Owner must own source acquisition, rights, data quality, corrections, missing semantics; no engine expertise required initially |
| Estimated engineering effort | `ASSUMED`: low start, high rework; no numerical score |

### Option B ready data plus gap filling

Use available datasets and suitable existing engines; develop only missing capabilities.

| Dimension | Assessment |
|---|---|
| Data completeness | Best current balance; reuse `lexifina` + `LawCodex` for evaluation, then fill acquisition/rights/history gaps; no claim complete Egyptian coverage |
| Historical correctness | Better than A; `LawVM` can model events but Egyptian source data still needed; conflicts preserved; no full production proof |
| Legal source quality | Reuse official-source-preserving `Global Law`, add source/rights registry; `LawCodex` cross-check not authority; no legal conclusion |
| Licensing | Reuse CC0 own contributions + official-text exclusion where cited; separate `LawCodex` conditional; `LawVM` MIT; no import; owner/legal review |
| Bitemporal capability | Reuse legal valid time; identify full system-time gap; `LawVM` partial; `Global Law` partial; fill if required; no full bitemporal claim |
| Amendment replay | Reuse `LawVM` core; build Egyptian frontend/adapter; verify partial/full repeal, delayed/retroactive/transitional, conflicts; not build kernel from scratch |
| Evidence traceability | Reuse `OperationSource`, `SourceAnchor`, `Finding`, `ExecutionAuthorization`, `Corrections`, source hashes; add source/rights registry; no production certification |
| Integration complexity | Medium; source schema mapping + Egyptian adapter + API; avoid rebuilding replay; `Global Law` storage can interoperate |
| Maintenance | Shared upstream `LawVM` + `Global Law`, own Egyptian adapter/data; tests; pin versions; rights registry; no claim upstream production SLA |
| Security | No secrets; no production data; safe isolated tests; source injection treated as data; no LLM legal authority; production hardening required |
| Testing | Reuse 123 + 170 + 16 + synthetic scenarios; add Egyptian fixtures, rights checks, unknown/conflict tests; no production claim |
| Long-term ownership | Owner retains architecture/source/legal decisions; adopt `LawVM` only after POC; own gap filling; no merge now |
| Estimated engineering effort | `ASSUMED`: medium, highest value; no numerical score; TASK 003 POC recommended |

### Option C ready temporal engine

Adopt an existing temporal engine and adapt it to Egyptian legal data.

| Dimension | Assessment |
|---|---|
| Data completeness | Independent of engine; still weak Egyptian data; engine does not supply legal coverage |
| Historical correctness | Depends on `LawVM` adaptation quality; no verified Egyptian frontend; no production proof |
| Legal source quality | Source preservation not automatic; need source/rights registry; no official Egyptian parser |
| Licensing | `LawVM` MIT; no data license; `CONDITIONAL`; no import; dependency audit |
| Bitemporal capability | `LawVM` strongest inspected engine; full system-time `Partial`; adaptation needed |
| Amendment replay | `LawVM` supported core; no Egyptian amendment language; no complete Egyptian source |
| Evidence traceability | `LawVM` strong evidence model; no Egyptian production evidence chain |
| Integration complexity | Higher than B for data-first start; no need to build kernel; API adaptation still needed |
| Maintenance | Upstream dependency risk; own adapter; `farchive`; no production SLA; pin and test |
| Security | Isolated POC; no production; source injection as data; no secrets |
| Testing | `LawVM` 170 + 16 + synthetic; no Egyptian tests; POC needed |
| Long-term ownership | Owner must own adapter and legal semantics; `LawVM` not production-approved |
| Estimated engineering effort | `ASSUMED`: high; no numerical score; not recommended before data/rights foundation unless Option B POC proves adaptation |

## Evidence-based comparison

| Dimension | Option A ready data first | Option B ready data + gap filling | Option C ready temporal engine |
|---|---|---|---|
| Evidence strength | weak data completeness | strongest balance | strongest engine, not data |
| Reuse | `Global Law`, `lexifina`, `LawCodex` | same + `LawVM` | `LawVM` + chosen data |
| Build from scratch? | no | no, only gap filling | no, but adaptation required |
| Egyptian readiness | partial Constitution + broad originals | best recommendation | unproven |
| Full bitemporal | missing | gap identified | partial in `LawVM`, not production |
| Rights | conditional | conditional | data separate from MIT |
| Owner decision | optional if minimal | required | required |

## Recommendation

Choose `Option B`. Confidence `PARTIALLY VERIFIED`. Reason: `Global Law` provides provenance and as-of reads; `LawVM` provides verified temporal replay core; Egyptian data is insufficient for complete historical replay; rights are unresolved; no Egyptian frontend. Building from scratch is not justified by evidence. `Option C` is a later step after a POC, not a current standalone recommendation. `Option A` alone would leave historical correctness gaps.

Do not recommend production adoption. Do not recommend building from scratch. Do not import data. Do not start TASK 003 automatically. Wait for owner review and approval.

## Required owner decisions

1. Approve `Option B` or choose `Option A` / `Option C`.
2. Choose source-of-truth hierarchy for Egyptian law: official SIS, official gazette, Court of Cassation, `lexifina`, `LawCodex`, other.
3. Approve source/rights review and any production data import; no import in TASK 002.
4. Approve `LawVM` adaptation POC vs no engine adoption.
5. Decide whether full system transaction time / bitemporal reconstruction is required for 8Giga.
6. Decide Egyptian coverage scope: Constitution first, then primary legislation, amendments, regulations, ministerial decisions, gazette, caselaw.
7. Decide API contract and consumer boundary for RAG/DeepVerifier; no RAG implemented.
8. Decide TASK 001 status and Master Roadmap location; no TASK 001 found.
9. Decide TASK 003 scope; not started.

## No silent changes

No owner decision is changed. No existing roadmap is replaced. No application code, production data, submodule pointer, dependency, test, `main`, or upstream repository is changed.
