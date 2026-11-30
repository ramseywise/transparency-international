# Review of proposal-v1 — 2026-11-30

**File checked:** `eia/docs/proposal-v1.md` (built from the marked draft; 48 notes, 19 sources, 3,963 words of main text).
**Client:** Claude Code. Main session: claude-sonnet-5-5.

| Reviewer | Model | Given |
|---|---|---|
| methods-reviewer | opus | the proposal, `eia/docs/technical-requirements.md`, `eia/literature/processed/records/` |
| citation-checker | sonnet | the proposal, `eia/literature/processed/records/`, `eia/literature/processed/text/` |
| numbers-checker | sonnet | the proposal, `eia/docs/archived/numbers.md` and the files it names |

The main session checked each finding against the file before listing it. Where two reviewers found the same problem, it is listed once.

## Must fix

1. **§1, line 15: "three of them before the country analysis".** Section 9 puts six decisions in that group (1–6). Change it to "six". (numbers, methods)
2. **Cost estimates are counted twice or more.** The transcripts repeat a reply's usage on each of its lines, and 629 multi-line replies were counted more than once. Count each reply once. The recomputed figures are:
   - source-reader: USD 0.1322 per source
   - decision-triage: USD 0.2688
   - citation-checker: USD 1.16
   - core cost: about USD 12.6–17.9, or about 19–27 with the margin
   - option E: about USD 7.3
   - option F: about USD 162

   Update numbers.md, §7, §1 and decision 8. (numbers)
3. **§3, line 44, note 10: "one point on which every source agrees" is overstated.** Bond p.4 does not support it. Change it to "Several sources identify…" and cite Williams & Dupuy 2017 p.3, U4 2016 p.12 and UNEP 2018 p.28. (citations, methods)
4. **"Integrity risk" is not defined, so the claims table has no rule for what goes in.** Add a definition with a test and exclusions under decision 4. (methods; *research choice*)
5. **Evidence level has two rules.** §4.4 sets it from what the claim rests on; §7, line 198, sets it from the document type. Keep one rule, add a field for primary or secondary, and add a rule for when peer review is unknown. (methods; *research choice*)
6. **"Structural risk" is used both as a kind of claim and as evidence level 4.** Add a claim type (occurred / vulnerability) and drop level 4. (methods; *research choice*)
7. **The undue-influence definition ("lawful or not proven unlawful", line 99) takes in bribery that has not been proven.** Capture also sits in two categories. Separate them, and add falsification without payment. (methods; *research choice*)
8. **Nothing measures claims that were missed.** The second coder should extract independently from whole documents (at least five per country) so that recall can be reported. State that the model reads whole documents, and add a stopping rule for the search. (methods; *research choice*)
9. **The counts of unread items disagree:** 3 (line 165), 12 runs, and 37 tier 1. Tier 5 is not defined. Make decision 8 conditional on revisiting the reading rubric. (methods, numbers)

## Should fix

10. **Citations:**
    - Note 1 is page 3, not 2.
    - Note 28 (Badr): half the reports were approved without asking for more detail, the rest after supplementary information.
    - Note 31 (UNEP p.49): SENACE took over partially, sector by sector.
    - Note 37 (Huneeus): 13 of 380 were rejected, but the authors do not call this rubber-stamping.
    - Note 38 is page 10.
    - Note 40: an absence of sanctions does not show an absence of corruption.
    - Note 45: Williams has four stages; participation, decision and monitoring are the study's own additions. (citations)
11. **§1, line 13: "every judgement is the researcher's".** The model proposes stage, kind and quote for each claim. Say instead that every decision on definitions, disputed cases and conclusions is the researcher's. (methods)
12. **The comparison table shows only the strongest evidence**, which builds in visibility bias. Show counts by evidence level. Event counts must not be read as frequency. (methods)
13. **The narrow and broad variants are defined but given no role.** Also, the study departs from recommendation 3 of the literature review. (methods; *research choice*)
14. **When sources disagree, record a direction for each event.** The table's outcome values should be: found / none reported / not searched. (methods)
15. **Hard cases.**
    - Give a test for approval granted after construction.
    - The Cambodia "package" payment went to consultants, not officials.
    - Add hard cases for officials' conflicts of interest, falsification without payment, and payments to community leaders. (methods, citations)
16. **Second coder (decision 7).**
    - Use stratified, blind sampling and report kappa.
    - Move the decision to before the country analysis; this changes the order of steps 8–10.
    - One day is an underestimate. (methods; *research choice on timing*)
