# Small island states (AOSIS): sections 5.3-5.7 of the COP31 insights report

Written by `src/analysis/group_report.py` (--group AOSIS) from `data/processed/delegates.csv` on 2026-12-22. Same definitions as the report (`report_final.py`). Every count is provisional:
labels are unvalidated, tier 3 is a draft rule, and the sector-code delegates are counted with tier 1 and 2
(Ramsey, 2026-12-08; the lead researcher's approval is not on record).

Delegations (39): Antigua and Barbuda, Bahamas, Barbados, Belize, Cabo Verde, Comoros, Cook Islands, Cuba, Dominica, Dominican Republic, Fiji, Grenada, Guinea-Bissau, Guyana, Haiti, Jamaica, Kiribati, Maldives, Marshall Islands, Mauritius, Micronesia (Federated States of), Naoero, Niue, Palau, Papua New Guinea, Saint Kitts and Nevis, Saint Lucia, Saint Vincent and the Grenadines, Samoa, Sao Tome and Principe, Seychelles, Singapore, Solomon Islands, Suriname, Timor-Leste, Tonga, Trinidad and Tobago, Tuvalu, Vanuatu.

| Count | Value |
|---|---:|
| delegates | 1,744 |
| delegations | 39 |
| delegates, Party | 1,138 |
| delegates, overflow | 606 |
| no usable organisation | 39 |
| organisation named, kind not identified | 107 |
| business | 202 |
| business, Party | 16 |
| business, overflow | 186 |
| delegations with a business delegate | 16 |
| delegations with a strict fossil link | 3 |

## Section 5.6: fossil fuel links of the business delegates

| Classification | Delegates | Share of business delegates |
|---|--:|--:|
| Tier 1: Core fossil fuel business | 4 | 2.0% |
| Tier 2: Fossil fuel utilities | 4 | 2.0% |
| Fossil link counted from the sector code | 0 | 0.0% |
| **Tier 1 and Tier 2** | 8 | 4.0% |
| *without the sector-code delegates* | 8 | 4.0% |
| Proposed Tier 3 | 10 | 5.0% |
| Renewables only | 2 | 1.0% |
| No link after a full search | 21 | 10.4% |
| No link by sector or look-up | 117 | 57.9% |
| Fossil classification open | 44 | 21.8% |
| *Open under the strict reading* | 161 | 79.7% |

Charts: `charts/chart4_kind_delegations.png`, `charts/chart5_business_badge.png`, `charts/chart6_sectors_fossil.png`, `charts/chart7_fossil_renewables.png`. Tables: `tables/`.
