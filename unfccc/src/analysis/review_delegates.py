"""One row per delegate for a delegation, for the lead researcher to check against the list.
PROVISIONAL.

Columns come in three groups, left to right:
  1. list_*   the delegate's row exactly as in the UNFCCC list (Parties and Party overflow sheets)
  2. clean_*, match_*, search_*   what cleaning, the organisation merge, the admitted-NGO list
     and the web search added
  3. class_*  the classification of the delegate's organisation, with rule, confidence,
     source and quote for each attribute, and the checks run on it
The organisation columns repeat for every delegate of that organisation. Inferred values sit in
their own columns beside the label, never over it (rule 5).

Delegates are joined to a classified case by org_id; when the organisation table was rebuilt
after a test draw and an org_id changed, by the spelling the draw recorded
(column match_case_joined_by says which).

The table holds names, so it is written under data/processed/ (never served, gitignored). The
tables built from it (eda) hold no names and go to outputs/.
Run from unfccc/: PYTHONPATH=src uv run python -I -m analysis.review_delegates Luxembourg
"""
import csv
import json
import sys
from collections import Counter, defaultdict

import pandas as pd

from analysis import all_progress as A
from analysis import review_table as R
from analysis import wave_progress as W

DELEGATES = W.ROOT / "data" / "processed" / "delegates_eu.parquet"
PRIVATE = W.ROOT / "data" / "processed" / "draft-codebook" / "review"
LIST_COLS = ("badge_type", "sheet_row", "Nominated by", "Name", "Functional title", "Department",
             "Home organization", "Relation")
CLEAN_COLS = ("row_id", "nominated_by_clean", "title_clean", "department_clean",
              "home_org_clean", "relation_clean", "counted_once", "dup_on_party_badge",
              "dup_within_sheet", "no_org_reason", "org_id", "org_canonical_name",
              "org_merge_pass")
# The attributes a reader needs; the rest (hard_case, tier_1_fuel, ...) stay in the long sheet.
CORE = ("kind", "business_status", "business_type", "commercial_activity",
        "represents_commercial_interests", "state_ownership", "utility", "sector",
        "fossil_link_kind", "tier_1", "tier_2A", "tier_2B_O", "tier_2B_S", "tier_3",
        "unknown_class")
PER_ATTR = ("label", "rule", "confidence", "unknown_reason", "inferred_label", "inferred_basis",
            "source_url", "quote", "evidence_level", "runs_agree")
OVERALL = ("identity_confidence", "activity_confidence", "rule_confidence")


def _split(s: str) -> list[str]:
    return [x.strip() for x in str(s or "").split(" | ") if x.strip()]


def case_index(long: list[dict]) -> tuple[dict, dict]:
    """org_id -> case and spelling -> case, from the long rows and the test draws."""
    by_id, by_name = {}, {}
    for r in long:
        if r["org_id"] and r["case"]:
            by_id.setdefault(r["org_id"], r["case"])
            for s in _split(r["spellings_in_list"]) + [r["name_in_list"]]:
                by_name.setdefault(s.casefold(), r["case"])
    for _, folder, stem in A.COUNTRY_TESTS:
        p = R.BASE / folder / f"{stem}_test_draw.csv"
        if p.exists():
            with open(p, newline="") as fh:
                for d in csv.DictReader(fh):
                    for s in _split(d["raw"]) + [d["org_canonical_name"]]:
                        by_name.setdefault(s.casefold(), d["case"])
    return by_id, by_name


