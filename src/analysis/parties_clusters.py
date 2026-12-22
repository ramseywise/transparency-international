"""Party delegations grouped by similar patterns. PROVISIONAL, exploratory.

Two groupings, both from analysis.parties_kind_stages (Party and overflow badges, a person on
both counted once):

  declaration   what the published list says: the shares of public sector, business, civil
                society, other and "not stated" (no kind from the name rules). All delegations.
  constituency  who the identified delegates represent, after search where a search has run:
                the shares of public sector, business, civil society and other among delegates
                with a kind. Only the EU 27 and the EU delegation have search results so far, so
                for every other delegation this is the list's declared part only.

Method, fixed before looking at the results:
  - each delegation is a row of shares (0-1); Ward hierarchical clustering on those rows;
  - delegations with at least MIN_SIZE delegates (declaration) or MIN_SIZE identified
    delegates (constituency) form the groups; smaller ones join the nearest group centre
    afterwards and are flagged (assigned_after = 1), so a handful of people cannot make a group;
  - the number of groups is the k in K_RANGE with the highest mean silhouette (ties: fewer);
  - groups are numbered by size (1 = most delegations); their descriptions are computed from
    the group centre, not written by hand;
  - constituency_group 0 = no delegate identified at all, so no constituency (not a group; left
    out of the profiles).

Run from unfccc/: PYTHONPATH=src uv run python -I -m analysis.parties_clusters
Writes outputs/parties_clusters_PROVISIONAL.csv (one row per delegation, counts and groups,
no names of people), outputs/parties_cluster_profiles_PROVISIONAL.csv, the declaration x
constituency cross-table outputs/parties_cluster_matrix_PROVISIONAL.csv, three overview
charts and one chart per group with every member's two patterns
(parties_cluster_<grouping>_<n>_members_PROVISIONAL.png).
"""
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.cluster.hierarchy import fcluster, linkage
from scipy.spatial.distance import cdist, pdist, squareform

from analysis import parties_kind as PK
from analysis import parties_kind_stages as ST

ROOT = Path(__file__).resolve().parents[2]
MIN_SIZE = 10
K_RANGE = range(3, 9)
DECLARED = ("public_sector", "business_and_commercial", "civil_society_and_other_non_state",
            "other")
SHORT_KIND = {"public_sector": "public", "business_and_commercial": "business",
              "civil_society_and_other_non_state": "civil society", "other": "other",
              "not_identified": "not stated"}


def silhouette(x: np.ndarray, labels: np.ndarray) -> float:
    d = squareform(pdist(x))
    s = []
    for i, li in enumerate(labels):
        same = labels == li
        if same.sum() < 2:
            s.append(0.0)
            continue
        a = d[i, same].sum() / (same.sum() - 1)
        b = min(d[i, labels == lj].mean() for lj in set(labels) if lj != li)
        s.append((b - a) / max(a, b) if max(a, b) else 0.0)
    return float(np.mean(s))


def cluster(shares: pd.DataFrame, core: pd.Series) -> tuple[pd.Series, pd.Series, int, dict]:
    """(group per delegation, assigned_after flag, k, silhouette per k)."""
    x = shares[core].to_numpy()
    z = linkage(x, method="ward")
    scores = {k: silhouette(x, fcluster(z, k, "maxclust")) for k in K_RANGE}
    k = max(scores, key=lambda k: (round(scores[k], 3), -k))
    lab = pd.Series(fcluster(z, k, "maxclust"), index=shares.index[core])
    centres = shares[core].groupby(lab).mean()
    rest = shares[~core]
    if len(rest):
        near = cdist(rest.to_numpy(), centres.to_numpy()).argmin(axis=1)
        lab = pd.concat([lab, pd.Series(centres.index[near], index=rest.index)])
    rank = {g: i + 1 for i, g in enumerate(lab.value_counts().sort_index()
                                           .sort_values(ascending=False, kind="stable").index)}
    lab = lab.map(rank).reindex(shares.index)
    return lab, (~core).astype(int), k, scores


