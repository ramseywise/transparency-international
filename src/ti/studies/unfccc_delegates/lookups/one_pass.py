"""One pass per organisation (Ramsey, 2026-12-03). PROVISIONAL.

One helper (.claude/agents/org-lookup.md) looks an organisation up once and returns kind, sector,
fossil tier, renewables, one page and an exact quote. The look-up itself (the API call, the quote
check, the records, the held keys, the run log) is the general tool, ti.tools.web.one_pass. This
module is what is this study's own: the prompt file, the fields a reply may hold, and

  queue     which organisations to look up: business, fossil result still unknown, largest
            delegate count first, down to MIN_DELEGATES (the rest is too small to matter)
  clean     the reply with only the fields and values the codebook allows
  save      one JSON record per organisation, with model, date and codebook version
  columns   the checked results beside the organisation table (COLS), blank except
            where the quote is on its page

A result whose quote is not on the page is kept in the record and never used. Nor is one held for a
person's review (data/processed/one-pass/held_for_review.json: key -> "all" or "fossil").

Run from the workspace root:
  uv run python -I -m ti.studies.unfccc_delegates.lookups.one_pass queue [min_delegates]    (stopped, see NO_QUEUE_TABLE)
  uv run python -I -m ti.studies.unfccc_delegates.lookups.one_pass save <key> <reply.json> <model>
  uv run python -I -m ti.studies.unfccc_delegates.lookups.one_pass never-searched           (stopped, same reason)
  uv run python -I -m ti.studies.unfccc_delegates.lookups.one_pass run <keys.json> [--limit N] [--dry-run]
`run` looks each key up through the Anthropic API (the org-lookup prompt and model, server web search
and fetch, at most three of each), checks the quote and saves the record, four at a time. It skips
keys that already have a record and every key in held_keys.json, so it resumes where it stopped.
<keys.json> is a list of keys (blocks/blockN.json) or of entries with a "key" (inputs.json).
Each run appends one line to data/processed/lookup_runs.jsonl: command, git commit, codebook
version, model, counts and estimated cost. --dry-run calls nothing and prints what would run.
The last lists bodies of unknown kind that no search has covered, in never_searched_inputs.json;
a kind found for one is counted by ti.studies.unfccc_delegates.rules.outside_kinds.
Writes data/processed/one-pass/inputs.json (organisation names only, no people) and
data/processed/one-pass/records/<key>.json.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

import pandas as pd

from ti import layout
from ti.studies.unfccc_delegates import tables
from ti.studies.unfccc_delegates.rules import name_rules as N
from ti.tools.web import one_pass as tool
from ti.tools.web import page_cache
from ti.tools.web.llm import parse
from ti.tools.web.one_pass import API_TOOLS, NOT_ON_PAGE, NOT_OPENED, ON_PAGE, NoAnswer  # noqa: F401

ROOT = layout.STUDY
DIR = ROOT / "data" / "processed" / "one-pass"
RECORDS = tables.ONE_PASS_RECORDS
PAGES = page_cache.PAGES      # the study-wide cache; one-pass/pages was merged into it
HELD = DIR / "held_keys.json"
RUNS = ROOT / "data" / "processed" / "lookup_runs.jsonl"
AGENT = ROOT / ".claude" / "agents" / "org-lookup.md"
# `queue` and `never-searched` were written against outputs/final/organisations_PROVISIONAL.csv: one row per
# organisation within a delegation, with kind_final, fossil_final, sector_final, case and next_step. The step
# that wrote it was removed and no current table has those columns, so the two commands stop with this
# message instead of guessing a mapping: which organisations are queued is a sample definition (rule 9).
NO_QUEUE_TABLE = (
    "The '{0}' command cannot run: it reads the organisation-within-delegation table of the earlier "
    "pipeline (outputs/final/organisations_PROVISIONAL.csv: kind_final, fossil_final, case, next_step), "
    "which is no longer written. The saved queues in data/processed/one-pass/ (inputs.json, "
    "never_searched_inputs.json) still work with 'run'. To build a new queue, its rule has to be restated "
    "on data/processed/delegates_working.csv and logged in decisions.md first.")
BUSINESS = "business_and_commercial"
MIN_DELEGATES = 2
# A search cannot change these: banks are set from the bank table, with no paid search
# (decisions 2026-11-30); consultancies are "not assessed by rule" (2026-12-02).
SKIP_SECTORS = ("64-66", "70.2")
FOSSIL = ("tier_1", "tier_2", "tier_3", "none_found", "unknown")
RENEWABLE = ("yes", "no", "unknown")
COLS = ("org_onepass_kind", "org_onepass_sector", "org_onepass_fossil", "org_onepass_renewable",
        "org_onepass_url", "org_onepass_quote", "org_onepass_check")


def key(delegation: str, organisation: str) -> str:
    return hashlib.sha1(f"{delegation}|{N.norm(organisation)}".encode()).hexdigest()[:12]


def queue(orgs: pd.DataFrame, min_delegates: int = MIN_DELEGATES) -> pd.DataFrame:
    """Business organisations whose fossil result is unknown, largest first."""
    n = pd.to_numeric(orgs["delegates"], errors="coerce").fillna(0).astype(int)
    skip = orgs["sector_final"].isin(SKIP_SECTORS) if "sector_final" in orgs \
        else pd.Series(False, index=orgs.index)
    # business by name only, after a search that did not identify the body (ti.studies.unfccc_delegates.rules.not_a_body)
    named = orgs["kind_inferred"].fillna("") != "" if "kind_inferred" in orgs \
        else pd.Series(False, index=orgs.index)
    q = orgs[(orgs["kind_final"] == BUSINESS) & (orgs["fossil_final"] == "unknown")
             & (n >= min_delegates) & ~skip & ~named].assign(delegates=n)
    q = q.sort_values(["delegates", "delegation", "organisation"], ascending=[False, True, True])
    q = q.assign(key=[key(d, o) for d, o in zip(q["delegation"], q["organisation"], strict=False)])
    return q[["key", "delegation", "organisation", "delegates"]].drop_duplicates("key")


def never_searched(orgs: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(queue, left out): named bodies of unknown kind that no search has covered, largest first,
    down to one delegate. Left out: placeholders and country names, which suit a person search."""
    o = orgs.fillna("")
    q = o[(o["kind_final"] == "unknown") & (o["case"] == "")
          & (o["next_step"] == "organisation search: kind")]
    q = q.assign(delegates=pd.to_numeric(q["delegates"], errors="coerce").fillna(0).astype(int),
                 key=[key(d, n) for d, n in zip(q["delegation"], q["organisation"], strict=False)])
    q = q.sort_values(["delegates", "delegation", "organisation"], ascending=[False, True, True])
    q = q.drop_duplicates("key")[["key", "delegation", "organisation", "delegates"]]
    countries = {N.norm(d) for d in o["delegation"]}
    place = pd.Series([bool(N.is_placeholder(n) or N.is_place(n, d) or N.norm(n) in countries)
                       for d, n in zip(q["delegation"], q["organisation"], strict=False)],
                      index=q.index, dtype=bool)
    return q[~place], q[place]


