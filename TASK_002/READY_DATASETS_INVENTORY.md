# Ready datasets inventory

Kind: descriptive. Audience: data engineers, architects, owner. Purpose: inventory identified datasets with actual evidence and import limits. Non-goals: no dataset import, no rights clearance, no claim of complete Egyptian coverage.

## Summary

Reusable data exists, but no listed Egyptian source proves complete historical legal coverage. `lexifina/egypt-law` provides only the Egyptian Constitution. `LawCodex/eg` provides 613 Egyptian Markdown texts, mostly original texts, not consolidated historical versions. Global Law is primarily a git-backed corpus and source/provenance layer, not proof of legal completeness. `lexifina/global-law` itself contains no legal text except through submodules.

## Inventory

### Dataset `GL-GLOBAL-LAW`

- Name: Global Law
- Repository or source URL: `https://github.com/Nyx-gif/global-law`, upstream `https://github.com/lexifina/global-law`
- Verified commit: `1e665b143583081cd6459a4b6d303bdf6554d246`
- Owner: `Nyx-gif`, upstream owner `lexifina`
- Jurisdiction: multi-jurisdiction; Egypt relevant through `egypt/national/acts`
- Legal category: legislation, case law, metadata; structure varies by submodule
- Document count: not a single verified count; submodules are separate corpora. Egypt pinned submodule points to `lexifina/egypt-law` at `a9a9f589c7537c1ff1796795ac87efbbd042c95a`
- Date range: varies by corpus; no global verified range
- File formats: Markdown, JSON, git submodules, corpus-specific files
- Language: varies; Egypt Arabic and English in pinned Egypt corpus
- Original source: each corpus has own `SOURCES.md`, `REPRODUCE.md`, `LICENSE`, metadata; Global Law license says it contains no legal text of its own
- Authority level: technical aggregation, not legal authority; original source retains authority
- Historical coverage: per corpus `history`: `in-force`, `replayed`, `as-enacted`, `current-only`, or `metadata-only`; Egypt `current-only`
- Amendment coverage: `In-force`, `Enacted`, `Published`, `Modifies`, `Applies`, `Corrections`, `future` support varies by corpus; Egypt has one consolidated version
- Metadata completeness: `manifest.json`, `jurisdiction.json`, corpus files; completeness varies; no global numerical score claimed
- Source provenance completeness: per-corpus sources; no global verification of every source; Global Law verification docs list known broken historical pins
- License: CC0 1.0 Universal for Global Law own contributions; law text remains under each source repository's terms, `LICENSE.md`
- Usage restrictions: no assumption that legal text is free everywhere; submodule terms control data; attribution and dual licensing may apply in non-Egyptian corpora
- Download or acquisition method: `git clone`, `git submodule update --init`, `tools/countries.py`, `tools/law.py`; `REPRODUCE.md`
- Import feasibility: `APPROVED FOR EVALUATION`, not approved for production import
- Known limitations: `REPRODUCE.md` documents missing historical pins; `FEATURES.md` says current-only, as-enacted, future branch, missing `Modifies`, `Applies`, transitional/saving rules; submodules can be incomplete
- Verification status: `VERIFIED` repository, owner, fork, default branch, commit, remote, clean working tree; `PARTIALLY VERIFIED` corpus-wide quality; Global Law `python3 -m unittest tests.test_law_fixtures`: 123 tests OK in this environment
- TASK 002 use: target technical repository and reference implementation evidence; not a complete Egyptian legal corpus

### Dataset `EG-LEXIFINA-EGYPT-LAW`

