# African Group: sections 5.3-5.7 of the COP31 insights report

Written by `src/analysis/group_report.py` (--group African Group) from `data/processed/delegates.csv` on 2026-12-22. Same definitions as the report (`report_final.py`). Every count is provisional:
labels are unvalidated, tier 3 is a draft rule, and the sector-code delegates are counted with tier 1 and 2
(Ramsey, 2026-12-08; the lead researcher's approval is not on record).

Delegations (54): Algeria, Angola, Benin, Botswana, Burkina Faso, Burundi, Cabo Verde, Cameroon, Central African Republic, Chad, Comoros, Congo, Côte d'Ivoire, Democratic Republic of the Congo, Djibouti, Egypt, Equatorial Guinea, Eritrea, Eswatini, Ethiopia, Gabon, Gambia, Ghana, Guinea, Guinea-Bissau, Kenya, Lesotho, Liberia, Libya, Madagascar, Malawi, Mali, Mauritania, Mauritius, Morocco, Mozambique, Namibia, Niger, Nigeria, Rwanda, Sao Tome and Principe, Senegal, Seychelles, Sierra Leone, Somalia, South Africa, South Sudan, Sudan, Togo, Tunisia, Uganda, United Republic of Tanzania, Zambia, Zimbabwe.

| Count | Value |
|---|---:|
| delegates | 8,023 |
| delegations | 54 |
| delegates, Party | 5,474 |
| delegates, overflow | 2,549 |
| no usable organisation | 821 |
| organisation named, kind not identified | 566 |
| business | 895 |
| business, Party | 389 |
| business, overflow | 506 |
| delegations with a business delegate | 44 |
| delegations with a strict fossil link | 22 |

## Section 5.6: fossil fuel links of the business delegates

| Classification | Delegates | Share of business delegates |
|---|--:|--:|
| Tier 1: Core fossil fuel business | 78 | 8.7% |
| Tier 2: Fossil fuel utilities | 54 | 6.0% |
| Fossil link counted from the sector code | 16 | 1.8% |
| **Tier 1 and Tier 2** | 148 | 16.5% |
| *without the sector-code delegates* | 132 | 14.7% |
| Proposed Tier 3 | 14 | 1.6% |
| Renewables only | 31 | 3.5% |
| No link after a full search | 18 | 2.0% |
| No link by sector or look-up | 347 | 38.8% |
| Fossil classification open | 337 | 37.7% |
| *Open under the strict reading* | 684 | 76.4% |

Charts: `charts/chart4_kind_delegations.png`, `charts/chart5_business_badge.png`, `charts/chart6_sectors_fossil.png`, `charts/chart7_fossil_renewables.png`. Tables: `tables/`.
