"""Charts for analysis.parties_clusters: one block per group - the group's average mix as a 100%
bar, then its member delegations, largest first. Colours and helpers as in parties_kind."""
import textwrap
from pathlib import Path

import pandas as pd
from matplotlib.patches import Patch

from analysis import parties_clusters as C
from analysis import wave_progress as WP

TEXT = {
    "declaration": (
        "Declaration patterns: what the published list says about the delegates of all {n} "
        "Party delegations. PROVISIONAL",
        "Each delegation is described by the shares of its delegates whose organisation, as "
        "written on the list, the name rules place as public sector, business, civil society or "
        "other, or not at all (not stated).\nDelegations with similar shares are grouped (Ward "
        "clustering; the number of groups chosen by silhouette score, 3 to 8). Bars: the "
        "group's average delegation.\nNumber after each name: delegates (Party and overflow "
        "badges, a person on both counted once). ° = under {m} delegates, placed in the "
        "nearest group afterwards. Not checked by the expert."),
    "constituency": (
        "Constituency: who the identified delegates represent, {n} Party delegations. "
        "PROVISIONAL",
        "Shares among delegates with a kind only (not stated left out). * = web search results "
        "included (EU 27 and the EU delegation so far); every other delegation is the list's "
        "declared part only,\nso its business share is a floor: business is mostly what the "
        "list leaves unstated. Number after each name: % of its delegates identified. "
        "° = under {m} identified delegates,\nplaced in the nearest group afterwards. Grouping "
        "as for declaration patterns (Ward, silhouette). Not checked by the expert."),
}
WRAP = 205
LINE = 0.34  # one line of the member list, in bar units


def names(members: pd.DataFrame, grouping: str) -> str:
    out = []
    for r in members.sort_values("delegates", ascending=False).to_dict("records"):
        mark = "°" if r[f"{grouping}_assigned_after"] else ""
        if grouping == "declaration":
            out.append(f"{r['label']}{mark} {r['delegates']}")
        else:
            star = "*" if r["searched_delegates"] else ""
            pct = 100 * r["identified_after"] / r["delegates"]
            out.append(f"{r['label']}{star}{mark} {pct:.0f}%")
    return textwrap.fill(", ".join(out), WRAP)


def draw_groups(t: pd.DataFrame, prof: pd.DataFrame, grouping: str, path: Path) -> None:
    kinds = list(C.DECLARED) + (["not_identified"] if grouping == "declaration" else [])
    seg = [s for s in WP.KIND_SEG if s[0] in kinds]
    p = prof[prof["grouping"] == grouping].sort_values("group")
    col = f"{grouping}_group"
    blocks = [(r, names(t[t[col] == r["group"]], grouping)) for r in p.to_dict("records")]
    none = t[t[col] == 0]
    lines = sum(2.85 + (b.count("\n") + 1) * LINE for _, b in blocks) + (2 if len(none) else 0)
    fig, ax = WP._fig(lines + 1, width=11.0)
    y = 0.0
    for r, text in blocks:
        ax.text(0, y, f"Group {r['group']}: {r['delegations']} delegations, "
                      f"{r['delegates']:,} delegates", fontsize=8.5, color=WP.INK,
                weight="bold", va="center")
        ax.text(100, y, r["profile"], fontsize=7.5, color=WP.INK, va="center", ha="right")
        y += 0.85
        left = 0.0
        for key, _, colour, ink in seg:
            w = r[f"mean_{C.SHORT_KIND[key]}"]
            if w > 0:
                WP._seg(ax, y, left, w, colour, ink, f"{w:.0f}%", False, label_min=5)
                left += w
        y += 0.75
        ax.text(0, y - 0.25, text, fontsize=6.6, color=WP.INK, va="top", linespacing=1.55)
        y += (text.count("\n") + 1) * LINE + 1.0
    if len(none):
        ax.text(0, y, "No delegate identified, so no constituency: " +
                ", ".join(f"{x} ({n})" for x, n in zip(none["label"], none["delegates"])),
                fontsize=7, color=WP.INK, va="center")
        y += 1
    ax.set_xlim(-0.5, 100.5)
    ax.set_ylim(y - 0.4, -0.7)
    title, note = TEXT[grouping]
    n = int(p["delegations"].sum()) + len(none)
    handles = [Patch(facecolor=c, edgecolor=WP.SURFACE,
                     label="Not stated on the list" if k == "not_identified" else lab)
               for k, lab, c, _ in seg]
    WP._finish(fig, ax, title.format(n=n), note.format(m=C.MIN_SIZE), path, handles,
               len(handles), 1)