- Name: Egypt Law
- Repository or source URL: `https://github.com/lexifina/egypt-law`
- Verified commits: `lexifina/egypt-law` main `881fba256d3524c0716357d3b12308e2a8944232`; Global Law pinned `a9a9f589c7537c1ff1796795ac87efbbd042c95a`
- Owner: `lexifina`
- Jurisdiction: Egypt, `EG`, Africa/Cairo
- Legal category: Constitution only; Arabic authoritative and English translation
- Document count: 2 acts in pinned corpus; `constitution` and `dustur`; `data/versions.json` has 1 version per act; `data/commits.csv` has 2 starts; total 540 files including docs/data/tools, not 540 legal instruments
- Unit counts: Arabic `dustur`: preamble + 254 article numbers + 3 additional bis articles = 258 units; English `constitution`: preamble + 254 articles = 255 units; actual `art-*.md` counts observed 257 and 254; `data/versions.json` uses 258 and 255
- Date range: `2019-04-23` to `2019-04-23`; no earlier version in source; Constitution as amended April 2019
- File formats: Markdown one article per file, JSON, CSV, SHA256, SVG
- Language: Arabic authoritative; English translation not official; English preserves printed typing errors
- Original source: State Information Service Egypt (`sis.gov.eg`); Arabic page retrieved 2026-11-02; English PDF retrieved 2026-10-29
- Authority level: government-published reproduction of official source; publisher does not endorse repository; Arabic is authoritative in repository docs; no legal authority claim for translation
- Historical coverage: `current-only`; no original 2014 version, no pre-2019 amendments, no individual amending acts; Global Law pinned corpus says text only as publisher gave it
- Amendment coverage: consolidated 2019 amendments represented in final text; no amendment event history; `vulnerabilities/` not yet run; no `Modifies`/`Applies` detail in this corpus
- Metadata completeness: `data/repo.json`, `data/versions.json`, `data/laws.csv`, `data/commits.csv`, `data/corpus.sha256`, per-article front matter not separately verified; `laws.csv` has header only
- Source provenance completeness: sources, retrieval dates, hashes, conversion notes in `REPRODUCE.md` and `LICENSE`; `check_repo.py` requires original corpus file not included, so full rebuild check not run
- License: official texts not protected under Egyptian Law No. 82 of 2002 art. 141 as quoted; Lexifina own arrangement/tools CC0 1.0; no claim of publisher endorsement; rights review still recommended before production import
- Usage restrictions: `RIGHTS REVIEW REQUIRED` for production import; no restricted legal documents downloaded; no third-party source copied
- Download or acquisition method: `git clone`, pinned submodule; source URLs in `REPRODUCE.md`
- Import feasibility: `APPROVED FOR EVALUATION`; `CONDITIONAL` for production import
- Known limitations: no non-constitutional Egyptian law in this repository; no historical versions; English translation not official; headings/footnotes excluded; source page may change; no completeness claim
- Verification status: `VERIFIED` counts, commits, files, commands run; `python3 tools/on.py 2024-01-01 dustur art-001` output inspected; `python3 tools/on.py 2019-04-22 dustur art-001` failed `not in the record`; Global Law `law.py show` emitted limits notes; `python3 tools/check_repo.py` could not run because `--corpus` original corpus is absent
- TASK 002 use: strongest small Egyptian source in inspected set

### Dataset `EG-LAWCODEX`

- Name: LawCodex Egypt
- Repository or source URL: `https://github.com/LawCodex/eg`
- Verified commit: `c8b8ad665691719991c4e20616263f8382306f9f`
- Owner: `LawCodex`
- Jurisdiction: Egypt, `EG`
- Legal category: Constitution, laws, decree-laws; not regulations, ministerial decisions, gazette issues, judgments
- Document count: 613 Markdown files under `ar/`: 1 Constitution + 580 laws + 32 decree-laws; README says total 613 texts; retrieval 2026-10-13
- Source claims in README: 661 archived pages fetched; 612 laws/decree-laws with text; 3 constitutional-court judgments skipped; these source counts were not independently re-scraped
- Date range: laws `ar/laws/<year>` 1914-2023; decree-laws 1956-1998; Constitution 2014 as amended 2019; individual `published` metadata varies; no verified legal coverage range
- File formats: Markdown with YAML front matter
- Language: Arabic only
- Original source: Court of Cassation `cc.gov.eg` legislation portal; Internet Archive captures; Constitution from State Information Service; official Official Gazette not used; paywall not bypassed in repository docs
- Authority level: secondary legal database / reproduction of original texts; not consolidated; not official authority
- Historical coverage: `as-enacted`, original texts, not consolidated; `status: unknown`; amending laws separate; historical amendments not applied
- Amendment coverage: amending laws separate; no repeal status; no consolidated versions; `note: Text as published (not consolidated.)`; no verified amendment graph
- Metadata completeness: front matter `identifier`, `published`, `gazette`, `status`, `source`, `archived_source`, `archived`, `retrieved`, `note`; `status` unknown; completeness varies
- Source provenance completeness: source and archived source URLs, retrieval/archive dates in sample inspected; no independent rights audit; no official source verification of every text
- License: no GitHub license detected; README says Egyptian official documents not copyright protected and Markdown conversion CC0; source repository rights and third-party materials require review
- Usage restrictions: `CONDITIONAL`; `RIGHTS REVIEW REQUIRED` for production import; no import performed
- Download or acquisition method: `git clone`; reproduction scripts `scripts/eg_fetch.py`, `scripts/eg_convert.py`; requires Python, requests, lxml, curl for regeneration
- Import feasibility: `APPROVED FOR EVALUATION`; `CONDITIONAL`; not approved for production import
- Known limitations: README says coverage limited to Internet Archive capture; many major codes may be missing or present only through amending laws; no consolidated versions; repeal status unknown; presidential decrees, ministerial decisions, regulations out of scope; `status: unknown`
- Verification status: `VERIFIED` GitHub metadata and counts; `PARTIALLY VERIFIED` source and rights statements from README/sample; no repository-specific automated validation run; no full official-source comparison
- TASK 002 use: broad Arabic cross-check and acquisition reference; not authoritative replacement for official source

