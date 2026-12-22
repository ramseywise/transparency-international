# Rainforest nations (CfRN): sections 5.3-5.7 of the COP31 insights report

Written by `src/analysis/group_report.py` (--group CfRN) from `data/processed/delegates.csv` on 2026-12-22. Same definitions as the report (`report_final.py`). Every count is provisional:
labels are unvalidated, tier 3 is a draft rule, and the sector-code delegates are counted with tier 1 and 2
(Ramsey, 2026-12-08; the lead researcher's approval is not on record).

Delegations (56): Argentina, Bangladesh, Belize, Bolivia (Plurinational State of), Botswana, Brazil, Cambodia, Cameroon, Central African Republic, China, Congo, Costa Rica, Democratic Republic of the Congo, Dominica, Dominican Republic, Ecuador, Equatorial Guinea, Fiji, Gabon, Ghana, Guatemala, Guyana, Honduras, India, Indonesia, Jamaica, Kenya, Lao People's Democratic Republic, Lesotho, Liberia, Madagascar, Malawi, Malaysia, Mali, Mozambique, Namibia, Nicaragua, Nigeria, Pakistan, Panama, Papua New Guinea, Paraguay, Saint Lucia, Samoa, Sierra Leone, Singapore, Solomon Islands, South Africa, Sudan, Suriname, Thailand, Uganda, Uruguay, Vanuatu, Viet Nam, Zambia.

| Count | Value |
|---|---:|
| delegates | 9,789 |
| delegations | 56 |
| delegates, Party | 4,660 |
| delegates, overflow | 5,129 |
| no usable organisation | 271 |
| organisation named, kind not identified | 581 |
| business | 1,836 |
| business, Party | 197 |
| business, overflow | 1,639 |
| delegations with a business delegate | 41 |
| delegations with a strict fossil link | 18 |

## Section 5.6: fossil fuel links of the business delegates

| Classification | Delegates | Share of business delegates |
|---|--:|--:|
| Tier 1: Core fossil fuel business | 144 | 7.8% |
| Tier 2: Fossil fuel utilities | 132 | 7.2% |
| Fossil link counted from the sector code | 20 | 1.1% |
| **Tier 1 and Tier 2** | 296 | 16.1% |
| *without the sector-code delegates* | 276 | 15.0% |
| Proposed Tier 3 | 29 | 1.6% |
| Renewables only | 64 | 3.5% |
| No link after a full search | 57 | 3.1% |
| No link by sector or look-up | 837 | 45.6% |
| Fossil classification open | 553 | 30.1% |
| *Open under the strict reading* | 1,390 | 75.7% |

Charts: `charts/chart4_kind_delegations.png`, `charts/chart5_business_badge.png`, `charts/chart6_sectors_fossil.png`, `charts/chart7_fossil_renewables.png`. Tables: `tables/`.