def describe(centre: pd.Series) -> str:
    """'not stated 62% · public 25% · business 7%': the parts of 5% or more, largest first."""
    parts = [f"{SHORT_KIND[k]} {100 * v:.0f}%" for k, v in
             centre.sort_values(ascending=False).items() if v >= 0.05]
    return " · ".join(parts)


def tables(d: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    n = d.groupby("delegation").size().rename("delegates")
    lst = pd.crosstab(d["delegation"], d["from_list"]).reindex(columns=ST.KINDS, fill_value=0)
    aft = pd.crosstab(d["delegation"], d["after_search"]).reindex(columns=ST.KINDS, fill_value=0)
    searched = d[d["step"].isin(ST.SEARCHED)].groupby("delegation").size()
    t = pd.concat([n, lst.add_prefix("list_"), aft.add_prefix("search_")], axis=1)
    t["searched_delegates"] = searched.reindex(t.index, fill_value=0).astype(int)
    t["identified_after"] = t[[f"search_{k}" for k in DECLARED]].sum(axis=1)

    dec = lst.div(n, axis=0)
    t["declaration_group"], t["declaration_assigned_after"], kd, sd = cluster(
        dec, n >= MIN_SIZE)
    ok = t["identified_after"] > 0
    con = aft.loc[ok, list(DECLARED)].div(t.loc[ok, "identified_after"], axis=0)
    g, a, kc, sc = cluster(con, t.loc[ok, "identified_after"] >= MIN_SIZE)
    t["constituency_group"], t["constituency_assigned_after"] = g, a
    t[["constituency_group", "constituency_assigned_after"]] = (
        t[["constituency_group", "constituency_assigned_after"]].fillna(0).astype(int))

    prof = []
    for name, shares, col, k, s in (("declaration", dec, "declaration_group", kd, sd),
                                    ("constituency", con, "constituency_group", kc, sc)):
        print(f"{name}: k = {k}; silhouette " +
              ", ".join(f"{kk}: {v:.3f}" for kk, v in s.items()))
        for grp, members in t.loc[shares.index].groupby(col):
            centre = shares.loc[members.index].mean()
            prof.append({"grouping": name, "group": int(grp), "k": k,
                         "delegations": len(members), "delegates": int(members["delegates"].sum()),
                         "assigned_after": int(members[f"{name}_assigned_after"].sum()),
                         "searched_delegations": int((members["searched_delegates"] > 0).sum()),
                         "profile": describe(centre)}
                        | {f"mean_{SHORT_KIND[c]}": round(100 * v, 1) for c, v in centre.items()})
    return t.reset_index(names="delegation"), pd.DataFrame(prof)


def main() -> None:
    from analysis import parties_clusters_chart as CH
    t, prof = tables(ST.labelled())
    out = ROOT / "outputs"
    t.to_csv(out / "parties_clusters_PROVISIONAL.csv", index=False)
    prof.to_csv(out / "parties_cluster_profiles_PROVISIONAL.csv", index=False)
    with pd.option_context("display.width", 200, "display.max_colwidth", 80):
        print(prof.drop(columns="k").to_string(index=False))
    t["label"] = t["delegation"].map(lambda x: PK.SHORT.get(x, x.split(" (")[0]))
    CH.draw_groups(t, prof, "declaration", out / "parties_declaration_groups_PROVISIONAL.png")
    CH.draw_groups(t, prof, "constituency", out / "parties_constituency_groups_PROVISIONAL.png")
    x = pd.crosstab(t["declaration_group"], t["constituency_group"], margins=True)
    x.to_csv(out / "parties_cluster_matrix_PROVISIONAL.csv")
    print(x.to_string())
    CH.draw_matrix(t, prof, out / "parties_cluster_matrix_PROVISIONAL.png")
    for name in ("declaration", "constituency"):
        for g in sorted(x for x in t[f"{name}_group"].unique() if x):
            CH.draw_members(t, prof, name, g,
                            out / f"parties_cluster_{name}_{g}_members_PROVISIONAL.png")


if __name__ == "__main__":
    main()
