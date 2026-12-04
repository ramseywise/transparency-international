# Revision from draft v6 to draft v7

Date: 2026-12-04. Made with Claude Code (claude-opus-5-5). Draft v6 is kept unchanged.

Sources of change:

- **R**: Ramsey's requests of 4 December 2026: put what the list lets a reader see first, add blocs and sectors by bloc with charts, add badge and the list's "Relation" field for business and fossil-linked delegates, and include the outside model's leads.
- **A**: the assistant's own corrections.

The v7 design and its rules are in `docs/decisions.md`, 2026-12-04 (v7 design; badge and Relation; OpenAI leads). They were fixed before the new counts and after the v6 results were seen.

| # | Change | Source | What was done |
|---|---|---|---|
| 1 | New section 4, "What the public list lets a reader see", before the questions | R | Gap table, bloc table, Charts 1 to 3; scenario line kept with its caveat |
| 2 | Research questions cited to the brief, not proposal v8 | A | Q1 to Q3 quoted from the brief [1]; proposal v8 note kept but marked as not cited in the main text |
| 3 | Blocs restored, from sourced lists | R | EU, G-77 and China, AOSIS, LDC from their published member lists, saved 4 December 2026 [12]. v6 had removed blocs because membership came from memory |
| 4 | Test of unusable entries against fossil fuel rents | R, A | Fixed before running; no association (rho 0.06, p 0.45) [13] |
| 5 | Delegations with many unusable entries not named | A | Chart 3 shows unnamed dots; Annex C marked as held for the lead researcher's decision |
| 6 | Sectors by bloc | R | Chart 5 and Annex E; v6 sector table moved to Annex E |
| 7 | Badge and Relation for business and fossil-linked delegates | R | Chart 4, Chart 6 and the Relation table; "Relation" removed from the "not run" list |
| 8 | Energy signals by bloc, exploratory | R | Table and Chart 7 with the coverage caveat |
| 9 | Outside model's leads | R | Sensitivity table only; nothing enters the main tables (decisions.md, 2026-12-03 rule). Page check was still running when written |
| 10 | "What is still unknown" table moved to Annex B | A | To keep the main text within 3,000 words |
| 11 | Technical annex gains a "v7 additions" paragraph | A | Bloc sources, rents method, Relation grouping, leads file |

## After the checks (4 December 2026)

Citation check: no broken citations. Numbers check: no mismatches. Methods review: not ready to share. Responses below (M = methods review, N = numbers check, C = citation check).

| # | Comment | From | Seriousness | Response |
|---|---|---|---|---|
| 12 | Section 3 overstated what the brief asks | C | medium | Fixed: the brief's wording quoted; the all-country extension stated as such |
| 13 | Comparison bases unclear ("other business") | N, M | medium | Fixed: fossil-linked compared with quoted business without a link; all figures recomputed |
| 14 | Paid gap may be a badge effect or a few delegations | M | high | Checked in code: the gap appears on both badge types and survives leaving out any one of the 22 delegations; reported with counts and ranges |
| 15 | Energy by bloc not in the v7 design; renewables filter let in outside-model and person-search values | M | high | Fixed: filter limited to main and shorter search (193 to 174); table moved to Annex H as exploratory, with tier split and open share; departure logged |
| 16 | Executive summary drops caveats | M | high | Fixed: tier split 153 and 224; "recorded as not disclosed"; LDC gap concentrated in five delegations; "descriptive" |
| 17 | Rents result overstated | M | medium | Fixed: "no detectable rank correlation", 95 per cent interval, test fixed after v6 seen |
| 18 | Outside leads in main text | M | medium | Moved to Annex G, unverified; interpretation removed; page-check row added |
| 19 | Sector contrasts need counts; LDC inside G-77; sectors inferred from names | M | low | Counts and overlap added. Declined on names: every known sector among quoted business comes from search evidence or the look-up's wording, not names |
| 20 | Naming sentence contradicts annex tables | M | medium | Softened: text does not single out delegations; Annexes A and B show the share as one column |
| 21 | Pre-specified Relation outputs not shown | M | low | Pointer to the by-bloc and any-route files |
| 22 | A person's name in the report | M | medium | Replaced by "the study team" |
| 23 | Reproducibility pointers | M | low | Script paths, frozen copy, robustness file; Afghanistan and Myanmar unmatched (Annex F) |
| 24 | "Six of the twelve banks" not traceable to a v7 file | N | low | Open: carried from v6; source is the v5 log |
| 25 | AOSIS address redirects | C | low | Open |

Still open: the lead researcher's decisions listed in section 10; the page check of the outside leads; no person has checked any result.
