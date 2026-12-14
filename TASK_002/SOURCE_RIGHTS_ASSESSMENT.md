# Source rights assessment

Kind: descriptive. Audience: owner, legal reviewer, data engineer. Purpose: separate technical availability from source rights and license obligations. Non-goals: no legal advice, no copyright conclusion beyond cited evidence, no import approval.

## Summary

Technical availability is not rights clearance. `Global Law` own contributions are CC0, but law text remains under submodule/source terms. `lexifina/egypt-law` documents Egyptian official-text copyright exclusion and CC0 Lexifina contributions, but production use still needs owner/legal review. `LawCodex/eg` states CC0 Markdown conversion but has no GitHub license file and no independent source/rights audit. `LawVM` is MIT, but that does not license Egyptian legal data. UK and EU sources have their own OGL, EUR-Lex, Westlaw, attribution, and dual-license conditions and are not Egyptian data.

## Required classifications

Classification values: `APPROVED FOR EVALUATION`, `APPROVED FOR INTERNAL TESTING`, `CONDITIONAL`, `RIGHTS REVIEW REQUIRED`, `NOT APPROVED FOR IMPORT`, `UNKNOWN`.

| Candidate | Repository license | Code/data/both | Third-party restrictions | Attribution | Redistribution | Commercial use | Derivative database | Unresolved rights | Class |
|---|---|---|---|---|---|---|---|---|---|
| `Nyx-gif/global-law` | CC0 1.0 Universal for own contributions, `LICENSE.md` | own contributions; law text in submodules under own terms | submodule `LICENSE`, `SOURCES.md`, `REPRODUCE.md`; source-specific restrictions | CC0 no attribution requirement for own contributions; underlying sources may require attribution | own contributions yes; underlying law text separate | own contributions yes; underlying separate | own contributions yes; underlying separate | submodule rights not all audited; historical pins broken; source authority separate | `APPROVED FOR EVALUATION`; `CONDITIONAL` for production |
| `lexifina/global-law` upstream | CC0 1.0 Universal own contributions; law text in submodules | same as `Nyx-gif` | same | same | same | same | same | upstream push access not used; not push destination | `APPROVED FOR EVALUATION`; not push target |
| `lexifina/egypt-law` | official texts not protected under Egyptian Law No. 82/2002 art. 141 as quoted; Lexifina own contributions CC0 1.0; no claim publisher endorses | data + docs + tools | official SIS source; English translation not official; original text copyright status not independently legally reviewed; source page can change | SIS attribution retained; CC0 own contributions; no publisher endorsement | likely for official text under cited law but owner/legal review needed; not a blanket guarantee | likely for official text under cited law but owner/legal review needed; not a blanket guarantee | not explicitly granted; review | Egyptian art. 141 applied by repository, not independently verified; no production clearance; English translation rights | `APPROVED FOR EVALUATION`; `CONDITIONAL`; `RIGHTS REVIEW REQUIRED`; not `APPROVED FOR IMPORT` |
| `LawCodex/eg` | no GitHub license detected; README says Egyptian official documents not copyright protected; Markdown conversion CC0 | data + docs; scripts included; no explicit script license separate from conversion statement | Court of Cassation source; Internet Archive; official SIS for Constitution; possible third-party material inside law texts; source not fully rechecked | source URLs, archived sources, retrieval metadata retained; exact attribution requirements unclear | CC0 conversion stated, but no license file; official text exclusion separate; review | CC0 conversion stated, but no license file; review | CC0 conversion may permit derivatives, but underlying data rights and conversion terms unclear; no explicit production grant | no license file; no source/rights audit; `status: unknown`; conversion note not legal opinion | `APPROVED FOR EVALUATION`; `CONDITIONAL`; `RIGHTS REVIEW REQUIRED`; not `APPROVED FOR IMPORT` |
| `eliask/lawvm` | MIT `LICENSE`; `pyproject.toml license = MIT` | code; included small fixtures/data not fully rights-audited | `farchive` dependency; external source repositories; bundled docs; no bundled Egyptian corpus found; full dependency license audit not completed | MIT notice retained; external data separate | code yes under MIT; data separate | code yes under MIT; data separate | code adaptation allowed under MIT; data separate | dependency license audit not complete; no production approval | `APPROVED FOR EVALUATION`; `CONDITIONAL` for adaptation; data separate |
| `LawCodex` organization generally | no org-level license inferred; `LawCodex/eg` no license info | varies | varies | varies | unknown | unknown | unknown | no blanket organization rights | `UNKNOWN`; `NOT APPROVED FOR IMPORT` |
| `legislation/*` UK reference repositories | OGL v3 for legislation.gov.uk content with attribution; dual licensing EUR-Lex/Westlaw; `legislation-gate-amendments` LGPL-3.0; `clml-schema` Crown copyright no explicit license in README; `data-documentation` OGL statement | data/code/schema separately | EUR-Lex `2011/833/EU`, EU CC BY 4.0, Westlaw, Crown, King's Printer; third-party content | attribution required; suggested wording in `reuse-licence.md`; Westlaw attribution | OGL permits with conditions; dual licenses both apply; schema license unclear | OGL permits; dual licenses both apply; schema license unclear | OGL permits; dual licenses both apply; schema license unclear | not Egyptian; schema license unclear; specific document restrictions possible | `CONDITIONAL`; `RIGHTS REVIEW REQUIRED`; reference only |
| `legalize-dev/legalize-eu` | pipeline MIT; data EUR-Lex consolidated texts and EU-owned editorial CC BY 4.0; metadata CC0 1.0; document-specific restrictions; not official | code + data | EUR-Lex legal notice; third-party works; images; official sources; not official verified text | attribution required; suggested EU attribution; no official endorsement | CC BY 4.0 for EU-owned content with attribution; restrictions | CC BY 4.0 for EU-owned content with attribution; restrictions | CC BY 4.0 for EU-owned content with attribution; restrictions | not Egyptian; not official; document-specific restrictions; source gaps | `CONDITIONAL`; reference only; no Egyptian import |
| Additional Egyptian GitHub search hits | `null`, `NOASSERTION`, or stated MIT only in API response; not independently reviewed | unknown | unknown | unknown | unknown | unknown | unknown | no source/rights audit; not inspected capabilities | `UNKNOWN`; `RIGHTS REVIEW REQUIRED`; `NOT APPROVED FOR IMPORT` |

