"""One pass per organisation (Ramsey, 2026-12-03). PROVISIONAL.

One helper (.claude/agents/org-lookup.md) looks an organisation up once and returns kind, sector,
fossil tier, renewables, one page and an exact quote. This module does everything else in code:

  queue     which organisations to look up: business, fossil result still unknown, largest
            delegate count first, down to MIN_DELEGATES (the rest is too small to matter)
  check     re-opens the page and tests that the quote is on it (web.pages.quote_on_page)
  save      one JSON record per organisation, with model, date and codebook version
  columns   the checked results beside the organisation table (COLS); analysis.final_dataset
            fills fossil_final and renewable_final from them only where ours is unknown

A result whose quote is not on the page is kept in the record and never used.

Run from unfccc/:
  PYTHONPATH=src:../src uv run python -I -m analysis.one_pass queue [min_delegates]
  PYTHONPATH=src:../src uv run python -I -m analysis.one_pass save <key> <reply.json> <model>
  PYTHONPATH=src:../src uv run python -I -m analysis.one_pass never-searched
The last lists bodies of unknown kind that no search has covered, in never_searched_inputs.json;
a kind found for one is counted by analysis.outside_kinds.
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

from analysis import name_rules as N
from analysis.wave_save import parse

ROOT = Path(__file__).resolve().parents[2]
DIR = ROOT / "data" / "processed" / "one-pass"
RECORDS = DIR / "records"
PAGES = DIR / "pages"
ORGS = ROOT / "outputs" / "final" / "organisations_PROVISIONAL.csv"
BUSINESS = "business_and_commercial"
MIN_DELEGATES = 2
# A search cannot change these: banks are set from the bank table, with no paid search
# (decisions 2026-11-30); consultancies are "not assessed by rule" (2026-12-02).
SKIP_SECTORS = ("64-66", "70.2")
FOSSIL = ("tier_1", "tier_2", "tier_3", "none_found", "unknown")
RENEWABLE = ("yes", "no", "unknown")
ON_PAGE, NOT_ON_PAGE, NOT_OPENED = "quote on page", "quote not on page", "could not open"
COLS = ("org_onepass_kind", "org_onepass_sector", "org_onepass_fossil", "org_onepass_renewable",
        "org_onepass_url", "org_onepass_quote", "org_onepass_check")


def key(delegation: str, organisation: str) -> str:
    return hashlib.sha1(f"{delegation}|{N.norm(organisation)}".encode()).hexdigest()[:12]


def queue(orgs: pd.DataFrame, min_delegates: int = MIN_DELEGATES) -> pd.DataFrame:
    """Business organisations whose fossil result is unknown, largest first."""
    n = pd.to_numeric(orgs["delegates"], errors="coerce").fillna(0).astype(int)
    skip = orgs["sector_final"].isin(SKIP_SECTORS) if "sector_final" in orgs \
        else pd.Series(False, index=orgs.index)
    # business by name only, after a search that did not identify the body (analysis.not_a_body)
    named = orgs["kind_inferred"].fillna("") != "" if "kind_inferred" in orgs \
        else pd.Series(False, index=orgs.index)
    q = orgs[(orgs["kind_final"] == BUSINESS) & (orgs["fossil_final"] == "unknown")
             & (n >= min_delegates) & ~skip & ~named].assign(delegates=n)
    q = q.sort_values(["delegates", "delegation", "organisation"], ascending=[False, True, True])
    q = q.assign(key=[key(d, o) for d, o in zip(q["delegation"], q["organisation"])])
    return q[["key", "delegation", "organisation", "delegates"]].drop_duplicates("key")


def never_searched(orgs: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(queue, left out): named bodies of unknown kind that no search has covered, largest first,
    down to one delegate. Left out: placeholders and country names, which suit a person search."""
    o = orgs.fillna("")
    q = o[(o["kind_final"] == "unknown") & (o["case"] == "")
          & (o["next_step"] == "organisation search: kind")]
    q = q.assign(delegates=pd.to_numeric(q["delegates"], errors="coerce").fillna(0).astype(int),
                 key=[key(d, n) for d, n in zip(q["delegation"], q["organisation"])])
    q = q.sort_values(["delegates", "delegation", "organisation"], ascending=[False, True, True])
    q = q.drop_duplicates("key")[["key", "delegation", "organisation", "delegates"]]
    countries = {N.norm(d) for d in o["delegation"]}
    place = pd.Series([bool(N.is_placeholder(n) or N.is_place(n, d) or N.norm(n) in countries)
                       for d, n in zip(q["delegation"], q["organisation"])],
                      index=q.index, dtype=bool)
    return q[~place], q[place]


