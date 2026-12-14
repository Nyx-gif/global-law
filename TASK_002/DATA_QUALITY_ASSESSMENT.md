# Data quality assessment

Kind: descriptive. Audience: data engineers, reviewers, owner. Purpose: assess provenance, dates, duplicates, importability, and limitations from actual evidence. Non-goals: no numerical quality score, no full corpus rebuild, no legal correctness conclusion.

## Summary

Quality varies sharply. `lexifina/egypt-law` is small, well-documented, hash-listed, source-linked, and tested by repository tools, but it covers only the Constitution and lacks original corpus file for full check. `LawCodex/eg` is broad but `status: unknown`, not consolidated, not fully rights-audited, and depends on archived secondary source capture. `Global Law` has strong provenance and append-only design, but submodule completeness and historical pins are imperfect. `LawVM` is strongest for temporal replay, but no Egyptian frontend was verified.

## `lexifina/egypt-law`, pinned `a9a9f589c7537c1ff1796795ac87efbbd042c95a`

### Counts and formats

Observed in local clone at pinned commit:

- total files excluding `.git`: 540
- Markdown files: 524
- `dustur/art-*.md`: 257; preamble plus 254 base article numbers plus `art-150-bis`, `art-241-bis`, `art-244-bis`; `versions.json` uses 258 units
- `constitution/art-*.md`: 254; preamble plus 254 articles; `versions.json` uses 255 units
- `data/versions.json`: 2 acts, 1 version each, `2019-04-23`, SHA256 values
- `data/commits.csv`: header + 2 rows; no law commits beyond starts
- `data/laws.csv`: header only
- `data/corpus.sha256`: content hash list for corpus verification
- `data/repo.json`: `EG`, `Africa/Cairo`, publisher `State Information Service (Egypt)`, `future` branch name; no future commits in `commits.csv`
- `vulnerabilities/`: placeholder, `README` says checks not yet run
- `visualisations/`: placeholder, no verified charts

### Provenance and dates

- `REPRODUCE.md` lists official sources, retrieval dates `2026-10-29` and `2026-11-02`, and source hashes.
- `LICENSE` states Arabic authoritative, English translation preserves typing errors, official texts not protected under Egyptian Law No. 82/2002 art. 141, Lexifina contributions CC0, publisher not endorsing.
- Commit `a9a9f...` message: placeholders for `vulnerabilities/` and `visualisations/`.
- Constitution effective date `2019-04-23`; `REPRODUCE.md` says 2014 original and pre-2019 versions not built; `Enacted`/`Published` details not independently verified in every file.
- `Global Law` emits `current-only` and `record starts` notes and says it does not hold `Modifies`, `Applies`, commencement/condition, transitional/saving rules in this corpus.

### Duplicates and broken references

- Arabic and English are separate language versions, not duplicate law instruments; do not merge silently.
- `art-150-bis`, `art-241-bis`, `art-244-bis` are separate articles, not duplicate `art-150`, `art-241`, `art-244`.
- English translation drops separate `*-bis` files because printed translation appends them to base articles; counts differ between `dustur` and `constitution`.
- No cross-reference integrity scan was completed; `vulnerabilities/` not run; no claim about broken references.
- `data/corpus.sha256` checks file hashes but is not proof of legal correctness.
- `python3 tools/check_repo.py` failed with usage error because required `--corpus CORPUS` original corpus was absent; no successful full check claimed.
- `python3 tools/on.py 2024-01-01 dustur art-001` returned article text; `python3 tools/on.py 2019-04-22 dustur art-001` failed `not in the record`.
- `python3 global-law/tools/law.py show 2024-01-01 egypt/national/acts/dustur/art-001.md` returned text with limitation notes; `show 2019-04-22` failed record starts `2019-04-23`.
- `python3 global-law/tools/law.py` standard tests: `python3 -m unittest tests.test_law_fixtures`, 123 tests OK in this environment, not a corpus completeness test.

## `LawCodex/eg`, `c8b8ad665691719991c4e20616263f8382306f9f`

### Counts and formats

Observed:

- `ar/constitution/constitution-2014.md`: 1
- `ar/laws/**/*.md`: 580; years 1914-2023; filename `law-<year>-<number>.md`
- `ar/decree-laws/**/*.md`: 32; years 1956-1998; filename `decree-law-<year>-<number>.md`
- total `ar/**/*.md`: 613
- README says total 613; source claims 661 archived pages fetched, 612 laws/decree-laws with text, 3 constitutional-court judgments skipped; source counts not independently re-scraped
- Markdown headings: `##`, `###`, `####`, `######`; Arabic article headings `مادة` / `المادة`
- no repository license file detected; README states CC0 Markdown conversion; no GitHub `licenseInfo`

### Provenance and dates

Sample `ar/laws/1972/law-1972-47.md` inspected:

