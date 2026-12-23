"""How often the tools are right. `src/` is the tools, `tests/` checks the code runs, this folder measures the results.

    uv run python -I evals/run.py            every eval; rewrites evals/results.md
    uv run python -I evals/run.py lookup     one of: lookup, rules, library

Nothing here calls a paid service or the web: each eval scores results already on disk.
The helpers (agents) have their own cases in .claude/skills/run-evals/ (`/run-evals`).
"""
