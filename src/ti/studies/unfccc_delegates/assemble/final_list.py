"""Build the delegate table for the FINAL COP31 on-site list (Parties + Party overflow) and carry over the
labels made on the provisional list.

Nothing is searched and nothing is classified here. A label reaches a final-list row only by matching it to a
labelled row of the provisional list; the match method and its confidence sit beside every carried value.
A blank or unusable organisation is never filled in: an organisation found for the same name and nominating
Party on an earlier COP list is written in separate `earlier_*` columns.

Reads   data/raw/COP31_Onsite_FLOP.xlsx (never written), the provisional labelled table (outputs/paper/figures_v18.py),
        data/processed/delegates.parquet, data/raw COP28/29/30 on-site lists.
Writes  data/processed/delegates_working.csv, outputs/final-list/*.csv, outputs/review-lists/10_final_list_unknown_entities.csv
        and 11_final_list_proposed_neither.csv
Run     uv run python -I -m ti.studies.unfccc_delegates.assemble.final_list      (from the study folder)
Prints counts only, never names. Provisional: not independently checked.
"""

from __future__ import annotations

import contextlib
import io
import json
import re
import runpy
import sys
import unicodedata
import warnings
from pathlib import Path

import pandas as pd

from ti.studies.unfccc_delegates import tables
from ti.studies.unfccc_delegates.lookups import one_pass as OP
from ti.studies.unfccc_delegates.prepare.clean import (
    COUNTRY_ALIASES,
    RAW_COLUMNS,
    add_row_ids,
    clean_series_steps,
    load_party_sheets,
    person_key,
)
from ti.studies.unfccc_delegates.prepare.orgs import (
    is_country_scoped,
    no_org_reason,
    normalise_org_name,
)
from ti.studies.unfccc_delegates.rules import name_rules as N

warnings.simplefilter("ignore")

FINAL = Path("data/raw/COP31_Onsite_FLOP.xlsx")
EARLIER = [
    (30, "data/raw/COP30_Onsite_FLOP.xlsx"),
    (29, "data/raw/COP29_FLOP_On-site.xlsx"),
    (28, "data/raw/COP28%20FLOP%20On-site.xlsx"),
]
OUT = Path("outputs/final-list")
BIZ = "business_and_commercial"
LABELS = ["kind", "sector", "energy", "energy9", "tier", "basis", "identified_by", "kind_method"]
# Sectors that are not energy production or supply. Finance is kept apart: the draft tier 3 rule may reach it.
OTHER_SECTORS = {"services", "industry", "associations", "holding"}


def loose(org: str) -> str:
    """Looser organisation key: accents, case, punctuation, legal endings and word order removed."""
    return " ".join(sorted(set(normalise_org_name(org).split())))


def name_key(name: str, nominator: str) -> str:
    """Name + nominating Party key used against earlier lists (same rule as outputs/paper/earlier_cops_match.py)."""

    def n(s):
        s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
        s = re.sub(r"^(mr|ms|mrs|dr|sr|sra|h\.?e\.?|prof|mme|m)\.?\s+", "", s.strip())
        return " ".join(sorted(re.sub(r"[^a-z ]", " ", s).split()))

    return n(name) + "|" + n(nominator)


