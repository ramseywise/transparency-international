---
name: ti-literature-review
description: Write or extend a literature review for a Transparency International study from the research library - comparing how the sources define, identify and measure the study's key terms - and list the sources still missing. Use when the researcher asks for a literature review, a comparison of definitions or methods across sources, a section on "what the literature says", or which sources to add.
---

# Literature review from the library

A review here answers the study's open questions about definitions and method. It is not a general summary of the field.

## Before starting

1. Read the study's decision log and its questions in GitHub: `<study>/docs/.../technical-requirements.md` or the research plan. If a review already exists (`<study>/docs/.../literature-review.md`), read it first and say whether you are extending it or writing a new section.
2. Agree the questions the review must answer (at most five) and the length.

## Steps

1. **Collect, one question at a time.** Hybrid search on the Weaviate collection `Claim`, filtered by `library`. Search by kind: `definition` for how a term is defined, `indicator` for how it is identified or measured, `finding` for results, `limitation` for what the sources admit they cannot show. Use several wordings. Keep for each hit: citation, claim, exact quote, page, peer reviewed or not, `quote_check` note if any.
2. **Check coverage.** For any source that matters to the argument, open its reading record in GitHub (path in the `record` field) and read its `pages_read` line and its limitations. A source read only in part is cited only for what was read.
3. **Write one section per question:**
   - a table, one row per source: source, peer reviewed or not, what it says, quote, page
   - where the sources agree
   - where they differ, and why (different purpose, data, or politics)
   - what none of them covers
   - a recommendation for this study, with the reasoning, clearly marked as a recommendation and not as a finding of the literature
4. **Reference list.** Only sources you quoted, with the `citation` and `url` fields as given. Never add a reference from memory.
5. **Missing sources.** If the researcher names a source, or a source is cited by several library sources but has no record, list it under "Sources to add" with whatever link is known. Adding and reading a source runs on Ramsey's machine; offer to write the list as a GitHub issue.
6. **Save** the draft where the researcher wants it in Google Drive (a Google Doc or Word file). Put it into the repository only on request, as a pull request that replaces `literature-review.md` in the study's docs folder.

## Standard

- Every sentence about a source has the source and page. A quote is exact.
- Fewer than five sources on a question: say so in that section.
- Keep the literature's claims, your comparison, and your recommendation visibly apart.
- No names of individuals other than authors.

End the document with: "Unchecked draft: not yet through the independent check."