### Dataset `EU-LEGALIZE-EU`

- Name: legalize-eu
- Repository or source URL: `https://github.com/legalize-dev/legalize-eu`
- Verified commit: `b21ef1a59200af61a592256c039cb2a58af6f9df`
- Owner: `legalize-dev`
- Jurisdiction: European Union; not Egyptian national law
- Legal category: EU regulations, directives, decisions, international agreements, as-enacted and consolidated snapshots
- Document count: not independently counted in full; `README` says measured selection, not complete EU-law coverage; local clone has many sharded files
- Date range: selected; not globally verified; latest observed commit dated 2024-10-09 in inspected clone
- File formats: Markdown with YAML front matter, sharded paths
- Language: English source; other official languages outside corpus
- Original source: EUR-Lex / CELLAR Publications Office; official publication date and source metadata in front matter
- Authority level: reformatted corpus, not official publication; not authoritative legal text; no legal effect for consolidated texts per `README`
- Historical coverage: original publication plus available consolidated snapshots; no snapshot cap in docs; known source gaps retained; as-enacted amendments not incorporated in body
- Amendment coverage: actual amending acts recorded separately where supported; known gaps documented; unconsolidated amended acts retain as-enacted body
- Metadata completeness: `source`, `Source-Date`, CELEX, source metadata, gaps; not fully audited
- Source provenance completeness: source field per file; known `source_version_gaps`, image omissions; not fully verified
- License: pipeline MIT; data EUR-Lex consolidated texts and EU-owned editorial content CC BY 4.0; metadata CC0 1.0; document-specific restrictions; attribution required
- Usage restrictions: `CONDITIONAL`; not Egyptian data; rights review for third-party content and images
- Download or acquisition method: `git clone`; upstream pipeline `legalize-pipeline`
- Import feasibility: `APPROVED FOR EVALUATION`; not Egyptian import; `CONDITIONAL` for production
- Known limitations: English only; scans and unsafe fonts may fail; image extraction limits; not official verified text; no Egyptian national law
- Verification status: `VERIFIED` repository and README/license; `PARTIALLY VERIFIED` counts; no full data audit run

### Reference `UK-LEGISLATION`

- Name: UK legislation data model, API, schema, amendment tooling
- Repository or source URLs: `https://github.com/legislation/data-documentation`, `https://github.com/legislation/clml-schema`, `https://github.com/legislation/legislation-gate-amendments`, `https://github.com/legislation/tna.legislation.transformations.akn`, `https://github.com/legislation`
- Verified commits: `data-documentation` `2812c7af46d405cab145f768bdcb2f6e6ec84aa7`; `clml-schema` `d267926900f40843dd75e165f47e6172c55d0a40`; `legislation-gate-amendments` `b48cf503ed49a6675a5923d32282698ecf1ae728`; `tna.legislation.transformations.akn` `a63c331649016956b4dc2f695ef37442ab9d35b4`
- Owner: `legislation`
- Jurisdiction: United Kingdom reference architecture; not Egyptian data
- Legal category: primary/secondary legislation data model, CLML schema, effects, transformations
- Document count: not a dataset inventory in inspected repos; no UK legal corpus committed for TASK 002
- Date range: not applicable; schema release 2.6 dated 2023-06-02; other repositories have own activity
- File formats: XSD, XSLT, Markdown docs, GATE pipelines
- Language: English docs; legal texts not inspected
- Original source: legislation.gov.uk / The National Archives; third-party EUR-Lex and Westlaw restrictions documented
- Authority level: reference architecture, not Egyptian authority
- Historical coverage: UK reference docs describe historical data, limits, revised versions, unapplied effects; no reusable UK corpus imported
- Amendment coverage: CLML effects schema, `schemaLegislationAmendments.xsd`, `schemaLegislationEffects.xsd`, amendment GATE tooling; UK docs note amendments from 1994 onwards generally recorded, with exceptions
- Metadata completeness: documented; no data-level audit
- Source provenance completeness: origins and reuse docs; no corpus-level verification
- License: OGL v3 for content on legislation.gov.uk with attribution; dual licensing for EUR-Lex/Westlaw; `legislation-gate-amendments` LGPL-3.0; schema repository Crown copyright no explicit license detected in README; not all content covered
- Usage restrictions: `CONDITIONAL`; `RIGHTS REVIEW REQUIRED` for any data import; no import performed
- Download or acquisition method: `git clone`; official APIs in `data-documentation`
- Import feasibility: reference only; `APPROVED FOR EVALUATION`
- Known limitations: not Egyptian; partial UK dataset; revised data not always up to date; historical base dates; no accessible license on schema repo from README
- Verification status: `VERIFIED` repositories, commits, docs, schema filenames; `PARTIALLY VERIFIED` license; no UK data tests run

