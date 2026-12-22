"""The whole Parties sheet (all countries), with organisation labels added. PROVISIONAL.

  Parties        the sheet exactly as published (same rows, order and columns), then:
                 org_kind, org_kind_confidence, org_business_sector, org_sector_confidence,
                 org_fossil_tier, org_fossil_confidence, label_source, next_step.
  Organisations  one row per organisation as written within a delegation, with the delegate
                 count, the same labels and the source URLs already found.
  Read me        what each column and value means.

Where labels come from, in order:
  1. a classified record (evidence search + classifier, codebook 0.16-0.17), joined by sheet row;
  2. a name rule (analysis.name_rules): kind only, confidence "low", never sector or fossil;
  3. nothing yet: the cells stay blank. Blank means "not yet assessed"; "unknown" means
     assessed and the evidence was not enough. The two are never merged (rules 3 and 4).

The workbook holds names, so it is written under data/processed/ (gitignored, never served).
Run from unfccc/: PYTHONPATH=src uv run python -I -m analysis.parties_workbook
"""
import json
import re
from collections import defaultdict

import pandas as pd

from analysis import name_rules as N
from analysis import review_delegates as D
from analysis import review_workbook as W

SHEET_COLS = ("Nominated by", "Name", "Functional title", "Department", "Home organization",
              "Relation")
ADDED = ("org_kind", "org_kind_confidence", "org_business_sector", "org_sector_confidence",
         "org_fossil_tier", "org_fossil_confidence", "label_source", "next_step")
NON_BUSINESS = {"public_sector", "civil_society_and_other_non_state", "media"}
FOSSIL_RE = re.compile(r"^(fits a tier|no link found|no link)[^:]*: (.+?)(?: \((.+)\))?$")


def fossil_split(summary: str) -> tuple[str, str]:
    """'fits a tier: definitive evidence (tier_2A)' -> ('tier_2A', 'definitive evidence')."""
    s = (summary or "").strip()
    if not s:
        return "", ""
    if s.startswith("unknown"):
        return "unknown", ""
    m = FOSSIL_RE.match(s)
    if not m:
        return s, ""
    head, conf, tiers = m.groups()
    if head == "fits a tier":
        return (tiers or "tier not named").replace(", ", " + "), conf
    return "none found", conf


def raw_parties(path) -> pd.DataFrame:
    c = pd.read_csv(path, dtype=str, keep_default_na=False, low_memory=False)
    p = c[c["sheet"] == "Parties"].reset_index(drop=True)
    p.insert(0, "sheet_row", range(1, len(p) + 1))
    return p[["sheet_row", *SHEET_COLS]]


def classified() -> tuple[dict, dict]:
    """sheet_row -> labels for Party-badge delegates; org_id -> organisation row."""
    delegates, orgs = W.build(None)
    by_org = {o["org_id"]: o for o in orgs}
    by_row = {int(d["sheet_row"]): d for d in delegates if d["badge_type"] == "Party"}
    return by_row, by_org


def urls(org: dict) -> str:
    ev = json.loads(org.get("identity_json") or "{}").get("evidence", [])
    return " | ".join(dict.fromkeys(e["source_url"] for e in ev if e.get("source_url")))


EXCLUDED = "not searched"


def excluded(kind: str, name: str, title: str) -> str:
    """Why a row is left out of the sector and fossil search, or "" if it is not.

    Leaving a row out is a cost choice, not a finding: its fossil cell says "not searched",
    never "none found". A non-business kind is always left out, energy word or not (Ramsey,
    2026-12-01; before that an energy or commercial word kept it in). A row of unknown kind
    whose name has an energy or commercial word is not left out for the delegate's role.
    """
    if kind in NON_BUSINESS or kind == "other":  # "other" = K5, intergovernmental
        return "non-business kind"
    if N.energy_remit(name):
        return ""
    if kind != "business_and_commercial" and N.role_excluded(title):
        return "role (interpretation, media, security, protocol, medical)"
    return ""


def label(row: dict, hit: dict | None, org: dict | None) -> dict:
    name, title = row["Home organization"], row.get("Functional title", "")
    if hit and hit.get("org_kind"):
        tier, conf = fossil_split(hit["org_fossil_link"])
        case = json.loads((org or {}).get("record_json") or "{}").get("case", "")
        why = excluded(hit["org_kind"], name, title) if tier == "unknown" else ""
        if why:  # left out of the fossil search (e.g. stopped after identification): not a finding
            tier, conf = EXCLUDED, f"excluded: {why}"
        nxt = ("organisation search: kind" if hit["org_kind"] == "unknown" and not why else
               f"excluded from search: {why}" if why else
               "organisation search: fossil" if tier == "unknown" else "")
        return {"org_kind": hit["org_kind"], "org_kind_confidence": hit["org_kind_confidence"],
                "org_business_sector": hit["org_business_sector"],
                "org_sector_confidence": hit["org_sector_confidence"],
                "org_fossil_tier": tier, "org_fossil_confidence": conf,
                "label_source": f"classified record {case}".strip(), "next_step": nxt,
                "_org_id": hit.get("org_id", ""), "_urls": urls(org) if org else ""}
    k, rid = N.kind(name, row.get("Nominated by", ""))
    out = dict.fromkeys(ADDED, "")
    # intergovernmental bodies (K5 "other") are still left out of the search, as before 0.20
    igo = rid.startswith("N-IGO")
    nb = k in NON_BUSINESS or igo
    # a research body (N-RES) is public or civil society: kind open, but not business
    why = excluded("public_sector" if igo or rid == N.RESEARCH else k, name, title)
    if not k and rid == N.RESEARCH:
        # Ramsey, 2026-11-30: research bodies counted as K3 (academia and research, as the codebook
        # says "whoever funds them"), low confidence; K1 or K3 stays open for the lead researcher
        out.update(org_kind="civil_society_and_other_non_state", org_kind_confidence="low",
                   label_source=f"name rule {rid}, K3 by codebook, K1 open",
                   org_business_sector="nan", org_sector_confidence="nan")
    elif k:
        out.update(org_kind=k, org_kind_confidence=N.confidence(rid, name),
                   label_source=f"name rule {rid}",
                   org_business_sector="nan" if nb else "",
                   org_sector_confidence="nan" if nb else "")
    else:
        out.update(label_source="no organisation given" if rid == "no organisation given"
                   else "name rule N-DESC-ROLE (job description, no organisation)"
                   if rid == "N-DESC-ROLE" else f"no rule ({rid})")
    if why:
        out.update(org_fossil_tier=EXCLUDED, org_fossil_confidence=f"excluded: {why}",
                   next_step=f"excluded from search: {why}")
    elif rid == "no organisation given" or rid.startswith("N-DESC"):
        out.update(next_step="person search: employer")
    elif k:
        out.update(next_step="organisation search: sector and fossil")
    else:
        out.update(next_step="organisation search: kind")
    return out | {"_org_id": "", "_urls": ""}


