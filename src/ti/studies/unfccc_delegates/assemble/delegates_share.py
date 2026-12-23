"""The condensed delegate table: the file that is shared and that every report number and chart is built from.

    data/processed/delegates_working.csv  (final_list.py, final_enrich.py: every matching and evidence column)
        -> data/processed/delegates.csv    (this module; report_final.py reads it)

One row per person: an overflow row whose person is also on the Party badge is left out.

- evidence_id points into data/processed/evidence.json: one entry per organisation, with the stored pages and
  quotes grouped by what they support (kind, sector, fossil, tier, person). A quote is the stored one; gathering
  it is not a new check of it against the page. "person" is the employer page from a search about a delegate:
  no quote, page not re-opened.
- sector_code, sector_name, business_sector: "NaN" = not applicable (not a business), "null" = missing (a
  business with no sector found, or a body whose kind is not known). pandas reads both as missing unless
  read_csv(..., keep_default_na=False). Names are the NACE Rev. 2.1 titles in sector.py.
- energy_category: the report counts "proposed neither ..." as "no link: another sector or look-up (not
  approved)" and only "open: ..." as open; under the strict reading both are open. "Proposed neither" is a
  proposal, not approved.
- identified_by starts with "no usable organisation: <reason>" where the list gives none.

Run from the study folder (final_enrich.py runs it too):
    uv run python -I -m ti.studies.unfccc_delegates.assemble.delegates_share
"""

import json
import re

import pandas as pd

from ti.studies.unfccc_delegates import tables
from ti.studies.unfccc_delegates.lookups import person_results
from ti.studies.unfccc_delegates.prepare.clean import clean_series_steps, person_key
from ti.studies.unfccc_delegates.rules.sector import LABEL

WORKING = tables.WORKING
SHARE = tables.DELEGATES
EVIDENCE = tables.EVIDENCE
PROVISIONAL = tables.CLEANED

NO_ORG = "no usable organisation"
EXPANSION_BASIS = "expansion company list (name match)"
PERSON_BASIS = "person search"
EXPANSION_URL = "https://www.bankingonclimatechaos.org/companies-2026"
RENAME = {
    "badge_type": "badge",
    "Nominated by": "state",
    "Name": "name",
    "Functional title": "title",
    "Department": "department",
    "Home organization": "organization",
    "Relation": "relation",
}
COLUMNS = [
    "badge",
    "state",
    "name",
    "title",
    "department",
    "organization",
    "relation",
    "matched_entity",
    "org_id",
    "identified_by",
    "evidence_id",
    "kind",
    "business_sector",
    "sector_code",
    "sector_name",
    "energy_category",
]
PARTS = [
    ("kind", "kind_source_url", "kind_quote"),
    ("sector", "sector_source_url", None),
    ("fossil", "fossil_source_url", "fossil_quote"),
]
BUSINESS = "business_and_commercial"
NOT_APPLICABLE, MISSING = "NaN", "null"


def public(text: str) -> str:
    """A path on one computer becomes a path inside the study, marked as not a public page."""
    text = re.sub(r"(file://)?/Users/[^ |]*?/(?=unfccc/)", "", text)
    return f"study file, not a public page: {text}" if text.startswith("unfccc/") else text


def by_tier(text: str) -> dict:
    """ "tier_1: x | tier_2A: y" -> {"tier_1": "x", "tier_2A": "y"}."""
    pieces = (p.partition(": ") for p in re.split(r" \| (?=tier_)", text) if p)
    return {tier: value for tier, _, value in pieces}


def entry(url: str, quote: str, **extra) -> dict:
    return {k: v for k, v in {**extra, "url": public(url), "quote": quote}.items() if v}


