# data

Everything the code reads and writes. The code is in `../src/ti/`; `../src/ti/layout.py` names each folder once. `uv run ti list` shows what can be run and whether its input is here.

**Status.** Every classification, table and chart here is **PROVISIONAL** until the lead researcher approves it in `../docs/unfccc-delegates/decisions.md`.

**Mostly not in git.** The repository is public. Only these are in it: this README, the four UNFCCC lists of participants in `raw/cop-delegates/`, the proceedings download list `raw/proceedings/manifest.csv`, the public tables in `public/delegates/`, and the public copy of each library in `public/literature/`. Nothing else here can be recovered from git, so keep a backup. Licences: `../LICENSE-DATA.md`.

## What is where

| Folder | What it holds | Who may see it |
|---|---|---|
| `raw/` | Files as downloaded. Never edited (rule 1). | the participant lists are public (decision of 2026-12-23); the rest is private |
| `processed/` | Working tables, look-up records, saved web pages | private: several tables name people |
| `tables/` | The table behind every number in the report, written by `ti.studies.unfccc_delegates.report.report_final` | no names; public only after approval |
| `numbers.md` | The report's headline counts, from the same run | same |
| `output/charts/` | The report's charts | same |
| `output/groups/<group>/` | The group reports (`/group-report`) | private: some name organisations before approval |
| `public/delegates/` | One file per COP (COP28 to COP31): the list's own columns, then the organisation matched, kind, sector and energy result with method and confidence. One row per organisation with a clean name, all spellings, pages and quotes, and delegates per conference. A fossil link is shown only once the version is approved in `decisions.md`; until then it reads "open: not settled" (version 3, 2026-12-24). Written by `ti.studies.unfccc_delegates.report.public_tables`; its own `README.md` explains each column | public, PROVISIONAL (decision of 2026-12-23) |
| `public/literature/<study>-literature/` | Each library's list of kept sources, reading records and catalogue, and a search index (keyword and meaning) of the sources with an open licence on file. Written by `ti.tools.library public`; `summary.json` gives the counts | public (Ramsey, 2026-12-23) |
| `releases/<study>/v<N>.json` | One release record per published report version: where each of the nine inputs behind it is recorded (source snapshot, participant dataset, proposal, codebook, classification run, model and prompt, validation sample, analysis code, report), by checksum, commit or id, and the result of rebuilding tables from it on a clean clone. It points to the records and copies none. Written by `uv run ti run release -- write v<N>`, only from a tree with nothing uncommitted | in git; no names, no table contents |
| `processed/one-pass/traces/` | One file per API look-up call: the request, every response and the prompt's checksum, to read or replay (`ti.tools.web.llm`). Written only by a paid run | private: never published |
| `public/lookups/` | Cleaned copies of the look-up records | not yet: waits for the split by confidence level |
| `literature/<study>-literature/` | Each study's source library | private: PDFs are copyrighted |

## raw/

Raw files can be made read-only with `make lock-raw` (files only, not folders, so new downloads can still be added); `tests/test_raw_unchanged.py` fails if one has changed.

| Path | What it is |
|---|---|
| `cop-delegates/*.xlsx` | The UNFCCC lists of participants, COP28 to COP31, exactly as the UNFCCC published them: four files, in git. They name people. The download address was not recorded at the time. |
| `bagozzi-2025/` | Bagozzi et al., UNFCCC attendance data (CC BY 4.0). `SOURCE.md` gives the address, commit and access date. Names people; used only for organisation spellings. |
| `proceedings/` | UNFCCC session documents and Earth Negotiations Bulletin reports for part two. `manifest.csv` lists every download with its address, date and checksum. |
| `unfccc-admitted-ngos-2026-11-25.json` | The UNFCCC register of admitted observer organisations, saved on 2026-11-25 from the data feed behind the table on the UNFCCC page "List of admitted NGOs" (<https://unfccc.int/process/parties-non-party-stakeholders/non-party-stakeholders/admitted-ngos/list-of-admitted-ngos>). One request for the whole table: official name, website, contact person, city, country, constituency. `ti.studies.unfccc_delegates.prepare.admitted_ngos` turns it into `processed/admitted_ngos.csv`. Private: it names contact people. |


## processed/

| Path | What it is |
|---|---|
| `delegates.csv`, `delegates.parquet`, `organisations.*`, `*_eu.*` | The cleaned delegate and organisation tables (`ti.studies.unfccc_delegates.prepare.clean`). **Name people.** |
| `one-pass/records/` | One JSON record per organisation looked up: kind, sector, fossil tier, renewables, one page and an exact quote, and whether code found the quote on the page. |
| `one-pass/held_keys.json` | Organisations that are never sent to a web search until released. |
| `lookup_runs.jsonl` | One line per look-up run through the API: command, commit, model, counts, cost. Written at the first such run; not here yet. |
| `evidence.json` | The evidence records of the earlier route, by organisation. |
| `pages/` | The saved copy of each web page a quote was checked against. |
| `page-check-v3/`, `-v4/`, `-v5/`, `draft-codebook/wave14/pages/` | More saved pages from earlier checks. **Keep:** they hold the only saved copy of about 3,300 pages that `evidence.json` and the look-up records cite. |
| `carry-forward/`, `earlier_cops/` | Earlier COPs matched to COP31 organisations. |
| `proceedings/` | Part two's extracted text and segments. |
| `reference/`, `external-findings/`, `openai-enrichment/`, `unknown-kinds/`, `person_search/` | Reference lists and the results of single checks; each is written by the module of the same name in `../src/ti/studies/unfccc_delegates/`. |
| `review_*.csv`, `merge_review_*.csv`, `proposed_merges*.csv` | Sheets prepared for a person to review. |
| `numbers_old_to_new.csv` | The last full comparison with draft v18 (9 December). The copy in `data/` is rewritten empty at each report run because the v18 tables are no longer here. |

## literature/

One library per study, `literature/<study>-literature/`: `ledger.jsonl` (every source considered), `fetch-log.jsonl`, `raw/` (downloaded PDFs and pages, never edited) and `processed/` (text, passages, search index, reading records, `catalogue.md`). Text, passages and index are rebuilt by code: `uv run python -I -m ti.tools.library --help`.

## Sharing

- **Public (git):** only the files named in `../.gitignore`.
- **With the research team, privately:** the delegate tables, review sheets, group reports and source PDFs go through a private shared folder, never git.
- **Rebuilt, not shared:** library text, passages and index.

Items archived on 2026-12-23 are in `../../transparency-international-archive/2026-12-23/`, with a note on each.