# Matrix cells: shade from the number of delegations (one hue, light to dark; the blues of the
# kind charts). (upper bound, fill, text ink) per step; 0 delegations = surface.
MATRIX_STEPS = ((9, "#efeee9", WP.INK), (29, "#dddbd3", WP.INK), (10**6, "#c4c1b6", WP.INK))
# neutral, so the cell shading (how many delegations) never reads as a kind colour
SHOW = 8   # names listed per cell, largest first; the CSV has every delegation


def cell_names(members: pd.DataFrame, width: int = 30) -> str:
    m = members.sort_values("delegates", ascending=False)
    out = [f"{r['label']}{'*' if r['searched_delegates'] else ''}"
           for r in m.head(SHOW).to_dict("records")]
    more = len(m) - SHOW
    return textwrap.fill(", ".join(out) + (f" + {more} more" if more > 0 else ""), width)


def _minibars(ax, x, y, m: pd.DataFrame, width: float = 0.66, unknown: bool = False) -> None:
    """Two thin 100% bars at (x, y): the members' average declared pattern (list, all
    delegates) and average constituency (identified delegates), as in the member charts.
    unknown=True draws the second bar over all delegates instead ("now"), so the delegates
    still not identified show as its grey part."""
    from matplotlib.patches import Rectangle
    pairs = (("list", shares(m, "list", ALL_KINDS, "delegates").mean()),
             ("now", shares(m, "search", ALL_KINDS, "delegates").mean()) if unknown else
             ("identified", shares(m, "search", C.DECLARED, "identified_after").mean()))
    for k, (lab, s) in enumerate(pairs):
        yy = y + 0.13 * k
        ax.text(x, yy, lab, fontsize=6.8, color=WP.INK, va="center", ha="left")
        left = x + 0.92 - width
        for key, _, colour, ink in WP.KIND_SEG:
            w = s.get(key, 0)
            if w > 0:
                ax.add_patch(Rectangle((left, yy - 0.05), width * w / 100, 0.1,
                                       facecolor=colour, edgecolor=WP.SURFACE, lw=0.6))
                if w >= 14:
                    ax.text(left + width * w / 200, yy, f"{w:.0f}", fontsize=6, color=ink,
                            ha="center", va="center")
                left += width * w / 100


