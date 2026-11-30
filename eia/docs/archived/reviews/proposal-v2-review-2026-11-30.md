# Check record: proposal-v2.md, 30 November 2026

- **File checked:** `eia/docs/proposal-v2.md`, the combined research proposal (methods plus the literature review as Annex C), draft of 30 November 2026, before the fixes below.
- **Reviewers:** `citation-checker` (Claude Sonnet 5.5) on the endnotes and a spot-check of Annex C against `eia/literature/processed/records/`; `methods-reviewer` (Claude Opus 5.5) on the proposal, with `eia/docs/decisions.md`; `numbers-checker` (Claude Sonnet 5.5) on the proposal with `eia/docs/archived/numbers.md` and the ledger. They ran in parallel. None was shown the drafting reasoning, and none opened the working paper draft (it is confidential and outside the repository). Open questions were then sorted by `decision-triage` (Claude Opus 5.5).
- **Fixes:** applied on 30 November 2026 at Ramsey's request. They have not been re-checked.

## Findings and action

### Must fix

| # | Finding (reviewer) | Action |
|---|---|---|
| 1 | Note 76: the court's words are known only as reported by Human Rights Watch, not from the ruling itself (citation) | Text and note now say "as reported by Human Rights Watch" |
| 2 | Note 71: the Cambodian payment was stated more firmly than the source supports (citation) | Now "reportedly asked unofficially for USD 20,000 (about 13 per cent of its fee) ... which the authors did not investigate", page 6 |
| 3 | Vulnerabilities had no evidence levels; the act levels did not fit them (methods) | Vulnerabilities graded "documented in law" or "described" (4.4) |
| 4 | Evidence level depended on peer review, and there was no rule for events reported by several sources that disagree (methods) | The level is set by what a claim rests on; peer review is a note. Events take the highest confirming level, or are marked disputed (4.4, 6.3). Put to the lead researcher as R1 |
| 5 | Interview claims came only from Peru but entered the same comparison as documents (methods) | Interview claims are kept in a separate table and enter the comparison only when a document confirms them (6.6). Put to the lead researcher as R3 |
| 6 | Interview ethics incomplete: risk, consent through interpreters, storage, deletion (methods) | Annex D written; ethics review is decision 11 |
| 7 | Second-coding design could not show missed claims and was not blind (methods) | Fresh documents read in full by a second coder; blind stratified sample of at least 60 claims; kappa per field; threshold set in advance (6.4, decision 7) |
| 8 | What counts as a claim was not bounded (methods) | Test in 4.1, with exclusions |
| 9 | §1 "Three of these" did not match the list; the "five places" list and a cross-reference in 4.3 were wrong (numbers) | Count and list corrected; 4.3 rewritten as the single list of departures |
| 10 | 161.81 should be 161.82 (numbers) | Corrected in section 7 and `numbers.md` |

### Should fix

| # | Finding (reviewer) | Action |
|---|---|---|
| 11 | Notes 3–4 (Bond), 11 (China), 23 (page), 77 (land sales), 98 (Kurniawan), 112 (interview guide): wording stronger than the record, or page wrong (citation) | Each reworded or re-paged to the record |
| 12 | 14 records give no year; the text implied all were dated (numbers) | Stated in 3.1 and `numbers.md` |
| 13 | Annex B tier counts did not add up after the reading round (numbers) | Tiers 3 and 4 explained in Annex B and `numbers.md` |
| 14 | Methods items 7–21: stopping rule, translation checks, pilot order, period of the brief, naming rule, decisions not grouped by when needed, and others (methods) | Section 6 steps added; section 9 restructured into 18 decisions in four time groups; table in section 10; R1–R3 in section 11 |

### Minor

Citation wording in notes 6, 7, 18, 22, 33, 36, 56, 79, 81, 93, 95 and 108, the framing of the U4 source, and Annex C items 23–25 were tightened to the records. Minor number points (rounding, counts stated twice) were aligned with `numbers.md`. Note 94 had a DOI mismatch that is already disclosed in the note; no action.

### Dropped

None.

## Questions sorted by decision-triage

- **To the lead researcher:** R1 (evidence levels and disputed events), R2 (evidence in the global sections), R3 (interview claims), in section 11 with options and recommendations.
- **To Ramsey:** where interview notes are stored, how they are encrypted and who has access; whether interpreters or a transcription service may receive interview material.

## Not checked

- The rest of Annex C beyond the spot-check, and the Dougherty record.
- The full ledger status of every cited item.
- The working paper draft (by design: confidential).
- The fixes themselves, including the section 4, 6, 7 and 8 cuts made to reach the length budget, and Annex D. These have not been re-checked; a second `/check-work` is needed before the proposal is called final.