17. **The cost estimate leaves out** the main session, full-document reads and web search. Say so, or add them. (methods)
18. **Translation and OCR checks:** who reads Spanish and Indonesian? (methods)
19. **Decision 3 amends the brief's "any year".** Say so. Define "current law" for Indonesia, given the 2020 law. (methods; *research choice*)
20. **"Global scoping review" (line 13).** Call it a literature review, or state a scoping review's limitations. (methods; *research choice*)
21. **Missing literature:** corruption measurement, regulatory capture, process tracing, Krippendorff, collective action. Name these as gaps. (methods)
22. **Literature-review recommendations not carried over:** case selection, a funder field, five stages against seven, scope, the indicator list and the event rule. (methods)
23. **Numbers:**
    - Margin wording in §1.
    - 33 of the 37 tier-1 items, and most of the 816, need copies first.
    - About 15 records are thin.
    - Label tier 5 and say why tiers 3–4 are empty (Annex B, line 275). (numbers)

## Minor

24. **Citations:**
    - Note 5: pages 2–4.
    - UNEP: say "PDF page" (printed page = PDF page − 24).
    - Note 11: "behind closed doors" is Bond quoting Sadler.
    - Note 15: say who was paid USD 20,000, and the "package agreement".
    - Note 17: the Goa finding cited by HRW comes from the 2011 Public Accounts Committee report.
    - Note 18: the corruption classification is the study's own.
    - Note 21: "three examples of neoliberal influence".
    - Note 23: pages 2–3.
    - Note 30: attribute it to Hanna and Noble and paraphrase.
    - Note 33: Dougherty (2015) as cited by Williams and Dupuy.
    - Note 34: cite it as a Research Square preprint (2024), and take the caveat text out of the venue field.
    - Note 39: Kobus and Lee (1993) as a secondary citation.
    - Note 41: add "in Albania".
25. **Numbers:**
    - Add the 42 to numbers.md.
    - Note the 14 undated records.
    - Rounding.
    - Relabel the decision-triage cost row.
    - Source the dates 2001, 2009 and 2020.
    - "Most evidence is allegation" should say "much".
26. **Methods:**
    - The wording of the 2.5 score.
    - Drop "other" from the country values (line 143).
    - Peru's 2025 climate item belongs to Q4.
    - The KPK case is a reported finding.
    - numbers.md and the literature review disagree on where peer review is counted.

**Alternative explanations to name in §8** (methods):
- enforcement intensity
- documentation bias
- which documents are available
- extraction error by language
- the permit-chain effect

## Dropped

- **The TI wording "private gain" against "private benefit" (methods minor 25).** Dropped. The cited source (Williams & Dupuy 2017, PDF page 2) gives "abuse of entrusted power for private benefit" as TI's definition, so the proposal quotes it correctly. Note 42 (page 2) is correct.
- **Record-keeping notes in the endnotes for notes 10 and 34 (methods minor 28).** Merged into findings 3 and 24.

## Not checked

- The counts in §3.1, and the journal version of note 34 (citation-checker).
- The working-paper docx, the ledger tiers, language ability, and the number of claims per document (methods-reviewer).
- The Word export: it is not made yet, and is checked after the fixes.

## Decision triage (decision-triage, opus, 2026-11-30)

No question goes to the lead researcher before the proposal. Her choices are made through §9, folded into existing decisions so that §9 stays at 11.

- **Q-A, what enters the claims table and how it is classified** (findings 4, 6, 7, 15; decisions 4 and 6). Recommended: define integrity risk with a test; add an occurred / vulnerability field in place of "structural risk"; set the kind by the act, with proof carried by the evidence level; capture as a marker; add "other integrity failure".
- **Q-B, which evidence counts and how it is shown** (findings 5, 12, 13; decisions 4 and 5). Recommended: level from what the claim rests on, plus primary / secondary and peer review (unknown is treated as level 3); withdraw the narrow and broad variants; comparison table shows counts by level; findings stated only at levels 1–2.
- **Q-C, second coding** (finding 16; decision 7 moved before the country analysis). Recommended: independent full reading of the pilot documents for recall, then a blind stratified sample for agreement; she sets the threshold.
- **Also in §9:** decision 3 options rewritten from sourced legal history (finding 19); "scoping study" title kept and the method described as a literature review with its limits (finding 20).
- **Assistant:** recompute costs in code before adopting any figure (finding 2); add fields and level caps; agreement statistic and seeded sampling; rewrite §4, §6 and §7 to one consistent rule each; the status line wrongly says decision numbers refer to the decision log.
- **Ramsey:** access for a second coder outside the repository (public repo; working paper kept out of it).

