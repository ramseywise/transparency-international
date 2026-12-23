"""Sections 5.3-5.7 of the COP31 insights report, redrawn for one group of delegations. PROVISIONAL.

Same source, same definitions, same tables and the same chart style as the report (report_final.py): the
delegates are filtered to the group first, then report_final.build_tables runs on them unchanged. Where the
report compares negotiating groups (charts 4 and 7), the group version compares the group's own delegations,
with the group total and all delegations as reference rows.

    group          a negotiating group from literature/processed/tables/blocs-2026-12-09.csv (--group EU), or
                   any list of delegations as they are spelled in delegates.csv (--delegations "A;B" --name x)
    writes         docs/delegates/groups/<name>/charts/chart4..chart7 *.png
                   docs/delegates/groups/<name>/tables/*.csv     the tables behind every number
                   docs/delegates/groups/<name>/numbers.md       headline counts and the section 5.6 table

Run from the study folder (unfccc/):
    uv run python -I -m ti.studies.unfccc_delegates.report.group_report --group EU
    uv run python -I -m ti.studies.unfccc_delegates.report.group_report --delegations "Brazil;India;China;South Africa" --name basic-check

Every count is provisional, as in the report: labels are unvalidated, tier 3 is a draft rule, and the
sector-code delegates are counted with tier 1 and 2 (Ramsey, 2026-12-08; lead researcher's approval not on
record). No person's or organisation's name is written.
"""

import argparse
import re
from datetime import date
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.ticker import MaxNLocator

from ti import layout
from ti.studies.unfccc_delegates.report import report_final as R
from ti.studies.unfccc_delegates.report.report_final import num

CHARTS = (
    "chart4_kind_delegations.png",
    "chart5_business_badge.png",
    "chart6_sectors_fossil.png",
    "chart7_fossil_renewables.png",
)


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def members(
    d: pd.DataFrame, group: str | None = None, delegations: list[str] | None = None
) -> tuple[str, list[str]]:
    """The group's label and its delegations. A named group must be one of the report's negotiating groups; a
    list of delegations must match delegates.csv exactly, so a misspelling stops the run instead of dropping."""
    if group:
        if group not in R.GORDER:
            raise SystemExit(f"unknown group {group!r}; known: {', '.join(R.GORDER)}")
        return R.GSHORT[group], sorted(d.delegation[d["bloc: " + group]].unique())
    known = set(d.delegation)
    missing = [x for x in delegations if x not in known]
    if missing:
        raise SystemExit(f"not in delegates.csv: {missing}")
    return None, sorted(set(delegations))


def subset(d: pd.DataFrame, dels: list[str]) -> pd.DataFrame:
    s = d[d.delegation.isin(dels)].copy()
    assert len(s) and set(s.delegation) == set(dels)
    return s


# ----------------------------------------------------------------------------------------------------
BANDS = ["public office", "civil society", "business", "kind not identified"]


def chart4_order(by_delegation: pd.DataFrame) -> pd.DataFrame:
    """Rows of chart 4, in bands by the largest block of a delegation's delegates: public office first, then
    civil society (with intergovernmental, media and other), then business, then kind not identified (both
    unknown kinds). Within a band, the larger that block's share the higher the row; in the last band the
    largest unknown share is at the bottom. So delegations with much business sit together."""
    g = by_delegation.set_index("delegation")
    n = g[R.K6].sum(axis=1)
    blocks = pd.DataFrame(
        {
            "public office": g["public office"],
            "civil society": g["civil society"] + g["intergovernmental, media and other"],
            "business": g["business"],
            "kind not identified": g[R.U_NAMED] + g[R.U_NOORG],
        }
    ).div(n, axis=0)
    band = blocks.idxmax(axis=1).map(BANDS.index)  # ties go to the earlier band
    lead = blocks.max(axis=1)
    key = pd.DataFrame(
        {"band": band, "lead": lead.where(band < 3, -lead), "delegates": g.delegates}
    )
    return g.loc[
        key.sort_values(["band", "lead", "delegates"], ascending=[True, False, False]).index
    ]


