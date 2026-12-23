"""Kinds from look-ups made outside the numbered waves (Ramsey, 2026-12-03). PROVISIONAL.

Four sources, each used only where our own result gives no kind (rule 5: beside, never over):

  wave 17      data/processed/external-findings/wave17_search_results.csv, one look-up per body
               (claude-sonnet-5-5), only rows whose quote code found on the page
  one pass     data/processed/one-pass/records (ti.studies.unfccc_delegates.lookups.one_pass), only "quote on page"
  ruling       a kind Ramsey's ruling on a codebook question gives (unknown-kinds/readings.json
               "ruled"): inferred from the name, no page or quote, low confidence (draft 0.24)
  outside model  a kind from another model's table whose page a checker re-opened and found to
               support it (data/processed/external-findings/url_check.json, kind_supported "yes")

Columns (COLS) on the delegate rows: kind_outside, its page, its quote and its source. A body that
was looked up with no usable kind gets a source and no kind, so that the countdown shows it as
searched and not as never searched. Nothing here is expert-checked.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from ti import layout
from ti.studies.unfccc_delegates import tables
from ti.studies.unfccc_delegates.rules import name_rules as N
from ti.tools.web import one_pass as tool

ROOT = layout.STUDY
EXT = ROOT / "data" / "processed" / "external-findings"
W17_INPUTS = ROOT / "data" / "processed" / "draft-codebook" / "wave17" / "inputs.json"
RULED = ROOT / "data" / "processed" / "unknown-kinds" / "readings.json"
COLS = ("kind_outside", "kind_outside_url", "kind_outside_quote", "kind_outside_source")
LOOKED_UP = "organisation look-up (quote on page)"
OUTSIDE = "outside model's kind (page checked, unverified)"
NOT_FOUND = "organisation look-up: no kind found"
RULING = "ruling on a codebook question (inferred, low)"
KINDS = {
    "public_sector": "public_sector",
    "business_and_commercial": "business_and_commercial",
    "commercial": "business_and_commercial",
    "media": "media",
    "other": "other",
    "civil_society_and_other_non_state": "civil_society_and_other_non_state",
    "civil_society": "civil_society_and_other_non_state",
    "intergovernmental": "other",
}
FOUND_STEP = "organisation search: sector and fossil"
NOT_FOUND_STEP = "looked up once: no kind found"


def _entry(kind: str, url: str, quote: str, source: str) -> tuple:
    k = KINDS.get(str(kind or "").strip().lower(), "")
    return (k, url, quote, source) if k and url and quote else ("", "", "", NOT_FOUND)


def wave17(folder: Path = EXT, inputs: Path = W17_INPUTS) -> dict:
    """(delegation, normalised name) -> entry, for every spelling of the wave's bodies."""
    if not (folder / "wave17_search_results.csv").exists() or not inputs.exists():
        return {}
    res = pd.read_csv(folder / "wave17_search_results.csv", dtype=str).fillna("")
    checks = json.loads((folder / "wave17_quote_check.json").read_text())
    names = {i["case"]: i for i in json.loads(inputs.read_text())}
    out = {}
    for r in res.to_dict("records"):
        good = r["identified"] == "yes" and checks.get(r["case"]) == tool.ON_PAGE
        e = _entry(r["kind"] if good else "", r["url"], r["quote"], LOOKED_UP)
        i = names.get(r["case"], {})
        other = i.get("other_spellings") or []
        other = other if isinstance(other, list) else [other]
        for name in (r["organisation"], i.get("name", ""), *other):
            if name and not N.is_placeholder(name):
                out[(r["delegation"], N.norm(name))] = e
    return out


def one_pass(records: Path = tables.ONE_PASS_RECORDS) -> dict:
    out = {}
    for r in tool.load(records).values():
        good = r.get("identified") == "yes" and r.get("check") == tool.ON_PAGE
        out[(r["delegation"], N.norm(r["organisation"]))] = _entry(
            r["kind"] if good else "", r["url"], r["quote"], LOOKED_UP
        )
    return out


def ruled(path: Path = RULED) -> dict:
    if not path.exists():
        return {}
    out = {}
    for k, r in json.loads(path.read_text()).get("ruled", {}).items():
        delegation, name = k.split("|", 1)
        out[(delegation, name)] = (r["kind"], "", "", RULING)
    return out


def outside_model(folder: Path = EXT) -> dict:
    p = folder / "url_check.json"
    if not p.exists():
        return {}
    out = {}
    for r in json.loads(p.read_text()).values():
        if r.get("kind_supported") != "yes" or not r.get("kind_claimed"):
            continue
        e = _entry(r["kind_claimed"], r.get("page_used", ""), r.get("kind_quote", ""), OUTSIDE)
        if e[0]:
            for d in r.get("nominated_by", []):
                out[(d, N.norm(r["organisation"]))] = e
    return out


def apply(
    full: pd.DataFrame,
    rows: pd.DataFrame,
    w17: dict | None = None,
    op: dict | None = None,
    ext: dict | None = None,
    rul: dict | None = None,
) -> pd.DataFrame:
    """COLS, and kind_counted / kind_counted_from / next_step where no kind was known. Own look-ups
    come before the outside model's. Only wave 17 also matches on Department (its Saudi bodies were
    queued from that column); rows settled by a rule or left out of the search are not touched."""
    w17 = wave17() if w17 is None else w17
    op = one_pass() if op is None else op
    ext = outside_model() if ext is None else ext
    rul = ruled() if rul is None else rul
    full = full.assign(**{c: "" for c in COLS})
    open_ = (
        full["kind_counted"].fillna("").isin(["", "unknown"])
        & ~full["next_step"].fillna("").str.startswith("excluded from search")
        & (full["org_fossil_result"].fillna("") != "tier")
    )  # a tier already says business (B1)
    for i in full.index[open_]:
        d = rows.at[i, "delegation"]
        home, dept = N.norm(rows.at[i, "Home organization"]), N.norm(rows.at[i, "Department"])
        found = [
            t[(d, n)]
            for t, n in ((w17, home), (w17, dept), (op, home), (rul, home), (ext, home))
            if (d, n) in t
        ]
        if not found:
            continue
        e = next((x for x in found if x[0]), found[0])
        full.loc[i, list(COLS)] = list(e)
        if e[0]:
            full.loc[i, ["kind_counted", "kind_counted_from"]] = [e[0], e[3]]
            full.at[i, "next_step"] = FOUND_STEP if e[0] == "business_and_commercial" else ""
        elif full.at[i, "next_step"] == "organisation search: kind":
            full.at[i, "next_step"] = NOT_FOUND_STEP
    return full
