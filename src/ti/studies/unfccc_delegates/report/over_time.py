"""Fossil presence over COP28-COP31 for the COP31 insights report, section 5.12. PROVISIONAL, exploratory.
Decision of 2026-12-22 (`docs/delegates/decisions.md`, "section 5.12"), fixed before any count was made.

Every delegate of the four on-site lists gets one colour: the COP31 report's own label for its organisation
(tier 1, tier 2, tier 1 or 2 from the sector code, draft tier 3), carried to the other years and to the
observer sheets by name with the `earlier_years` matcher; everything else is grey. Beside it, the Banking on
Climate Chaos 2026 expansion list as the year-fair check (never added to our labels).

The same person in two consecutive lists is found by name alone (an opaque hash, names used once within a list),
which gives the flow between badges and labels. Names are read to make the hash and dropped at once; no name of
a person or an organisation is written.

Run from unfccc/:  uv run python -I -m ti.studies.unfccc_delegates.report.over_time
Writes the tables to docs/delegates/tables/over_time_*.csv and the charts to docs/delegates/charts/chart13-15.
"""

from __future__ import annotations

import sys
from collections import defaultdict

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.patches import PathPatch  # noqa: E402
from matplotlib.path import Path as MPath  # noqa: E402

from ti import layout  # noqa: E402
from ti.studies.unfccc_delegates.prepare.clean import clean_text, person_key  # noqa: E402
from ti.studies.unfccc_delegates.report import carry_forward as CF  # noqa: E402
from ti.studies.unfccc_delegates.report import earlier_years as EY  # noqa: E402
from ti.studies.unfccc_delegates.report import report_final as R  # noqa: E402

TABLES, CHARTS = layout.REPORT_TABLES, layout.REPORT_CHARTS
YEARS = list(EY.COPS)
BADGES = ["Party", "Party overflow", "observer"]
GREY_L = "not shown to be fossil-linked"
LABELS = [R.F1, R.F2, R.FSC, R.F3]  # the report's order (chart 7)
COLOUR = {R.F1: R.T1, R.F2: R.T2, R.FSC: R.PROP, R.F3: R.T3, GREY_L: "#d9d9d9"}
SHORT = {
    R.F1: "Tier 1",
    R.F2: "Tier 2",
    R.FSC: "Tier 1 or 2, from the sector code",
    R.F3: "Draft tier 3",
    GREY_L: "Not shown to be fossil-linked",
}
SRC = (
    "Source: UNFCCC lists of participants, COP28-COP31 (on-site), all sheets; labels from the COP31 report, "
    "carried to other years by organisation name. "
)


# --- labels --------------------------------------------------------------------------------------------


