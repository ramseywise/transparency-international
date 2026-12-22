# Arab Group: sections 5.3-5.7 of the COP31 insights report

Written by `src/analysis/group_report.py` (--group Arab Group) from `data/processed/delegates.csv` on 2026-12-22. Same definitions as the report (`report_final.py`). Every count is provisional:
labels are unvalidated, tier 3 is a draft rule, and the sector-code delegates are counted with tier 1 and 2
(Ramsey, 2026-12-08; the lead researcher's approval is not on record).

Delegations (22): Algeria, Bahrain, Comoros, Djibouti, Egypt, Iraq, Jordan, Kuwait, Lebanon, Libya, Mauritania, Morocco, Oman, Qatar, Saudi Arabia, Somalia, State of Palestine, Sudan, Syrian Arab Republic, Tunisia, United Arab Emirates, Yemen.

| Count | Value |
|---|---:|
| delegates | 2,826 |
| delegations | 22 |
| delegates, Party | 1,700 |
| delegates, overflow | 1,126 |
| no usable organisation | 346 |
| organisation named, kind not identified | 220 |
| business | 356 |
| business, Party | 111 |
| business, overflow | 245 |
| delegations with a business delegate | 18 |
| delegations with a strict fossil link | 14 |

## Section 5.6: fossil fuel links of the business delegates

| Classification | Delegates | Share of business delegates |
|---|--:|--:|
| Tier 1: Core fossil fuel business | 58 | 16.3% |
| Tier 2: Fossil fuel utilities | 44 | 12.4% |
| Fossil link counted from the sector code | 17 | 4.8% |
| **Tier 1 and Tier 2** | 119 | 33.4% |
| *without the sector-code delegates* | 102 | 28.7% |
| Proposed Tier 3 | 6 | 1.7% |
| Renewables only | 10 | 2.8% |
| No link after a full search | 8 | 2.2% |
| No link by sector or look-up | 102 | 28.7% |
| Fossil classification open | 111 | 31.2% |
| *Open under the strict reading* | 213 | 59.8% |

Charts: `charts/chart4_kind_delegations.png`, `charts/chart5_business_badge.png`, `charts/chart6_sectors_fossil.png`, `charts/chart7_fossil_renewables.png`. Tables: `tables/`.
