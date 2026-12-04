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