def chart5_order(by_delegation: pd.DataFrame, by: str = "business", k: int = 25) -> pd.DataFrame:
    """Rows of a chart 5 panel: the k delegations with most business delegates on the panel's measure, ordered
    by their total of business delegates (the bar's length), most first."""
    g = by_delegation.set_index("delegation")
    g = g[g.business > 0]
    top = g.sort_values([by, "business"], ascending=False).head(k)
    return top.sort_values(["business", by], ascending=False)


def chart4(T, full_T, label, put):
    """Kind of body by delegation within the group, with the group total and all delegations below."""
    g = chart4_order(T["by_delegation"])
    allg = full_T["kind_by_group"].set_index("group").loc[R.ALL_ROW]
    grp = T["kind_by_group"].set_index("group").loc[R.ALL_ROW]
    rows = [(k, g.loc[k, R.K6], g.loc[k, "delegates"]) for k in g.index]
    rows += [(label, grp[R.K6], grp.delegates), (R.GSHORT[R.ALL_ROW], allg[R.K6], allg.delegates)]
    fig = R.fig_(
        10.4,
        0.3 * len(rows) + 2.6,
        f"Kind of body by delegation: {label}",
        "Share of each delegation's delegates by kind of body. Grouped by the largest block: public office, civil "
        "society and other bodies, business, kind not identified.\nThe last two rows are the group and all "
        "delegations.",
        [(R.KSHORT[k], c) for k, c in zip(R.K6, R.KCOL, strict=False)],
    )
    ax = R.axes(fig, 3.3, 10.1, 0.05, 0.85)
    for i, (_, v, n) in enumerate(rows):
        R.stack(
            ax=ax,
            y=i,
            vals=[100 * x / n for x in v],
            cols=R.KCOL,
            minw=5,
            fmt=lambda x: f"{x:.0f}%",
            size=7.4,
        )
    R.ylab(
        ax,
        [f"{R.SHORT.get(k, k)} ({num(n)})" for k, _, n in rows],
        bold=(len(rows) - 2, len(rows) - 1),
    )
    ax.axhline(len(rows) - 2.5, color=R.MUTED, linewidth=0.6)
    ax.set_xlim(0, 100)
    ax.xaxis.set_major_formatter(lambda x, _=None: f"{x:.0f}%")
    R.note(fig, R.SRC + "In brackets: delegates.\nLabels unvalidated. Provisional.")
    put(fig, CHARTS[0])


def chart5(T, label, put):
    """As the report's chart 5: business delegates per delegation, by badge, ordered by the total. With 25 or
    fewer delegations that have business delegates the two panels would hold the same rows, so there is one."""
    g = T["by_delegation"].set_index("delegation")
    g = g[g.business > 0]
    nb = int(g.business.sum())
    bp, bo = int(g.business_party.sum()), int(g.business_overflow.sum())
    two = len(g) > 25
    k = 25 if two else len(g)
    panels = (
        [
            ((2.0, 5.4), "business_party", f"Most business delegates on Party badges (top {k})"),
            (
                (7.3, 11.3),
                "business_overflow",
                f"Most business delegates on overflow badges (top {k})",
            ),
        ]
        if two
        else [((3.0, 11.3), "business", f"All {k} delegations with business delegates")]
    )
    how = (
        "The left panel holds the 25 delegations with most on Party badges, the right the 25 with most on "
        "overflow badges;\nin each, rows run from most to fewest business delegates."
        if two
        else "Rows run from most to fewest business delegates."
    )
    fig = R.fig_(
        11.6,
        0.26 * k + 2.2,
        f"Business delegates by badge: {label}",
        f"Business delegates per delegation. Of {num(nb)} business delegates, {num(bp)} hold a Party badge and "
        f"{num(bo)} an overflow badge. " + how,
        [
            ("Business delegate, Party badge", R.BIZ),
            ("Business delegate, overflow badge", R.BIZ, True),
        ],
    )
    for ax_args, col, ttl in panels:
        ax = R.axes(fig, *ax_args, 0.3, 0.6, ttl, height=0.26 * k)
        s = chart5_order(T["by_delegation"], by=col, k=k)
        for i, r in enumerate(s.itertuples()):
            R.seg2(
                ax,
                i,
                0,
                r.business_party,
                r.business_overflow,
                R.BIZ,
                minw=s.business.max() * 0.09,
                size=7.4,
            )
            ax.text(
                r.business + s.business.max() * 0.015,
                i,
                num(r.business),
                va="center",
                fontsize=7.6,
                color=R.MUTED,
            )
        R.ylab(ax, list(s.index))
        ax.set_xlim(0, s.business.max() * 1.12)
        ax.xaxis.set_major_locator(
            MaxNLocator(nbins="auto", steps=[1, 2, 2.5, 5, 10], integer=True)
        )  # counts: no ticks at 2.5
    R.note(
        fig, R.SRC + "The grey number is the delegation's total of business delegates. Provisional."
    )
    put(fig, CHARTS[1])


