"""Party delegations: what the published list tells us vs what the web search added. PROVISIONAL.

For every row of the Parties and Party overflow sheets, two kinds side by side:
  from_list    the name rules applied to the organisation as written (analysis.name_rules):
               what can be said from the published information alone.
  after_search the kind used in parties_kind: a classified record (web evidence + classifier)
               where one exists, otherwise the name rule.
Each row then gets a step:
  identified from list, confirmed   name rule and classified record agree
  identified from list, changed     the classified record gives a different kind
  identified from list only         no classified record (yet)
  gap filled by search              no kind from the list; the search identified one
  searched, still unknown           no kind from the list; the search could not settle it
  not yet searched                  no kind from the list and no classified record
Media goes with other; "unknown" or blank is "not identified" (as in parties_kind).
An overflow row whose person is also on the Party badge is counted once (rule D6).

Run from unfccc/: PYTHONPATH=src uv run python -I -m analysis.parties_kind_stages
Writes outputs/parties_kind_stages_by_country_PROVISIONAL.csv (one row per delegation and
badge) and outputs/parties_kind_stages_totals_PROVISIONAL.csv (counts only, no names).
"""
import json
from pathlib import Path

import pandas as pd

from analysis import name_rules as N
from analysis import parties_kind as PK
from analysis import parties_workbook as P
from analysis import review_workbook as W
from cleaning.clean import person_key

ROOT = Path(__file__).resolve().parents[2]
KINDS = ("public_sector", "business_and_commercial", "civil_society_and_other_non_state",
         "other", "not_identified")
STEPS = ("identified from list, confirmed", "identified from list, changed",
         "identified from list only", "gap filled by search", "searched, still unknown",
         "not yet searched")


def tidy(k: str) -> str:
    return PK.CHART_KIND.get(k or "", k or "not_identified")


def step(listed: str, searched: str, has_record: bool) -> str:
    if listed != "not_identified":
        if not has_record:
            return "identified from list only"
        return ("identified from list, confirmed" if searched == listed else
                "identified from list, changed")
    if not has_record:
        return "not yet searched"
    return "searched, still unknown" if searched == "not_identified" else "gap filled by search"


def labelled() -> pd.DataFrame:
    c = pd.read_csv(PK.RAW, dtype=str, keep_default_na=False, low_memory=False)
    delegates, orgs = W.build(None)
    by_org = {o["org_id"]: o for o in orgs}
    hits = {(d["badge_type"], int(d["sheet_row"])): d for d in delegates}
    out = []
    for sheet, badge in PK.SHEETS.items():
        p = c[c["sheet"] == sheet].reset_index(drop=True)
        for i, row in enumerate(p.to_dict("records"), start=1):
            hit = hits.get((badge, i))
            if hit and hit["Name"] != row["Name"]:
                raise ValueError(f"{badge} row {i} joins a different delegate")
            final = P.label(row, hit, by_org.get(hit["org_id"]) if hit else None)
            listed = tidy(N.kind(row["Home organization"], row.get("Nominated by", ""))[0])
            searched = tidy(final["org_kind"])
            rec = final["label_source"].startswith("classified record")
            org = by_org.get(hit["org_id"]) if hit else None
            book = json.loads((org or {}).get("record_json") or "{}").get("codebook", "")
            why = json.loads((org or {}).get("fossil_json") or "{}").get("unknown_class") or {}
            out.append({"delegation": row["Nominated by"].strip(), "badge": badge,
                        "from_list": listed, "after_search": searched,
                        "step": step(listed, searched, rec),
                        "fossil_tier": final["org_fossil_tier"] or "",
                        "fossil_confidence": final["org_fossil_confidence"] or "",
                        "org_id": final.get("_org_id", ""), "codebook": book if rec else "",
                        "fossil_unknown_class": why.get("label", "") if rec else "",
                        "key": person_key(row["Name"], row["Nominated by"])})
    d = pd.DataFrame(out)
    on_party = set(d.loc[d["badge"] == "Party", "key"].dropna())
    d = d[~((d["badge"] == "Party overflow") & d["key"].isin(on_party))]
    return d.drop(columns="key")


def by_country(d: pd.DataFrame) -> pd.DataFrame:
    parts = [d.groupby(["delegation", "badge"]).size().rename("delegates")]
    for col, tag in (("from_list", "list"), ("after_search", "search")):
        parts.append(pd.crosstab([d["delegation"], d["badge"]], d[col])
                     .reindex(columns=KINDS, fill_value=0).add_prefix(f"{tag}_"))
    parts.append(pd.crosstab([d["delegation"], d["badge"]], d["step"])
                 .reindex(columns=STEPS, fill_value=0))
    t = pd.concat(parts, axis=1).fillna(0).astype(int).reset_index()
    t["business_added_by_search"] = t["search_business_and_commercial"] - t[
        "list_business_and_commercial"]
    return t