- `identifier`: `قانون رقم ٤٧ لسنة ١٩٧٢`
- `published`: `1972-10-05`
- `gazette`: `القوانين الرئيسية`
- `status: unknown`
- `source`: `https://www.cc.gov.eg/legislation_single?id=424791`
- `archived_source`: Internet Archive `web.archive.org` URL
- `archived`: `2023-08-26`
- `retrieved`: `2026-10-13`
- `note`: `Text as published (not consolidated.)`
- official gazette issues not included; Court of Cassation source portal not answering outside Egypt per README; Internet Archive used
- `published` is publication date, not proof of `In-force`, `Enacted`, `Effective`, `End of Effect`, `Repeal Date`, `Recording Date`

### Duplicates, missing data, and importability

- No full duplicate scan across 613 files was performed; `status: unknown`; no consolidated version; no repeal detection.
- `LawCodex` says many major codes may be missing or present only through amending laws; coverage limited to Wayback capture; no consolidated versions; no presidential decrees, ministerial decisions, regulations.
- No `LawCodex` test suite run; no schema validation; no official source re-check for every file; no license file; no import performed.
- Importability for evaluation is `APPROVED FOR EVALUATION`; production import `CONDITIONAL`, `RIGHTS REVIEW REQUIRED`; preserve original files, source URLs, archived URLs, metadata, hashes, retrieval timestamps, rights status.

## `Global Law`, `1e665b143583081cd6459a4b6d303bdf6554d246`

### Structure and provenance

- parent contains no legal text of its own; `LICENSE.md` CC0 for own contributions; law in each submodule under own license
- `.gitmodules` declares submodules; `manifest.json`, `jurisdiction.json`, `SOURCES.md`, `REPRODUCE.md`, corpus-specific metadata; `data/future-pins.tsv` for future
- `REPRODUCE.md` says append-only since 2026-11-02; pins move forward; no rebuilt history; `python tools/verify.py`, `python tools/describe.py --check`, `python -m unittest tests.test_law_fixtures`
- `Global Law` `FEATURES.md`: `law.py show` chooses latest in-force date <= date; corrections apply; repeal notice reads repealed; `law.py log`, `blame`, `diff`, `today`; limits for renumbering, `Modifies`, `Applies`, transitional/saving rules, current-only/as-enacted
- `FRESHNESS.md` and per-corpus `freshness` can be stale; no claim all sources current
- no `ROADMAP.md`, TASK 001 outputs, or Master Roadmap found in inspected `Nyx-gif/global-law` checkout

### Known quality limits from `REPRODUCE.md`

- Some old commits pin corpus commits no longer held; historical submodule checkouts best effort.
- GitHub may still serve some removed commits by hash, but nothing preserves them.
- Some known pins are not on corpus main; `tools/verify-known.tsv` lists known exceptions; `--remote` can find others.
- No complete rebuild comparison run for TASK 002; `python tools/verify.py --full` not run.
- Parent tests passed, not full `tools/verify.py` or full submodule tests.

## `LawVM`, `e5f5f696c30ea6dc04e7908a82ac6eb547fa9636`

### Quality signals

- `pyproject.toml`: Python >=3.14, MIT, pinned dependency `farchive`, `pytest`, `hypothesis`, strict typing/lint settings
- `uv sync --python 3.14` succeeded in isolated `.research/lawvm` clone; `uv run lawvm --help` succeeded
- safe synthetic tests run; no upstream repository modified; no production corpus imported
- `uv run pytest -n 0 -q -m 'not network and not slow' tests/test_fi_bitemporal.py tests/test_fi_temporal.py tests/test_fi_future_repeal.py tests/test_fi_temporal_activation.py tests/test_fi_duplicate_repeal_suppression.py tests/test_timeline_invariants.py`: 170 passed
- `uv run pytest -n 0 -q tests/test_legal_operation_text_patch.py`: 16 passed
- `notes/` says residuals, findings, uncertainty, manual frontier; not all legal cases automatic; no Egyptian frontend verified
- `README.md` says full Finland replay requires archived sources under `data/*.farchive`; small fixtures are not full corpus; not production readiness proof
- `OperationSource.corrected_by`, `corrigendum`, source anchors, `ProvisionVersion.source`, `materialized_as_of`, `ExecutionAuthorization`, `Finding` exist; full system-time query not verified

## `LawCodex`, UK, legalize-eu additional quality notes

- `LawCodex`: no repo license file, `status: unknown`, no consolidated history, no full duplicate/broken-reference scan.
- `UK legislation`: reference docs say partial dataset, revised data not always up to date, historical base dates, unapplied effects, pre-1988 limitations, no guarantee for old rekeyed/OCRed text, dual licensing; no UK corpus imported.
- `legalize-eu`: reformatted not official, English only, known source gaps/image omissions, not complete EU coverage, CC BY 4.0/CC0 split; no data-level audit run.
- Additional Egyptian search hits: GitHub metadata only; `UNKNOWN` rights and `PARTIALLY VERIFIED` capabilities; not adopted.

## Quality conclusion

No invented numerical readiness score is used. `lexifina/egypt-law` has stronger provenance for a tiny scope. `LawCodex` has broader Egyptian text coverage but weaker temporal/rights metadata. `Global Law` has strong technical provenance and tests but inherits corpus limitations. `LawVM` has strong temporal/test evidence but no verified Egyptian adaptation. Production import requires source/rights review, duplicate analysis, schema validation, historical validation, and owner approval.
