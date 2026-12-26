"""One run of look-ups: sort the keys, ask, check, save, and write the run line.

`run` looks each key up through the Anthropic API (the org-lookup prompt and model, server web search
and fetch, at most three of each), checks the quote and saves the record, four at a time. It skips
keys that already have a record and every held key, so it resumes where it stopped.
"""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

from ti import layout
from ti.studies.unfccc_delegates.lookups.keys import ROOT, held_keys, key
from ti.studies.unfccc_delegates.lookups.records import PAGES, RECORDS, save
from ti.tools.web import lookup as web
from ti.tools.web import runs

RUNS = ROOT / "data" / "processed" / "lookup_runs.jsonl"
# One file per API call: the request and every response, to read or replay (ti.tools.web.llm). They hold
# organisation names and what the model was given, and are never published.
TRACES = ROOT / "data" / "processed" / "one-pass" / "traces"
AGENT = ROOT / ".claude" / "agents" / "org-lookup.md"


def system_prompt(agent: Path = AGENT) -> str:
    """The org-lookup agent file without its front matter: one prompt for both routes."""
    return web.system_prompt(agent)


def case_prompt(row: dict) -> str:
    return (
        f"case: {row['key']}\norganisation: {row['organisation']}\ndelegation: {row['delegation']}"
    )


def lookup(row: dict, api, usage, model: str, system: str) -> dict:
    """One look-up through the API; NoAnswer on a refusal or a reply without JSON (rule 4)."""
    return web.ask(case_prompt(row), api, usage, model, system, trace=row["key"])


def prompt_version(system: str) -> str:
    """The checksum of the prompt a run sends: the org-lookup text and the search tools."""
    from ti.tools.web import llm

    return llm.prompt_sha256(llm.cached_system(system), web.API_TOOLS)


def plan(
    entries: list, orgs: pd.DataFrame, records: Path = RECORDS, held: set[str] | None = None
) -> dict:
    """Sort the keys of a run: to do, held, already saved, not in the organisation table."""
    held = held_keys() if held is None else held
    index = {
        key(d, o): {"delegation": d, "organisation": o}
        for d, o in zip(orgs["delegation"], orgs["organisation"], strict=False)
    }
    # An entry that carries its own delegation and organisation (earlier COPs: not in the COP31 table) is used
    # when its key is the key of that pair (decisions.md 2026-12-22, section 5.12 searches).
    for e in entries:
        if (
            isinstance(e, dict)
            and e.get("organisation")
            and key(e.get("delegation", ""), e["organisation"]) == e.get("key")
        ):
            index.setdefault(
                e["key"], {"delegation": e.get("delegation", ""), "organisation": e["organisation"]}
            )
    keys = list(dict.fromkeys(e["key"] if isinstance(e, dict) else e for e in entries))
    out: dict[str, list] = {"todo": [], "held": [], "saved": [], "missing": []}
    for k in keys:
        if k in held:
            out["held"].append(k)
        elif (records / f"{k}.json").exists():
            out["saved"].append(k)
        elif k not in index:
            out["missing"].append(k)
        else:
            out["todo"].append({"key": k, **index[k]})
    return out


def run(
    rows: list[dict],
    api,
    http,
    usage,
    model: str,
    codebook: str,
    records: Path = RECORDS,
    cache: Path | None = PAGES,
    held: set[str] | None = None,
    workers: int = 4,
    done: list[dict] | None = None,
) -> list[dict]:
    """Look up, check and save each row. Held keys are refused here too, whatever the caller sent.
    `done` collects each result as its case ends (see `run_logged`)."""
    from ti.tools.web import llm

    system = system_prompt()
    more = {"prompt_sha256": prompt_version(system)}

    def one(row):
        reply = lookup(row, api, usage, model, system)
        made = dict(more)
        if getattr(usage, "trace_dir", None) is not None:
            made["trace"] = llm.trace_name(row["key"])
        return save(
            row, reply, model, codebook, http, records, cache, client_name=web.CLIENT, more=made
        )

    return runs.run_all(rows, one, records, held_keys() if held is None else held, workers, done)


def run_logged(
    command: str,
    p: dict,
    rows: list[dict],
    api,
    http,
    usage,
    model: str,
    codebook: str,
    date: str,
    traces: Path | None = None,
    approved: int | None = None,
    records: Path = RECORDS,
    log: Path = RUNS,
    **more,
) -> tuple[list[dict], dict]:
    """A paid run with its line in the run log, whatever happens: `run`, then one line appended to
    `log`. Before anything is sent the model must have a price and the number of cases must be under
    the ceiling or approved (ti.tools.web.runs.check_cases). A run that stops half way (an interrupt,
    a crash) still writes its line, marked `aborted`, with what it spent, and the error goes on."""
    from ti.tools.web import llm

    llm.price(model)
    runs.check_cases(len(rows), approved)
    done: list[dict] = []
    try:
        results = run(rows, api, http, usage, model, codebook, records, done=done, **more)
    except BaseException as e:
        results = done + runs.unfinished(rows, done)
        why = f"{type(e).__name__}: {e}".rstrip(": ")
        entry = manifest(command, model, codebook, p, results, usage.as_dict(), date, traces, why)
        llm.append_jsonl(log, entry)
        raise
    entry = manifest(command, model, codebook, p, results, usage.as_dict(), date, traces)
    llm.append_jsonl(log, entry)
    return results, entry


def manifest(
    command: str,
    model: str,
    codebook: str,
    p: dict,
    results: list[dict],
    usage: dict,
    date: str,
    traces: Path | None = None,
    aborted: str | None = None,
) -> dict:
    more = {"prompt_sha256": prompt_version(system_prompt())}
    if aborted:
        more["aborted"] = aborted
    if traces is not None:
        more["traces"] = traces.relative_to(ROOT).as_posix() if traces.is_relative_to(ROOT) else ""
    return runs.manifest(command, model, codebook, p, results, usage, date, ROOT, more)


def codebook_version() -> str:
    m = re.search(r"\*\*Version:\*\* (\d+\.\d+)", layout.doc("codebook.md", ROOT).read_text())
    return m.group(1) if m else "?"


def past_cost_per_case(runs_file: Path = RUNS) -> float | None:
    """Mean dollars per case over earlier `run` lines, for a dry run's estimate."""
    return runs.past_cost_per_case(runs_file)