def chart6(T, label, put):
    """As the report's chart 6, on the group's business delegates."""
    s5 = T["sector_by_energy"].set_index("sector")
    nb = int(s5.loc[R.ALLB, "business delegates"])

    def lab(s):
        return f"Other sectors (fewer than {R.MIN_SECTOR} each)" if s == R.OTHER_S else s

    rows, heads = R.block_rows(s5, first=(R.ALLB,))
    hgt = rows[-1][0] + 1
    al = s5.loc[R.ALLB]
    fig = R.fig_(
        12.6,
        0.27 * hgt + 2.75,
        f"What the business delegates' organisations do, and where the fossil links sit: {label}",
        f"Left: business delegates by sector of their organisation (NACE groups) and badge. {num(nb)} business "
        "delegates.\nRight: share of each sector's business delegates by energy link.",
        [
            ("Business delegates, Party badge", R.BIZ),
            ("Business delegates, overflow badge", R.BIZ, True),
        ]
        + R.ELEG7,
    )
    axl = R.axes(fig, 4.2, 7.0, 0.3, 0.8, "Business delegates")
    axr = R.axes(fig, 7.45, 12.3, 0.3, 0.8, "Share by energy link")
    body = [s for _, s in rows if s != R.ALLB]
    mx = s5.loc[body, "business delegates"].max()
    for y, s in rows:
        r = s5.loc[s]
        tt = r["business delegates"]
        if s == R.ALLB:
            axl.text(0, y, " " + num(tt), va="center", fontsize=8, fontweight="bold")
        else:
            R.seg2(
                axl,
                y,
                0,
                r["business, Party"],
                r["business, overflow"],
                R.UNK if s == R.NOT_EST else R.BIZ,
            )
            axl.text(
                tt + mx * 0.015,
                y,
                f"{num(tt)} ({100 * tt / nb:.0f}%)" if tt / nb >= 0.005 else num(tt),
                va="center",
                fontsize=7.8,
                color=R.INK,
            )
        vals = [
            r[R.F1],
            r[R.F2],
            r[R.FSC],
            r[R.F3],
            r[R.REN_L],
            r[R.NONE_L] + r[R.NEI_L],
            r[R.OPEN_L],
        ]
        R.stack(
            axr,
            y,
            [100 * v / tt for v in vals],
            R.ECOL7,
            minw=6,
            fmt=lambda v: f"{v:.0f}%",
            size=7.2,
        )
    R.ylab_blocks(axl, rows, heads, [lab(s) for _, s in rows], bold=(0,))
    axl.set_xlim(0, mx * 1.25)
    axl.xaxis.set_major_locator(
        MaxNLocator(nbins="auto", steps=[1, 2, 2.5, 5, 10], integer=True)
    )  # counts: no ticks at 2.5
    axl.xaxis.set_major_formatter(lambda v, _=None: num(v))
    axr.set_yticks([])
    axr.set_ylim(*axl.get_ylim())
    axr.set_xlim(0, 100)
    axr.xaxis.set_major_formatter(lambda v, _=None: f"{v:.0f}%")
    R.note(
        fig,
        R.SRC
        + "Sector from the organisation's main activity; grey bar: no sector could be established.\n"
        f"No fossil link: {num(al[R.NONE_L])} after the full search and {num(al[R.NEI_L])} by sector or a single "
        f"look-up. From the sector code: {num(al[R.FSC])} delegates in coal mining, oil and gas extraction,\n"
        "refining and pipelines, counted with tier 1 and 2; no page was read for them. Labels unvalidated; tier 3 is "
        "a draft rule. Provisional.",
    )
    put(fig, CHARTS[2])


