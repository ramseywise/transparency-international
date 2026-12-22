# Review folder for the v9 figures

Made on 2026-12-04 with Claude Code (claude-sonnet-5-5) by `code/review_export.py`.
No new look-ups, classifications or counting rules.

**Status: provisional.** The classifications are not approved or expert-validated, and no
independent check (`/check-work`) has been run on this folder.

**Do not share outside the research team as it stands.** It names organisations as having fossil
links, which needs approval first. It has no name, title or department columns, but organisation
entries, quotes, search notes and reasoning are free text and can name or identify people. The files
in `inputs/` are raw frozen copies and have not been screened at all.

## How the v9 figures are built

1. The participant list was cleaned (`data/processed/delegates.parquet`).
2. Organisations were classified by rules on the entry and by web look-ups. The result was frozen as
   the "snapshot-v7" copy (`inputs/*PROVISIONAL*.gz`). Each model is recorded per look-up.
3. Code re-opened the quoted pages and recorded whether each quote is there (`inputs/page_check.csv`).
4. `code/figures_v5.py` derives the counting categories; `code/figures_v9.py` adds the Relation
   field and groups of states and writes the tables (`tables_reported/`). The design is recorded in
   `rules/decisions.md` ("Draft v9 design").
5. `code/charts_v9.py` draws the charts from those tables only.

## Files

| File | One row per | Use |
|---|---|---|
| `delegates_v9.parquet` / `.csv` | counted delegate | every category v9 counts, how it was set, the deciding quotes |
| `organisations_v9.csv` | delegation and organisation as written | delegate counts by category, including unknown, with evidence |
| `evidence_used_v9.csv` | quote behind a delegate's values | URL, quote, page-check result; join on `evidence_ids` |
| `lookups_v9.csv` | web look-up | searches run, status, reasoning, proposed kind, sector and fossil result |
| `lookup_evidence_all_v9.csv` | item a look-up gathered | everything gathered, used or not; join on `case` |
| `kind_rules_used.csv` | route, method, rule, codebook version | how many delegates each rule decided |
| `rules/` | | codebook (text of the rule numbers) and decision log |
| `report/`, `charts/` | | the draft and charts as they were when this folder was made |
| `inputs/`, `code/` | | frozen inputs and scripts |
| `MANIFEST.csv` | file | size and SHA-256 |

## Main columns of the delegate file

- `delegate_id`: P (Party badge) or O (overflow) plus the row in the participant list's sheet.
- `kind`, `kind_group`: kind of organisation. `kind_unknown` and `unknown_why` give the unknowns.
- `kind_route_chart`, `kind_method`, `kind_rule`, `kind_confidence`: how the kind was set.
- `biz_quoted` / `biz_some_evidence`: business with a quote found on its page / with weaker support.
- `sector` (used in the counts), `sector_final_raw`, `sector_inferred_beside`: inferred sector is
  kept beside the original with `sector_inferred_method`.
- `fossil_link`: counted only when the deciding quote was found on its page. `fossil_final`,
  `fossil_unverified_tier` and `fossil_other_outcome` keep the other outcomes. Not counted is not
  the same as no link.
- `renewables_named`: counted for quoted business only. For some there is no single deciding quote;
  use `case` to read the look-up's evidence.
- `case`: the look-up behind the row, blank where none was run.

## Which table feeds which chart

| Chart | Tables | Delegate columns |
|---|---|---|
| 1 declared | c1_declared, c1_declared_by_badge | no_org_reason, unusable_entry, party_badge |
| 2 kind | c2_kind_by_route, c2_unknown_why | kind_group, kind_route_chart, unknown_why |
| 3 business | c3_all_delegates, c3_sector_by_signal | biz_*, sector, energy_signal |
| 4 non-declared | nondeclared_top_share, nondeclared_bands | unusable_entry by delegation |
| 5 energy by delegation | energy_by_delegation | fossil_link, renewables_named, sector, delegation |
| 6 groups, kind | groups_kind_by_badge | k6, region, in_* |
| 7 groups, energy | groups | fossil_link, renewables_named, region, in_* |
| 8 groups, top delegations | groups_top_delegations, delegations | biz_quoted, delegation |
| 9 Relation | relation_by_class, relation_by_group | class_relation_chart, relation_group |

## Checks and how to repeat them

- `check_tables.csv`: all v9 tables rebuilt by the original script and compared with the reported ones.
- `check_recount.csv`: main tables recounted from the delegate file alone (`uv run python -I recount.py`).
- `check_quote_coverage.csv`: how many delegates in each category have a quote found on its page.

These show the tables follow from these files. They do not show the classifications are right, and
the numbers written in the draft's text were not compared here.

Full rebuild, from the study folder `unfccc/`:
`PYTHONPATH=src:../src uv run python -I outputs/paper/figures_v9.py`, then `charts_v9.py` likewise.
That uses the files in the study folder, not the copies here.