## What was done

Fixed in place in `eia/docs/proposal-v1.md` on 2026-11-30, at Ramsey's request, after the triage above. The version number stays 1 because the proposal has not been sent. Section numbers below refer to the revised text.

| Finding | What was done |
|---|---|
| 1 | §1 now gives the count from section 9: seven decisions before the country analysis, because decision 7 moved there (finding 16) |
| 2 | Costs recomputed in code, counting each reply once by message id. numbers.md, §7, §1 and decision 8 now give USD 13.64–18.93 for the core work, USD 20.46–28.40 with the margin, option E USD 4.89 (7.34), and option F USD 107.88 (161.81). The small differences from the checker's figures come from five citation-checker runs (not four) and from separating methods review from triage |
| 3 | §3.2 now reads "Several sources identify…", citing three sources |
| 4 | §4.1 defines integrity risk, with a test and exclusions; it is Q-A in §11 and decision 4 |
| 5 | §4.4 sets one rule: the level follows what the claim rests on. Added fields for primary or secondary and for peer review, with unknown peer review treated as level 3. §7 refers to it |
| 6 | "Structural risk" removed. A claim type (occurred / vulnerability) was added, and level 4 dropped |
| 7 | §4.2 separates corruption from undue influence by the act. Capture is a marker, not a kind. Falsification without payment was added as a kind |
| 8 | §6.4 has the second coder read the five pilot documents per country in full, so that missed claims can be measured. §6.2 has a stopping rule for the search |
| 9 | One count, seven unread country items (title or context match; numbers.md), is used throughout. Tiers are labelled in Annex B. Decision 8 covers the tier-1 reading |
| 10 | Notes corrected as listed. Note 45: the four stages are the source's; the other three are marked as the study's own (§4.5) |
| 11 | §1 limits the researcher's role to definitions, disputed cases and conclusions |
| 12 | The comparison table shows counts by evidence level. §1 and §8 say that event counts are not frequency |
| 13 | Variants withdrawn (§4.3). The departure from the literature review's recommendation 3 is stated there |
| 14 | Outcome values are found / none reported / not searched (§6.3) |
| 15 | §4.7 adds the test for approval after construction, the Cambodia payment to consultants, officials' conflicts of interest, falsification without payment, and payments to community leaders |
| 16 | Second coding is blind and stratified, reports an agreement statistic, and comes before the country analysis (§6.4, decision 7, Q-C). Time estimate raised in §10 |
| 17 | §7 says what the estimate leaves out: the main session, longer documents, web search and making copies |
| 18 | §6.2 point 6: quotes are kept in the original language with a marked translation, and text from scans is checked. A reader of Spanish and of Indonesian checks every translated quote a finding rests on; who that is remains open (a staffing question for Ramsey and the lead researcher, not yet in §10) |
| 19 | Decision 3 says that it amends the brief's "any year" and defines current law for Indonesia after the 2020 law |
| 20 | The title keeps "scoping study". The method is described as a literature review, with its limits in §3.1 |
| 21 | Named as knowledge gaps in §3.7, to be searched before the final draft (decision 8) |
| 22 | Carried over: case selection (§2, §8), a funder field (§4.8), four plus three stages (§4.5), the indicator list (§6.3) and the event rule (§6.3) |
| 23 | Margin wording fixed. Copies needed: 33 of 37 tier-1 items (numbers.md, §7). Thin records: not noted in the proposal (about 15 records, a library-quality point kept here). Tier 5 labelled, and the empty tiers 3–4 explained, in Annex B |
| 24 | Notes corrected as listed. Note 34 is cited as a Research Square preprint through a display override in the build script; the record itself is unchanged |
| 25 | numbers.md has the 42 seed documents, the 14 undated records and the rounding rule. The cost rows were relabelled. "Most" became "much" |
| 26 | Done as listed. Alternative explanations were added to §8 |

**Added:** §11, "Points for the lead researcher to consider", with the three research choices from the triage (Q-A, Q-B, Q-C as A, B and C), each with options and a recommendation, and each folded into a decision in §9.

**Not re-checked:** the revised proposal has not been through `/check-work` again. Before it is sent, a further citation check of the changed notes is recommended.