def chart7(T, label, put):
    """As the report's chart 7, right panel: documented fossil links left of zero, renewables right, for every
    delegation of the group with one or more (up to 30), and the group total on its own scale above."""
    eb = T["energy_by_delegation_badge"].set_index("delegation")
    ecols = [c for c in eb.columns if ", " in c]
    eb = eb[eb[ecols].sum(axis=1) > 0]
    k = max(1, min(30, len(eb)))
    top = eb.head(k)
    tot = eb[ecols].sum().to_frame(label).T
    FOS = (("tier_1", R.T1), ("tier_2", R.T2), ("draft_tier_3", R.T3))
    fsc = int(T["totals"].set_index("count").value[R.FSC])
    fig = R.fig_(
        12.6,
        0.3 * k + 3.6,
        f"Fossil links and renewables, by delegation: {label}",
        "Business delegates with a documented link. Fossil links run to the left of zero, renewables to the "
        f"right.\nTop: the group. Below: the {k} delegations of the group with a documented link, by tier 1 and 2.",
        [
            ("Fossil link, tier 1", R.T1),
            ("Fossil link, tier 2", R.T2),
            ("Fossil link, draft tier 3", R.T3),
            ("Renewables named only", R.REN),
        ]
        + R.BADGE_KEY,
    )
    axt = R.axes(fig, 2.6, 12.3, 0.3, 0, "Group total", height=0.42)
    axb = R.axes(fig, 2.6, 12.3, 1.25, 1.25, "Delegations", height=0.3 * k)
    for ax, tab in ((axt, tot), (axb, top)):
        fos = tab[[f"{a}, {v}" for a, _ in FOS for v in ("Party", "overflow")]].sum(axis=1)
        ren = tab["renewables_only, Party"] + tab["renewables_only, overflow"]
        mx = max(fos.max(), ren.max(), 1)
        mw = mx * 0.05
        for i, (_, r) in enumerate(tab.iterrows()):
            x = 0
            for a, c in FOS:
                for v in ("Party", "overflow"):
                    w = r[f"{a}, {v}"]
                    R.seg(ax, i, x - w, w, c, num(w), minw=mw, size=7.2, hatched=v == "overflow")
                    x -= w
            R.seg2(
                ax,
                i,
                0,
                r["renewables_only, Party"],
                r["renewables_only, overflow"],
                R.REN,
                minw=mw,
                size=7.2,
            )
        R.ylab(ax, list(tab.index))
        ax.set_xlim(-max(fos.max(), 1) * 1.05, max(ren.max(), 1) * 1.25)
        ax.axvline(0, color=R.INK, linewidth=0.8, zorder=5)
        ax.xaxis.set_major_locator(
            MaxNLocator(nbins="auto", steps=[1, 2, 2.5, 5, 10], integer=True)
        )  # counts: no ticks at 2.5
        ax.xaxis.set_major_formatter(lambda v, _: num(abs(v)))
    R.note(
        fig,
        R.SRC + "Counts of business delegates; the two panels have different scales.\n"
        f"Not shown: the {num(fsc)} delegates counted as fossil-linked from the sector code alone. Renewables named "
        "only: the organisation names renewables and no fossil link was found;\nfossil-linked organisations that also "
        "work in renewables count on the fossil side. Labels unvalidated; tier 3 is a draft rule. Provisional.",
    )
    put(fig, CHARTS[3])


