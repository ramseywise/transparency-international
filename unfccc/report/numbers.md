# Where each number in draft-v6.md comes from

Frozen copy: `outputs/paper/snapshot-v5/` (build of 4 December 2026), hashes in `outputs/paper/v5/snapshot-v5.sha256`. Draft v6 uses the same build.
Scripts, run from `unfccc/` with `PYTHONPATH=src:../src uv run python -I`: in `outputs/paper/`, first `page_check_v5.py`, `figures_v5.py`, `name_screen_v5.py`, `blocs_v5.py` (only for one log figure), then `figures_v6.py`, `charts_v6.py`, `annexes_v6.py`. Files below are in `outputs/paper/v6/` or `outputs/paper/v5/` as marked. `outputs/` is git-ignored.
Counting choices: Ramsey, 2026-12-04 (decisions.md); not the lead researcher's approval.
Percentages not listed as a file column are the two counts in the same sentence or row, divided.
"Quoted" = stored quotation found at its source. "Link" (`met`) = tier 1 or 2 on a quoted business label.
The version of draft v5's list is in git history.

| Numbers | Section | File, column or cell |
|---|---|---|
| 34,809; 19; 34,790; 18,812; 15,978; 194 | 1, 4 | v5/figures_v5.log; v5/totals.csv row all |
| 4,021; 11.6%; 3,379; 642; 84%; 3.4%; 21.1%; 4,030 | 1, 5 | v5/totals.csv; v6/badges.csv |
| 377; 50; 153; 224; 31; 86.7%; 3,488 | 1, 6 | v5/totals.csv; v5/q2_base.csv |
| 1,747; 15 delegations | 1, 8 | v5/unknown_by_entry.csv; v6/country_table.csv |
| COP30 95%, 63, nine; 1,773; 58%, 26% | 2 | notes 3 to 5 |
| Kinds table; 5,616 | 5 | v5/kind_routes.csv, kind_methods.csv, kinds.csv |
| 11.2%; 11.9% | 5 | v5/leave_one_out_quoted.csv |
| 4,021 of 6,804 (59.1%) | 5 | v6/variants.csv; v5/kinds.csv |
| Badge table; chart 1 | 5 | v6/badges.csv |
| 72; 56; 30; 16; Russian Federation 107 of 113; ten delegations 1,786 | 5, 7 | v6/country_table.csv: biz_overflow, biz_party, biz_q |
| Sector table; 288; 240; 1,793 | 5 | v6/sectors.csv, org_types.csv |
| 1,878; 1,043; 266; 139; 68; 122; 70; 31; 69; 38; 14; seven | 5, 6 | v6/organisations.csv |
| Group table; 73; 38; 1 on Party; 82.4% | 1, 6 | v5/totals.csv; v6/badges.csv; v5/q2_base.csv |
| Position table; 90.3%; 95.3% | 1, 6 | v5/q2_position.csv, q2_base.csv |
| 86 (= 85 + 1) | 6 | v6/nonefound_by_codebook.csv |
| 22; six banks; four; 15; 68 | 6 | v6/tier3.csv |
| 309; 58; 8; 2; 3,824; 311 | 6 | v6/state_flag.csv; v5/state_ownership_fossil.csv |
| 127 of 194; top-five lists; Türkiye 8.3%, 51.2%; Senegal 46; EU figures | 7 | v6/country_table.csv; v5/by_delegation.csv |
| Japan 64 | 7 | v5/by_delegation.csv: biz_u |
| 2,283; 1,565; 90; 50; 33; 9; chart 2 | 8 | v5/unknown_by_entry.csv |
| 3,259; 161; 15; percentages by delegation; 1,745 | 8 | v5/unusable_reasons.csv; v6/country_table.csv |
| 7.9% | 8 | v5/leave_one_out.csv row Türkiye |
| 67; 17 | 9 | v6/variants.csv |
| 5,666; 5,145; 300; 220; 4.1% (= 220 / (5,666 − 300)); 1 | Technical detail | v5/page_check.csv, column status |
| 1,073; 505; 248 | Technical detail | v5/figures_v5.log, kinds by evidence status |
| 5,655; 39; 5,616; 0.24; 0.22/0.23 | Technical detail | snapshot-v5 delegate file; v5/figures_v5.log; docs/decisions.md |
| Hash 6ff2f4e3c38d | Technical detail | SHA-256 of data/raw/unfcc-full-2026.csv |
| 3,498; 2,335 | 8, 9 | v6/variants.csv; docs/research-proposal.md |
| 52; 20 | Technical detail | v5/figures_v5.log, line "unverified tier on quoted business" |
| 51; 348; 29 | Technical detail | v5/totals.csv: met_other; v5/fossil_met_by_route.csv |
| 104; 133; 115 | Technical detail | v5/name_screen.csv; v5/proposed_rule_quoted.csv |
| Annexes A, B, C | Annexes | v6/country_table.csv, written by annexes_v6.py |
| 107; 67; 488; 19; 127; 22; 13; 92; Australia; Denmark | Annex D | v5/figures_v5.log; v5/renewables_with_fossil.csv, renewables_by_delegation_quoted.csv |
| Twelve banks | 4 | note 8; literature/processed/tables/bankingonclimatechaos-top12-2026.csv |

