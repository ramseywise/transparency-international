## Summary

<!-- What this changes and why, in one or two plain sentences. -->

## Issue

<!-- "Closes #N" when the issue is finished (one keyword per issue), "Part of #N" when it
     stays open, or "No issue: <reason>". The pr-issue-link check reads this. -->
Closes #

## Type of change

- [ ] Research content: codebook, definitions, thresholds, report text or numbers
- [ ] Data made public: a file added under `data/raw/cop-delegates/` or `data/public/`
- [ ] Tools: code in `src/`, a skill, an agent or a template
- [ ] Documents or setup only

## Approval (CLAUDE.md rule 7)

<!-- Needed for the first two types above. Delete this section for the other two. -->

- [ ] The decision is in `docs/unfccc-delegates/decisions.md` with version, who and date
- [ ] Approved by the lead researcher (name and date: )
- [ ] No organisation is newly named as fossil-linked, or that naming is approved

## What changed

<!-- The notable changes, grouped by area. The diff has the file list. -->

-

## Checks

- [ ] `uv run pytest -q` passes (say how many passed, failed, skipped)
- [ ] `uv run ruff check .` and `uv run ruff format --check .` pass
- [ ] `/check-work` run, or this PR says it is unchecked
- [ ] `/run-evals` run if an agent, a skill or `CLAUDE.md` changed (or N/A)
- [ ] `uv run python -I evals/run.py` run if a look-up, rule or search tool changed (or N/A)
- [ ] Report numbers unchanged, or the change is explained below

## Data and privacy

- [ ] Nothing from `data/processed/`, `data/literature/` or `notebooks/` is in this PR
- [ ] No `.env`, key or password
- [ ] No list of people in the description, the documents or the code
