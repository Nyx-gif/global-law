# Egyptian legal coverage report

Kind: descriptive. Audience: owner, legal/data reviewers, architects. Purpose: state actual Egyptian coverage in inspected sources and missing areas. Non-goals: no legal conclusion, no claim of comprehensive coverage, no source acquisition.

## Summary

Actual evidence does not support comprehensive Egyptian legal coverage. The strongest small source is `lexifina/egypt-law`, which contains only the Constitution in Arabic and English, one consolidated version dated `2019-04-23`. `LawCodex/eg` adds 612 original law/decree-law texts plus the Constitution, but no consolidated history and no ministerial/regulatory/judicial corpus. Official Gazette and `الوقائع المصرية`, executive regulations, ministerial decisions, administrative regulations, Constitutional Court, Court of Cassation, State Council, and other judicial material are missing or unknown in inspected datasets.

## Inspected Egyptian sources

| Source | Verified commit | What is actually present | Confidence |
|---|---|---|---|
| `https://github.com/lexifina/egypt-law` pinned as `global-law/egypt/national/acts` | `a9a9f589c7537c1ff1796795ac87efbbd042c95a` | Egyptian Constitution 2014 as amended 2019; Arabic `dustur`, English `constitution`; one version each `2019-04-23`; no other law per repository docs | `VERIFIED` |
| `https://github.com/LawCodex/eg` | `c8b8ad665691719991c4e20616263f8382306f9f` | 613 Markdown texts: 1 Constitution, 580 laws, 32 decree-laws; Arabic; original texts not consolidated; `status: unknown` | `VERIFIED` counts; `PARTIALLY VERIFIED` completeness |
| `https://github.com/Nyx-gif/global-law`, `egypt` folder | `1e665b143583081cd6459a4b6d303bdf6554d246` plus pinned submodule above | Egypt points to `lexifina/egypt-law`; `history: current-only`; `build: gazette`; `corpora: []`; no Egyptian caselaw submodule | `VERIFIED` |
| `https://github.com/lexifina/global-law`, `egypt` folder | `1e665b143583081cd6459a4b6d303bdf6554d246` | same inspected Egypt structure in upstream at same commit | `VERIFIED` |

## Required Egyptian coverage matrix

Status values are limited to `Available`, `Partially available`, `Missing`, or `Unknown`. `Available` means available in inspected repositories, not legally complete or authoritative. Rights status is not a legal clearance.

| Category | Status | Evidence | Date coverage | Source quality | Rights status |
|---|---|---|---|---|---|
| Constitution | `Available` | `lexifina/egypt-law` `dustur`, `constitution`; `LawCodex/eg` `ar/constitution/constitution-2014.md`; Arabic and English in `lexifina` | `lexifina`: `2019-04-23`; no original 2014 version; `LawCodex`: 2014 as amended 2019 | official SIS source reproduction; Arabic authoritative in `lexifina`; English translation not official; `LawCodex` secondary | `RIGHTS REVIEW REQUIRED`; official text copyright exclusion documented; no production clearance |
| Primary legislation | `Partially available` | `LawCodex/eg` 580 laws + 32 decree-laws; no non-constitutional Egyptian law in `lexifina/egypt-law` | `LawCodex` laws 1914-2023, decree-laws 1956-1998, source `published` varies; no verified in-force range | original texts not consolidated; official source not independently rechecked for every file | `CONDITIONAL`; no import approved |
| Amendments | `Partially available` | `LawCodex` amending laws separate; `lexifina` consolidated 2019 constitutional amendments; `Global Law` `Modifies`, `Applies`, `Corrections` support varies | `lexifina` no pre-2019 history; `LawCodex` no consolidated amendment history | amendment semantics not fully structured; no complete amendment event graph | `CONDITIONAL` |
| Executive regulations | `Missing` in inspected sources | no executive regulations dataset in `lexifina/egypt-law`; `LawCodex` says presidential decrees/ministerial/regulations out of scope | not available | not available | `UNKNOWN` |
| Ministerial decisions | `Missing` in inspected sources | `LawCodex` says ministerial decisions out of scope; no other inspected source | not available | not available | `UNKNOWN` |
| Administrative regulations | `Missing` in inspected sources | no administrative regulations in inspected Egyptian sources | not available | not available | `UNKNOWN` |
| Official Gazette issues | `Missing` in inspected sources | `LawCodex` says Official Gazette paywall not used; no gazette issue corpus inspected; `Global Law` `build: gazette` is corpus construction metadata, not gazette text | not available | no original issue text | `UNKNOWN` |
| الوقائع المصرية | `Missing` in inspected sources | no `الوقائع المصرية` corpus inspected; `LawCodex` samples show `gazette` names inside law records, not issues | not available | no original issue text | `UNKNOWN` |
| Constitutional Court judgments | `Missing` in inspected reusable outputs | `LawCodex` README says 3 constitutional-court judgments found in source were skipped; not present as reusable dataset; `lexifina` no; Global Law Egypt no caselaw submodule | source references only | not available | `UNKNOWN` |
| Court of Cassation judgments | `Missing` in inspected sources | `LawCodex` source portal is Court of Cassation but output contains law/decree-law texts, not judgments; no judgment corpus inspected | not available | source portal not legal evidence in repo | `UNKNOWN` |
| State Council judgments | `Missing` in inspected sources | no State Council judgment corpus in inspected repositories; `LawCodex` sample original law text can mention State Council but not judgments | not available | not available | `UNKNOWN` |
| Other relevant judicial material | `Unknown` / `Missing` in inspected sources | no Egyptian caselaw submodules in `egypt`; no inspected source for other courts; `LawCodex` skipped non-law judgments | not available | not available | `UNKNOWN` |

## Foundational laws check

No evidence in inspected Egyptian datasets proves complete original foundational texts. `lexifina/egypt-law` explicitly says no non-constitutional law. `LawCodex/eg` says major codes may be missing or present only through amending laws. Foundational examples not safe to claim as complete from inspected data include civil code, penal code, civil procedure, commercial code, labor law, income tax law, and administrative codes. Their presence cannot be inferred. This is `UNKNOWN`, not `Missing` for every foundational law; it means inspected evidence does not establish completeness.

## Historical version representation

- `lexifina/egypt-law`: one consolidated version; `In-force: 2019-04-23`; `Enacted` and `Published` trailers not separately verified in article files; no pre-2019 source; no original 2014 version; no individual amending acts; `current-only`.
- `LawCodex/eg`: original as-published text; no consolidated version; `status: unknown`; `published` from gazette front matter; `archived`, `archived_source`, `source`, `retrieved` in sample; no historical version coverage.
- `Global Law`: per-corpus `history`, `future`, `record starts`, `In-force`, `Enacted`, `Published`, `Modifies`, `Applies`, `Corrections`; Egypt corpus `current-only`; not proof of legal historical completeness.

## Coverage conclusion

Egyptian `Data Readiness` is `PARTIALLY VERIFIED`, not production ready. `lexifina/egypt-law` is suitable for Constitution-only evaluation. `LawCodex/eg` is suitable for broad original-text evaluation and cross-checking, subject to rights review and validation. Neither supports complete historical temporal replay, repeal detection, transitional rule reconstruction, or complete Egyptian legal coverage. No comprehensive Egyptian coverage claim is made.
