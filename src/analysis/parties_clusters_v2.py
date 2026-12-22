"""Party delegations in six groups by fixed thresholds (version 2 preview). PROVISIONAL.

Same counts as analysis.parties_clusters, but the groups come from rules instead of Ward
clustering (set by Ramsey 2026-11-29 after seeing the v1 clusters; logged in docs/decisions.md):

  constituency  among identified delegates (after search where one ran):
                  high business        business share > 15%
                  high civil society   otherwise, civil society share > 15%
                  high public          otherwise
                business is checked first, so a delegation above 15% on both counts as business;
                group 0 = nobody identified (left out).
  declaration   among all delegates, from the published list:
                  mostly declared      the list places 80% or more of the delegates in a kind
                  less declared        otherwise
                (80% chosen 2026-11-29 after comparing 50, 60, 70, 75 and 80%: the top row
                should hold delegations whose list already shows what the search finds; at
                50-60% the declared business share in both rows was about the same)

Run from unfccc/: PYTHONPATH=src uv run python -I -m analysis.parties_clusters_v2
Writes outputs/parties_clusters_v2_PROVISIONAL.csv (one row per delegation, no names of people),
the cell counts outputs/parties_cluster_matrix_v2_PROVISIONAL.csv and the chart
outputs/parties_cluster_matrix_v2_PROVISIONAL.png.
"""
from pathlib import Path

import pandas as pd

from analysis import parties_clusters as C
from analysis import parties_kind as PK
from analysis import parties_kind_stages as ST

ROOT = Path(__file__).resolve().parents[2]
HIGH = 0.15        # business or civil society share among identified delegates
DECLARED = 0.80   # share of all delegates the list places in a kind
CONSTITUENCY = {1: "High public", 2: "High business", 3: "High civil society"}
DECLARATION = {1: "Mostly declared", 2: "Less declared"}


def constituency(business: float, civil: float, identified: int) -> int:
    if identified == 0:
        return 0
    if business > HIGH:
        return 2
    return 3 if civil > HIGH else 1


def declaration(declared: float) -> int:
    return 1 if declared >= DECLARED else 2


def groups(t: pd.DataFrame) -> pd.DataFrame:
    t = t.copy()
    ida = t["identified_after"].where(t["identified_after"] > 0)
    b = (t["search_business_and_commercial"] / ida).fillna(0)
    c = (t["search_civil_society_and_other_non_state"] / ida).fillna(0)
    t["constituency_group"] = [constituency(x, y, n)
                               for x, y, n in zip(b, c, t["identified_after"])]
    t["declaration_group"] = (1 - t["list_not_identified"] / t["delegates"]).map(declaration)
    t["both_above_15"] = ((b > HIGH) & (c > HIGH)).astype(int)
    t["few_identified"] = ((t["identified_after"] > 0) &
                           (t["identified_after"] < C.MIN_SIZE)).astype(int)
    return t


def profiles(t: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for name, col, kinds, denom in (
            ("declaration", "declaration_group", ST.KINDS, "delegates"),
            ("constituency", "constituency_group", C.DECLARED, "identified_after")):
        for g, m in t[t[col] > 0].groupby(col):
            s = m[[f"{'list' if name == 'declaration' else 'search'}_{k}" for k in kinds]]
            centre = s.div(m[denom], axis=0).mean().set_axis(list(kinds))
            rows.append({"grouping": name, "group": int(g), "delegations": len(m),
                         "delegates": int(m["delegates"].sum()),
                         "profile": C.describe(centre)})
    return pd.DataFrame(rows)


def main() -> None:
    from analysis import parties_clusters_chart as CH
    t, _ = C.tables(ST.labelled())
    t = groups(t.drop(columns=["declaration_group", "constituency_group",
                               "declaration_assigned_after", "constituency_assigned_after"]))
    t["label"] = t["delegation"].map(lambda x: PK.SHORT.get(x, x.split(" (")[0]))
    out = ROOT / "outputs"
    t.drop(columns="label").to_csv(out / "parties_clusters_v2_PROVISIONAL.csv", index=False)
    x = pd.crosstab(t["declaration_group"].map(DECLARATION),
                    t["constituency_group"].map(CONSTITUENCY | {0: "nobody identified"}),
                    margins=True)
    x.to_csv(out / "parties_cluster_matrix_v2_PROVISIONAL.csv")
    print(x.to_string())
    print(f"both above 15%: {t['both_above_15'].sum()}; under {C.MIN_SIZE} identified: "
          f"{t['few_identified'].sum()}")
    names = ({("constituency", k): v for k, v in CONSTITUENCY.items()} |
             {("declaration", k): v for k, v in DECLARATION.items()})
    shown = int((t["constituency_group"] > 0).sum())
    CH.draw_matrix(
        t, profiles(t), out / "parties_cluster_matrix_v2_PROVISIONAL.png", names,
        f"Version 2 preview: six groups by fixed thresholds, {shown} Party delegations. "
        "PROVISIONAL",
        "Columns, among identified delegates: high business = business over 15%; high civil "
        "society = otherwise civil society over 15%; high public = the rest "
        f"({t['both_above_15'].sum()} delegations over 15% on both are counted as business).\n"
        "Rows, among all delegates: mostly declared = the list places 80% or more of them "
        f"in a kind; less declared = under 80%. Thresholds set by Ramsey 2026-11-29 after seeing the v1 groups (decisions.md); "
        f"{t['few_identified'].sum()} delegations have under {C.MIN_SIZE} identified "
        "delegates.", "parties_clusters_v2_PROVISIONAL.csv", margins=False)


if __name__ == "__main__":
    main()