## Additional Egyptian dataset discovery

GitHub search query `Egyptian legislation`, executed with `gh api search/repositories?q=Egyptian+legislation&per_page=20`, returned these candidates. Only GitHub API metadata was verified; no capability or rights claim is made.

| Dataset ID | Exact URL | Owner | Evidence from GitHub API | License status | Last meaningful activity observed | Implementation status | Rights class |
|---|---|---|---|---|---|---|---|
| `ADD-IMAGED-EG-RAG` | `https://github.com/I-Maged/egyptian-legislation-RAG` | `I-Maged` | description null | null | `2026-09-03T18:30:48Z` | unknown | `UNKNOWN` |
| `ADD-IMAGED-EG-RAG-V3` | `https://github.com/I-Maged/egyptian-legislation-RAG-v3` | `I-Maged` | description null | null | `2026-11-01T09:31:08Z` reported by search; not independently verified | unknown | `UNKNOWN` |
| `ADD-MAHROUS-SCRAPING` | `https://github.com/mmahrous/Egypt-Legislations-scraping` | `mmahrous` | Egypt Legislations from cc.gov.eg scraping | null | `2015-10-15T09:51:12Z` | scraping toolkit; not inspected | `UNKNOWN` |
| `ADD-TARIFF-SCRAPER` | `https://github.com/4MaxR/Tariff-Scraper` | `4MaxR` | Egyptian Customs tariff and legislation research | MIT | `2026-05-22T21:28:05Z` | toolkit; not inspected | `RIGHTS REVIEW REQUIRED` |
| `ADD-EGYPTIAN-LAW-CORPUS` | `https://github.com/johnbeniamin/egyptian-law-corpus` | `johnbeniamin` | structured Markdown corpus starting with Cybercrime Law 175/2018 for NLP/RAG | null | `2026-08-19T16:39:19Z` | corpus; not inspected | `UNKNOWN` |
| `ADD-MIZAN-PIPELINE` | `https://github.com/Hany-Zamalkawy/mizan-egyptian-laws-pipeline` | `Hany-Zamalkawy` | automated pipeline for Egyptian legal texts | null | `2026-11-29T16:05:28Z` | pipeline; not inspected | `UNKNOWN` |
| `ADD-EGYPTIAN-LEGAL-AI` | `https://github.com/Ahmed-Hamed-Attallah/Egyptian-Legal-AI` | `Ahmed-Hamed-Attallah` | Arabic RAG platform, MIT reported | MIT | `2026-11-24T23:46:37Z` | application; not inspected | `RIGHTS REVIEW REQUIRED` |
| `ADD-ELSHAMEL-IMPORTER` | `https://github.com/mohammed-yassien15/elshamel-data-importer` | `mohammed-yassien15` | Node.js import pipeline | null | `2026-11-20T19:31:36Z` | pipeline; not inspected | `UNKNOWN` |
| `ADD-ELKM` | `https://github.com/heshammalek/ELKM-Egyptian-Legal-Knowledge-Model` | `heshammalek` | Egyptian legal knowledge graph, amendment/repeal tracking claims | `NOASSERTION` | `2026-11-21T00:34:00Z` | knowledge graph; not inspected | `UNKNOWN` |

Additional discovery terms searched in TASK 002 planning: temporal legislation databases, historical statute repositories, legislative amendment tracking systems, legal document versioning engines, legal citation resolution systems, bitemporal legal data models, legislative replay engines, Egyptian legislation datasets, Arabic legal corpora. Required candidates inspected: Global Law, `lexifina/egypt-law`, LawCodex, LawVM, UK Legislation, legalize-eu. Other search hits are `PARTIALLY VERIFIED`, not adopted.

## Import boundary

No dataset is imported into `Nyx-gif/global-law`. `NOT APPROVED FOR IMPORT` applies to candidates with `UNKNOWN` rights or unverified source. `APPROVED FOR EVALUATION` does not mean legal authority, completeness, or production clearance.