def draw_matrix(t: pd.DataFrame, prof: pd.DataFrame, path: Path, names: dict | None = None,
                title: str | None = None, method: str | None = None,
                csv: str = "parties_clusters_PROVISIONAL.csv", margins: bool = True,
                star_note: str | None = None, unknown: bool = False,
                cell_note=None, extra=None, extra_h: float = 0.0,
                extra_handles: list | None = None) -> None:
    """unknown: True draws the second bar of each cell over all delegates, the not identified
    in grey (see _minibars); cell_note: optional function(members) -> one line of text drawn
    between the names and the bars of a cell.
    names: optional {(grouping, group): header name} in place of "Declaration 1" etc.;
    title, method: optional replacements for the title and the first line of the note;
    margins: False leaves out the whole-group average bars on the right and at the bottom;
    extra: optional function(ax, x, y, members) drawing more bars under a cell's two, in a band
    extra_h cells tall; extra_handles: legend entries for them."""
    import matplotlib.pyplot as plt
    from matplotlib.patches import Patch, Rectangle
    names = names or {}
    p = prof.set_index(["grouping", "group"])
    rows = sorted(t["declaration_group"].unique())
    left_out = t[t["constituency_group"] == 0]
    t = t[t["constituency_group"] > 0]
    cols = sorted(t["constituency_group"].unique())
    ph = 1 + extra_h   # row pitch, in cells
    fig, ax = plt.subplots(figsize=(15, 2.7 * ph * len(rows) + 3.4), dpi=200)
    fig.patch.set_facecolor(WP.SURFACE)
    ax.set_facecolor(WP.SURFACE)
    ax.axis("off")
    lw, n = 1.1, len(cols)   # width of the row-label column, in cells; then the cells
    for j, c in enumerate(cols):
        head = (names.get(("constituency", c), f"Constituency {c}") + "\n"
                + textwrap.fill(p.loc[("constituency", c), "profile"], 28))
        ax.text(lw + j + 0.5, -0.06, head, ha="center", va="bottom", fontsize=8.5,
                color=WP.INK, weight="bold", linespacing=1.4)
    if margins:
        ax.text(lw + n + 0.5, -0.06, "Whole declaration\ngroup (average)", ha="center",
                va="bottom", fontsize=8.5, color=WP.INK, weight="bold", linespacing=1.4)
    for i0, r in enumerate(rows):
        i = i0 * ph
        pr = p.loc[("declaration", r)]
        ax.text(lw - 0.06, i + 0.4, names.get(("declaration", r), f"Declaration {r}") + "\n" +
                textwrap.fill(pr["profile"], 22) + f"\n{pr['delegations']} delegations",
                ha="right", va="center", fontsize=8.5, color=WP.INK, linespacing=1.4)
        for j, c in enumerate(cols):
            m = t[(t["declaration_group"] == r) & (t["constituency_group"] == c)]
            fill, ink = WP.SURFACE, WP.INK
            for top, f, k in MATRIX_STEPS:
                if len(m) and len(m) <= top:
                    fill, ink = f, k
                    break
            ax.add_patch(Rectangle((lw + j + 0.02, i + 0.02), 0.96, 0.96 + extra_h, facecolor=WP.SURFACE,
                                   edgecolor="#e3e2dc", lw=0.8))
            if len(m):
                ax.add_patch(Rectangle((lw + j + 0.02, i + 0.02), 0.96, 0.62, facecolor=fill,
                                       edgecolor=fill, lw=0.8))
                ax.text(lw + j + 0.06, i + 0.07, f"{len(m)} delegation{'s' * (len(m) > 1)}"
                        f"\n{int(m['delegates'].sum()):,} delegates", fontsize=8.5,
                        color=ink, weight="bold", va="top", linespacing=1.3)
                ax.text(lw + j + 0.06, i + 0.25, cell_names(m), fontsize=8.5, color=ink,
                        va="top", linespacing=1.4)
                if cell_note:
                    ax.text(lw + j + 0.05, i + 0.685, cell_note(m), fontsize=6.8,
                            color=WP.INK, va="center", ha="left")
                _minibars(ax, lw + j + 0.05, i + 0.76, m, unknown=unknown)
                if extra:
                    extra(ax, lw + j + 0.05, i + 1.02, m)
        if margins:
            _minibars(ax, lw + n + 0.05, i + 0.76, t[t["declaration_group"] == r],
                      unknown=unknown)
    y = len(rows) * ph
    if margins:
        ax.text(lw - 0.06, y + 0.21, "Whole constituency\ngroup (average)", ha="right",
                va="center", fontsize=8.5, color=WP.INK, weight="bold", linespacing=1.4)
        for j, c in enumerate(cols):
            _minibars(ax, lw + j + 0.05, y + 0.15, t[t["constituency_group"] == c],
                      unknown=unknown)
    ax.set_xlim(0, lw + n + (1 if margins else 0.05))
    ax.set_ylim(y + (0.42 if margins else 0.05), -0.5)
    handles = [Patch(facecolor=f, label=lab) for (_, f, _), lab in
               zip(MATRIX_STEPS, ("cell: 1-9 delegations", "10-29", "30 or more"))]
    handles += [Patch(facecolor=c, edgecolor=WP.SURFACE,
                      label=("Not stated on the list (list) / still not identified (now)"
                             if unknown else "Not stated on the list")
                      if k == "not_identified" else lab)
                for k, lab, c, _ in WP.KIND_SEG if k in ALL_KINDS]
    WP._finish(fig, ax, title or "Declaration pattern against constituency: the "
                        f"{len(t)} Party delegations in both groupings. PROVISIONAL",
               (method or "Rows: groups by what the published list declares. Columns: groups "
                "by who the identified delegates represent (shares among delegates with a "
                "kind).") + "\n"
               "Names: the largest delegations in the cell. Bars under each cell"
               + (", and in the margins for whole groups" if margins else "") +
               ": average % per delegation, list = what the list "
               "declares about all delegates, " +
               ("now = all delegates after rules and web search, grey = still not identified.\n"
                if unknown else "identified = who the identified delegates represent.\n") + (star_note if star_note is not None else
               "* = web search results included "
               "(EU 27 and the EU delegation so far); every other delegation's constituency is "
               "the list's declared part only, so its business share is a floor.") + "\n"
               f"Full list per delegation: {csv}. "
               + (f"Left out, no delegate identified yet: {', '.join(left_out['label'])}. "
                  if len(left_out) else "") +
               "Not checked by the expert.",
               path, handles + (extra_handles or []),
               len(handles) if not extra_handles else 3,
               1 if not extra_handles else -(-(len(handles) + len(extra_handles)) // 3)
               + sum(h.get_label().count("\n") for h in extra_handles))  # wrapped labels


# One chart per group: every member delegation as two 100% bars, exactly what each grouping saw -
# left the declaration (all delegates, as the list states them), right the constituency
# (identified delegates only, after search where one ran). Members are split by the other
# grouping, each part with its average first, so similar and dissimilar members show.
ALL_KINDS = C.DECLARED + ("not_identified",)
GAP = 12   # between the two bars, in % units


def shares(t: pd.DataFrame, prefix: str, kinds: tuple, denom: str) -> pd.DataFrame:
    """% of `denom` per kind, columns named by kind; 0 where the denominator is 0."""
    x = t[[f"{prefix}_{k}" for k in kinds]].set_axis(list(kinds), axis=1)
    return x.div(t[denom].where(t[denom] > 0), axis=0).mul(100).fillna(0)


def _bar(ax, y, offset, row: pd.Series) -> None:
    left = offset
    for key, _, colour, ink in WP.KIND_SEG:
        w = row.get(key, 0)
        if w > 0:
            WP._seg(ax, y, left, w, colour, ink, f"{w:.0f}%", False, label_min=8)
            left += w


def draw_members(t: pd.DataFrame, prof: pd.DataFrame, grouping: str, group: int,
                 path: Path) -> None:
    other = "constituency" if grouping == "declaration" else "declaration"
    m = t[(t[f"{grouping}_group"] == group) & (t["constituency_group"] > 0)]
    dec = shares(m, "list", ALL_KINDS, "delegates")
    con = shares(m, "search", C.DECLARED, "identified_after")
    key = (dec["not_identified"] if grouping == "declaration" else -con["public_sector"])
    p = prof.set_index(["grouping", "group"])
    subs = sorted(m[f"{other}_group"].unique())
    fig, ax = WP._fig(len(m) + 2.6 * len(subs) + 1.5, width=11.0)
    x1 = 100 + GAP
    ax.text(50, -0.9, "Declared on the list\n(all delegates)", ha="center", va="bottom",
            fontsize=7.5, color=WP.INK, weight="bold")
    ax.text(x1 + 50, -0.9, "Constituency\n(identified delegates only)", ha="center",
            va="bottom", fontsize=7.5, color=WP.INK, weight="bold")
    y = 0.0
    for s in subs:
        cell = m[m[f"{other}_group"] == s]
        idx = key.loc[cell.index].sort_values(kind="stable").index
        ax.text(-46, y, f"{other.capitalize()} {s} ({p.loc[(other, s), 'profile']}): "
                f"{len(cell)} delegation{'s' * (len(cell) > 1)}", fontsize=8, color=WP.INK,
                weight="bold", va="center")
        y += 1
        for label, d, c, bold in [("average", dec.loc[idx].mean(), con.loc[idx].mean(), True)] + [
                (f"{t.at[i, 'label']}{'*' if t.at[i, 'searched_delegates'] else ''}"
                 f"{'°' if t.at[i, f'{grouping}_assigned_after'] else ''} "
                 f"({t.at[i, 'delegates']})", dec.loc[i], con.loc[i], False) for i in idx]:
            ax.text(-2, y, label, ha="right", va="center", fontsize=7, color=WP.INK,
                    weight="bold" if bold else "normal")
            _bar(ax, y, 0, d)
            _bar(ax, y, x1, c)
            y += 1.35 if bold else 1
        y += 0.6
    ax.set_xlim(-47, x1 + 101)
    ax.set_ylim(y - 0.4, -2.6)
    pr = p.loc[(grouping, group)]
    handles = [Patch(facecolor=c, edgecolor=WP.SURFACE,
                     label="Not stated on the list" if k == "not_identified" else lab)
               for k, lab, c, _ in WP.KIND_SEG if k in ALL_KINDS]
    WP._finish(fig, ax, f"{grouping.capitalize()} group {group} ({pr['profile']}):\nits "
                        f"{len(m)} delegations, split by {other} group. PROVISIONAL",
               "Each row: the two patterns the groupings were made from, in % (numbers on "
               "segments of 8% or more). Left: what the published list says about all "
               "delegates. Right: who the identified delegates represent.\n"
               "* = web search results included (EU 27 and the EU delegation so far); for every "
               "other delegation the right bar is the list's declared part only, so business "
               "there is a floor. Number in brackets: delegates.\n"
               f"° = placed in this group afterwards (under {C.MIN_SIZE} delegates or identified "
               "delegates). Delegations with no delegate identified yet are left out. "
               "Not checked by the expert.",
               path, handles, len(handles), 1)
