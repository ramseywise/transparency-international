# Least developed countries (LDC): sections 5.3-5.7 of the COP31 insights report

Written by `src/analysis/group_report.py` (--group LDC) from `data/processed/delegates.csv` on 2026-12-22. Same definitions as the report (`report_final.py`). Every count is provisional:
labels are unvalidated, tier 3 is a draft rule, and the sector-code delegates are counted with tier 1 and 2
(Ramsey, 2026-12-08; the lead researcher's approval is not on record).

Delegations (42): Angola, Bangladesh, Benin, Burkina Faso, Burundi, Cambodia, Central African Republic, Chad, Comoros, Democratic Republic of the Congo, Djibouti, Eritrea, Ethiopia, Gambia, Guinea, Guinea-Bissau, Haiti, Kiribati, Lao People's Democratic Republic, Lesotho, Liberia, Madagascar, Malawi, Mali, Mauritania, Mozambique, Nepal, Niger, Rwanda, Senegal, Sierra Leone, Solomon Islands, Somalia, South Sudan, Sudan, Timor-Leste, Togo, Tuvalu, Uganda, United Republic of Tanzania, Yemen, Zambia.

| Count | Value |
|---|---:|
| delegates | 5,445 |
| delegations | 42 |
| delegates, Party | 3,950 |
| delegates, overflow | 1,495 |
| no usable organisation | 624 |
| organisation named, kind not identified | 432 |
| business | 487 |
| business, Party | 238 |
| business, overflow | 249 |
| delegations with a business delegate | 30 |
| delegations with a strict fossil link | 12 |

## Section 5.6: fossil fuel links of the business delegates

| Classification | Delegates | Share of business delegates |
|---|--:|--:|
| Tier 1: Core fossil fuel business | 15 | 3.1% |
| Tier 2: Fossil fuel utilities | 28 | 5.7% |
| Fossil link counted from the sector code | 3 | 0.6% |
| **Tier 1 and Tier 2** | 46 | 9.4% |
| *without the sector-code delegates* | 43 | 8.8% |
| Proposed Tier 3 | 10 | 2.1% |
| Renewables only | 16 | 3.3% |
| No link after a full search | 13 | 2.7% |
| No link by sector or look-up | 204 | 41.9% |
| Fossil classification open | 198 | 40.7% |
| *Open under the strict reading* | 402 | 82.5% |

Charts: `charts/chart4_kind_delegations.png`, `charts/chart5_business_badge.png`, `charts/chart6_sectors_fossil.png`, `charts/chart7_fossil_renewables.png`. Tables: `tables/`.
