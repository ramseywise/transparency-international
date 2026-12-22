# Landlocked developing (LLDC): sections 5.3-5.7 of the COP31 insights report

Written by `src/analysis/group_report.py` (--group LLDC) from `data/processed/delegates.csv` on 2026-12-22. Same definitions as the report (`report_final.py`). Every count is provisional:
labels are unvalidated, tier 3 is a draft rule, and the sector-code delegates are counted with tier 1 and 2
(Ramsey, 2026-12-08; the lead researcher's approval is not on record).

Delegations (31): Armenia, Azerbaijan, Bhutan, Bolivia (Plurinational State of), Botswana, Burkina Faso, Burundi, Central African Republic, Chad, Eswatini, Ethiopia, Kazakhstan, Kyrgyzstan, Lao People's Democratic Republic, Lesotho, Malawi, Mali, Mongolia, Nepal, Niger, North Macedonia, Paraguay, Republic of Moldova, Rwanda, South Sudan, Tajikistan, Turkmenistan, Uganda, Uzbekistan, Zambia, Zimbabwe.

| Count | Value |
|---|---:|
| delegates | 3,696 |
| delegations | 31 |
| delegates, Party | 2,496 |
| delegates, overflow | 1,200 |
| no usable organisation | 281 |
| organisation named, kind not identified | 250 |
| business | 413 |
| business, Party | 168 |
| business, overflow | 245 |
| delegations with a business delegate | 21 |
| delegations with a strict fossil link | 7 |

## Section 5.6: fossil fuel links of the business delegates

| Classification | Delegates | Share of business delegates |
|---|--:|--:|
| Tier 1: Core fossil fuel business | 32 | 7.7% |
| Tier 2: Fossil fuel utilities | 18 | 4.4% |
| Fossil link counted from the sector code | 3 | 0.7% |
| **Tier 1 and Tier 2** | 53 | 12.8% |
| *without the sector-code delegates* | 50 | 12.1% |
| Proposed Tier 3 | 8 | 1.9% |
| Renewables only | 16 | 3.9% |
| No link after a full search | 7 | 1.7% |
| No link by sector or look-up | 135 | 32.7% |
| Fossil classification open | 194 | 47.0% |
| *Open under the strict reading* | 329 | 79.7% |

Charts: `charts/chart4_kind_delegations.png`, `charts/chart5_business_badge.png`, `charts/chart6_sectors_fossil.png`, `charts/chart7_fossil_renewables.png`. Tables: `tables/`.
