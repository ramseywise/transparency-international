---
name: ti-ask-library
description: Answer a question from Transparency International's research library - what the sources say about a definition, an indicator, a finding, a method or a limitation - with exact quotes, pages and citations. Use when the researcher asks "what does the literature say", "who defines", "is there evidence that", "find me a source for", or asks for a quote, a citation or the PDF of a source.
---

# Answer a question from the library

The library is searched through the Weaviate connector. Each result is one claim from a source that was read in full into a reading record: a definition, indicator, finding, limitation, recommendation, a named list or dataset, or a summary of the source.

## Steps

1. **Search.** Use hybrid search on the collection `Claim` with the researcher's question in plain words. Ask for 10 to 15 results. Useful filters:
   - `library`: `unfccc` or `eia`, when the question belongs to one study
   - `kind`: `definition`, `indicator`, `finding`, `limitation`, `recommendation`, `dataset`, `summary`
   - `peer_reviewed`: `yes` when the researcher wants academic sources only
   Search two or three times with different wording (a synonym, the German or French term, the narrower concept) before concluding that the library holds nothing.
2. **Read what came back.** Use the fields as they are: `claim`, `quote`, `page`, `citation`, `url`, `quote_check`. Do not reword a quote. Results from one source are not several sources: count sources, not hits.
3. **Need more than the claim?** Open the source's reading record in GitHub (the result's `record` field gives the path). It holds every item read from that source and a `pages_read` line saying what was and was not read.
4. **Need the original?** The result's `file_name` is the PDF's name in the shared Google Drive library folder. Search Drive for that file name. If it is not there, give the `url`.
5. **Answer.**
   - Two or three sentences that answer the question.
   - Then a short table: source (author, year), what it says, exact quote, page.
   - Then: where the sources agree, where they differ, what none of them covers.
   - Mark which sources are peer reviewed.
   - If a result has a `quote_check` note, write "quote not confirmed against the source" beside it.

## Limits to state

- The library holds only the sources that were screened in and read for these studies. "Not in the library" does not mean "not in the literature". Say so, and offer to note the gap for Ramsey so the source search can be extended.
- A claim is what the source says, not a finding of TI's own study.
- Numbers about the delegates study itself (how many delegates, how many fossil links) are not in this search. They are in the study's tables; use the `ti-report` skill.
- If the Weaviate connector is not available, search the reading records through GitHub by keyword (`<study>/literature/processed/records/`) and say that the search was by keyword only, so sources using other wording may have been missed.

End with: "Unchecked draft: not yet through the independent check."
