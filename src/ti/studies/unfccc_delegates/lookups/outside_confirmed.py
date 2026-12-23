"""Outside-model (OpenAI) fossil links that Ramsey approved for the counts, each kept only while code finds its
exact quote on its page. PROVISIONAL.

Rule: docs/decisions.md, 2026-12-09, "OpenAI enrichment: the five confirmed links" (Ramsey: "ok lets add the
five"; not the lead researcher's approval). The five rows marked FOSSIL_LINK_CONFIRMED in
data/processed/cop31_organisation_review_with_enrichment_batch2.csv. OpenAI gave URLs but no quotes, so for each
a quote was taken from the cited page or, where that page could not be read, from a page found by an org-lookup
helper; the quote and URL sit in ACCEPTED_FILE (git-ignored; keys only here, as in open_lookups.APPROVED).

  quote found on the saved page  open business rows of the organisation take the tier in energy_category_proposed
  no quote, or not on the page   unchanged; the finding stays a lead (rule 2)

The strict label (energy_category) is never changed. The outside_* columns are written for every row of the
organisation either way, beside our own labels (rule 5).

Run from the study folder, after open_call and before delegates_share.py:
    uv run python -I -m ti.studies.unfccc_delegates.lookups.outside_confirmed
    uv run python -I -m ti.studies.unfccc_delegates.lookups.outside_confirmed checklist   # list for the yes/no prompt
Prints counts only.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from ti import layout
from ti.studies.unfccc_delegates.lookups import open_lookups as L
from ti.tools.web.pages import _key, quote_on_page

ROOT = layout.STUDY
DIR = ROOT / "data" / "processed" / "openai-enrichment"
ACCEPTED_FILE = DIR / "accepted.json"
PAGES = DIR / "pages"
SOURCE = "outside model (OpenAI, batch 2, model and run date not recorded); quote checked by code; Ramsey 2026-12-09"
COLS = ("outside_fossil", "outside_url", "outside_quote", "outside_check", "outside_source")

# org_id -> tier under the codebook (F1 transport -> tier_1; F7 utility burning fossil fuel -> tier_2)
APPROVED = {
    "org_0206f89d3ff2": "tier_1",
    "org_1f5c6f69e6a5": "tier_2",
    "org_dcf5928baad2": "tier_2",
    "org_f7652f2c2dd5": "tier_2",
    "org_3734521693a0": "tier_1",
}


def page_text(url: str, pages: Path = PAGES) -> str | None:
    """The saved copy of the page, or None if it was never saved or could not be read."""
    path = pages / f"{_key(url)}.json"
    if not url or not path.exists():
        return None
    page = json.loads(path.read_text())
    return page.get("text") or None


def check(rec: dict, pages: Path = PAGES) -> str:
    if not rec.get("quote"):
        return "no quote"
    text = page_text(rec.get("url", ""), pages)
    if text is None:
        return "page not read"
    return "on page" if quote_on_page(rec["quote"], text) else "not on page"


def apply(
    d: pd.DataFrame, accepted: dict, pages: Path = PAGES, approved: dict = APPROVED
) -> pd.DataFrame:
    d = d.copy()
    for c in COLS:
        if c not in d:
            d[c] = ""
    for org, tier in approved.items():
        rec = accepted.get(org, {})
        rows = d.org_id == org
        if not rows.any():
            continue
        result = check(rec, pages)
        d.loc[rows, list(COLS)] = [tier, rec.get("url", ""), rec.get("quote", ""), result, SOURCE]
        if result != "on page":
            continue
        op = rows & (d.kind == L.BIZ) & d.energy_category_proposed.str.startswith("open")
        d.loc[op, "energy_category_proposed"] = L.TIER_LABEL[tier]
    return d


def checklist(d: pd.DataFrame, held: set[str]) -> pd.DataFrame:
    """Open business organisations to give the outside model for a yes/no check (docs/openai-yes-no-prompt.md).
    Organisation name and delegation only; never a held key, a one-word name or a name that is a delegate's own."""
    op = d[
        (d.kind == L.BIZ)
        & d.energy_category_proposed.str.startswith("open")
        & (d["Home organization"] != "")
    ]
    op = op[~op.key.isin(held)]
    names = {L.N.norm(x) for x in d["Name"]}
    g = op.groupby("key", sort=False).agg(
        organisation=("Home organization", "first"),
        delegation=("Nominated by", "first"),
        delegates=("key", "size"),
    )
    g = g[(g.organisation.str.split().str.len() > 1) & ~g.organisation.map(L.N.norm).isin(names)]
    g = g.sort_values(["delegates", "delegation", "organisation"], ascending=[False, True, True])
    return g.reset_index()[["key", "organisation", "delegation", "delegates"]]


def main() -> None:
    import sys

    if sys.argv[1:] == ["checklist"]:
        g = checklist(L.load(), L.OP.held_keys())
        g.to_csv(DIR / "to_check.csv", index=False, encoding="utf-8-sig")
        print(len(g), "organisations,", g.delegates.sum(), "delegates ->", DIR / "to_check.csv")
        return
    d = L.load()
    before = d.energy_category_proposed.copy()
    d = apply(d, json.loads(ACCEPTED_FILE.read_text()))
    moved = d[before != d.energy_category_proposed]
    print(len(moved), "delegates moved,", moved.org_id.nunique(), "organisations")
    print(d[d.outside_check != ""].groupby("outside_check").org_id.nunique().to_string())
    print(pd.crosstab(before[moved.index], moved.energy_category_proposed).to_string())
    d.drop(columns="key").to_csv(L.DELEGATES, index=False, encoding="utf-8-sig")


if __name__ == "__main__":
    main()
