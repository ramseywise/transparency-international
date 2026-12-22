# BASIC: sections 5.3-5.7 of the COP31 insights report

Written by `src/analysis/group_report.py` (--group BASIC) from `data/processed/delegates.csv` on 2026-12-22. Same definitions as the report (`report_final.py`). Every count is provisional:
labels are unvalidated, tier 3 is a draft rule, and the sector-code delegates are counted with tier 1 and 2
(Ramsey, 2026-12-08; the lead researcher's approval is not on record).

Delegations (4): Brazil, China, India, South Africa.

| Count | Value |
|---|---:|
| delegates | 2,587 |
| delegations | 4 |
| delegates, Party | 990 |
| delegates, overflow | 1,597 |
| no usable organisation | 18 |
| organisation named, kind not identified | 120 |
| business | 625 |
| business, Party | 10 |
| business, overflow | 615 |
| delegations with a business delegate | 4 |
| delegations with a strict fossil link | 4 |

## Section 5.6: fossil fuel links of the business delegates

| Classification | Delegates | Share of business delegates |
|---|--:|--:|
| Tier 1: Core fossil fuel business | 37 | 5.9% |
| Tier 2: Fossil fuel utilities | 38 | 6.1% |
| Fossil link counted from the sector code | 3 | 0.5% |
| **Tier 1 and Tier 2** | 78 | 12.5% |
| *without the sector-code delegates* | 75 | 12.0% |
| Proposed Tier 3 | 9 | 1.4% |
| Renewables only | 27 | 4.3% |
| No link after a full search | 12 | 1.9% |
| No link by sector or look-up | 317 | 50.7% |
| Fossil classification open | 182 | 29.1% |
| *Open under the strict reading* | 499 | 79.8% |

Charts: `charts/chart4_kind_delegations.png`, `charts/chart5_business_badge.png`, `charts/chart6_sectors_fossil.png`, `charts/chart7_fossil_renewables.png`. Tables: `tables/`.