# Where each number in draft-v7.md comes from

Draft v7 uses the same build as v6 (`outputs/paper/snapshot-v5/`). New figures are in `outputs/paper/v7/`, written by `figures_v7.py`, `charts_v7.py` and `leads_v7.py`, run from `unfccc/` with `PYTHONPATH=src:../src uv run python -I`. Numbers not listed here are carried from v6 and sourced in the table above.

| Number(s) | Section | Source |
|---|---|---|
| 3,259; 4,030; 10,913; 4,021; 5,616; 3,488; 377; 9,646 and their per cents | 1, 4 | v7/gap.csv |
| 1,512; 2,283 | 4 | v7/kind_route_by_entry.csv |
| Bloc delegations, delegates, unusable % | 1, 3, 4 | v7/transparency_by_bloc.csv |
| Relation not disclosed %, 19.1 | 1, 4 | v7/badge_relation_by_bloc.csv, column not_disclosed_pct_all |
| Median ≤ 1%; 172; 12; 1,745 | 4 | v7/delegation_table.csv |
| rho 0.06, p 0.45, 165, interval −0.09 to 0.21; rho 0.02, 180, interval −0.12 to 0.17; 14 without data | 4, annex | v7/fossil_rents_test.csv |
| Five LDC delegations hold 677 of 793 | 1 | v7/delegation_table.csv, column unusable, LDC rows, five largest |
| 899; 451; 119; 82; 229; 21; 7; 67; 78; 271; 210; 4; 3,579 (10.3); 3,820 (11.0); 9,216 (26.5) | Annex G | v7/openai_leads_sensitivity.csv, after the page check; shares over 34,790 |
| 472; 260; 32; 65; 115 | Annex G | data/processed/outside_leads_openai.csv, column status |
| 45.9; 84.0; 70.6 | 5 | v7/badge_group_by_group_pct.csv (Party = 100 − overflow) |
| 29 against 15; 24.9 against 11.5; 46 of 111, 129 of 531, 48 of 266, 290 of 3,113; 22 delegations, 16 per cent; 33.7 to 49.5; 25.9 to 32.9; 12.5 to 15.6 | 1, 8 | v7/fossil_badge_relation_robustness.csv |
| 153; 224 | 1, 6 | v7/energy_by_bloc_open.csv, column all |
| Sector shares by bloc; Annex E bloc columns | 8, Annex E | v7/sectors_by_bloc.csv, sectors_by_bloc_pct.csv |
| Relation table | 8 | v7/rel_by_group_pct.csv (paid direct + paid via affiliate) |
| Annex H table | Annex H | v7/energy_by_bloc_open.csv (counts, open %, renewables); tier 1 or 2 % = (tier_1 + tier_2_only) / quoted_business |
| Finance and services counts by bloc | 8 | v7/sectors_by_bloc.csv |
| Annex E badge columns | Annex E | v6 sector table (draft-v6.md section on sectors) |