def tier_reference(d: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """The COP31 report's organisations as a reference for the matcher: one row per (name, delegation), with
    the report's label for a business (else blank). org_id is the matching key, so one key is one organisation."""
    x = d[d.organization.notna()].copy()
    x["k"] = [CF.org_key(o, s) for o, s in zip(x.organization, x.delegation, strict=False)]
    x = x[x.k != ""]
    x["lab"] = x.energy.where(x.energy.isin(LABELS), "")
    g = x.groupby("k")["lab"].agg(lambda s: " ; ".join(sorted(set(s)))).reset_index()
    ref = pd.DataFrame(
        {
            "ref_id": [f"r{i}" for i in range(len(g))],
            "org_id": g.k,
            "keys": g.k,
            "kind": "",
            "fossil": g.lab,
            "fossil_tier": g.lab,
            "keys_translated": "",
            "keys_translated_source": "",
        }
    )
    parties = defaultdict(set)
    for k, s in zip(x.k, x.delegation, strict=False):
        parties[k].add(EY.party(s))
    return ref, parties


def bocc_hit(raw, bocc: dict) -> str:
    key = (
        CF.normalise_org_name(clean_text(EY._s(raw)) or "")
        if clean_text(EY._s(raw) or None)
        else ""
    )
    hit = (bocc.get(key) or bocc.get(" ".join(sorted(set(key.split()))))) if key else None
    return hit[1] if hit else ""


def label_of(
    home, nom, sheet_group: str, m: EY.Matcher, bocc: dict, cache: dict
) -> tuple[str, str]:
    """(our label or GREY_L, BoCC proposed tier or ""), from the home organisation, else (observer sheets)
    the nominating body."""
    names = [
        (home, EY.party(nom) if sheet_group == "Party" else (clean_text(EY._s(nom) or None) or ""))
    ]
    if sheet_group != "Party":
        names.append((nom, ""))
    ours, bc = GREY_L, ""
    for raw, scope in names:
        ck = (EY._s(raw), scope)
        if ck not in cache:
            lab = ""
            if clean_text(EY._s(raw) or None):
                rids, _ = m.find(raw, scope)
                hit = m.labels(rids) if rids else None
                lab = hit["fossil_tier"] if hit and hit["fossil_tier"] in LABELS else ""
            cache[ck] = (lab, bocc_hit(raw, bocc))
        lab, b = cache[ck]
        if lab and ours == GREY_L:
            ours = lab
        bc = bc or b
        if ours != GREY_L:
            break
    return ours, bc


def load_cop(cop: str, m: EY.Matcher, bocc: dict, keep_home: bool = False) -> pd.DataFrame:
    """One row per delegate of one list: badge, delegation (Party sheets), label, BoCC tier and an opaque name
    hash (blank when the name occurs more than once in the list). D6 applied to the Party sheets. keep_home adds
    the home organisation as written (for kinds; never written to a published table)."""
    x = pd.ExcelFile(EY.RAW / EY.COPS[cop])
    frames = []
    for sheet in x.sheet_names:
        d = pd.read_excel(x, sheet_name=sheet, dtype=str).rename(columns=EY.COLUMN_ALIASES)
        d = d[["Nominated by", "Name", "Home organization"]].copy()
        g = EY.sheet_group(sheet)
        d["badge"] = EY.SHEETS.get(sheet, "observer")
        d["sheet_group"] = g
        frames.append(d)
    d = pd.concat(frames, ignore_index=True)
    pk = [
        person_key(EY._s(n) or None, EY.party(q)) if b != "observer" else None
        for n, q, b in zip(d.Name, d["Nominated by"], d.badge, strict=False)
    ]
    on_party = {k for k, b in zip(pk, d.badge, strict=False) if k and b == "Party"}
    d = d[
        [not (b == "Party overflow" and k in on_party) for k, b in zip(pk, d.badge, strict=False)]
    ].copy()  # rule D6
    d["name_hash"] = [person_key(EY._s(n) or None, "") for n in d.Name]
    dup = d.name_hash.duplicated(keep=False)
    d.loc[dup, "name_hash"] = None
    d = d.drop(columns=["Name"])
    cache, labs = {}, []
    for home, nom, g in zip(d["Home organization"], d["Nominated by"], d.sheet_group, strict=False):
        labs.append(label_of(home, nom, g, m, bocc, cache))
    d["label"], d["bocc"] = zip(*labs, strict=False)
    d["delegation"] = [
        EY.party(q) if b != "observer" else ""
        for q, b in zip(d["Nominated by"], d.badge, strict=False)
    ]
    d["cop"] = cop
    # organisation key (never written to a published table): lets eu_over_time split counts by organisation
    d["org_key"] = [
        CF.org_key(h, q) if b != "observer" else ""
        for h, q, b in zip(d["Home organization"], d.delegation, d.badge, strict=False)
    ]
    cols = ["cop", "badge", "sheet_group", "delegation", "label", "bocc", "name_hash", "org_key"]
    return d[cols + (["Home organization"] if keep_home else [])].reset_index(drop=True)


# --- tables --------------------------------------------------------------------------------------------


def by_badge(a: pd.DataFrame) -> pd.DataFrame:
    t = a.groupby(["cop", "badge", "label"]).size().unstack("label", fill_value=0)
    t = t.reindex(columns=LABELS + [GREY_L], fill_value=0)
    t["delegates"] = t.sum(axis=1)
    t["fossil_linked"] = t[LABELS].sum(axis=1)
    t["tier_1_and_2"] = t[[R.F1, R.F2, R.FSC]].sum(axis=1)
    t["per_1000"] = (1000 * t.fossil_linked / t.delegates).round(1)
    t["bocc"] = a.assign(b=a.bocc != "").groupby(["cop", "badge"]).b.sum()
    t["bocc_per_1000"] = (1000 * t.bocc / t.delegates).round(1)
    return t.reset_index()


def flows(a: pd.DataFrame) -> pd.DataFrame:
    """Persons in two consecutive lists (name hash): from (badge, label) to (badge, label)."""
    out = []
    for c0, c1 in zip(YEARS, YEARS[1:], strict=False):
        x = a[(a.cop == c0) & a.name_hash.notna()][["name_hash", "badge", "label"]]
        y = a[(a.cop == c1) & a.name_hash.notna()][["name_hash", "badge", "label"]]
        j = x.merge(y, on="name_hash", suffixes=("_from", "_to"))
        out.append(
            j.groupby(["badge_from", "label_from", "badge_to", "label_to"])
            .size()
            .rename("persons")
            .reset_index()
            .assign(cop_from=c0, cop_to=c1)
        )
    return pd.concat(out, ignore_index=True)


def by_group(a: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    p = a[a.badge != "observer"]
    blocs = pd.read_csv(R.BLOCS_FILE)
    dl = (
        p.groupby(["delegation", "cop", "badge"])
        .agg(
            delegates=("label", "size"),
            fossil_linked=("label", lambda s: int(s.isin(LABELS).sum())),
            bocc=("bocc", lambda s: int((s != "").sum())),
        )
        .reset_index()
    )
    rows = []
    for g in R.GORDER + [R.ALL_ROW]:
        mem = set(blocs.delegation[blocs.bloc == g]) if g != R.ALL_ROW else set(dl.delegation)
        s = (
            dl[dl.delegation.isin(mem)]
            .groupby(["cop", "badge"])[["delegates", "fossil_linked", "bocc"]]
            .sum()
        )
        rows.append(s.reset_index().assign(group=g, delegations_listed=len(mem)))
    gr = pd.concat(rows, ignore_index=True)
    for t in (dl, gr):
        t["per_1000"] = (1000 * t.fossil_linked / t.delegates).round(1)
    missing = set(blocs.delegation) - set(dl.delegation)
    print("group members not found in the lists:", len(missing))
    return dl, gr


# --- charts --------------------------------------------------------------------------------------------


def ribbon(ax, x0, y0a, y0b, x1, y1a, y1b, colour, alpha):
    xm = (x0 + x1) / 2
    verts = [
        (x0, y0a),
        (xm, y0a),
        (xm, y1a),
        (x1, y1a),
        (x1, y1b),
        (xm, y1b),
        (xm, y0b),
        (x0, y0b),
        (x0, y0a),
    ]
    codes = [
        MPath.MOVETO,
        MPath.CURVE4,
        MPath.CURVE4,
        MPath.CURVE4,
        MPath.LINETO,
        MPath.CURVE4,
        MPath.CURVE4,
        MPath.CURVE4,
        MPath.CLOSEPOLY,
    ]
    ax.add_patch(
        PathPatch(MPath(verts, codes), facecolor=colour, edgecolor="none", alpha=alpha, zorder=1)
    )


def ribbon_style(label: str, cats: list[str], col: dict, all_coloured: bool) -> tuple[str, float]:
    """Fossil labels in their colour; with a full palette (kind chart) every category in its own colour,
    lighter; otherwise grey."""
    if label in LABELS:
        return col[label], 0.6
    if all_coloured and label in cats:
        return col[label], 0.4
    return "#a6a6a6", 0.35


def alluvial(
    ax,
    nodes: pd.DataFrame,
    fl: pd.DataFrame,
    only_fossil: bool,
    gap: float,
    badges=None,
    cats: list[str] | None = None,
    colours: dict | None = None,
):
    """Columns are COPs; inside each, blocks by badge, and inside each badge the labels (fossil first, grey last).
    Ribbons join the same person in two consecutive lists, coloured by the label at the later list."""
    badges = badges or BADGES
    cats = cats or LABELS + (
        [] if only_fossil else [GREY_L]
    )  # categories inside a badge, top to bottom
    col = colours or COLOUR
    order = [(b, l) for b in badges for l in cats]
    pos, w = {}, 0.16
    for i, cop in enumerate(YEARS):
        y = 0
        for b in badges:
            for l in cats:
                v = nodes.get((cop, b, l), 0)
                pos[(cop, b, l)] = [y, y, y]  # bottom, out-cursor, in-cursor
                if v:
                    ax.add_patch(
                        plt.Rectangle(
                            (i - w / 2, y),
                            w,
                            v,
                            facecolor=col[l],
                            edgecolor="white",
                            linewidth=0.4,
                            zorder=3,
                        )
                    )
                y += v
            tot = sum(nodes.get((cop, b, l), 0) for l in cats)
            ax.text(
                i + w / 2 + 0.02,
                y - tot / 2,
                f"{SHORTB[b]}\n{R.num(tot)}",
                fontsize=7.2,
                va="center",
                color=R.MUTED,
                zorder=4,
                bbox=dict(facecolor="white", edgecolor="none", alpha=0.85, pad=1),
            )
            y += gap
    for i, (c0, c1) in enumerate(zip(YEARS, YEARS[1:], strict=False)):
        f = fl[(fl.cop_from == c0)]
        if only_fossil:
            f = f[f.label_from.isin(cats) & f.label_to.isin(cats)]
        f = f.assign(
            o0=[order.index((b, l)) for b, l in zip(f.badge_from, f.label_from, strict=False)],
            o1=[order.index((b, l)) for b, l in zip(f.badge_to, f.label_to, strict=False)],
        ).reset_index(drop=True)
        out, inn = {}, {}
        for r in f.sort_values(["o0", "o1"]).itertuples():  # leave a block in the order of arrival
            s = pos[(c0, r.badge_from, r.label_from)]
            out[r.Index] = s[1]
            s[1] += r.persons
        for r in f.sort_values(["o1", "o0"]).itertuples():  # arrive in the order of departure
            t = pos[(c1, r.badge_to, r.label_to)]
            inn[r.Index] = t[2]
            t[2] += r.persons
        grey_first = f.assign(g=f.label_to.isin(LABELS)).sort_values("g")  # coloured ribbons on top
        for r in grey_first.itertuples():
            ribbon(
                ax,
                i + w / 2,
                out[r.Index],
                out[r.Index] + r.persons,
                i + 1 - w / 2,
                inn[r.Index],
                inn[r.Index] + r.persons,
                *ribbon_style(r.label_to, cats, col, colours is not None),
            )
    ax.set_xlim(-0.35, len(YEARS) - 0.45)
    ax.set_xticks(range(len(YEARS)))
    ax.set_xticklabels(YEARS, fontsize=9, fontweight="bold")
    ax.xaxis.set_ticks_position("top")
    ax.set_yticks([])
    ax.invert_yaxis()
    for s in ax.spines.values():
        s.set_visible(False)
    ax.xaxis.grid(False)
    ax.tick_params(length=0)


SHORTB = {"Party": "Party", "Party overflow": "Overflow", "observer": "Observer sheets"}


COPC = ["#c6dbef", "#6baed6", "#2171b5", "#08306b"]  # one hue, light to dark: COP28 to COP31


def chart_flow(t: pd.DataFrame, fl: pd.DataFrame):
    nodes = {(r.cop, r.badge, l): r[l] for _, r in t.iterrows() for l in LABELS + [GREY_L]}
    fig = R.fig_(
        12.6,
        11.2,
        "Who came back: all participants and fossil-linked participants, COP28 to COP31",
        "Each column is one COP's list, in three blocks: Party badge, Party overflow badge, observer sheets. "
        "Colour: the COP31 report's fossil label\nfor the delegate's organisation; grey: not shown to be "
        "fossil-linked. Ribbons join the same name in two consecutive lists, coloured by the later label.",
        [(SHORT[l], COLOUR[l]) for l in LABELS + [GREY_L]],
    )
    tot = max(sum(v for (c, _, _), v in nodes.items() if c == cop) for cop in YEARS)
    ax1 = R.axes(fig, 0.4, 12.2, 0.35, 0, "A. All participants", height=5.2)
    alluvial(ax1, nodes, fl, False, gap=tot * 0.035)
    ax1.set_ylim(tot * 1.1, 0)
    fos = max(sum(v for (c, _, l), v in nodes.items() if c == cop and l in LABELS) for cop in YEARS)
    ax2 = R.axes(
        fig,
        0.4,
        12.2,
        6.35,
        0.9,
        "B. Fossil-linked participants only (same chart, enlarged about "
        f"{round(tot / fos / 10) * 10}-fold)",
        height=None,
    )
    alluvial(ax2, nodes, fl, True, gap=fos * 0.12)
    ax2.set_ylim(fos * 1.35, 0)
    R.note(
        fig,
        SRC
        + "Party and Party overflow: rule D6. A ribbon is a name in both lists, not a verified person; "
        "a name that occurs twice in one list is left out.\nOur labels can reach only organisations that came to "
        "COP31, so earlier years are undercounted; see chart 14 for the year-fair check. No web search. Provisional.",
    )
    fig.savefig(
        CHARTS / "chart13_flow_over_time.png", dpi=170, bbox_inches="tight", facecolor="white"
    )
    plt.close(fig)


def chart_badges(t: pd.DataFrame):
    fig = R.fig_(
        12.6,
        5.6,
        "Fossil-linked participants by badge, COP28 to COP31",
        "Delegates whose organisation carries a COP31 fossil label, by badge and COP. Right: per 1,000 "
        "delegates on that badge, our labels and the\nBanking on Climate Chaos (BoCC) expansion list, which "
        "does not depend on who came to COP31.",
        [(SHORT[l], COLOUR[l]) for l in LABELS],
    )
    ax = R.axes(fig, 2.2, 8.4, 0.3, 0.75)
    rows, y, ticks = [], 0, []
    for b in BADGES:
        for cop in YEARS:
            rows.append((y, t[(t.cop == cop) & (t.badge == b)].iloc[0], b, cop))
            ticks.append(cop)
            y += 1
        y += 0.6
    mx = t.fossil_linked.max()
    for y, r, _b, _cop in rows:
        x = 0
        for l in LABELS:
            R.seg(ax, y, x, r[l], COLOUR[l], R.num(r[l]), minw=mx * 0.05, size=7.2)
            x += r[l]
        ax.text(x + mx * 0.01, y, R.num(r.fossil_linked), va="center", fontsize=7.6, color=R.INK)
    ax.set_yticks([y for y, *_ in rows])
    ax.set_yticklabels(ticks, fontsize=8.3)
    ax.set_ylim(rows[-1][0] + 0.6, -0.6)
    for b in BADGES:
        y0 = [y for y, _, bb, _ in rows if bb == b][0]
        ax.text(
            -0.09,
            y0 - 0.75,
            SHORTB[b].upper(),
            transform=ax.get_yaxis_transform(),
            fontsize=7.8,
            fontweight="bold",
            color=R.MUTED,
            va="center",
        )
    ax.set_xlim(0, mx * 1.12)
    ax.xaxis.set_major_formatter(lambda v, _: R.num(v))
    ax2 = R.axes(fig, 9.0, 12.3, 0.3, 0.75, "Per 1,000 delegates on the badge")
    for y, r, _b, _cop in rows:
        ax2.plot([r.bocc_per_1000, r.per_1000], [y, y], color=R.GRID, linewidth=2, zorder=2)
        ax2.scatter(
            [r.per_1000], [y], color=R.T2, s=26, zorder=3, label="Our labels" if y == 0 else None
        )
        ax2.scatter(
            [r.bocc_per_1000],
            [y],
            color=R.INK,
            marker="D",
            s=20,
            zorder=3,
            label="BoCC list" if y == 0 else None,
        )
    ax2.set_yticks([])
    ax2.set_ylim(rows[-1][0] + 0.6, -0.6)
    ax2.legend(loc="lower right", fontsize=7.8, frameon=False)
    R.note(
        fig,
        SRC + "Observer sheets: home organisation, else the nominating body. Our labels reach only "
        "organisations that came to COP31: earlier years are undercounted by the method.\nA change over time is "
        "read only where the BoCC series moves the same way. No web search. Provisional.",
    )
    fig.savefig(
        CHARTS / "chart14_fossil_by_badge_over_time.png",
        dpi=170,
        bbox_inches="tight",
        facecolor="white",
    )
    plt.close(fig)


def dots(ax, tab: pd.DataFrame, col: str, labels: list[str], bold=()):
    for i, k in enumerate(labels):
        v = [tab.get((k, c), float("nan")) for c in YEARS]
        ax.plot([min(v), max(v)], [i, i], color=R.GRID, linewidth=2, zorder=2)
        for c, x, colr in zip(YEARS, v, COPC, strict=False):
            ax.scatter(
                [x],
                [i],
                color=colr,
                s=28,
                zorder=3,
                edgecolor="white",
                linewidth=0.5,
                label=c if i == 0 else None,
            )
    R.ylab(ax, labels, bold=bold)


def chart_groups(gr: pd.DataFrame, dl: pd.DataFrame):
    g = gr.groupby(["group", "cop"])[["delegates", "fossil_linked", "bocc"]].sum()
    g["per_1000"] = 1000 * g.fossil_linked / g.delegates
    g["bocc_per_1000"] = 1000 * g.bocc / g.delegates
    order = [R.ALL_ROW] + R.GORDER
    labels = [R.GSHORT.get(x, x) for x in order]
    d = dl.groupby(["delegation", "cop"])[["delegates", "fossil_linked"]].sum()
    top = (
        d.fossil_linked.groupby("delegation")
        .sum()
        .sort_values(ascending=False)
        .head(20)
        .index.tolist()
    )
    fig = R.fig_(
        12.6,
        8.6,
        "Fossil-linked delegates by negotiating group and delegation, COP28 to COP31",
        "Party and Party overflow badges. Left: per 1,000 delegates of the group, our labels. Right: the 20 "
        "delegations with the most fossil-linked delegates\nacross the four COPs, counts. One dot per COP.",
        [(c, colr) for c, colr in zip(YEARS, COPC, strict=False)],
    )
    ax1 = R.axes(
        fig, 2.9, 6.3, 0.3, 0.75, "Negotiating groups: per 1,000 delegates", height=0.3 * len(order)
    )
    dots(
        ax1,
        {(R.GSHORT.get(k, k), c): v for (k, c), v in g.per_1000.items()},
        "per_1000",
        labels,
        bold=(0,),
    )
    ax2 = R.axes(
        fig, 8.4, 12.3, 0.3, 0.75, "Delegations: fossil-linked delegates", height=0.3 * len(top)
    )
    dots(ax2, {(k, c): v for (k, c), v in d.fossil_linked.items()}, "fossil_linked", top)
    ax2.xaxis.set_major_formatter(lambda v, _: R.num(v))
    R.note(
        fig,
        SRC
        + "Groups overlap and use the report's member lists. Our labels reach only organisations that "
        "came to COP31: earlier years are undercounted by the method;\nthe BoCC check by group is in the table "
        "over_time_by_group.csv. No web search. Provisional.",
    )
    fig.savefig(
        CHARTS / "chart15_groups_delegations_over_time.png",
        dpi=170,
        bbox_inches="tight",
        facecolor="white",
    )
    plt.close(fig)


def main(argv: list[str]) -> None:
    d31 = R.load()
    ref, parties = tier_reference(d31)
    m = EY.Matcher(ref, parties)
    bocc = EY.bocc_index(pd.read_csv(EY.BOCC, dtype=str))
    a = pd.concat([load_cop(c, m, bocc) for c in YEARS], ignore_index=True)
    t = by_badge(a)
    fl = flows(a)
    dl, gr = by_group(a)
    t.to_csv(TABLES / "over_time_by_badge.csv", index=False)
    fl.to_csv(TABLES / "over_time_flows.csv", index=False)
    dl.to_csv(TABLES / "over_time_by_delegation.csv", index=False)
    gr.to_csv(TABLES / "over_time_by_group.csv", index=False)
    # The check against the report: COP31 Party badges, our carried labels against the report's own counts.
    rep = d31[d31.energy.isin(LABELS)].groupby("energy").size()
    got = a[(a.cop == "COP31") & (a.badge != "observer")].label.value_counts()
    chk = (
        pd.DataFrame({"report": rep, "carried_by_name": got.reindex(LABELS)}).fillna(0).astype(int)
    )
    chk.to_csv(TABLES / "over_time_check_cop31.csv")
    print(chk.to_string())
    print(t.to_string(index=False))
    chart_flow(t, fl)
    chart_badges(t)
    chart_groups(gr, dl)


if __name__ == "__main__":
    main(sys.argv[1:])