def evidence(js: str) -> dict:
    """Flatten the stored evidence record of one provisional row into review columns."""
    out = dict.fromkeys(
        [
            "matched_entity_search",
            "kind_confidence",
            "kind_rule",
            "kind_source_url",
            "kind_quote",
            "sector_code",
            "sector_basis",
            "sector_source_url",
            "fossil_result",
            "fossil_link",
            "fossil_confidence",
            "fossil_rule",
            "fossil_source_url",
            "fossil_quote",
            "tier_source_url",
            "tier_quote",
        ],
        "",
    )
    if not isinstance(js, str) or not js:
        return out
    try:
        r = json.loads(js)
    except ValueError:
        return out
    k, s, f = r.get("kind") or {}, r.get("sector") or {}, r.get("fossil") or {}
    out["matched_entity_search"] = (r.get("search") or {}).get("matched_entity", "") or ""
    out.update(
        kind_confidence=k.get("confidence", ""),
        kind_rule=k.get("rule", ""),
        kind_source_url=k.get("source_url", ""),
        kind_quote=k.get("quote", ""),
        sector_code=s.get("value", ""),
        sector_basis=s.get("basis", ""),
        sector_source_url=s.get("source_url", ""),
        fossil_result=f.get("value", ""),
    )
    lk = f.get("link_kind") or {}
    out.update(
        fossil_link=lk.get("label", ""),
        fossil_confidence=lk.get("confidence", ""),
        fossil_rule=lk.get("rule", ""),
        fossil_source_url=lk.get("source_url", ""),
        fossil_quote=lk.get("quote", ""),
    )
    met = [
        (t, v)
        for t, v in (f.get("by_tier") or {}).items()
        if isinstance(v, dict) and v.get("label") == "met"
    ]
    out["tier_source_url"] = " | ".join(
        f"{t}: {v.get('source_url', '')}" for t, v in met if v.get("source_url")
    )
    out["tier_quote"] = " | ".join(f"{t}: {v.get('quote', '')}" for t, v in met if v.get("quote"))
    return {k: ("" if v is None else str(v)) for k, v in out.items()}


def proposed(energy: str, energy9: str, sector: str) -> str:
    """Proposed reading of the open group, beside the strict label. A proposal only: not approved."""
    if energy != "open":
        return energy
    if "evidence of neither" in energy9:
        return "proposed neither: search evidence points to another activity"
    if "own line" in energy9:
        if sector == "finance":
            return "proposed neither, pending the tier 3 rule: finance"
        if sector in OTHER_SECTORS:
            return f"proposed neither: other sector ({sector})"
        return "open: sector not established"
    if "confirm" in energy9:
        return "open: label to confirm"
    return "open: still unknown"


PROVISIONAL_SCRIPT = Path("outputs/paper/figures_v18.py")


