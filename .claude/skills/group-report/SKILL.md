---
name: group-report
description: Redraw sections 5.3-5.7 of the COP31 insights report (kind of body, business by badge, sectors and fossil links, fossil and renewables links) for one group of delegations - a negotiating group such as the EU, or any list of delegations - with the same data, definitions and chart style as the report. Use when the researcher asks for the report's charts, figures or numbers for one group, region, bloc or set of countries.
---

# Report sections 5.3-5.7 for one group

The report's charts are written by `src/ti/studies/unfccc_delegates/report/report_final.py` from `data/processed/delegates.csv`. This skill runs the same tables on the group's delegates only, through `src/ti/studies/unfccc_delegates/report/group_report.py`. Nothing is redefined: a group's count is the report's count restricted to the group (a test holds this).

## Steps

1. **Name the group.** A negotiating group from `data/literature/unfccc-literature/processed/tables/blocs-2026-12-09.csv` (G-77 and China, African Group, LDC, LLDC, AOSIS, CfRN, Arab Group, ALBA, AILAC, Group SUR, BASIC, Mountain Group, EIG, Umbrella Group, EU), or a list of delegations spelled as in `delegates.csv` (the `state` column). A list the researcher draws up is a research decision: confirm it with them before running, and say which delegations it holds.
2. **Run it** from the workspace root:
   - `uv run python -I -m ti.studies.unfccc_delegates.report.group_report --group EU`
   - `uv run python -I -m ti.studies.unfccc_delegates.report.group_report --delegations "Brazil;India;China;South Africa" --name basic-check`
   A misspelt delegation or an unknown group stops the run.
3. **Look at each chart** once (Read the PNG): no labels colliding, nothing cut off.
4. **Report** in plain language: the group's delegates and business delegates, tier 1 and 2 with and without the sector-code delegates, and the open share, read from the run's `numbers.md`, never typed from memory.

## What it writes

`data/output/groups/<group>/`, overwritten at each run:

| File | Report section | What changes for a group |
|---|---|---|
| `charts/chart4_kind_delegations.png` | 5.3 (chart 4) | rows are the group's delegations, then the group and all delegations. Delegations are in bands by their largest block: public office, then civil society (with intergovernmental, media and other), then business, then kind not identified; within a band, largest share first (in the last band, largest unknown share at the bottom). So mostly public delegations lead, high-business ones sit together, unknowns come last |
| `charts/chart5_business_badge.png` | 5.4 (chart 5) | as in the report, on the group's delegations, with rows ordered by the total of business delegates, most first. More than 25 delegations with business delegates: two panels, the top 25 by Party badge and the top 25 by overflow badge. 25 or fewer: one panel with all of them |
| `charts/chart6_sectors_fossil.png` | 5.5 (chart 6) | as in the report, on the group's business delegates |
| `numbers.md` | 5.6 (table) | the fossil classification table, with shares |
| `charts/chart7_fossil_renewables.png` | 5.7 (chart 7) | group total on top, the group's delegations below |
| `tables/*.csv` | | the tables behind every number |

## Rules

- Every number is provisional, as in the report: labels unvalidated, tier 3 a draft rule, the sector-code delegates counted with tier 1 and 2 (approval not on record). Say so whenever a number is quoted.
- Counts only: no person's name and no organisation's name in a chart, table or reply.
- The Google Sheet `COP31-imputed` is a shared copy, not the source. Its tabs can lag behind `delegates.csv`, and Sheets turns the sector code `07-08` into a date. Build from `delegates.csv`.
- A group is not a finding about the group: the badge says nothing about who negotiated, and groups overlap.
- Run `/check-work` before calling a group's figures finished, or say they are unchecked.
