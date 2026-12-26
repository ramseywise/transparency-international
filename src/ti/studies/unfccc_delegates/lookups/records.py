"""The look-up records of this study: save one, load them, and put the checked ones beside the
organisation table.

A result whose quote is not on the page is kept in the record and never used. Nor is one held for a
person's review (data/processed/one-pass/held_for_review.json: key -> "all" or "fossil").

Which loader to use:
  reviewed()  any code that reads a record's RESULT (kind, sector, fossil, renewable) into a table, a
              count or a published file. A held record is dropped, a held fossil result reads "unknown".
              `tests/studies/unfccc_delegates/lookups/test_holds.py` fails if a module reads results
              through `load` or straight from the folder.
  load()      only to ask which keys have a record, or to work on the records themselves.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from ti.studies.unfccc_delegates import tables
from ti.studies.unfccc_delegates.lookups.keys import key
from ti.studies.unfccc_delegates.lookups.schema import COLS, RECORD, Lookup, clean
from ti.tools import schemas
from ti.tools.web import lookup as web
from ti.tools.web import page_cache
from ti.tools.web import records as store
from ti.tools.web.pages import ON_PAGE

RECORDS = tables.ONE_PASS_RECORDS
PAGES = page_cache.PAGES  # the study-wide cache; one-pass/pages was merged into it


def check(rec: dict, client, cache: Path | None = PAGES) -> str:
    """Re-open the page and test that the quote is on it."""
    return web.check(rec["url"], rec["quote"], client, cache)


def save(
    row: dict,
    reply: dict,
    model: str,
    codebook: str,
    client,
    records: Path = RECORDS,
    cache: Path | None = PAGES,
    date: str | None = None,
    client_name: str = "Claude Code",
    more: dict | None = None,
) -> dict:
    """Check the quote, and write the record if it matches the record schema (schema.RECORD); one that
    does not is refused and nothing is written. `more` adds how an API call was made (trace,
    prompt_sha256). A page that reads as an instruction to a model is noted in `page_flags`: the
    record is kept as it is, and whether such records are held is a person's decision."""
    from ti.tools.web import pages

    rec = clean(reply)
    checked = check(rec, client, cache)  # first: it saves the page that page_flags then reads
    flags = web.page_flags(rec["url"], rec["quote"], client, cache)
    span = web.quote_span(rec["url"], rec["quote"], client, cache) if checked == ON_PAGE else None
    out = {
        "key": row["key"],
        "delegation": row["delegation"],
        "organisation": row["organisation"],
        **rec,
        "check": checked,
        "model": model,
        "client": client_name,
        "codebook_version": codebook,
        "date": date or pages.today(),
        "expert_checked": "no",
        **(more or {}),
        **({"page_flags": flags} if flags else {}),
        **({"quote_span": span} if span else {}),
    }
    schemas.require(out, RECORD, f"look-up record {row['key']}")
    return store.write(records, row["key"], out)


def load(records: Path = RECORDS) -> dict:
    return store.load(records)


def holds(records: Path = RECORDS) -> dict:
    """key -> "all" or "fossil": what a person has still to review (held_for_review.json)."""
    held = records.parent / "held_for_review.json"
    return json.loads(held.read_text()) if held.exists() else {}


def typed(records: Path = RECORDS) -> dict[str, Lookup]:
    """Every record as a `Lookup`, with the hold a person has put on it."""
    held = holds(records)
    return {k: Lookup.read(r, held.get(k, "")) for k, r in load(records).items()}


def resting_on(url: str, records: Path = RECORDS) -> list[str]:
    """The keys of the records whose used result rests on this page: what to look at again if the
    page is withdrawn or its quote is found wrong. Records that are not used are not listed."""
    return sorted(k for k, r in typed(records).items() if r.proposed.url == url and r.used())


def behind(column: str, value: str, working: Path | None = None, records: Path = RECORDS) -> dict:
    """From a finding back to its records: the organisations the final list labels `value` in
    `column` (for example fossil_tier, "tier 1"), and the look-up records in use for them.

    Organisation level only: counts and keys, no names. A label can also rest on a rule or a
    published list and need no look-up, so `without_record` is not a fault; the row's basis and
    source columns say which. Only the main record folder is read, not the second-opinion ones.
    """
    w = tables.read(
        working or tables.WORKING,
        blanks=True,
        usecols=["Nominated by", "Home organization", column],
    )
    rows = w[(w[column] == value) & (w["Home organization"] != "")]
    ks = {key(d, o) for d, o in zip(rows["Nominated by"], rows["Home organization"], strict=True)}
    used = {k for k, r in typed(records).items() if k in ks and r.used()}
    return {
        "delegates": len(rows),
        "organisations": len(ks),
        "keys": sorted(used),
        "without_record": len(ks - used),
    }


def held_for_review(done: dict, held: dict) -> dict:
    """Records a person has still to review: "all" drops the record, "fossil" only its fossil result.
    A hold this code does not know drops the record: an unreadable hold is not a release."""
    return {
        k: {**r, "fossil": "unknown"} if held.get(k) == "fossil" else r
        for k, r in done.items()
        if held.get(k, "fossil") == "fossil"
    }


def reviewed(records: Path = RECORDS, held: dict | None = None) -> dict:
    """The records of one folder as any result-reading code may see them: without what a person has
    still to review. `held` defaults to the hold file beside the folder; a folder kept elsewhere (the
    second look-ups, the earlier-year records) is read with the main file by passing `holds()`."""
    return held_for_review(load(records), holds(records) if held is None else held)


def columns(orgs: pd.DataFrame, records: Path = RECORDS) -> pd.DataFrame:
    """COLS on the organisation table: blank except where a record's quote is on its page."""
    orgs = orgs.assign(**{c: "" for c in COLS})
    done = {k: r for k, r in reviewed(records).items() if r.get("check") == ON_PAGE}
    if not done:
        return orgs
    for i, d, o in zip(orgs.index, orgs["delegation"], orgs["organisation"], strict=False):
        r = done.get(key(d, o))
        if r:
            orgs.loc[i, list(COLS)] = [
                r["kind"],
                r["sector"],
                r["fossil"],
                r["renewable"],
                r["url"],
                r["quote"],
                r["check"],
            ]
    return orgs
