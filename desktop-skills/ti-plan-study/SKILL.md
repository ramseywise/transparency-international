---
name: ti-plan-study
description: Turn a research brief or a new research question for Transparency International into a short research plan, and propose it to the shared repository as a pull request. Use when the researcher has a new study, a new question for an existing study, or next year's edition of a study, and asks to plan, scope or propose it.
---

# Plan a study and propose it

A plan is agreed before anything is built. Planning needs no code; building does, and that part is Ramsey's.

## Steps

1. **Read what exists.** In GitHub: the nearest study's research plan, proposal and decision log (`unfccc/docs/delegates/`, `unfccc/docs/proceedings/`, `eia/docs/`), and the guide `.claude/docs/new-study-guide.md`. Reuse the process of an earlier study, never its conclusions or its screening decisions.
2. **Ask the researcher** at most three questions, each with options and your recommendation: the research questions (two to four), the unit of analysis and the scope (years, countries, bodies), and what the result is for (article, briefing, dataset).
3. **Check the library.** Use the Weaviate search to see what the existing sources already cover for each question. Note the gaps as "sources to find".
4. **Write the plan**, at most two pages:
   - the brief in three sentences
   - research questions
   - key terms that need a definition, and which sources define them (with quote and page), or "not yet in the library"
   - data: what exists, where, its licence, what it cannot show
   - method in plain steps, saying which need code
   - what must be approved by the lead researcher, and when
   - risks and limits, including what stays unknown
   - what is asked of Ramsey (data collection, source search, classification runs, tables)
5. **Decide before you look.** Definitions, thresholds and the sample are written into the plan before any data is examined. Later changes are logged with the reason.
6. **Save the draft** in Google Drive for the researcher to edit.
7. **Propose it**, when the researcher says it is ready: open a pull request in `ramseywise/transparency-international` from a new branch named `plan/<short-name>`, adding one file, `<study>/docs/<topic>/research-plan.md`. In the description say what is asked for and that the plan is a draft awaiting approval. Never change the main branch directly. The repository is public: the plan must hold nothing confidential and no names of individuals.

## Next year's edition of the delegates study

The yearly re-run (new participant list, matching organisations already classified in earlier years, look-ups only for organisations never seen before) is run by code on Ramsey's machine. Here you can prepare it: note where the new list is published, what changed in its format, and which rules of the codebook the researcher wants reviewed first. Write that as the plan and propose it the same way.

End with: "Unchecked draft: not yet through the independent check. A plan is not approved until the decision log records who approved which version, and when."
