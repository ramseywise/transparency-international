"""Run many look-ups, name how each one ended, and write one line per run. No study is known here.

How a case can end (rule 4: a failed look-up, a quote that is not on its page and a page that would
not open are different things, and none of them is a negative finding):

  completed           a record was saved and its quote is on the page
  quote_not_on_page   a record was saved; the page opened and the quote is not on it (kept, never used)
  page_not_opened     a record was saved; the page could not be opened (kept, never used)
  nothing_to_check    a record was saved with no page or no quote (it makes no claim)
  no_answer           the model refused or gave no JSON; nothing saved, the case runs again
  could_not_save      the record could not be written whole; nothing saved, the case runs again
  provider_error      anything else went wrong on the way (the API, the network); nothing saved
  not_sent_ceiling    the run reached its spend ceiling first; nothing sent, the case runs again
  not_sent_deadline   the run reached its deadline first; nothing sent, the case runs again
  held                the key is on the held list and was not sent
  already_saved       the key has a record and was not sent again
  not_in_table        the key matches no case the caller knows
"""

from __future__ import annotations

import json
import subprocess
from collections import Counter
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from ti.tools import schemas
from ti.tools.web.llm import RunDeadline, SpendCeiling
from ti.tools.web.lookup import CLIENT, NoAnswer
from ti.tools.web.pages import NOT_ON_PAGE, NOT_OPENED, ON_PAGE
from ti.tools.web.records import CouldNotSave, saved

COMPLETED, QUOTE_NOT_ON_PAGE, PAGE_NOT_OPENED, NOTHING_TO_CHECK = (
    "completed",
    "quote_not_on_page",
    "page_not_opened",
    "nothing_to_check",
)
NO_ANSWER, COULD_NOT_SAVE, PROVIDER_ERROR = "no_answer", "could_not_save", "provider_error"
NOT_SENT_CEILING, NOT_SENT_DEADLINE = "not_sent_ceiling", "not_sent_deadline"
HELD, ALREADY_SAVED, NOT_IN_TABLE = "held", "already_saved", "not_in_table"
SAVED_OUTCOMES = (COMPLETED, QUOTE_NOT_ON_PAGE, PAGE_NOT_OPENED, NOTHING_TO_CHECK)
FAILED_OUTCOMES = (NO_ANSWER, COULD_NOT_SAVE, PROVIDER_ERROR, NOT_SENT_CEILING, NOT_SENT_DEADLINE)
BY_CHECK = {ON_PAGE: COMPLETED, NOT_ON_PAGE: QUOTE_NOT_ON_PAGE, NOT_OPENED: PAGE_NOT_OPENED}


def failure(error: Exception) -> str:
    if isinstance(error, NoAnswer):
        return NO_ANSWER
    if isinstance(error, SpendCeiling):
        return NOT_SENT_CEILING
    if isinstance(error, RunDeadline):
        return NOT_SENT_DEADLINE
    return COULD_NOT_SAVE if isinstance(error, CouldNotSave) else PROVIDER_ERROR


def outcome(result: dict) -> str:
    """How one case ended, from what `run_all` returned for it (a saved record, or a failure)."""
    if "error" in result:
        return result.get("outcome", PROVIDER_ERROR)
    return BY_CHECK.get(result.get("check", ""), NOTHING_TO_CHECK)


def run_all(
    rows: list[dict], one: Callable[[dict], dict], records: Path, held: set[str], workers: int = 4
) -> list[dict]:
    """`one(row)` for each row that is neither held nor saved. Held keys are refused here, whatever
    the caller sent. An error becomes {"key", "error", "outcome"} and saves nothing, so the key runs
    again."""
    rows = [r for r in rows if r["key"] not in held and not saved(records, r["key"])]

    def safe(row):
        try:
            return one(row)
        except Exception as e:
            return {"key": row["key"], "error": f"{type(e).__name__}: {e}", "outcome": failure(e)}

    with ThreadPoolExecutor(workers) as pool:
        return list(pool.map(safe, rows))


def manifest(
    command: str,
    model: str,
    version: str,
    plan: dict,
    results: list[dict],
    usage: dict,
    date: str,
    root: Path,
    more: dict | None = None,
) -> dict:
    """One line for the run log, checked against its schema (ti.tools.schemas.RUN_LINE). `plan` holds
    the keys by outcome: todo, held, saved, missing. `more` adds the prompt's checksum and the folder
    of the run's call traces."""
    commit = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"], cwd=root, capture_output=True, text=True
    ).stdout.strip()
    done = [r for r in results if "error" not in r]
    ended = Counter(outcome(r) for r in results)
    ended.update(
        {
            HELD: len(plan["held"]),
            ALREADY_SAVED: len(plan["saved"]),
            NOT_IN_TABLE: len(plan["missing"]),
        }
    )
    line = {
        "org_id": "_run",
        "date": date,
        "command": command,
        "git_commit": commit,
        "codebook_version": version,
        "model": model,
        "client": CLIENT,
        "requested": sum(len(v) for v in plan.values()),
        "held": len(plan["held"]),
        "already_saved": len(plan["saved"]),
        "not_in_table": len(plan["missing"]),
        "saved": len(done),
        "errors": len(results) - len(done),
        "quote_on_page": sum(r.get("check") == ON_PAGE for r in done),
        "outcomes": {k: n for k, n in sorted(ended.items()) if n},
        **usage,
        "dollars_per_case": round(usage["estimated_dollars"] / len(results), 4)
        if results
        else None,
        **(more or {}),
    }
    schemas.require(line, schemas.RUN_LINE, "run line")
    return line


def past_cost_per_case(runs: Path) -> float | None:
    """Mean dollars per case over earlier API runs, for a dry run's estimate."""
    if not runs.exists():
        return None
    rows = [json.loads(x) for x in runs.read_text().splitlines() if x.strip()]
    rows = [r for r in rows if r.get("client") == CLIENT and r.get("saved")]
    n = sum(r["saved"] + r["errors"] for r in rows)
    return sum(r["estimated_dollars"] for r in rows) / n if n else None
