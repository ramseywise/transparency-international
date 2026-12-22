---
name: ti-report
description: Draft, edit, shorten, restructure or reformat a Transparency International research report (Google Doc, Word, PDF or Markdown) while keeping every figure exactly as the study's tables give it. Use when the researcher asks to write or revise a report, article, summary, briefing or section, to answer "how many" about the delegates study, or to check that a draft's numbers still match.
---

# Write or edit a report, keeping the figures

The words are the researcher's to change. The figures are not: each one comes from a table that code wrote.

## Where the figures are

For the delegates study (`unfccc`), in this order:

1. `numbers.md` in `unfccc/docs/delegates/`: the list of every number the report uses, with its label.
2. The CSV tables in `unfccc/docs/delegates/tables/` (for example `totals.csv`, `kind_of_body.csv`, `energy_by_group.csv`).
3. The current report, `cop31-insights-report.md`, same folder.

Look for them in the shared Google Drive folder first, then in GitHub. If you can find neither the numbers list nor the tables, stop and say so: without them you may edit wording but must not add, change or confirm any figure.

Read the top of `numbers.md` and the decision log (`unfccc/docs/delegates/decisions.md`): they say which figures are provisional and which labels are approved.

## Editing an existing draft

1. **Before touching it, list its figures.** Every number, percentage, count and ranking in the draft, with the sentence it sits in.
2. **Edit** as asked: wording, order, length, tone, format.
3. **After editing, list the figures again and compare.** Every figure must still be there with the same value, the same unit, and the same thing counted (a count of delegates must not become a count of organisations; "tier 1 and 2" must not become "fossil-linked" without the definition). Report: figures unchanged, figures removed (with the researcher's agreement), figures that moved.
4. **A figure that was cut** is listed for the researcher, not dropped silently.
5. Keep "provisional", ranges and the share that is unknown attached to the figures they qualify. Do not smooth them away when shortening.

## Adding or changing a figure

- Copy it from `numbers.md` or a table. Name the file and the row in a comment or a short source note for the researcher.
- Never calculate a new figure, not even a percentage or a difference from two table values. If the report needs a figure the tables do not hold, say which, and offer to write the request for Ramsey: new tables come only from the study's code.
- If the draft and the tables disagree, do not pick one. Show both and ask.

## Drafting from nothing

Outline first (one line per section and the one finding each section states), agree the length, then write. Order of an online article: short summary of findings, body with the data source named before each number, recommendations, a closing method section that ends on the limits. Background and literature come from the literature review; cite sources with page, using the library (`ti-ask-library`).

## Always

- Organisations, never lists of individuals.
- An organisation is named as fossil-linked only if the decision log records that label as approved; otherwise leave it out or write "under review".
- Save the result where the researcher wants it in Google Drive, in the format asked for (Google Doc, Word, PDF). To put a new version into the repository, open a pull request that replaces `cop31-insights-report.md`, only on request.
- End your reply with the figure comparison and the line: "Unchecked draft: not yet through the independent check."
