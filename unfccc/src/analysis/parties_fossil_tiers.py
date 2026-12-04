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
The latest codebook's rules come first and gaps are filled from evidence of any version
(decisions.md, 2026-12-03, replacing 2026-11-26); the chart still shows each delegation's versions.

Since 2026-12-01 the table comes from the final dataset (analysis.final_dataset: every wave,
every delegation), not from parties_kind_stages (EU waves only); table() and draw() are kept for
that route. It uses the energy-signal segments of final_charts (tier 1, tier 2: met or proposed
from the sector code; tier 3 scope: finance; searched; not searched; renewable signal word,
named), one row per delegation with the codebook versions under the name.

Run from unfccc/: PYTHONPATH=src uv run python -I -m analysis.parties_fossil_tiers
Writes outputs/final/parties_fossil_tiers_PROVISIONAL.csv (counts of delegates and organisations
per delegation, version and result; no names of people) and the chart
outputs/final/parties_fossil_tiers_PROVISIONAL.png.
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


def table_final(d: pd.DataFrame) -> pd.DataFrame:
    """From final_dataset.delegate_table: business delegates counted once, by delegation,
    codebook version of the organisation's record, and energy signal (the segments of
    final_charts: tier 1, tier 2, tier 3, none found, undetermined, not assessed, not searched,
    renewable word,
    renewables named), with the both-sides count and how many have the tier met (not
    proposed)."""
    from analysis.final_charts import business_frame
    b = business_frame(d)
    b["result"] = b["energy"]
    b["codebook"] = b["codebook_version"].fillna("").astype(str)
    b["org"] = b["delegation"] + "|" + b["Home organization"].fillna("").astype(str)
    g = b.groupby(["delegation", "codebook", "result"])
    return pd.concat([g.size().rename("delegates"), g["org"].nunique().rename("organisations"),
                      g["both"].sum().astype(int).rename("both"),
                      g["tier_met"].sum().astype(int).rename("tier_met"),
                      g["tier3_pending"].sum().astype(int).rename("tier3_pending")],
                     axis=1).reset_index()


def rows_final(t: pd.DataFrame) -> list[dict]:
    """One row per delegation with any fossil signal (every one, not a top list), sorted by
    fossil signals; under the name the codebook versions its records come from."""
    from analysis.final_charts import ENERGY, FOSSIL_KEYS, SHORT
    keys = [k for k, *_ in ENERGY]
    w = t.pivot_table(index="delegation", columns="result", values="delegates", aggfunc="sum",
                      fill_value=0).reindex(columns=keys, fill_value=0)
    both = t.groupby("delegation")["both"].sum()
    met = t.pivot_table(index="delegation", columns="result", values="tier_met",
                        aggfunc="sum", fill_value=0).reindex(columns=FOSSIL_KEYS, fill_value=0)
    books = t[t["codebook"] != ""].groupby("delegation")["codebook"].agg(
        lambda s: ", ".join(sorted(set(s), key=lambda v: [int(x) for x in v.split(".")])))
    out = []
    for dlg, r in w.iterrows():
        row = {"label": SHORT.get(dlg, dlg.split(" (")[0]), "n": int(r.sum()),
               "both": int(both[dlg]), "sub": "codebook " + books.get(dlg, "none")} | \
            {k: int(r[k]) for k in keys} | {f"{k} met": int(met.loc[dlg, k]) for k in FOSSIL_KEYS}
        out.append(row)
    total = {"label": f"All {len(out)} delegations", "bold": True, "n": int(w.values.sum()),
             "both": int(both.sum())} | {k: int(w[k].sum()) for k in keys} | \
        {f"{k} met": int(met[k].sum()) for k in FOSSIL_KEYS}
    f = lambda r: sum(r[k] for k in FOSSIL_KEYS)
    shown = sorted((r for r in out if f(r)), key=lambda r: (-f(r), -r["n"]))
    if shown:
        shown[0]["gap"] = 0.5
    return [total] + shown, len(out) - len(shown)


def draw_final(t: pd.DataFrame, path: Path) -> None:
    from analysis import final_charts as FC
    rows, rest = rows_final(t)
    a = rows[0]
    note = FC.energy_note(a, int(t["tier3_pending"].sum()))
    FC.draw_energy_chart(
        rows, path, f"Business delegates by delegation: the {len(rows) - 1} delegations with a "
        "tier 1 or 2 fossil signal. PROVISIONAL",
        "Same segments as business_by_delegation, every delegation with at least one tier 1 or "
        "2 signal; under each name, the codebook versions of its records (latest rules first, "
        f"gaps filled from any version). Not shown: {rest} delegations with no "
        "tier 1 or 2 signal (in the CSV and the All row). " + note, sector=False, label_w=40,
        width=9.5, row_h=1.3, drawn=FC.ENERGY_DRAWN)


def main() -> None:
    from analysis import final_dataset as F
    full, orgs, _, _ = F.build()
    t = table_final(F.delegate_table(full, orgs).replace("", pd.NA))
    out = F.OUT
    t.to_csv(out / "parties_fossil_tiers_PROVISIONAL.csv", index=False)
    with pd.option_context("display.width", 200):
        print(t.pivot_table(index="codebook", columns="result",
                            values=["delegates", "organisations"], aggfunc="sum",
                            fill_value=0).to_string())
    draw_final(t, out / "parties_fossil_tiers_PROVISIONAL.png")


if __name__ == "__main__":
    main()
