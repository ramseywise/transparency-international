# Environmental Integrity Group: sections 5.3-5.7 of the COP31 insights report

Written by `src/analysis/group_report.py` (--group EIG) from `data/processed/delegates.csv` on 2026-12-22. Same definitions as the report (`report_final.py`). Every count is provisional:
labels are unvalidated, tier 3 is a draft rule, and the sector-code delegates are counted with tier 1 and 2
(Ramsey, 2026-12-08; the lead researcher's approval is not on record).

Delegations (6): Georgia, Liechtenstein, Mexico, Monaco, Republic of Korea, Switzerland.

| Count | Value |
|---|---:|
| delegates | 670 |
| delegations | 6 |
| delegates, Party | 253 |
| delegates, overflow | 417 |
| no usable organisation | 10 |
| organisation named, kind not identified | 31 |
| business | 141 |
| business, Party | 1 |
| business, overflow | 140 |
| delegations with a business delegate | 4 |
| delegations with a strict fossil link | 2 |

## Section 5.6: fossil fuel links of the business delegates

| Classification | Delegates | Share of business delegates |
|---|--:|--:|
| Tier 1: Core fossil fuel business | 5 | 3.5% |
| Tier 2: Fossil fuel utilities | 23 | 16.3% |
| Fossil link counted from the sector code | 0 | 0.0% |
| **Tier 1 and Tier 2** | 28 | 19.9% |
| *without the sector-code delegates* | 28 | 19.9% |
| Proposed Tier 3 | 1 | 0.7% |
| Renewables only | 3 | 2.1% |
| No link after a full search | 1 | 0.7% |
| No link by sector or look-up | 74 | 52.5% |
| Fossil classification open | 34 | 24.1% |
| *Open under the strict reading* | 108 | 76.6% |

Charts: `charts/chart4_kind_delegations.png`, `charts/chart5_business_badge.png`, `charts/chart6_sectors_fossil.png`, `charts/chart7_fossil_renewables.png`. Tables: `tables/`.
