# ALBA: sections 5.3-5.7 of the COP31 insights report

Written by `src/analysis/group_report.py` (--group ALBA) from `data/processed/delegates.csv` on 2026-12-22. Same definitions as the report (`report_final.py`). Every count is provisional:
labels are unvalidated, tier 3 is a draft rule, and the sector-code delegates are counted with tier 1 and 2
(Ramsey, 2026-12-08; the lead researcher's approval is not on record).

Delegations (10): Antigua and Barbuda, Bolivia (Plurinational State of), Cuba, Dominica, Grenada, Nicaragua, Saint Kitts and Nevis, Saint Lucia, Saint Vincent and the Grenadines, Venezuela (Bolivarian Republic of).

| Count | Value |
|---|---:|
| delegates | 372 |
| delegations | 10 |
| delegates, Party | 295 |
| delegates, overflow | 77 |
| no usable organisation | 4 |
| organisation named, kind not identified | 36 |
| business | 11 |
| business, Party | 6 |
| business, overflow | 5 |
| delegations with a business delegate | 5 |
| delegations with a strict fossil link | 1 |

## Section 5.6: fossil fuel links of the business delegates

| Classification | Delegates | Share of business delegates |
|---|--:|--:|
| Tier 1: Core fossil fuel business | 2 | 18.2% |
| Tier 2: Fossil fuel utilities | 0 | 0.0% |
| Fossil link counted from the sector code | 0 | 0.0% |
| **Tier 1 and Tier 2** | 2 | 18.2% |
| *without the sector-code delegates* | 2 | 18.2% |
| Proposed Tier 3 | 2 | 18.2% |
| Renewables only | 0 | 0.0% |
| No link after a full search | 0 | 0.0% |
| No link by sector or look-up | 7 | 63.6% |
| Fossil classification open | 0 | 0.0% |
| *Open under the strict reading* | 7 | 63.6% |

Charts: `charts/chart4_kind_delegations.png`, `charts/chart5_business_badge.png`, `charts/chart6_sectors_fossil.png`, `charts/chart7_fossil_renewables.png`. Tables: `tables/`.
