# Group SUR: sections 5.3-5.7 of the COP31 insights report

Written by `src/analysis/group_report.py` (--group Group SUR) from `data/processed/delegates.csv` on 2026-12-22. Same definitions as the report (`report_final.py`). Every count is provisional:
labels are unvalidated, tier 3 is a draft rule, and the sector-code delegates are counted with tier 1 and 2
(Ramsey, 2026-12-08; the lead researcher's approval is not on record).

Delegations (5): Argentina, Brazil, Ecuador, Paraguay, Uruguay.

| Count | Value |
|---|---:|
| delegates | 1,429 |
| delegations | 5 |
| delegates, Party | 725 |
| delegates, overflow | 704 |
| no usable organisation | 17 |
| organisation named, kind not identified | 93 |
| business | 261 |
| business, Party | 10 |
| business, overflow | 251 |
| delegations with a business delegate | 3 |
| delegations with a strict fossil link | 2 |

## Section 5.6: fossil fuel links of the business delegates

| Classification | Delegates | Share of business delegates |
|---|--:|--:|
| Tier 1: Core fossil fuel business | 4 | 1.5% |
| Tier 2: Fossil fuel utilities | 3 | 1.1% |
| Fossil link counted from the sector code | 0 | 0.0% |
| **Tier 1 and Tier 2** | 7 | 2.7% |
| *without the sector-code delegates* | 7 | 2.7% |
| Proposed Tier 3 | 3 | 1.1% |
| Renewables only | 11 | 4.2% |
| No link after a full search | 4 | 1.5% |
| No link by sector or look-up | 176 | 67.4% |
| Fossil classification open | 60 | 23.0% |
| *Open under the strict reading* | 236 | 90.4% |

Charts: `charts/chart4_kind_delegations.png`, `charts/chart5_business_badge.png`, `charts/chart6_sectors_fossil.png`, `charts/chart7_fossil_renewables.png`. Tables: `tables/`.
