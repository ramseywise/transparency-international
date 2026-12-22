# AILAC: sections 5.3-5.7 of the COP31 insights report

Written by `src/analysis/group_report.py` (--group AILAC) from `data/processed/delegates.csv` on 2026-12-22. Same definitions as the report (`report_final.py`). Every count is provisional:
labels are unvalidated, tier 3 is a draft rule, and the sector-code delegates are counted with tier 1 and 2
(Ramsey, 2026-12-08; the lead researcher's approval is not on record).

Delegations (7): Chile, Colombia, Costa Rica, Guatemala, Honduras, Panama, Peru.

| Count | Value |
|---|---:|
| delegates | 474 |
| delegations | 7 |
| delegates, Party | 151 |
| delegates, overflow | 323 |
| no usable organisation | 14 |
| organisation named, kind not identified | 49 |
| business | 72 |
| business, Party | 0 |
| business, overflow | 72 |
| delegations with a business delegate | 6 |
| delegations with a strict fossil link | 1 |

## Section 5.6: fossil fuel links of the business delegates

| Classification | Delegates | Share of business delegates |
|---|--:|--:|
| Tier 1: Core fossil fuel business | 2 | 2.8% |
| Tier 2: Fossil fuel utilities | 0 | 0.0% |
| Fossil link counted from the sector code | 0 | 0.0% |
| **Tier 1 and Tier 2** | 2 | 2.8% |
| *without the sector-code delegates* | 2 | 2.8% |
| Proposed Tier 3 | 2 | 2.8% |
| Renewables only | 0 | 0.0% |
| No link after a full search | 3 | 4.2% |
| No link by sector or look-up | 50 | 69.4% |
| Fossil classification open | 15 | 20.8% |
| *Open under the strict reading* | 65 | 90.3% |

Charts: `charts/chart4_kind_delegations.png`, `charts/chart5_business_badge.png`, `charts/chart6_sectors_fossil.png`, `charts/chart7_fossil_renewables.png`. Tables: `tables/`.
