# COP31 study

One study in two parts.

- **Part one, delegations.** Who is listed on national delegations at COP31, and how many delegates represent business and fossil fuel-linked organisations. Report: `report/`. Proposal, codebook and decisions: `docs/`.
- **Part two, proceedings.** What part fossil fuel interests play in the Party sessions and in the texts that come out of them. Drafts: `docs/proceedings/`. Nothing is collected or coded yet.

Start with `docs/decisions.md`.

## Rebuild the numbers of the part one report

From this folder:

```
uv run python -I src/analysis/report_final.py
```

Reads `data/processed/delegates.csv` (one row per person on the final COP31 list) and, for the old-to-new comparison only, `outputs/paper/v18/`.

Writes to `outputs/report/`: `tables/*.csv` (the table behind every number), `charts/*.png` (eleven charts), `numbers.md` and `numbers_old_to_new.csv`.

Checked on 2026-12-09: a rebuild into an empty folder gave 32 tables and a `numbers.md` identical to the saved ones. Charts were not compared. Three saved tables come from other scripts and are not rebuilt by this command: `carry_over.csv`, `evidence_levels.csv`, `fossil_evidence_basis.csv`.

All counts are provisional: labels are not validated and the report is not approved.

## Where things are

| Folder | Holds |
|---|---|
| `docs/` | part one documents; `docs/proceedings/` for part two |
| `src/` | part one code; part two goes in `src/proceedings/` |
| `data/raw/`, `data/processed/` | not in git; part two under a `proceedings/` subfolder of each |
| `outputs/` | not in git; generated tables and charts |
| `report/` | report drafts |
| `literature/` | the source library for both parts |
| `archived/` | superseded material |
