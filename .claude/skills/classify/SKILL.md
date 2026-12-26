---
name: classify
description: Classify organisations against the latest codebook, producing for each a kind, sector, fossil tier, renewables flag and a source URL with an exact quote that code checks against the page. Use when the researcher asks to classify, categorise, label or look up organisations, or to run or re-run the classification.
---

# Classify organisations

One look-up per organisation, checked by code (decided 2026-12-03, `docs/<study>/decisions.md`). No API key is used.

## Order of work

1. **Hard rules first, in code, no model.** The latest codebook's name rules, role rules and reference lists settle what they can. Rebuild the report's tables from the delegates table: `uv run python -I -m ti.studies.unfccc_delegates.report.report_final`, from the workspace root.
2. **Fill gaps from evidence already held**, whatever codebook version produced it. Each record keeps its own version. Nothing already saved is looked up again.
3. **Queue what is left, by size.** Only business organisations with no fossil result, largest delegate count first, down to two delegates:
   `uv run python -I -m ti.studies.unfccc_delegates.lookups.one_pass queue`
   Bodies of unknown kind that no search has covered are a second queue, for their kind first: `ti.studies.unfccc_delegates.lookups.one_pass never-searched`, which writes `never_searched_inputs.json`. Run it only when the researcher asks.
   Each prints its count; the first writes `data/processed/one-pass/inputs.json` (organisation names only). Public bodies, civil society, media and intergovernmental bodies are never searched for a fossil link. Banks and consultancies are left out too: earlier decisions settle them without a search.
4. **Tell the researcher** how many organisations the run covers and the cost: `ti.studies.unfccc_delegates.lookups.one_pass run <list> --dry-run` prints both, from the last logged run. Wait for a go-ahead for anything over 20.
5. **Look up in code when the run is over 20 cases** (the usual case):
   `uv run python -I -m ti.studies.unfccc_delegates.lookups.one_pass run data/processed/one-pass/inputs.json [--limit N] --approved-cases N`
   The code refuses a run of more than 20 cases unless `--approved-cases N` gives the number the researcher approved in step 4 (N at least the size of the run).
   It sends each case to the API with the `org-lookup` prompt and model, checks the quote, saves the record, and logs the run (commit, codebook version, model, counts, cost) in `data/processed/lookup_runs.jsonl`. It never sends a key in `held_keys.json`, and it resumes from the records saved. Run it in the background and report the counts it prints; do not read its records into the chat.
6. **Twenty cases or fewer** may go to `org-lookup` helpers instead (`subagent_type: "org-lookup"`, no model override), all in one message. Give each the case key, the organisation's name and the delegation, and nothing else: no people's names, no expected answer. Never send a key in `held_keys.json`. Save each reply: write it to a scratch file, then
   `uv run python -I -m ti.studies.unfccc_delegates.lookups.one_pass save <key> <reply file> <model id>`
   Either way, code re-opens the cited page and tests that the quote is on it. A result whose quote is not on the page is kept in the record and never used.
7. **Rebuild the tables** (step 1 again) and report.

## Checks

- **Known answers first.** Before a full run, look up ten organisations whose answer is already settled and compare.
- **Does the quote support the label?** Code cannot judge that. Give a random 10% of used records to `citation-checker`. A person decides any re-labelling.
- **Report:** how many looked up, how many used, how many failed the quote check, counts by fossil tier, and what stays unknown. Say plainly that accuracy is not measured until `/validate`.

## Rules

- No label without a page opened in this run and a quote on it. "Unknown" is a correct output.
- Until the codebook is approved, every result is provisional and labelled so. Naming an organisation as fossil-linked in a report needs the lead researcher's approval.
- Sector never sets the fossil tier. An inferred value sits beside the original.
- The model id and codebook version go into every record.
- No results by delegation and no conclusions here. That waits for validation.

The older three-step route (`evidence-finder`, `evidence-reader`, `org-classifier`) is retired: its code was removed on 2026-12-22 and only its agent files and eval cases remain. Do not use it for new look-ups.