def org_columns(rows: list[dict]) -> dict:
    """The case's rows of the long sheet, flattened to one row of columns."""
    by = defaultdict(list)
    for r in rows:
        by[r["attribute"]].append(r)
    first = rows[0]
    items = by.get("evidence item", [])
    levels = sorted(int(i["evidence_level"]) for i in items if i["evidence_level"].isdigit())
    ident = (by.get("identity (web search)") or [{}])[0]
    searches = ident.get("quote", "").split(" searches:")[0] if ident.get("quote") else "0"
    adm = (by.get("admitted NGO list (registration)") or [{}])[0]
    out = {
        "match_case": first["case"], "match_spellings_in_list": first["spellings_in_list"],
        "match_admitted_list": adm.get("made_by", "").removeprefix("code (name match: ")
        .rstrip(")") or "no match",
        "match_admitted_constituency": adm.get("label", ""),
        "match_admitted_official_name": adm.get("quote", ""),
        "search_matched_entity": first["matched_entity"],
        "search_identity_status": first["identity_status"],
        "search_identity_note": first["identity_note"],
        "search_queries_run": searches,
        "search_evidence_items": len(items),
        "search_best_evidence_level": levels[0] if levels else "",
        "search_evidence_levels": "; ".join(f"{k}:{v}" for k, v in sorted(Counter(levels).items())),
    }
    for a in CORE:
        r = (by.get(a) or [{}])[0]
        for f in PER_ATTR:
            out[f"class_{a}_{f}"] = r.get(f, "")
    for a in OVERALL:
        out[f"class_{a}"] = (by.get(a) or [{}])[0].get("label", "")
    for a in ("sector_group", "fossil_summary"):
        r = (by.get(a) or [{}])[0]
        out[f"class_{a}"] = r.get("label", "")
        out[f"class_{a}_made_by"] = r.get("made_by", "")
        out[f"class_{a}_unknown_reason"] = r.get("unknown_reason", "")
    agree = [r["runs_agree"] for a in CORE for r in by.get(a, []) if r["runs_agree"]]
    out["class_second_run"] = (f"{agree.count('yes')} of {len(agree)} attributes agree"
                               if agree else "not run")
    out["class_schema_check"] = first["schema_check"]
    out["class_classified"] = "yes" if "kind" in by else "no (evidence only)"
    out |= {"class_model": first["model"], "class_codebook": first["codebook"],
            "class_run_date": first["run_date"], "class_client": first["client"]}
    return out


def lookups(delegation: str) -> dict:
    """row_id -> person look-up result (employer and source only; rule 8)."""
    out = {}
    for _, folder, _ in A.COUNTRY_TESTS:
        d = R.BASE / folder / "person-lookup"
        for p in sorted(d.glob("PL*.json")) if d.exists() else []:
            r = json.loads(p.read_text())
            if r.get("row_id"):
                out[r["row_id"]] = {"search_person_lookup": r.get("status", ""),
                                    "search_person_employer": r.get("employer_found") or "",
                                    "search_person_source": r.get("source_url") or "",
                                    "search_person_quote": r.get("quote") or ""}
    return out


def build(delegation: str, long: list[dict] | None = None) -> list[dict]:
    long = long if long is not None else R.build({delegation})[0]
    long = [r for r in long if r["delegation"] == delegation]
    cases = defaultdict(list)
    for r in long:
        if r["attribute"] != "employer (person look-up)":
            cases[r["case"]].append(r)
    orgs = {c: org_columns(rs) for c, rs in cases.items()}
    by_id, by_name = case_index(long)
    people = lookups(delegation)
    d = pd.read_parquet(DELEGATES)
    d = d[d["nominated_by_clean"] == delegation].sort_values(["badge_type", "sheet_row"])
    out = []
    for _, x in d.iterrows():
        row = {f"list_{c}": x.get(c, "") for c in LIST_COLS}
        row |= {f"clean_{c}": x.get(c, "") for c in CLEAN_COLS}
        case, how = by_id.get(x["org_id"]), "org_id"
        if not case:
            case = by_name.get(str(x["home_org_clean"] or "").casefold())
            case = case if case in cases else None     # drawn but no stored result
            how = "spelling (org_id changed after the draw)" if case else ""
        if not case:
            how = "no organisation" if pd.isna(x["org_id"]) else "organisation not in the run"
        row["match_case_joined_by"] = how
        row |= orgs.get(case, {})
        row |= people.get(x["row_id"], {})
        out.append({k: ("" if v is None or (isinstance(v, float) and pd.isna(v)) else v)
                    for k, v in row.items()})
    return out


def _pct(n, d):
    return round(100 * n / d, 1) if d else ""