## `lexifina/egypt-law` rights details

`LICENSE` states:

- legal text is Constitution of Arab Republic of Egypt 2014 with April 2019 amendments, published by State Information Service, a state body
- Arabic `dustur` authoritative from SIS Arabic page retrieved 2026-11-02; English `constitution` translation from SIS PDF retrieved 2026-10-29; English typing errors kept; official Arabic text authoritative in repository
- official texts are not protected by copyright in Egypt; Law No. 82 of 2002 on Protection of Intellectual Property Rights, article 141, quoted; official documents excluded, but collections can still have protectable arrangement/selection if original
- Lexifina contributions: version arrangement, commit messages, tables, tools dedicated CC0 1.0 Universal
- no AI wrote/translated/corrected legal text; no AI runs at build time per `REPRODUCE.md`; scripts written by AI per repository text, not applied to production data here
- publisher does not endorse repository; no legal conclusions from this document

## `LawCodex/eg` rights details

`README.md` states:

- official documents such as laws, decrees, judicial decisions are not copyright protected under Egyptian Law No. 82 of 2002 art. 141
- Markdown conversion published under CC0
- source Court of Cassation `cc.gov.eg`, Internet Archive captures; `status: unknown`; no consolidated versions; no claim about in-force/repeal
- no GitHub `licenseInfo` returned by `gh repo view LawCodex/eg`; no separate `LICENSE` file observed at repository root

No conclusion is made that every embedded legal text, source scan, translation, annotation, or third-party material is clear. No import is approved.

## Global Law rights details

`global-law/LICENSE.md` states CC0 for jurisdiction tree, manifest, tools, tests, docs, visualisations; says law itself is not in repository; each country repo has own `LICENSE`, `SOURCES.md`, `REPRODUCE.md`; CC0 does not change status of text in submodule. This matches inspected Egypt pinned `LICENSE`. No push to upstream is performed. `upstream` remote is read-only for this task; `origin` `Nyx-gif/global-law` is push target if permissions verified; no upstream push attempted.

## Unresolved rights questions for owner/legal review

1. Is production use of official Egyptian text permitted in target jurisdictions beyond quoted Egyptian art. 141? No legal conclusion made.
2. Are `LawCodex` CC0 conversion and no-license statements sufficient for production derivative databases? Owner/legal review required.
3. Are original source scans, archived pages, English translations, or third-party content inside law texts separately restricted?
4. Are `LawCodex` scripts under same CC0 as data? Not explicitly separated.
5. Are UK/EU reference materials needed? They are not Egyptian data and are not imported; if used, OGL/EUR-Lex/Westlaw obligations must be handled.
6. Are LawVM dependencies and bundled fixtures production-cleared? Dependency and data license audit required.
7. Are any restricted legal documents or official gazette paywalls needed? No restricted documents were downloaded; owner must obtain rights.

## Import boundary

No downloaded third-party datasets are committed. No restricted legal documents are committed. No application code or production data changes are made. `APPROVED FOR EVALUATION` and `APPROVED FOR INTERNAL TESTING` do not authorize import, redistribution, production use, or legal reliance. `UNKNOWN`, `RIGHTS REVIEW REQUIRED`, `CONDITIONAL`, and `NOT APPROVED FOR IMPORT` require owner/legal review. `NOT APPROVED FOR IMPORT` applies now to unverified additional candidates.
