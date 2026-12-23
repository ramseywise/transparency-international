"""Look one case up on the web in one pass, and check its quote in code. The general tool.

A study supplies what is its own: the prompt (an agent file), how a case is put to the model, which
fields and values a reply may hold, and where the records are kept. This module supplies what is the
same for every study:

  ask         one API call with server web search and fetch (at most three of each); a refusal or a
              reply without JSON raises NoAnswer, so nothing is saved and the case runs again
  check       re-opens the cited page and tests that the quote is on it
  write/load  one JSON record per case
  held_keys   keys never sent to a search until a person releases them
  run_all     several cases at a time; an error saves nothing
  manifest    one line per run: command, commit, model, counts, cost

The unfccc delegates study uses it from ti.studies.unfccc_delegates.lookups.one_pass. A new study writes its
own small module of the same shape: a `clean` for its fields, a `case_prompt`, its folders.
"""
from __future__ import annotations

import json
import subprocess
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from ti.tools.web.pages import NOT_ON_PAGE, NOT_OPENED, ON_PAGE  # noqa: F401  (one vocabulary)

# The limit every look-up prompt states: three searches and three pages.
API_TOOLS = [{"type": "web_search_20260209", "name": "web_search", "max_uses": 3},
             {"type": "web_fetch_20260209", "name": "web_fetch", "max_uses": 3}]
CLIENT = "Anthropic API"


class NoAnswer(RuntimeError):
    """The look-up produced no answer (a refusal, or a reply with no JSON). Not a finding: nothing is saved."""


def system_prompt(agent: Path) -> str:
    """An agent file without its front matter: one prompt for the helper and for the API."""
    text = agent.read_text()
    return text.split("---", 2)[2].strip() if text.startswith("---") else text.strip()


def ask(prompt: str, api, usage, model: str, system: str, tools: list | None = None) -> dict:
    """One look-up through the API. A refusal or a reply without JSON raises NoAnswer: it is a failed
    look-up, not "searched and not found", so the caller writes no record and the case runs again."""
    from ti.tools.web import llm
    msg, blocks = llm.call(api, usage, model=model, max_tokens=4000,
                           system=llm.cached_system(system),
                           tools=API_TOOLS if tools is None else tools,
                           messages=[{"role": "user", "content": prompt}])
    if msg.stop_reason == "refusal":
        raise NoAnswer("the model refused this case")
    try:
        return llm.json_of(blocks)
    except ValueError:
        raise NoAnswer("the reply held no JSON object") from None


def check(url: str, quote: str, client, cache: Path | None) -> str:
    """Re-open the page and test that the quote is on it. Blank when there is nothing to check."""
    from ti.tools.web import pages
    if not url or not quote:
        return ""
    return pages.check_quote(quote, pages.fetch(url, client, cache))


def write(records: Path, key: str, record: dict) -> dict:
    records.mkdir(parents=True, exist_ok=True)
    (records / f"{key}.json").write_text(json.dumps(record, indent=1, ensure_ascii=False))
    return record


def load(records: Path) -> dict:
    return {p.stem: json.loads(p.read_text()) for p in sorted(records.glob("*.json"))} \
        if records.exists() else {}


def saved(records: Path, key: str) -> bool:
    return (records / f"{key}.json").exists()


def held_keys(path: Path) -> set[str]:
    """Keys never sent to a web search until released: {"held": [{"key": ...}, ...]}."""
    return {e["key"] for e in json.loads(path.read_text())["held"]} if path.exists() else set()


def run_all(rows: list[dict], one: Callable[[dict], dict], records: Path, held: set[str],
            workers: int = 4) -> list[dict]:
    """`one(row)` for each row that is neither held nor saved. Held keys are refused here, whatever
    the caller sent. An error becomes {"key", "error"} and saves nothing, so the key runs again."""
    rows = [r for r in rows if r["key"] not in held and not saved(records, r["key"])]

    def safe(row):
        try:
            return one(row)
        except Exception as e:
            return {"key": row["key"], "error": f"{type(e).__name__}: {e}"}

    with ThreadPoolExecutor(workers) as pool:
        return list(pool.map(safe, rows))


def manifest(command: str, model: str, version: str, plan: dict, results: list[dict],
             usage: dict, date: str, root: Path) -> dict:
    """One line for the run log. `plan` holds the keys by outcome: todo, held, saved, missing."""
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=root,
                            capture_output=True, text=True).stdout.strip()
    done = [r for r in results if "error" not in r]
    return {"org_id": "_run", "date": date, "command": command, "git_commit": commit,
            "codebook_version": version, "model": model, "client": CLIENT,
            "requested": sum(len(v) for v in plan.values()), "held": len(plan["held"]),
            "already_saved": len(plan["saved"]), "not_in_table": len(plan["missing"]),
            "saved": len(done), "errors": len(results) - len(done),
            "quote_on_page": sum(r.get("check") == ON_PAGE for r in done), **usage,
            "dollars_per_case": round(usage["estimated_dollars"] / len(results), 4)
            if results else None}


def past_cost_per_case(runs: Path) -> float | None:
    """Mean dollars per case over earlier API runs, for a dry run's estimate."""
    if not runs.exists():
        return None
    rows = [json.loads(x) for x in runs.read_text().splitlines() if x.strip()]
    rows = [r for r in rows if r.get("client") == CLIENT and r.get("saved")]
    n = sum(r["saved"] + r["errors"] for r in rows)
    return sum(r["estimated_dollars"] for r in rows) / n if n else None