def pairs(working: Path | None = None) -> pd.DataFrame:
    """Each delegation and organisation as written in the final list (columns delegation, organisation):
    what `run` and `save` need to turn a key back into a search. No labels, no people."""
    w = tables.read(working or tables.WORKING, blanks=True, usecols=["Nominated by", "Home organization"])
    w = w.rename(columns={"Nominated by": "delegation", "Home organization": "organisation"})
    return w[w["organisation"] != ""].drop_duplicates().reset_index(drop=True)


def find(orgs: pd.DataFrame, k: str) -> dict:
    """The organisation behind a key, from the whole table, so a rebuild never loses it."""
    for d, o in zip(orgs["delegation"], orgs["organisation"], strict=False):
        if key(d, o) == k:
            return {"key": k, "delegation": d, "organisation": o}
    raise SystemExit(f"no organisation with key {k}")


def todo(q: pd.DataFrame, records: Path = RECORDS) -> pd.DataFrame:
    return q[[not (records / f"{k}.json").exists() for k in q["key"]]]


def clean(reply: dict) -> dict:
    """The helper's reply with only the known fields and values; anything else is unknown."""
    g = lambda k: str(reply.get(k) or "").strip()
    fossil = g("fossil") if g("fossil") in FOSSIL else "unknown"
    renewable = g("renewable") if g("renewable") in RENEWABLE else "unknown"
    if g("identified") != "yes" or not g("quote") or not g("url"):   # no quote, no claim
        fossil, renewable = "unknown", "unknown"
    return {"identified": "yes" if g("identified") == "yes" else "no", "kind": g("kind"),
            "sector": g("sector"), "fossil": fossil, "renewable": renewable, "url": g("url"),
            "quote": g("quote"), "note": g("note")}