def find(orgs: pd.DataFrame, k: str) -> dict:
    """The organisation behind a key, from the whole table, so a rebuild never loses it."""
    for d, o in zip(orgs["delegation"], orgs["organisation"]):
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
    from web import pages
    if not rec["url"] or not rec["quote"]:
        return ""
    page = pages.fetch(rec["url"], client, cache)
    if not page.get("ok"):
        return NOT_OPENED
    return ON_PAGE if pages.quote_on_page(rec["quote"], page.get("text") or "") else NOT_ON_PAGE


def save(row: dict, reply: dict, model: str, codebook: str, client, records: Path = RECORDS,
         cache: Path | None = PAGES, date: str | None = None) -> dict:
    from web import pages
    rec = clean(reply)
    out = {"key": row["key"], "delegation": row["delegation"],
           "organisation": row["organisation"], **rec, "check": check(rec, client, cache),
           "model": model, "client": "Claude Code", "codebook_version": codebook,
           "date": date or pages.today(), "expert_checked": "no"}
    records.mkdir(parents=True, exist_ok=True)
    (records / f"{row['key']}.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    return out


def load(records: Path = RECORDS) -> dict:
    return {p.stem: json.loads(p.read_text()) for p in sorted(records.glob("*.json"))} \
        if records.exists() else {}


def columns(orgs: pd.DataFrame, records: Path = RECORDS) -> pd.DataFrame:
    """COLS on the organisation table: blank except where a record's quote is on its page."""
    orgs = orgs.assign(**{c: "" for c in COLS})
    done = {k: r for k, r in load(records).items() if r.get("check") == ON_PAGE}
    if not done:
        return orgs
    for i, d, o in zip(orgs.index, orgs["delegation"], orgs["organisation"]):
        r = done.get(key(d, o))
        if r:
            orgs.loc[i, list(COLS)] = [r["kind"], r["sector"], r["fossil"], r["renewable"],
                                       r["url"], r["quote"], r["check"]]
    return orgs


def main(argv: list[str]) -> None:
    orgs = pd.read_csv(ORGS, dtype=str).fillna("")
    if argv[:1] == ["queue"]:
        q = queue(orgs, int(argv[1]) if len(argv) > 1 else MIN_DELEGATES)
        left = todo(q)
        DIR.mkdir(parents=True, exist_ok=True)
        (DIR / "inputs.json").write_text(json.dumps(left.to_dict("records"), indent=1,
                                                    ensure_ascii=False))
        print(len(q), "organisations in the queue,", int(q["delegates"].sum()), "delegates;",
              len(left), "still to look up")
    elif argv[:1] == ["never-searched"]:
        q, out = never_searched(orgs)
        left = todo(q)
        DIR.mkdir(parents=True, exist_ok=True)
        (DIR / "never_searched_inputs.json").write_text(
            json.dumps(left.to_dict("records"), indent=1, ensure_ascii=False))
        print(len(left), "organisations still to look up,", int(left["delegates"].sum()),
              "delegates;", len(out), "left out as a place or placeholder")
    elif argv[:1] == ["save"]:
        import httpx
        from web import pages
        k, path, model = argv[1:4]
        row = find(orgs, k)
        m = re.search(r"\*\*Version:\*\* (\d+\.\d+)", (ROOT / "docs" / "codebook.md").read_text())
        version = m.group(1) if m else "?"
        with httpx.Client(headers={"User-Agent": pages.USER_AGENT}, timeout=30,
                          follow_redirects=True) as client:
            out = save(row, parse(Path(path).read_text()), model, version, client)
        print(k, out["fossil"], out["renewable"], out["check"])
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
