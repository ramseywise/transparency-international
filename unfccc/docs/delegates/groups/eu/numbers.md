# EU and its member states: sections 5.3-5.7 of the COP31 insights report

Written by `src/analysis/group_report.py` (--group EU) from `data/processed/delegates.csv` on 2026-12-22. Same definitions as the report (`report_final.py`). Every count is provisional:
labels are unvalidated, tier 3 is a draft rule, and the sector-code delegates are counted with tier 1 and 2
(Ramsey, 2026-12-08; the lead researcher's approval is not on record).

Delegations (28): Austria, Belgium, Bulgaria, Croatia, Cyprus, Czechia, Denmark, Estonia, European Union, Finland, France, Germany, Greece, Hungary, Ireland, Italy, Latvia, Lithuania, Luxembourg, Malta, Netherlands, Poland, Portugal, Romania, Slovakia, Slovenia, Spain, Sweden.

| Count | Value |
|---|---:|
| delegates | 3,478 |
| delegations | 28 |
| delegates, Party | 1,283 |
| delegates, overflow | 2,195 |
| no usable organisation | 25 |
| organisation named, kind not identified | 122 |
| business | 725 |
| business, Party | 32 |
| business, overflow | 693 |
| delegations with a business delegate | 23 |
| delegations with a strict fossil link | 10 |

## Section 5.6: fossil fuel links of the business delegates

| Classification | Delegates | Share of business delegates |
|---|--:|--:|
| Tier 1: Core fossil fuel business | 14 | 1.9% |
| Tier 2: Fossil fuel utilities | 36 | 5.0% |
| Fossil link counted from the sector code | 8 | 1.1% |
| **Tier 1 and Tier 2** | 58 | 8.0% |
| *without the sector-code delegates* | 50 | 6.9% |
| Proposed Tier 3 | 19 | 2.6% |
| Renewables only | 17 | 2.3% |
| No link after a full search | 88 | 12.1% |
| No link by sector or look-up | 391 | 53.9% |
| Fossil classification open | 152 | 21.0% |
| *Open under the strict reading* | 543 | 74.9% |

Charts: `charts/chart4_kind_delegations.png`, `charts/chart5_business_badge.png`, `charts/chart6_sectors_fossil.png`, `charts/chart7_fossil_renewables.png`. Tables: `tables/`.