def check(rec: dict, client, cache: Path | None = PAGES) -> str:
    """Re-open the page and test that the quote is on it."""
    return tool.check(rec["url"], rec["quote"], client, cache)


def save(row: dict, reply: dict, model: str, codebook: str, client, records: Path = RECORDS,
         cache: Path | None = PAGES, date: str | None = None,
         client_name: str = "Claude Code") -> dict:
    from ti.tools.web import pages
    rec = clean(reply)
    out = {"key": row["key"], "delegation": row["delegation"],
           "organisation": row["organisation"], **rec, "check": check(rec, client, cache),
           "model": model, "client": client_name, "codebook_version": codebook,
           "date": date or pages.today(), "expert_checked": "no"}
    return tool.write(records, row["key"], out)


def load(records: Path = RECORDS) -> dict:
    return tool.load(records)


def held_for_review(done: dict, held: dict) -> dict:
    """Records a person has still to review: "all" drops the record, "fossil" only its fossil result."""
    return {k: {**r, "fossil": "unknown"} if held.get(k) == "fossil" else r
            for k, r in done.items() if held.get(k) != "all"}


def columns(orgs: pd.DataFrame, records: Path = RECORDS) -> pd.DataFrame:
    """COLS on the organisation table: blank except where a record's quote is on its page."""
    orgs = orgs.assign(**{c: "" for c in COLS})
    done = {k: r for k, r in load(records).items() if r.get("check") == ON_PAGE}
    held = records.parent / "held_for_review.json"
    done = held_for_review(done, json.loads(held.read_text()) if held.exists() else {})
    if not done:
        return orgs
    for i, d, o in zip(orgs.index, orgs["delegation"], orgs["organisation"], strict=False):
        r = done.get(key(d, o))
        if r:
            orgs.loc[i, list(COLS)] = [r["kind"], r["sector"], r["fossil"], r["renewable"],
                                       r["url"], r["quote"], r["check"]]
    return orgs


def held_keys(path: Path = HELD) -> set[str]:
    """Keys never sent to a web search until released (held_keys.json)."""
    return tool.held_keys(path)


def system_prompt(agent: Path = AGENT) -> str:
    """The org-lookup agent file without its front matter: one prompt for both routes."""
    return tool.system_prompt(agent)


def case_prompt(row: dict) -> str:
    return (f"case: {row['key']}\norganisation: {row['organisation']}\n"
            f"delegation: {row['delegation']}")


def lookup(row: dict, api, usage, model: str, system: str) -> dict:
    """One look-up through the API; NoAnswer on a refusal or a reply without JSON (rule 4)."""
    return tool.ask(case_prompt(row), api, usage, model, system)


def plan(entries: list, orgs: pd.DataFrame, records: Path = RECORDS,
         held: set[str] | None = None) -> dict:
    """Sort the keys of a run: to do, held, already saved, not in the organisation table."""
    held = held_keys() if held is None else held
    index = {key(d, o): {"delegation": d, "organisation": o}
             for d, o in zip(orgs["delegation"], orgs["organisation"], strict=False)}
    # An entry that carries its own delegation and organisation (earlier COPs: not in the COP31 table) is used
    # when its key is the key of that pair (decisions.md 2026-12-22, section 5.12 searches).
    for e in entries:
        if isinstance(e, dict) and e.get("organisation") and key(e.get("delegation", ""), e["organisation"]) == e.get("key"):
            index.setdefault(e["key"], {"delegation": e.get("delegation", ""), "organisation": e["organisation"]})
    keys = list(dict.fromkeys(e["key"] if isinstance(e, dict) else e for e in entries))
    out = {"todo": [], "held": [], "saved": [], "missing": []}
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


