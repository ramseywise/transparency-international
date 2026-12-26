"""One pass per organisation (Ramsey, 2026-12-03). PROVISIONAL.

One helper (.claude/agents/org-lookup.md) looks an organisation up once and returns kind, sector,
fossil tier, renewables, one page and an exact quote. The look-up itself (the API call, the quote
check, the records, the held keys, the run log) is the general tool, ti.tools.web.one_pass. This
module is the command line and the one name the rest of the study imports (`one_pass as OP`). What is
this study's own sits in five modules beside it, one job each:

  keys.py      the key of a look-up and the organisation behind it; the held keys
  queue.py     which organisations to look up: business, fossil result still unknown, largest
               delegate count first, down to MIN_DELEGATES (the rest is too small to matter)
  schema.py    clean (the reply with only the fields and values the codebook allows) and Lookup,
               a record read as five things: how it ran, what the check found, what was proposed,
               what a person decided, whether it may be published
  records.py   save (one JSON record per organisation, with model, date and codebook version),
               columns (the checked results beside the organisation table, blank except where
               the quote is on its page), resting_on (the records that rest on one page),
               behind (the records behind one label of the final list)
  workflow.py  plan, run and the run line

A result whose quote is not on the page is kept in the record and never used. Nor is one held for a
person's review (data/processed/one-pass/held_for_review.json: key -> "all" or "fossil").

Run from the workspace root:
  uv run python -I -m ti.studies.unfccc_delegates.lookups.one_pass queue [min_delegates]    (stopped, see NO_QUEUE_TABLE)
  uv run python -I -m ti.studies.unfccc_delegates.lookups.one_pass save <key> <reply.json> <model>
  uv run python -I -m ti.studies.unfccc_delegates.lookups.one_pass never-searched           (stopped, same reason)
  uv run python -I -m ti.studies.unfccc_delegates.lookups.one_pass run <keys.json> [--limit N] [--dry-run] [--approved-cases N]
  uv run python -I -m ti.studies.unfccc_delegates.lookups.one_pass source <url>              (which records rest on a page)
  uv run python -I -m ti.studies.unfccc_delegates.lookups.one_pass finding <column> <value>  (which records are behind a label, e.g. fossil_tier "tier 1")
`run` looks each key up through the Anthropic API (the org-lookup prompt and model, server web search
and fetch, at most three of each), checks the quote and saves the record, four at a time. It skips
keys that already have a record and every key in held_keys.json, so it resumes where it stopped.
<keys.json> is a list of keys (blocks/blockN.json) or of entries with a "key" (inputs.json).
Each run appends one line to data/processed/lookup_runs.jsonl: command, git commit, codebook
version, model, counts and estimated cost. --dry-run calls nothing and prints what would run.
A run of more than 20 cases is refused unless --approved-cases N says the researcher approved N
cases or more. A run that is stopped half way still writes its line, marked "aborted".
The last lists bodies of unknown kind that no search has covered, in never_searched_inputs.json;
a kind found for one is counted by ti.studies.unfccc_delegates.rules.outside_kinds.
Writes data/processed/one-pass/inputs.json (organisation names only, no people) and
data/processed/one-pass/records/<key>.json.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

from ti.studies.unfccc_delegates import tables  # noqa: F401  (OP.tables is patched in tests)
from ti.studies.unfccc_delegates.lookups.keys import DIR, HELD, ROOT, find, held_keys, key, pairs  # noqa: F401
from ti.studies.unfccc_delegates.lookups.queue import (  # noqa: F401
    BUSINESS,
    MIN_DELEGATES,
    NO_QUEUE_TABLE,
    SKIP_SECTORS,
    never_searched,
    queue,
    todo,
)
from ti.studies.unfccc_delegates.lookups.records import (  # noqa: F401
    PAGES,
    RECORDS,
    behind,
    check,
    columns,
    held_for_review,
    holds,
    load,
    resting_on,
    reviewed,
    save,
    typed,
)
from ti.studies.unfccc_delegates.lookups.schema import COLS, FOSSIL, RENEWABLE, Lookup, clean  # noqa: F401
from ti.studies.unfccc_delegates.lookups.workflow import (  # noqa: F401
    AGENT,
    RUNS,
    TRACES,
    case_prompt,
    codebook_version,
    lookup,
    manifest,
    past_cost_per_case,
    plan,
    run,
    run_logged,
    system_prompt,
)
from ti.tools.web import runs
from ti.tools.web.llm import parse
from ti.tools.web.one_pass import API_TOOLS, NOT_ON_PAGE, NOT_OPENED, ON_PAGE, NoAnswer  # noqa: F401


def main(argv: list[str]) -> None:
    if argv[:1] in (["queue"], ["never-searched"]):
        raise SystemExit(NO_QUEUE_TABLE.format(argv[0]))
    if argv[:1] not in (["save"], ["run"], ["source"], ["finding"]) or len(argv) < 2:
        raise SystemExit(__doc__)
    if argv[0] == "finding":  # organisation level only: counts and keys
        if len(argv) != 3:
            raise SystemExit(__doc__)
        got = behind(argv[1], argv[2], records=RECORDS)
        print(
            f"{argv[1]} = {argv[2]}: {got['delegates']} delegate(s), {got['organisations']} "
            f"organisation(s); {len(got['keys'])} with a used look-up record, "
            f"{got['without_record']} without (a rule, a list or no look-up)"
            + (": " + " ".join(got["keys"]) if got["keys"] else "")
        )
        return
    if argv[0] == "source":  # organisation level only: keys and a count, no names of people
        keys = resting_on(argv[1], RECORDS)
        print(
            f"{len(keys)} used record(s) rest on {argv[1]}"
            + (": " + " ".join(keys) if keys else "")
        )
        return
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
    p = plan(json.loads(path.read_text()), orgs, RECORDS)
    rows = p["todo"][:limit]
    per = past_cost_per_case()
    est = (
        f"about ${per * len(rows):.2f} at ${per:.3f} a case"
        if per
        else "no estimate yet (no earlier run logged): try --limit 20 first"
    )
    print(
        f"{len(rows)} to look up ({len(p['todo'])} not yet saved); {len(p['held'])} held, "
        f"{len(p['saved'])} already saved, {len(p['missing'])} not in the table; {est}"
    )
    if p["missing"]:
        print("not in the table:", " ".join(p["missing"][:20]))
    approved = runs.approved_cases(argv)
    if dry or not rows:
        if len(rows) > runs.MAX_CASES and (approved is None or len(rows) > approved):
            print(
                f"over the ceiling of {runs.MAX_CASES} cases: the run itself needs "
                f"{runs.APPROVED_FLAG} N once the researcher has approved its size"
            )
        return
    runs.check_cases(len(rows), approved)
    from ti.tools.web import llm, pages

    model, version = llm.agent_model("org-lookup"), codebook_version()
    llm.price(model)
    usage = llm.Usage(trace_dir=TRACES)
    with pages.client() as http:
        results, entry = run_logged(
            " ".join(["one_pass"] + argv),
            p,
            rows,
            llm.make_client(),
            http,
            usage,
            model,
            version,
            pages.today(),
            TRACES,
            approved,
            RECORDS,
            RUNS,
        )
    for r in results:
        print(
            r["key"],
            runs.outcome(r),
            r.get("error") or f"{r['fossil']} {r['renewable']} {r['check']}",
        )
    print(
        f"saved {entry['saved']}, errors {entry['errors']}, quote on page "
        f"{entry['quote_on_page']}; ${entry['estimated_dollars']:.2f} "
        f"(${entry['dollars_per_case']} a case)"
    )


if __name__ == "__main__":
    main(sys.argv[1:])