# ----------------------------------------------------------------------------------------------------
def numbers_md(T, label, dels, how, source="data/processed/delegates.csv"):
    t = T["totals"].set_index("count").value
    nb = int(t["business"])

    def p(v):
        return f"{100 * v / nb:.1f}%" if nb else ""

    rows = [
        ("Tier 1: Core fossil fuel business", t[R.F1]),
        ("Tier 2: Fossil fuel utilities", t[R.F2]),
        ("Fossil link counted from the sector code", t[R.FSC]),
        ("**Tier 1 and Tier 2**", t["strict fossil links (tier 1 and 2)"]),
        ("*without the sector-code delegates*", t[R.STRICT_NO_SC]),
        ("Proposed Tier 3", t[R.F3]),
        ("Renewables only", t[R.REN_L]),
        ("No link after a full search", t[R.NONE_L]),
        ("No link by sector or look-up", t[R.NEI_L]),
        ("Fossil classification open", t[R.OPEN_L]),
        ("*Open under the strict reading*", t[R.STRICT_OPEN]),
    ]
    L = [
        f"# {label}: sections 5.3-5.7 of the COP31 insights report",
        "",
        f"Written by `src/ti/studies/unfccc_delegates/report/group_report.py` ({how}) from `{source}` on "
        f"{date.today().isoformat()}. Same definitions as the report (`report_final.py`). Every count is provisional:",
        "labels are unvalidated, tier 3 is a draft rule, and the sector-code delegates are counted with tier 1 and 2",
        "(Ramsey, 2026-12-08; the lead researcher's approval is not on record).",
        "",
        f"Delegations ({len(dels)}): {', '.join(dels)}.",
        "",
        "| Count | Value |",
        "|---|---:|",
    ]
    for k in (
        "delegates",
        "delegations",
        "delegates, Party",
        "delegates, overflow",
        "no usable organisation",
        "organisation named, kind not identified",
        "business",
        "business, Party",
        "business, overflow",
        "delegations with a business delegate",
        "delegations with a strict fossil link",
    ):
        L.append(f"| {k} | {int(t[k]):,} |")
    L += [
        "",
        "## Section 5.6: fossil fuel links of the business delegates",
        "",
        "| Classification | Delegates | Share of business delegates |",
        "|---|--:|--:|",
    ]
    L += [f"| {k} | {int(v):,} | {p(v)} |" for k, v in rows]
    L += ["", "Charts: " + ", ".join(f"`charts/{c}`" for c in CHARTS) + ". Tables: `tables/`.", ""]
    return "\n".join(L)


def run(
    group=None,
    delegations=None,
    name=None,
    out_root: Path = layout.GROUP_REPORTS,
    d=None,
    title=None,
    source="data/processed/delegates.csv",
) -> Path:
    """`d`: a loaded table of the delegates.csv form other than COP31 (eu_over_time: COP30); `title` replaces the
    group's label in the charts and numbers.md."""
    d = R.load() if d is None else d
    label, dels = members(d, group, delegations)
    label = title or label or name or "Selected delegations"
    s = subset(d, dels)
    out = out_root / slug(name or group or label)
    tab, ch = out / "tables", out / "charts"
    for p in (tab, ch):
        p.mkdir(parents=True, exist_ok=True)
    for old in ch.glob("chart*.png"):
        old.unlink()
    T = R.build_tables(s)
    full_T = {"kind_by_group": R.build_tables(d)["kind_by_group"]}
    keep = (
        "totals",
        "by_delegation",
        "kind_by_group",
        "business_by_badge",
        "sector_by_energy",
        "sector_block_by_energy",
        "energy_by_badge",
        "energy_by_delegation_badge",
        "strict_by_delegation_badge",
        "kinds_of_uncertainty",
        "disclosure_by_delegation",
    )
    for k in keep:
        T[k].to_csv(tab / f"{k}.csv", index=False)

    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "text.color": R.INK,
            "axes.labelcolor": R.INK,
            "xtick.color": R.MUTED,
            "ytick.color": R.INK,
            "axes.edgecolor": R.GRID,
            "hatch.linewidth": 0.7,
        }
    )

    def put(fig, fname):
        fig.savefig(ch / fname, dpi=170, bbox_inches="tight", facecolor="white")
        plt.close(fig)

    chart4(T, full_T, label, put)
    chart5(T, label, put)
    chart6(T, label, put)
    chart7(T, label, put)
    how = f"--group {group}" if group else f"--delegations, --name {name}"
    (out / "numbers.md").write_text(numbers_md(T, label, dels, how, source))
    return out


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    a.add_argument("--group", help=f"one of: {', '.join(R.GORDER)}")
    a.add_argument(
        "--delegations", help='delegations separated by ";", spelled as in delegates.csv'
    )
    a.add_argument("--name", help="folder and title for a --delegations group")
    x = a.parse_args(argv)
    if bool(x.group) == bool(x.delegations):
        a.error("give --group or --delegations, not both")
    if x.delegations and not x.name:
        a.error("--delegations needs --name")
    dels = [s.strip() for s in x.delegations.split(";")] if x.delegations else None
    out = run(x.group, dels, x.name)
    print(f"wrote {out.relative_to(layout.STUDY)}")
    print((out / "numbers.md").read_text())


if __name__ == "__main__":
    main()