def run(rows: list[dict], api, http, usage, model: str, codebook: str, records: Path = RECORDS,
        cache: Path | None = PAGES, held: set[str] | None = None, workers: int = 4) -> list[dict]:
    """Look up, check and save each row. Held keys are refused here too, whatever the caller sent."""
    system = system_prompt()

    def one(row):
        reply = lookup(row, api, usage, model, system)
        return save(row, reply, model, codebook, http, records, cache, client_name=tool.CLIENT)

    return tool.run_all(rows, one, records, held_keys() if held is None else held, workers)


def manifest(command: str, model: str, codebook: str, p: dict, results: list[dict],
             usage: dict, date: str) -> dict:
    return tool.manifest(command, model, codebook, p, results, usage, date, ROOT)


def codebook_version() -> str:
    m = re.search(r"\*\*Version:\*\* (\d+\.\d+)", layout.doc("codebook.md", ROOT).read_text())
    return m.group(1) if m else "?"


def past_cost_per_case(runs: Path = RUNS) -> float | None:
    """Mean dollars per case over earlier `run` lines, for a dry run's estimate."""
    return tool.past_cost_per_case(runs)


def main(argv: list[str]) -> None:
    if argv[:1] in (["queue"], ["never-searched"]):
        raise SystemExit(NO_QUEUE_TABLE.format(argv[0]))
    if argv[:1] not in (["save"], ["run"]) or len(argv) < 2:
        raise SystemExit(__doc__)
    orgs = pairs()
    if argv[0] == "save":
        from ti.tools.web import pages
        k, path, model = argv[1:4]
        row = find(orgs, k)
        version = codebook_version()
        with pages.client() as client:
            out = save(row, parse(Path(path).read_text()), model, version, client)
        print(k, out["fossil"], out["renewable"], out["check"])
    else:
        run_command(orgs, argv)


def run_command(orgs: pd.DataFrame, argv: list[str]) -> None:
    path, dry = Path(argv[1]), "--dry-run" in argv
    if not path.is_absolute() and not path.exists():
        path = DIR / path
    limit = int(argv[argv.index("--limit") + 1]) if "--limit" in argv else None
    p = plan(json.loads(path.read_text()), orgs)
    rows = p["todo"][:limit]
    per = past_cost_per_case()
    est = f"about ${per * len(rows):.2f} at ${per:.3f} a case" if per else \
        "no estimate yet (no earlier run logged): try --limit 20 first"
    print(f"{len(rows)} to look up ({len(p['todo'])} not yet saved); {len(p['held'])} held, "
          f"{len(p['saved'])} already saved, {len(p['missing'])} not in the table; {est}")
    if p["missing"]:
        print("not in the table:", " ".join(p["missing"][:20]))
    if dry or not rows:
        return
    from ti.tools.web import llm, pages
    model, version = llm.agent_model("org-lookup"), codebook_version()
    usage = llm.Usage()
    with pages.client() as http:
        results = run(rows, llm.make_client(), http, usage, model, version)
    for r in results:
        print(r["key"], r.get("error") or f"{r['fossil']} {r['renewable']} {r['check']}")
    entry = manifest(" ".join(["one_pass"] + argv), model, version, p, results,
                     usage.as_dict(), pages.today())
    from ti.tools.web.llm import append_jsonl
    append_jsonl(RUNS, entry)
    print(f"saved {entry['saved']}, errors {entry['errors']}, quote on page "
          f"{entry['quote_on_page']}; ${entry['estimated_dollars']:.2f} "
          f"(${entry['dollars_per_case']} a case)")


if __name__ == "__main__":
    main(sys.argv[1:])
