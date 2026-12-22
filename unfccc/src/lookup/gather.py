"""Gather the evidence for one organisation by code: registers, web search, pages.

The hybrid pipeline (decision of 2026-11-29) splits the evidence-finder's work in two. Code does
the searching and the opening of pages, and keeps every page with its address and date; a reader
with no web access then writes the evidence record from what was kept. So every quote can be
found again in a page we hold, and the searches cost search credits, not model tokens.

For one organisation this:
  1. asks the open registers (Wikidata, GLEIF) by name, and keeps each hit as a page;
  2. sends one identity query, four fossil queries (the four the evidence record needs,
     wave_save.MIN_FOSSIL_QUERIES, in the evidence-finder's terms) and one document query
     ("annual report"), to the search service;
  3. opens the official website a register gives, and the top results of each query;
  4. writes `<folder>/gathered/<case>.md`, the text the reader is shown: each page's address,
     date and the parts that matter (pages.excerpt), wrapped so no line is too long to read;
     and `<folder>/gathered/<case>.json`, what was searched, opened and spent.
Pages go to the study-wide cache `data/processed/pages/` (or `<folder>/pages/` for an older wave
that has one), the cache evidence_gate uses, under the same key as pages.fetch.
"""

from __future__ import annotations

import json
import textwrap
from pathlib import Path
from typing import Callable

import httpx

from web import pages, search

from . import page_cache, registries

IDENTITY_RESULTS = 3      # pages opened from the identity query
FOSSIL_RESULTS = 2        # pages opened from each fossil query
DOCUMENT_RESULTS = 2      # pages opened from the document query
MAX_PAGES = 12
EXCERPT_HEAD, EXCERPT_LIMIT = 400, 1200
DOCUMENT_LIMIT = 2500     # annual reports are long, and state activities far from the name
WRAP = 400
# One term per search, never joined with OR (the wave prompts' rule): each search counts once.
# English only: the searches in the country's language are left to the evidence-finder step.
FOSSIL_TERMS = ("oil", "gas", "coal", "fossil fuel")
# After the pilot (decisions.md, 2026-11-29): the code search missed the documents that settled
# the fossil question in the agent run (annual reports, founding acts, mandates). One more search,
# for the annual report, which public bodies publish too; it costs one credit more per case.
DOCUMENT_TERMS = ("annual report",)
# Paragraphs kept from a page beside those naming the organisation: activity, remit and owner.
FOCUS_TERMS = ("oil", "gas", "coal", "fossil", "petrol", "lignite", "refin", "pipeline",
               "electricity", "power plant", "power generation", "heat", "energy", "mining",
               "fuel", "shareholder", "subsidiar", "owned by", "ownership", "mandate",
               "established", "statute", "principal activit", "business activit")


def queries(name: str, country: str) -> tuple[str, list[str], list[str]]:
    """The identity query, the four fossil queries and the document queries for `name`."""
    q = f'"{name}"'
    return (f"{q} {country}".strip(),
            [f"{q} {term}" for term in FOSSIL_TERMS],
            [f"{q} {term}" for term in DOCUMENT_TERMS])


def _store(page: dict, cache: Path) -> None:
    """Keep a register hit in the page cache, so the gate finds it by its address."""
    path = cache / f"{pages._key(page['url'])}.json"
    if not path.exists():
        cache.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(page, ensure_ascii=False))


def _wrap(text: str) -> str:
    return "\n".join(textwrap.fill(ln, WRAP, break_long_words=False, break_on_hyphens=False)
                     if len(ln) > WRAP else ln for ln in text.splitlines())


