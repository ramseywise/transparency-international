"""High business Party delegations ranked by how far the business share rises from the list
to the identified delegates, searched and unsearched delegations apart. PROVISIONAL, exploratory.

From analysis.parties_clusters_v2 (thresholds of decisions.md, 2026-11-29), the delegations in
the high business column (both declaration rows). For each:
  declared    business delegates on the published list / all delegates
  identified  business delegates after search / identified delegates (after search where one
              ran; elsewhere the list's identified part only)
  rise        identified - declared, in percentage points; the ranking, within each group
  found       business delegates the search added (identified business - list business)
Where no search ran (every delegation outside the EU 27 and the EU delegation, so far) the
rise comes only from leaving out the delegates the list does not place: it shows how much the
list hides if the unplaced delegates are like the placed ones, not what a search found.

Run from unfccc/: PYTHONPATH=src uv run python -I -m analysis.parties_business_gap
Writes outputs/parties_business_gap_PROVISIONAL.csv (one row per delegation, no names of
people) and the chart outputs/parties_business_gap_PROVISIONAL.png.
"""
from pathlib import Path

import pandas as pd

from analysis import parties_clusters_v2 as V2
from analysis import parties_kind as PK

ROOT = Path(__file__).resolve().parents[2]


def gap(t: pd.DataFrame) -> pd.DataFrame:
    """The high business delegations with declared, identified, rise and found; searched
    delegations first, then by largest rise (then more delegates first)."""
    b = t[t["constituency_group"] == 2].copy()
    b["declared"] = b["list_business_and_commercial"] / b["delegates"]
    b["identified"] = b["search_business_and_commercial"] / b["identified_after"]
    b["rise"] = b["identified"] - b["declared"]
    b["found"] = b["search_business_and_commercial"] - b["list_business_and_commercial"]
    b["row"] = b["declaration_group"].map(V2.DECLARATION)
    b["searched"] = b["searched_delegates"] > 0
    return b.sort_values(["searched", "rise", "delegates"], ascending=[False, False, False])


HIGH = 20  # business share treated as high on the chart (Ramsey, 2026-11-29); display only


def draw(b: pd.DataFrame, path: Path) -> None:
    from matplotlib.lines import Line2D

    from analysis import wave_progress as WP
    grey, green = "#9a9890", WP.GREEN
    top = 10 * -(-100 * b["identified"].max() // 10)
    groups = [(True, "Web search ran: the rise is business delegates the search found"),
              (False, "No search yet: the rise is an estimate, if the unplaced delegates are "
                      "like the placed ones")]
    rows, y = [], 0          # (y, record) for each delegation; headers take a row each
    heads = []
    for searched, label in groups:
        g = b[b["searched"] == searched]
        if g.empty:
            continue
        heads.append((y, f"{label} ({len(g)})"))
        y += 1
        for r in g.itertuples():
            rows.append((y, r))
            y += 1
        y += 0.6
    n = y
    fig, ax = WP._fig(int(n) + 2, width=8.6)
    ax.fill_betweenx([-1.3, n - 0.9], HIGH, top, color="#f1efe8", zorder=0, lw=0)
    ax.text(HIGH + 0.6, -0.9, f"{HIGH}% or more: high", ha="left", va="center", fontsize=6.5,
            color=WP.MUTED)
    for x in range(0, int(top) + 1, 10):
        ax.plot([x, x], [-0.5, n - 0.9], color="#e4e2da", lw=0.6, zorder=0)
        ax.text(x, n - 0.5, f"{x}%", ha="center", va="top", fontsize=6.5, color=WP.MUTED)
    for hy, label in heads:
        ax.text(-top * 0.42, hy, label, ha="left", va="center", fontsize=7.5, color=WP.INK,
                weight="bold")
    for y, r in rows:
        name = PK.SHORT.get(r.delegation, r.delegation.split(" (")[0])
        md = r.row == "Mostly declared"
        ax.text(-2, y, f"{name} ({r.delegates})" + (" \u2020" if md else ""), ha="right",
                va="center", fontsize=7.5, color=WP.INK)
        x0, x1 = 100 * r.declared, 100 * r.identified
        ax.plot([x0, x1], [y, y], color="#cfcdc4", lw=2.2, solid_capstyle="round", zorder=1)
        ax.scatter([x0], [y], s=26, color=grey, zorder=2, edgecolor=WP.SURFACE, lw=1.5)
        ax.scatter([x1], [y], s=34, color=green, zorder=3, edgecolor=WP.SURFACE, lw=1.5)
        rise = round(100 * r.rise)
        ax.text(x1 + 1.2, y, f"+{rise}" if rise else "0", ha="left", va="center", fontsize=7,
                color=WP.INK, weight="bold" if rise >= HIGH else "normal")
        if r.searched:
            ax.text(top + 7, y, f"{r.found:+d}", ha="right", va="center", fontsize=7,
                    color=WP.MUTED)
    if heads and heads[0][1].startswith("Web"):
        ax.text(top + 7, heads[0][0], "found", ha="right", va="center", fontsize=6.5,
                color=WP.MUTED)
    ax.set_xlim(-top * 0.42, top + 7.5)
    ax.set_ylim(n + 0.2, -1.6)
    handles = [Line2D([], [], marker="o", ls="", color=grey, label="Business share on the list "
                      "(of all delegates)"),
               Line2D([], [], marker="o", ls="", color=green, label="Business share of "
                      "identified delegates")]
    WP._finish(fig, ax, "How much business the delegate lists leave out: high business "
                        f"delegations,\n{len(b)} Party delegations, largest rise first in each "
                        "group. PROVISIONAL",
               "Number after the green dot = rise in percentage points (bold = 20 or more). "
               "Name in brackets = all delegates. \u2020 = list places 80% or more of its "
               "delegates.\nfound = business delegates the web search added (EU 27 and the EU "
               "delegation so far). Shaded = business share of 20% or more.\n"
               "Thresholds as in decisions.md (2026-11-29). Full table: "
               "parties_business_gap_PROVISIONAL.csv. Not checked by the expert.",
               path, handles, 2, 1)


def main() -> None:
    t = pd.read_csv(ROOT / "outputs" / "parties_clusters_v2_PROVISIONAL.csv")
    b = gap(t)
    out = ROOT / "outputs"
    b.to_csv(out / "parties_business_gap_PROVISIONAL.csv", index=False)
    with pd.option_context("display.width", 160):
        print(b[["delegation", "row", "delegates", "declared", "identified", "rise", "found",
                 "searched_delegates"]].round(3).to_string(index=False))
    draw(b, out / "parties_business_gap_PROVISIONAL.png")


if __name__ == "__main__":
    main()