def load_provisional() -> pd.DataFrame:
    if not PROVISIONAL_SCRIPT.exists():
        # The script was retired with draft v18 and was never in the repository, so this stage cannot be
        # run again from a fresh copy. What it wrote (data/processed/delegates_working.csv) is the input of
        # every later stage and is kept; rebuilding it needs the script restored or this step rewritten.
        raise SystemExit(
            f"final_list cannot run: it reads the provisional labels from {PROVISIONAL_SCRIPT}, which was "
            "retired with draft v18 and is not in this workspace. Nothing was written."
        )
    sys.argv = ["x"]
    with contextlib.redirect_stdout(io.StringIO()):
        d = runpy.run_path(str(PROVISIONAL_SCRIPT))["d"]
    dp = pd.read_parquet(tables.CLEANED)
    dp["badge"] = dp.badge_type.replace({"Party overflow": "overflow"})
    d = d.merge(
        dp[["badge", "sheet_row", "person_key", "org_id", "org_canonical_name"]],
        on=["badge", "sheet_row"],
        how="left",
    )
    return d


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    prov = load_provisional()

    # ---- final list, cleaned with the study's own rules ---------------------------------------------------
    f = add_row_ids(load_party_sheets(FINAL), RAW_COLUMNS)
    for col, new in {
        "Nominated by": "nominated_by_clean",
        "Home organization": "home_org_clean",
    }.items():
        f[new] = clean_series_steps(f[col])["final"]
    f["person_key"] = [
        person_key(n, c) for n, c in zip(f["Name"], f["nominated_by_clean"], strict=False)
    ]
    party = set(f.loc[f.badge_type == "Party", "person_key"].dropna())
    f["dup_on_party_badge"] = (f.badge_type == "Party overflow") & f.person_key.isin(party)
    f["counted_once"] = ~f.dup_on_party_badge
    ckeys = {
        normalise_org_name(x, strip_legal=False)
        for x in set(f["Nominated by"].dropna()) | set(COUNTRY_ALIASES)
    }
    f["no_org_reason"] = [
        no_org_reason(c, r, ckeys)
        for c, r in zip(f.home_org_clean, f["Home organization"], strict=False)
    ]
    org = f["Home organization"].fillna("").astype(str)
    f["k"] = [OP.key(a, o) for a, o in zip(f.nominated_by_clean, org, strict=False)]
    f["loose"] = [loose(o) for o in org]
    f["pk_k"] = f.person_key.fillna("") + "|" + f.k

    # ---- provisional look-up tables -------------------------------------------------------------------------
    prov["loose"] = [loose(o) for o in prov["Home organization"].fillna("").astype(str)]
    prov["pk_k"] = prov.person_key.fillna("") + "|" + prov.k
    carry = LABELS + ["review_json", "org_id", "org_canonical_name", "Home organization"]
    sig = prov[["kind", "sector", "energy", "tier"]].astype(str).agg("|".join, axis=1)
    prov["sig"] = sig
    row_tab = prov[prov.person_key.notna()].drop_duplicates("pk_k").set_index("pk_k")
    k_n = prov.groupby("k").sig.nunique()
    k_tab = prov.drop_duplicates("k").set_index("k")
    # looser spelling inside the same delegation: usable only when it points to one labelled result
    prov["dl"] = prov.delegation + "|" + prov.loose
    dl_n = prov.groupby("dl").sig.nunique()
    dl_tab = prov.drop_duplicates("dl").set_index("dl")
    # same name under another delegation: only bodies that are not country-scoped, one labelled result everywhere
    gl_n = prov.groupby("loose").sig.nunique()
    gl_tab = prov.drop_duplicates("loose").set_index("loose")

    method, conf, src = [], [], []
    for r in f.itertuples():
        dl = f"{r.nominated_by_clean}|{r.loose}"
        if r.person_key and r.pk_k in row_tab.index:
            method.append("same person, same delegation, same organisation as written")
            conf.append("high")
            src.append(row_tab.loc[r.pk_k])
        elif r.no_org_reason is not None and not pd.isna(r.no_org_reason):
            method.append("no usable organisation on the final list")
            conf.append("")
            src.append(None)
        elif r.k in k_tab.index and k_n[r.k] == 1:
            method.append("same delegation, same organisation as written")
            conf.append("high")
            src.append(k_tab.loc[r.k])
        elif r.k in k_tab.index:
            method.append(
                "same delegation and organisation, but its provisional rows carry different labels"
            )
            conf.append("review")
            src.append(None)
        elif r.loose and dl in dl_tab.index and dl_n[dl] == 1:
            method.append("same delegation, looser spelling of the organisation")
            conf.append("medium")
            src.append(dl_tab.loc[dl])
        elif (
            r.loose
            and len(r.loose.split()) >= 2
            and r.loose in gl_tab.index
            and gl_n[r.loose] == 1
            and not is_country_scoped(normalise_org_name(org[r.Index]))
        ):
            method.append("same organisation name under another delegation")
            conf.append("low")
            src.append(gl_tab.loc[r.loose])
        else:
            method.append("not on the provisional list")
            conf.append("")
            src.append(None)
    f["match_method"], f["match_confidence"] = method, conf
    for c in carry:
        f["prov_" + c if c == "Home organization" else c] = [
            ("" if s is None or pd.isna(s[c]) else s[c]) for s in src
        ]
    ev = pd.DataFrame([evidence(j) for j in f.review_json])
    f = pd.concat([f.reset_index(drop=True), ev], axis=1)

    matched = f.kind != ""
    f["matched_entity"] = f.matched_entity_search.where(
        f.matched_entity_search != "", f.org_canonical_name
    )
    f.loc[~matched, "matched_entity"] = ""
    f["energy_category_proposed"] = [
        proposed(e, e9, s) if e else ""
        for e, e9, s in zip(f.energy, f.energy9, f.sector, strict=False)
    ]
    f.loc[f.kind != BIZ, "energy_category_proposed"] = ""
    tie = f.energy.astype(str).str.contains("tier", case=False)
    has_url = (f.fossil_source_url != "") | (f.tier_source_url != "")
    f["review_fossil_tie"] = ""
    f.loc[tie & has_url, "review_fossil_tie"] = "yes: tie with a source to check"
    f.loc[tie & ~has_url, "review_fossil_tie"] = "yes: tie without a stored source"

    # ---- organisation from earlier COP lists, for rows with no usable organisation ------------------------------
    past = []
    for cop, path in EARLIER:
        if not Path(path).exists():
            continue
        for sh, t in pd.read_excel(path, sheet_name=None, dtype=str).items():
            t = t.rename(
                columns={"Nominator": "Nominated by", "Organization": "Home organization"}
            )  # COP28 headers
            if not {"Nominated by", "Name", "Home organization"} <= set(t.columns):
                continue
            t = t.fillna("")
            past.append(
                pd.DataFrame(
                    {
                        "nk": [
                            name_key(a, b) for a, b in zip(t.Name, t["Nominated by"], strict=False)
                        ],
                        "org": t["Home organization"].str.strip(),
                        "cop": cop,
                        "sheet": sh,
                    }
                )
            )
    past = pd.concat(past)
    past_all = past[past.nk.str.split("|").str[0] != ""]
    past = past_all[~past_all.org.map(N.is_placeholder) & (past_all.org != "")]
    repeated = set(map(tuple, past_all.groupby(["cop", "nk"]).size().loc[lambda s: s > 1].index))
    by = {k: g.sort_values("cop", ascending=False) for k, g in past.groupby("nk")}
    f["nk"] = [
        name_key(a, b)
        for a, b in zip(f.Name.fillna(""), f["Nominated by"].fillna(""), strict=False)
    ]
    attended = past_all.groupby("nk").cop.agg(lambda s: " ".join(str(c) for c in sorted(set(s))))
    f["earlier_cops_same_name_and_party"] = f.nk.map(attended).fillna("")
    cols = {
        c: []
        for c in [
            "earlier_organisation",
            "earlier_cop",
            "earlier_years",
            "earlier_agree",
            "earlier_confidence",
            "earlier_namesake_risk",
            "earlier_method",
        ]
    }
    need = f.no_org_reason.notna()
    for r in f.itertuples():
        g = by.get(r.nk) if need[r.Index] else None
        if g is None:
            for c in cols:
                cols[c].append("")
            continue
        top = g.iloc[0]
        agree = len({loose(o) for o in g.org}) == 1
        years = g.cop.nunique()
        ntok = len(r.nk.split("|")[0].split())
        risk = (top.cop, r.nk) in repeated
        cols["earlier_organisation"].append(top.org)
        cols["earlier_cop"].append(int(top.cop))
        cols["earlier_years"].append(years)
        cols["earlier_agree"].append("yes" if agree else "no")
        cols["earlier_confidence"].append(
            "medium" if ((years >= 2 and agree) or ntok >= 3) and not risk else "low"
        )
        cols["earlier_namesake_risk"].append("yes" if risk else "no")
        cols["earlier_method"].append(
            "same name + same nominating Party on an earlier on-site list"
        )
    for c, v in cols.items():
        f[c] = v
    # what the earlier organisation would be labelled, if the same delegation used it on the provisional list
    ek = [
        OP.key(a, o) if o else ""
        for a, o in zip(f.nominated_by_clean, f.earlier_organisation, strict=False)
    ]
    f["kind_if_earlier_organisation"] = [
        k_tab.kind.get(k, "") if k and k_n.get(k, 0) == 1 else "" for k in ek
    ]
    f["energy_if_earlier_organisation"] = [
        k_tab.energy.get(k, "") if k and k_n.get(k, 0) == 1 else "" for k in ek
    ]
    f.loc[f.kind_if_earlier_organisation != BIZ, "energy_if_earlier_organisation"] = ""

    # ---- write the delegate table ---------------------------------------------------------------------------------
    order = (
        ["row_id", "badge_type", "sheet_row"]
        + RAW_COLUMNS
        + [
            "counted_once",
            "no_org_reason",
            "match_method",
            "match_confidence",
            "matched_entity",
            "org_id",
            "prov_Home organization",
            "kind",
            "kind_method",
            "identified_by",
            "sector",
            "energy",
            "energy_category_proposed",
            "tier",
            "basis",
            "review_fossil_tie",
            "fossil_result",
            "fossil_link",
            "fossil_confidence",
            "fossil_rule",
            "fossil_source_url",
            "fossil_quote",
            "tier_source_url",
            "tier_quote",
            "kind_confidence",
            "kind_rule",
            "kind_source_url",
            "kind_quote",
            "sector_code",
            "sector_basis",
            "sector_source_url",
            "earlier_cops_same_name_and_party",
            "earlier_organisation",
            "earlier_cop",
            "earlier_years",
            "earlier_agree",
            "earlier_confidence",
            "earlier_namesake_risk",
            "earlier_method",
            "kind_if_earlier_organisation",
            "energy_if_earlier_organisation",
        ]
    )
    out = f[order].rename(
        columns={
            "energy": "energy_category",
            "prov_Home organization": "organisation_on_provisional_list",
            "sector": "business_sector",
            "tier": "fossil_tier",
        }
    )
    out.to_csv(tables.WORKING, index=False, encoding="utf-8-sig")

    # ---- summary tables (counts only) ---------------------------------------------------------------------------------
    def vc(s, name):
        t = (
            s.replace("", "(none)")
            .value_counts()
            .rename("delegates")
            .rename_axis(name)
            .reset_index()
        )
        t["pct"] = (100 * t.delegates / len(s)).round(1)
        return t

    pk_prov = set(prov.person_key.dropna())
    tot = pd.DataFrame(
        [
            ("final list rows, Parties", int((f.badge_type == "Party").sum())),
            ("final list rows, Party overflow", int((f.badge_type == "Party overflow").sum())),
            ("final list rows, both sheets", len(f)),
            ("provisional list rows used for draft v18", len(prov)),
            (
                "final rows whose person (name + Party) was on the provisional list",
                int(f.person_key.isin(pk_prov).sum()),
            ),
            (
                "final rows whose person was not on the provisional list",
                int((~f.person_key.isin(pk_prov)).sum()),
            ),
            (
                "provisional rows whose person is not on the final list",
                int((~prov.person_key.isin(set(f.person_key.dropna()))).sum()),
            ),
            ("final rows with a label carried over", int(matched.sum())),
            ("final rows with no usable organisation", int(f.no_org_reason.notna().sum())),
            (
                "final rows with an organisation not on the provisional list",
                int((f.match_method == "not on the provisional list").sum()),
            ),
            (
                "distinct organisations not on the provisional list (delegation + name)",
                int(f.loc[f.match_method == "not on the provisional list", "k"].nunique()),
            ),
            (
                "rows with no usable organisation and an organisation on an earlier list",
                int((f.earlier_organisation != "").sum()),
            ),
            ("business delegates (carried labels)", int((f.kind == BIZ).sum())),
        ],
        columns=["measure", "value"],
    )
    tot.to_csv(OUT / "totals.csv", index=False)
    vc(f.match_method, "match_method").to_csv(OUT / "match_method.csv", index=False)
    vc(f.kind, "kind").to_csv(OUT / "kind.csv", index=False)
    b = f[f.kind == BIZ]
    vc(b.energy, "energy_category").to_csv(OUT / "business_energy_strict.csv", index=False)
    vc(b.energy_category_proposed, "energy_category_proposed").to_csv(
        OUT / "business_energy_proposed.csv", index=False
    )
    pd.crosstab(b.sector.replace("", "(none)"), b.energy_category_proposed).to_csv(
        OUT / "business_sector_by_proposed.csv"
    )
    e = f[f.earlier_organisation != ""]
    pd.crosstab(e.earlier_cop, [e.earlier_confidence, e.earlier_namesake_risk]).to_csv(
        OUT / "earlier_cops_match.csv"
    )
    vc(f.review_fossil_tie, "review_fossil_tie").to_csv(
        OUT / "fossil_ties_to_review.csv", index=False
    )

    # ---- unknown entities, organisation level ----------------------------------------------------------------------
    with open("data/processed/one-pass/held_keys.json") as fh:
        held = json.load(fh)
    held_keys = {h["key"] for h in held.get("held", [])}
    known = set()
    for name in [
        "2_organisations_unknown_kind",
        "3_businesses_no_energy_evidence",
        "4_look_up_queue",
    ]:
        t = pd.read_csv(f"outputs/review-lists/{name}.csv", dtype=str).fillna("")
        known |= {k for cell in t.lookup_keys for k in re.split(r"[;,| ]+", cell) if k}

    def why(r):
        if r.match_method == "not on the provisional list":
            return "new on the final list: never looked up"
        if r.match_confidence == "review":
            return "provisional rows of this organisation carry different labels"
        if r.kind == "unknown":
            return "kind unknown"
        if r.kind == BIZ and r.energy_category_proposed.startswith("open"):
            return "business, fossil question " + r.energy_category_proposed
        if r.kind == BIZ and r.energy_category_proposed.startswith("proposed neither"):
            return "business, " + r.energy_category_proposed + " (to confirm)"
        return ""

    u = f[f.no_org_reason.isna()].copy()
    u["what_is_unknown"] = [why(r) for r in u.itertuples()]
    u = u[u.what_is_unknown != ""]
    g = u.groupby("k")
    ent = (
        pd.DataFrame(
            {
                "organisation": g["Home organization"].agg(lambda s: s.value_counts().index[0]),
                "delegation": g.nominated_by_clean.first(),
                "delegates": g.size(),
                "delegates_counted_once": g.counted_once.sum().astype(int),
                "what_is_unknown": g.what_is_unknown.first(),
                "kind": g.kind.first(),
                "business_sector": g.sector.first(),
                "energy_category": g.energy.first(),
                "energy_category_proposed": g.energy_category_proposed.first(),
                "match_method": g.match_method.first(),
            }
        )
        .reset_index()
        .rename(columns={"k": "lookup_key"})
    )
    ent["already_on_lists_2_3_4"] = ent.lookup_key.isin(known).map({True: "yes", False: "no"})
    ent["held_never_send"] = ent.lookup_key.isin(held_keys).map({True: "yes", False: ""})
    ent = ent.sort_values(["what_is_unknown", "delegates"], ascending=[True, False])
    neither = ent.what_is_unknown.str.contains("proposed neither")
    ent[~neither].to_csv(
        "outputs/review-lists/10_final_list_unknown_entities.csv", index=False, encoding="utf-8-sig"
    )
    ent[neither].to_csv(
        "outputs/review-lists/11_final_list_proposed_neither.csv", index=False, encoding="utf-8-sig"
    )
    s = (
        ent.groupby("what_is_unknown")
        .agg(
            organisations=("lookup_key", "size"),
            delegates=("delegates", "sum"),
            new_to_lists_2_3_4=("already_on_lists_2_3_4", lambda x: int((x == "no").sum())),
        )
        .reset_index()
    )
    s.to_csv(OUT / "unknown_entities_summary.csv", index=False)

    for name in [
        "totals",
        "match_method",
        "kind",
        "business_energy_strict",
        "business_energy_proposed",
        "business_sector_by_proposed",
        "earlier_cops_match",
        "fossil_ties_to_review",
        "unknown_entities_summary",
    ]:
        print(f"\n== {name}\n" + pd.read_csv(OUT / f"{name}.csv").to_string(index=False))


if __name__ == "__main__":
    main()