SEARCHED = ("identified from list, confirmed", "identified from list, changed",
            "gap filled by search", "searched, still unknown")
STAGES = (("list", "list"), ("search", "after search"))


def searched_order(t: pd.DataFrame) -> list[str]:
    """Delegations the search has reached, most "not identified" (share) from the list first."""
    g = t.groupby("delegation").sum(numeric_only=True)
    g = g[g[list(SEARCHED)].sum(axis=1) > 0]
    return sorted(g.index, key=lambda d: (-g.at[d, "list_not_identified"] / g.at[d, "delegates"],
                                          -g.at[d, "delegates"], d))


def draw(t: pd.DataFrame, n_other: int, path: Path) -> None:
    """Two 100% bars per delegation, the kinds from the list and after the search; hatched =
    Party overflow badge. Colours and helpers as in parties_kind (wave_progress)."""
    import matplotlib.pyplot as plt  # noqa: F401  (backend set in wave_progress)
    from matplotlib.patches import Patch

    from analysis import wave_progress as WP
    order = searched_order(t)
    seg = [s for s in WP.KIND_SEG if s[0] in KINDS]
    fig, ax = WP._fig(len(order) * 2.6 + 1, width=9.0)
    y = 0.0
    for d in order:
        rows = t[t["delegation"] == d].set_index("badge")
        total = int(rows["delegates"].sum())
        name = PK.SHORT.get(d, d.split(" (")[0])
        ax.text(-21, y + 0.5, f"{name} ({total})", ha="right", va="center", fontsize=8,
                color=WP.INK, weight="bold")
        for tag, label in STAGES:
            left = 0.0
            for key, _, colour, ink in seg:
                for badge, hatched in (("Party", False), ("Party overflow", True)):
                    n = int(rows[f"{tag}_{key}"].get(badge, 0))
                    if n:
                        w = 100 * n / total
                        WP._seg(ax, y, left, w, colour, ink, n, hatched)
                        left += w
            ax.text(-2, y, label, ha="right", va="center", fontsize=7, color=WP.INK)
            y += 1
        add = int(rows["business_added_by_search"].sum())
        ax.text(101.5, y - 1, f"business {add:+d}" if add else "", ha="left", va="center",
                fontsize=7, color=WP.INK)
        y += 0.6
    ax.set_xlim(-48, 113)
    ax.set_ylim(y - 0.4, -0.7)
    handles = [Patch(facecolor=c, edgecolor=WP.SURFACE, label=lab) for _, lab, c, _ in seg]
    handles += WP._badge_legend()
    WP._finish(fig, ax, f"What the list tells us, and what the web search added: the "
                        f"{len(order)} delegations searched so far. PROVISIONAL",
               "List = kind from the name rules, using only the organisation as written on the "
               "published list.\nAfter search = kind from the web evidence and classifier where "
               "a record exists, otherwise the name rule.\nNumbers in the bars are delegates; "
               "hatched = Party overflow badge; a person on both badges is counted once. "
               "Right: change in business delegates.\n"
               f"The other {n_other} delegations have not been searched yet, so their two bars "
               "would be the same. Not checked by the expert.",
               path, handles, 2, (len(handles) + 1) // 2)


def main() -> None:
    d = labelled()
    t = by_country(d)
    out = ROOT / "outputs"
    t.to_csv(out / "parties_kind_stages_by_country_PROVISIONAL.csv", index=False)
    n_other = t["delegation"].nunique() - len(searched_order(t))
    draw(t, n_other, out / "parties_kind_stages_PROVISIONAL.png")
    tot = (pd.concat([d["from_list"].value_counts().rename("from_list"),
                      d["after_search"].value_counts().rename("after_search")], axis=1)
           .reindex(KINDS).fillna(0).astype(int))
    tot.index.name = "kind"
    tot.to_csv(out / "parties_kind_stages_totals_PROVISIONAL.csv")
    print(f"{len(d):,} delegates, {d['delegation'].nunique()} delegations")
    print(tot.to_string())
    print(d["step"].value_counts().reindex(STEPS).fillna(0).astype(int).to_string())
    print(pd.crosstab(d["from_list"], d["after_search"]).to_string())
    b = (t.groupby("delegation")[["list_business_and_commercial",
                                  "search_business_and_commercial"]].sum()
         .sort_values("search_business_and_commercial", ascending=False).head(10))
    print(b.to_string())


if __name__ == "__main__":
    main()
