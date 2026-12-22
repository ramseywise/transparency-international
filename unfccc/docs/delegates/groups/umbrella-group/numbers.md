# Umbrella Group: sections 5.3-5.7 of the COP31 insights report

Written by `src/analysis/group_report.py` (--group Umbrella Group) from `data/processed/delegates.csv` on 2026-12-22. Same definitions as the report (`report_final.py`). Every count is provisional:
labels are unvalidated, tier 3 is a draft rule, and the sector-code delegates are counted with tier 1 and 2
(Ramsey, 2026-12-08; the lead researcher's approval is not on record).

Delegations (9): Australia, Canada, Iceland, Japan, Kazakhstan, New Zealand, Norway, Ukraine, United Kingdom of Great Britain and Northern Ireland.

| Count | Value |
|---|---:|
| delegates | 2,686 |
| delegations | 9 |
| delegates, Party | 699 |
| delegates, overflow | 1,987 |
| no usable organisation | 24 |
| organisation named, kind not identified | 167 |
| business | 674 |
| business, Party | 24 |
| business, overflow | 650 |
| delegations with a business delegate | 9 |
| delegations with a strict fossil link | 7 |

## Section 5.6: fossil fuel links of the business delegates

| Classification | Delegates | Share of business delegates |
|---|--:|--:|
| Tier 1: Core fossil fuel business | 32 | 4.7% |
| Tier 2: Fossil fuel utilities | 33 | 4.9% |
| Fossil link counted from the sector code | 8 | 1.2% |
| **Tier 1 and Tier 2** | 73 | 10.8% |
| *without the sector-code delegates* | 65 | 9.6% |
| Proposed Tier 3 | 22 | 3.3% |
| Renewables only | 44 | 6.5% |
| No link after a full search | 35 | 5.2% |
| No link by sector or look-up | 290 | 43.0% |
| Fossil classification open | 210 | 31.2% |
| *Open under the strict reading* | 500 | 74.2% |

Charts: `charts/chart4_kind_delegations.png`, `charts/chart5_business_badge.png`, `charts/chart6_sectors_fossil.png`, `charts/chart7_fossil_renewables.png`. Tables: `tables/`.