def eda(rows: list[dict]) -> list[dict]:
    """Tables without names: what the data lets us confirm, and where it stops."""
    out = []

    def add(table, group, value, delegates, orgs="", base="", note=""):
        out.append({"table": table, "group": group, "value": value, "delegates": delegates,
                    "organisations": orgs, "pct_of_group": _pct(delegates, base) if base else "",
                    "note": note})

    badges = ("Party", "Party overflow")
    for b in badges + ("both",):
        g = [r for r in rows if b == "both" or r["list_badge_type"] == b]
        n = len(g)
        for label, test in (
                ("delegates on the list", lambda r: True),
                ("counted once (not a duplicate)", lambda r: r["clean_counted_once"] in (True, "True")),
                ("has an organisation", lambda r: r["clean_org_id"] != ""),
                ("organisation searched", lambda r: r.get("match_case")),
                ("organisation classified", lambda r: r.get("class_classified") == "yes"),
                ("kind known", lambda r: (r.get("class_kind_label") or "") not in ("", "unknown")),
                ("kind with high confidence", lambda r: r.get("class_kind_confidence") == "high")):
            k = [r for r in g if test(r)]
            add("1 coverage", b, label, len(k), len({r["clean_org_id"] for r in k if r["clean_org_id"]}), n)
    for b in badges + ("both",):
        g = [r for r in rows if b == "both" or r["list_badge_type"] == b]
        for kind, k in sorted(_groupby(g, kind_or_reason).items()):
            add("2 kind by badge", b, kind, len(k), len({r["clean_org_id"] for r in k}), len(g))
    orgs = {r["match_case"]: r for r in rows if r.get("class_classified") == "yes"}
    for a in CORE + ("sector_group", "fossil_summary") + OVERALL:
        vals = [o.get(f"class_{a}_label", o.get(f"class_{a}", "")) for o in orgs.values()]
        confs = Counter(o.get(f"class_{a}_confidence", "") or "none" for o in orgs.values())
        unk = sum(v == "unknown" for v in vals)
        inferred = sum(1 for o in orgs.values() if o.get(f"class_{a}_inferred_label"))
        out.append({"table": "3 attributes (organisations)", "group": a,
                    "value": "; ".join(f"{k}:{v}" for k, v in Counter(vals).most_common()),
                    "delegates": "", "organisations": len(vals), "pct_of_group": _pct(unk, len(vals)),
                    "note": f"pct = unknown; confidence {dict(confs)}; inferred beside {inferred}"})
    level = lambda o: o.get("class_kind_evidence_level") or "not matched to a stored item"
    for lvl, k in sorted(_groupby(list(orgs.values()), level).items()):
        add("4 evidence level behind the kind label", "classified organisations", lvl,
            sum(_n(rows, o["match_case"]) for o in k), len(k), "",
            "codebook order of evidence: 1 = A strongest ... 5 = E, own description or general "
            "web page, weak for anything but identification")
    for (cons, kind), k in sorted(_groupby(
            [o for o in orgs.values() if o.get("match_admitted_constituency")],
            lambda o: (o["match_admitted_constituency"], o["class_kind_label"])).items()):
        add("5 admitted-NGO constituency vs kind", cons, kind, sum(_n(rows, o["match_case"]) for o in k),
            len(k), "", "the list is a registration fact (G2), not evidence; an independent check")
    for (rel, kind), k in sorted(_groupby(rows, lambda r: (r["clean_relation_clean"] or "(blank)",
                                                          r.get("class_kind_label") or "(none)")).items()):
        add("6 list Relation vs kind", rel, kind, len(k), len({r["clean_org_id"] for r in k}), "",
            "Relation is what the delegate declared to the UNFCCC")
    return out


def kind_or_reason(r: dict) -> str:
    """The kind label, or why there is none, in brackets."""
    if r.get("class_kind_label"):
        return r["class_kind_label"]
    if r.get("match_case"):
        return "(searched, not classified)"
    return f"({r['match_case_joined_by']})"


def _groupby(xs, key):
    g = defaultdict(list)
    for x in xs:
        g[key(x)].append(x)
    return g


def _n(rows, case):
    return sum(r.get("match_case") == case for r in rows)


def _write(path, rows, cols=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    cols = cols or list(dict.fromkeys(k for r in rows for k in r))
    with open(path, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def main() -> None:
    delegation = " ".join(sys.argv[1:]) or "Luxembourg"
    stem = delegation.lower().replace(" ", "-")
    rows = build(delegation)
    cols = list(dict.fromkeys(k for r in rows for k in r if not k.startswith("_")))
    wide = PRIVATE / f"delegates_{stem}_PROVISIONAL.csv"
    _write(wide, rows, cols)
    e = eda(rows)
    _write(R.OUT / f"review_eda_{stem}_PROVISIONAL.csv", e)
    print(f"{wide.relative_to(W.ROOT)}: {len(rows)} delegates, {len(cols)} columns; "
          f"eda: {len(e)} rows")


if __name__ == "__main__":
    main()