def evidence_of(row: dict, persons: dict) -> dict:
    """The stored evidence of one row, grouped by what it supports. Empty groups are left out."""
    out = {}
    for label, url_col, quote_col in PARTS:
        found = entry(row.get(url_col, ""), row.get(quote_col, "") if quote_col else "")
        if found:
            out[label] = [found]
    urls, quotes = by_tier(row.get("tier_source_url", "")), by_tier(row.get("tier_quote", ""))
    tiers = [
        entry(urls.get(t, ""), quotes.get(t, ""), tier=t) for t in dict.fromkeys([*urls, *quotes])
    ]
    if row.get("basis") == EXPANSION_BASIS:
        tiers.append(
            entry(EXPANSION_URL, "", note=f"name match: {row.get('expansion_list_company', '')}")
        )
    if tiers:
        out["tier"] = tiers
    found = persons.get((row.get("Name"), row.get("Nominated by")))
    if found and row.get("basis", "").startswith(PERSON_BASIS):
        employer, page = found
        out["person"] = [
            entry(
                page,
                "",
                note=f"employer: {employer}; found by an outside search model, not re-checked",
            )
        ]
    return out


def sector_cells(row: dict) -> tuple[str, str, str]:
    """(business_sector, sector_code, sector_name)."""
    if row.get("kind") != BUSINESS:
        blank = MISSING if row.get("kind") in ("", "unknown") else NOT_APPLICABLE
        return blank, blank, blank
    group, code = (
        MISSING if row.get(c, "") in ("", "unknown") else row[c]
        for c in ("business_sector", "sector_code")
    )
    return group, code, LABEL.get(code, MISSING)


def condense(working: pd.DataFrame, persons: dict | None = None) -> tuple[pd.DataFrame, dict]:
    """The shared table and its evidence file. persons: (name, state) -> (employer, url), used only on rows
    labelled from a person search. Rows of one organisation with the same evidence share one entry."""
    persons = persons or {}
    d = working[working.counted_once.str.lower() == "true"]
    ids, how, sectors, store, seen, used = [], [], [], {}, {}, {}
    for r in d.to_dict("records"):
        found = evidence_of(r, persons)
        key = ""
        if found:
            org = r.get("org_id", "")
            same = (org or r.get("Home organization", ""), json.dumps(found, sort_keys=True))
            key = seen.get(same, "")
            if not key:
                base = org or "no-id"
                used[base] = used.get(base, 0) + 1
                key = seen[same] = base if org and used[base] == 1 else f"{base}.{used[base]}"
                name = r.get("matched_entity", "") or r.get("Home organization", "")
                store[key] = {"organisation": name, **found}
        ids.append(key)
        why, by = r.get("no_org_reason", ""), r.get("identified_by", "")
        how.append("; ".join(x for x in (f"{NO_ORG}: {why}" if why else "", by) if x))
        sectors.append(sector_cells(r))
    group, code, name = zip(*sectors, strict=False) if sectors else ((), (), ())
    out = (
        d.assign(energy_category=d.energy_category_proposed)
        .rename(columns=RENAME)
        .assign(
            evidence_id=ids,
            identified_by=how,
            business_sector=list(group),
            sector_code=list(code),
            sector_name=list(name),
        )
    )
    return out[COLUMNS].reset_index(drop=True), store


def person_pages(working: pd.DataFrame) -> dict:
    """(name, state) on the final list -> (employer, page) of the accepted person search of that person."""
    found = person_results.results()
    if not found or not PROVISIONAL.exists():
        return {}
    old = pd.read_parquet(PROVISIONAL, columns=["badge_type", "sheet_row", "person_key"])
    by_person = {}
    for badge, sheet_row, key in zip(old.badge_type, old.sheet_row, old.person_key, strict=False):
        hit = found.get(("overflow" if badge == "Party overflow" else badge, int(sheet_row)))
        if hit and key and hit["employer_url"]:
            by_person[key] = (hit["employer"], hit["employer_url"])
    nominators = clean_series_steps(working["Nominated by"])["final"]
    return {
        (name, state): by_person[k]
        for name, state, clean in zip(
            working.Name, working["Nominated by"], nominators, strict=False
        )
        if (k := person_key(name, clean)) in by_person
    }


def main() -> None:
    working = pd.read_csv(WORKING, dtype=str, encoding="utf-8-sig").fillna("")
    out, store = condense(working, person_pages(working))
    out.to_csv(SHARE, index=False, encoding="utf-8-sig")
    EVIDENCE.write_text(json.dumps(store, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"{len(out)} delegates, {len(out.columns)} columns -> {SHARE}; {len(store)} entries -> {EVIDENCE}"
    )


if __name__ == "__main__":
    main()
