# Review: the refactoring sequence (code change and its log row)

- **Date:** 2026-12-23
- **Checked:** commit `1ddf353` on branch `hardening/enforcement-evaluation-design`: the look-up safe writes and named outcomes, five-part record reading, the splits of `tools/web/one_pass.py`, `lookups/one_pass.py`, `server/workspace.py` and `library/search/index.py`, the stage contracts (`ti plan`), mypy in CI, the search comparison table, and the text that describes them: the 2026-12-23 row "rest of the refactoring sequence" in `docs/unfccc-delegates/decisions.md`, `.claude/scripts/build_system_design.py` and `docs/system-design.html`.
- **Reviewer:** `numbers-checker` (sonnet), run in Claude Code. It read the decisions row, the design script and page, `.github/workflows/ci.yml`, `pyproject.toml`, the two search comparison tables in `data/tables/`, and reran `uv run pytest -q`, `uv run mypy`, `uv run ruff check .`, `uv run ruff format --check .` and `uv run ti run verify`.
- **Verified by:** Claude Code (Fable 5.2), which reran the two ruff commands and searched the design script for each disputed figure.
- `methods-reviewer` and `citation-checker` were not run: this is a code change and a log row, not a research document.

## What matched

- Search comparison on the 23 frozen questions: keyword 14 / 19 / 0.68, meaning 10 / 18 / 0.57, fused 16 / 20 / 0.76. On the 47 candidate questions: first place 7 (keyword) against 4 (fused), first five 13 against 15.
- mypy: 11 files, no issues.
- `ti run verify`: 41 files and 9 inputs identical.
- Tests: 1,160 passed, 13 skipped, 1 expected failure.
- Every file the row names exists. The table rows and the sequence text are the same in the design script and the built page.

## Findings

### Must fix

1. **Count of style findings is wrong and inconsistent.** `uv run ruff check .` gives 175. The decisions row and the note under D8 say 174; the D8 title and the plate row in the design script (lines 668 and 535) and the built page (twice) say 170. Fix: one figure, taken from the command on the day, in all four places.
2. **Count of files to reformat is wrong.** `uv run ruff format --check .` gives 190 files (177 in `src` and `tests` alone). The decisions row and the D8 note say 164. Fix: state 190 and which folders the count covers.

### Should fix

3. **Step 7 of the sequence overstates the check on GitHub.** The design script (line 697) says "format and type checks on GitHub". `ci.yml` runs `ruff check --select F,I,E9` and mypy; no format check runs. Fix: "lint and type checks".
4. **"1,136 passed before" cannot be reproduced.** No file records the earlier count. Fix: drop it, or label it as read from the terminal on the day and not kept.
5. **D3's "PDFs 9 of 35, web pages 6 of 12" has no table behind it.** Neither comparison table splits results by document type. Fix: write the split to `data/tables/` from code, or remove the figures.

### Minor

None.

## Findings dropped

None. Each finding above was confirmed against the file or the command.

## Not checked

- The code itself was checked only by the tests. No reviewer read the diff for errors.
- The behaviour claims in D15 to D17: the dry run's "1 to look up", the 5 MB cap, the refusal of private addresses.
- `one_pass source`, the five-part test, and that the old import paths still work, beyond what the tests cover.
- Whether the candidate-questions table regenerates from code to the same values.

## Status

At the time of the check nothing had been fixed and the list went to Ramsey first. Ramsey, 2026-12-23: "yes fix the five points and add the decisions row and any code changes that are left to do". The five points were then corrected in `docs/unfccc-delegates/decisions.md` and on the design page (see the 2026-12-23 row "Check-work findings corrected" in the log). Those corrections, and the code changes made with them, have not themselves been through `/check-work`.
