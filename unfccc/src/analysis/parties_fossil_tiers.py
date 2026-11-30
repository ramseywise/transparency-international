"""Business delegates on Party delegations by fossil fuel result. PROVISIONAL, exploratory.

From analysis.parties_kind_stages (Party and overflow badges, a person on both counted once):
the delegates whose kind after search is business, split by the fossil result of their
organisation's classified record (parties_workbook.label):
  tier 1         fits tier 1 (fossil fuel production is the core business)
  tier 2         fits tier 2A, 2B-O or 2B-S (a utility with fossil supply or dependence)
  none found     searched, no fossil link found
  unknown        searched, the evidence was not enough to say (or no reason recorded)
  not assessed   searched, but the fossil question was not assessed for it (unknown, class
                 "not assessed": left out by a rule, or not covered by the bank table)
  not searched   business from the name rules only; no organisation search yet (every
                 delegation outside the EU 27 and the EU delegation, so far)
Fossil results of different codebook versions are never added together (decisions.md,
2026-11-26): the chart shows each delegation's version and gives no overall total.

Run from unfccc/: PYTHONPATH=src uv run python -I -m analysis.parties_fossil_tiers
Writes outputs/parties_fossil_tiers_PROVISIONAL.csv (counts of delegates and organisations
per delegation, version and result; no names of people) and the chart
outputs/parties_fossil_tiers_PROVISIONAL.png.
"""
from pathlib import Path

import pandas as pd

from analysis import parties_kind as PK
from analysis import parties_kind_stages as ST

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ("tier 1", "tier 2", "none found", "unknown", "not assessed", "not searched")


def result(tier: str, unknown_class: str = "") -> str:
    """'tier_2A + tier_2B_O' -> 'tier 2'; '' (no record) -> 'not searched'."""
    if not tier or tier == "not searched":
        return "not searched"
    if tier == "unknown" and unknown_class == "not_assessed":
        return "not assessed"
    if "tier_1" in tier:
        return "tier 1"
    if "tier_2" in tier:
        return "tier 2"
    if tier.startswith("tier_3"):
        return "tier 3"
    return tier if tier in ("none found", "unknown") else "unknown"


def table(d: pd.DataFrame) -> pd.DataFrame:
    b = d[d["after_search"] == "business_and_commercial"].copy()
    b["result"] = [result(t, u) for t, u in zip(b["fossil_tier"], b["fossil_unknown_class"])]
    b["codebook"] = b["codebook"].where(b["result"] != "not searched", "")
    g = b.groupby(["delegation", "codebook", "result"])
    t = pd.concat([g.size().rename("delegates"),
                   g["org_id"].agg(lambda s: s[s != ""].nunique()).rename("organisations")],
                  axis=1).reset_index()
    return t


def draw(t: pd.DataFrame, path: Path) -> None:
    from matplotlib.patches import Patch

    from analysis import wave_progress as WP
    seg = (("tier 1", "Fits tier 1: fossil fuel production is the core business", "#6e2206",
            "white"),
           ("tier 2", "Fits tier 2: utility with fossil supply or dependence", "#ad3f14", "white"),
           ("none found", "Searched: no fossil link found", "#3987e5", "white"),
           ("unknown", "Searched: evidence not enough to say", "#c9c8c2", WP.INK),
           ("not assessed", "Searched, fossil link not assessed (by a rule, or no bank table)",
            WP.NO_EVIDENCE, WP.INK))
    s = t[t["result"] != "not searched"]
    w = s.pivot_table(index=["delegation", "codebook"], columns="result", values="delegates",
                      aggfunc="sum", fill_value=0).reindex(columns=[k for k, *_ in seg],
                                                           fill_value=0)
    w["n"] = w.sum(axis=1)
    found = w["tier 1"] + w["tier 2"]
    w = w.assign(found=found).sort_values(["found", "n"], ascending=False)
    fig, ax = WP._fig(len(w) + 1, width=8.6)
    top = w["n"].max()
    for y, ((dlg, book), r) in enumerate(w.iterrows()):
        name = PK.SHORT.get(dlg, dlg.split(" (")[0])
        ax.text(-top * 0.02, y, f"{name}  ·  {book}", ha="right", va="center", fontsize=7.5,
                color=WP.INK)
        left = 0
        for key, _, colour, ink in seg:
            n = int(r[key])
            if n:
                WP._seg(ax, y, left, n, colour, ink, n, False, label_min=2.5)
                left += n
        ax.text(left + top * 0.01, y, str(int(r["n"])), ha="left", va="center", fontsize=7,
                color=WP.MUTED)
    ax.text(-top * 0.02, -1.1, "delegation  ·  codebook version", ha="right", va="center",
            fontsize=7, color=WP.MUTED)
    ax.set_xlim(-top * 0.32, top * 1.08)
    ax.set_ylim(len(w) - 0.4, -1.6)
    ns = t[t["result"] == "not searched"]
    handles = [Patch(facecolor=c, edgecolor=WP.SURFACE, label=lab) for _, lab, c, _ in seg]
    fig.set_figheight(fig.get_figheight() + 0.3)
    WP._finish(fig, ax, "Business delegates on Party delegations, by fossil fuel result:\n"
                        f"the {len(w)} searched delegations with business delegates. PROVISIONAL",
               "Bars count delegates whose organisation is business after the web search (Party "
               "and overflow badges, a person on both counted once).\nNumber at the end = all "
               "business delegates of that delegation.\nResults from different codebook versions "
               "are not added together, so there is no overall total. No tier 3 (finance) result "
               "so far.\n"
               f"Not shown: {int(ns['delegates'].sum()):,} business delegates in "
               f"{ns['delegation'].nunique()} delegations identified from the list's name rules "
               "only; their organisations have not been searched for a fossil link yet. "
               "Not checked by the expert.",
               path, handles, 2, 3)


def main() -> None:
    t = table(ST.labelled())
    out = ROOT / "outputs"
    t.to_csv(out / "parties_fossil_tiers_PROVISIONAL.csv", index=False)
    with pd.option_context("display.width", 200):
        print(t.pivot_table(index="codebook", columns="result",
                            values=["delegates", "organisations"], aggfunc="sum",
                            fill_value=0).to_string())
    draw(t, out / "parties_fossil_tiers_PROVISIONAL.png")


if __name__ == "__main__":
    main()