def gather(case: dict, http: httpx.Client, key: str, folder: Path,
           skip: Callable[[str], bool] = lambda url: False, identity_only: bool = False) -> dict:
    """Search, open and keep the pages for one input row ({case, name, nominated_by, ...}).

    `identity_only` runs the identity search alone (1 credit, not 6): enough to settle the kind.
    Only a body found to be a business is gathered again in full; the identity search is then
    read from the cache, so the second pass costs the other five (decision log 2026-11-30).

    Raises search.BudgetExhausted when the search credits run out; what was kept so far stays."""
    name = case["name"]
    country = case.get("country_context") or case.get("nominated_by") or ""
    if isinstance(country, list):
        country = ", ".join(country)
    cache, out = page_cache.choose(folder), folder / "gathered"
    reg_pages, problems = registries.lookup(name, http, folder / "registers")
    for p in reg_pages:
        _store(p, cache)
    ident, fossil, docs = queries(name, country)
    if identity_only:
        fossil, docs = [], []
    runs, credits = [], 0
    for q in [ident, *fossil, *docs]:
        r = search.search(q, http, key, folder / "searches")
        credits += r["credits"]
        runs.append(r)
    want: list[tuple[str, str]] = []  # (url, why)
    for p in reg_pages:
        want += [(w, f"official website ({p['kind']})") for w in p.get("websites") or []]
    want += [(x["url"], "identity search") for x in runs[0]["results"][:IDENTITY_RESULTS]]
    for r in runs[1:1 + len(fossil)]:
        want += [(x["url"], "fossil search") for x in r["results"][:FOSSIL_RESULTS]]
    for r in runs[1 + len(fossil):]:
        want += [(x["url"], "document search") for x in r["results"][:DOCUMENT_RESULTS]]
    seen, opened = {p["url"] for p in reg_pages}, []
    for url, why in want:
        if url in seen or len(opened) >= MAX_PAGES:
            continue
        seen.add(url)
        if skip(url):
            opened.append({"url": url, "why": why, "result": "not opened: copies register data"})
            continue
        pg = pages.fetch(url, http, cache)
        bad = pg.get("error") or pages.needs_browser(pg)
        opened.append({"url": url, "why": why, "fetched": pg.get("fetched"),
                       "result": f"would not open ({bad})" if bad else "opened", "_page": pg})
    names = [name, *(case.get("other_spellings") or [])]
    md = [f"# {case['case']}: stored pages", "",
          f"Organisation as written: {name}", f"Nominated by: {country}", ""]
    if case.get("list_context"):
        md += [f"List context: {case['list_context']}", ""]
    md += ["## Searches run by code (snippets are leads, not evidence: quote only from pages below)"]
    for r in runs:
        md += ["", f"### {r['query']}  (searched {r['searched']})"]
        md += [f"- {x['url']} : {_wrap((x.get('snippet') or '')[:300])}" for x in r["results"]] \
            or ["- no results"]
    md += ["", "## Pages (quote only from these; each quote must be one continuous run of words)"]
    for p in reg_pages:
        md += ["", f"### {p['url']}", f"source: {p['kind']}; opened {p['fetched']}",
               "", _wrap(p["text"])]
    for o in opened:
        md += ["", f"### {o['url']}", f"found by: {o['why']}; {o['result']}"
               + (f"; opened {o['fetched']}" if o.get("fetched") else "")]
        pg = o.pop("_page", None)
        if pg and o["result"] == "opened":
            md += [f"title: {pg.get('title') or ''}", "",
                   _wrap(pages.excerpt(pg["text"], names, EXCERPT_HEAD,
                                       DOCUMENT_LIMIT if o["why"] == "document search"
                                       else EXCERPT_LIMIT, FOCUS_TERMS))]
    summary = {"case": case["case"], "name_as_written": name, "country": country,
               "gathered": pages.today(), "service": "tavily basic", "credits": credits,
               "scope": "identity only" if identity_only else "full",
               "searches": [{"query": r["query"], "searched": r["searched"],
                             "results": [x["url"] for x in r["results"]]} for r in runs],
               "register_pages": [p["url"] for p in reg_pages], "pages": opened,
               "problems": problems}
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{case['case']}.md").write_text("\n".join(md) + "\n")
    (out / f"{case['case']}.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1))
    return summary