def build(path) -> tuple[pd.DataFrame, pd.DataFrame]:
    p = raw_parties(path)
    by_row, by_org = classified()
    added = []
    for row in p.to_dict("records"):
        hit = by_row.get(row["sheet_row"])
        if hit and hit["Name"] != row["Name"]:
            raise ValueError(f"sheet_row {row['sheet_row']} joins a different delegate")
        added.append(label(row, hit, by_org.get(hit["org_id"]) if hit else None))
    a = pd.DataFrame(added)
    sheet = pd.concat([p, a[list(ADDED)]], axis=1)
    key = p["Home organization"].map(N.norm)
    grp = pd.concat([p[["Nominated by", "Home organization"]], key.rename("_key"), a], axis=1)
    orgs = (grp.groupby(["Nominated by", "_key"], sort=True)
            .agg(home_organization=("Home organization", "first"),
                 n_delegates=("Home organization", "size"),
                 **{c: (c, "first") for c in ADDED},
                 org_id=("_org_id", "first"), source_urls=("_urls", "first"))
            .reset_index().drop(columns="_key"))
    return sheet, orgs


README = [
    ("PROVISIONAL", "Not checked by the expert. Labels from name rules are inferences, not evidence."),
    ("Parties sheet", "The UNFCCC Parties sheet unchanged (row order, columns), plus the columns below."),
    ("sheet_row", "Position in the published sheet (Excel row = sheet_row + 1)."),
    ("org_kind", "public_sector, civil_society_and_other_non_state, business_and_commercial, media, other, unknown. Blank = not yet assessed."),
    ("org_kind_confidence", "From the classified record. Name rules: 'medium' for a form of the state named outright (ministry, embassy, parliament, presidency; 121 of 122 agree with classified records), 'low' for the rest. PROPOSED, for the lead researcher."),
    ("org_business_sector", "NACE group, set by code from the evidence. nan = not a business. null = searched, not found. Blank = not yet assessed."),
    ("org_fossil_tier", "tier_1, tier_2A, tier_2B_O, tier_2B_S, tier_3 (several joined by +), 'none found', or 'unknown' (searched, evidence not enough), or 'not searched' (left out of the search: non-business kind or a service role; this is NOT a finding of no link). Blank = not yet assessed."),
    ("org_fossil_confidence", "definitive evidence, some evidence, or by proxy (codebook P1/P2)."),
    ("label_source", "'classified record W?-n' (web evidence + classifier), 'name rule N-...' (name only), or why no label."),
    ("next_step", "The cheapest step that could fill the gap: person search, organisation search, or a decision pending with the lead researcher."),
    ("Name rules", "Tested against the classified organisations with a known kind: 250 agree, 3 disagree (all foundations set up by a state). Words that make kind depend on members or owners (association, federation, chamber, council, bank) block the rule. Revised 2026-11-27: 313 of 318 agree; revised again the same day (company forms, more languages, sub-national bodies): 360 of 368 agree. Third batch 2026-11-30 (codebook 0.22: intergovernmental, academic, media, commercial banks; research bodies left out of the search with kind open): 50 of 52 newly settled agree. A name with an energy or commercial word (energy, oil, gas, power, investment, port, trade...) is never left out of the search."),
]


def main() -> None:
    sheet, orgs = build(W.R.W.ROOT / "data" / "raw" / "unfcc-full-2026.csv")
    out = D.PRIVATE / "parties_all_PROVISIONAL.xlsx"
    with pd.ExcelWriter(out, engine="openpyxl") as xw:
        sheet.to_excel(xw, sheet_name="Parties", index=False, freeze_panes=(1, 0))
        orgs.to_excel(xw, sheet_name="Organisations", index=False, freeze_panes=(1, 0))
        pd.DataFrame(README, columns=["item", "meaning"]).to_excel(xw, sheet_name="Read me", index=False)
    print(out)
    print(len(sheet), "rows;", len(orgs), "organisations")
    print(sheet["label_source"].str.extract(r"^(classified|name rule|no )")[0]
          .value_counts(dropna=False).to_string())
    print(sheet["next_step"].replace("", "(none)").value_counts().to_string())


if __name__ == "__main__":
    main()
