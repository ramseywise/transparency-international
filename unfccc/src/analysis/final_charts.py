"""The charts that answer the research questions, drawn from the final dataset. PROVISIONAL.

Reads analysis.final_dataset (for who the delegates represent) and its outputs in
outputs/final/ (funnel and fossil detail), and writes to outputs/final/:
  kind_by_delegation_PROVISIONAL.png  Q1, all Party delegations: who the delegates represent,
                                      one row per delegation, Party badge solid, overflow hatched
  funnel_PROVISIONAL.png              how far each delegate got: organisation given, kind known,
                                      business, fossil answer; gaps drawn in grey
  business_fossil_PROVISIONAL.png     Q2, business delegates: the fossil answer, one bar per
                                      codebook version (versions are never pooled)
Counts only, no names. Colours are those of analysis.country_charts (validated there).
Run from unfccc/: PYTHONPATH=src uv run python -I -m analysis.final_charts
"""
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

from analysis import final_dataset as F  # noqa: E402
from analysis import wave_progress as WP  # noqa: E402
from analysis.country_charts import GREY, INK, MUTED, NO_EVIDENCE, SURFACE  # noqa: E402

OUT = F.OUT
SHORT = {"United Kingdom of Great Britain and Northern Ireland": "United Kingdom",
         "Democratic People's Republic of Korea": "DPR Korea",
         "Democratic Republic of the Congo": "DR Congo",
         "Lao People's Democratic Republic": "Lao PDR",
         "Saint Vincent and the Grenadines": "St Vincent and the Grenadines"}
CHART_KIND = {"media": "other", "unknown": "not_identified", "": "not_identified"}
KNOWN, GAP = "#3987e5", GREY
FOSSIL_SEG = (("tier", "Fits a fossil tier", "#ad3f14", "white"),
              ("none found", "No link found", "#104281", "white"),
              ("unknown", "Searched, neither yes nor no", NO_EVIDENCE, INK))


def kind_rows(full) -> list[dict]:
    """Rows for wave_progress.draw_kind: delegates by delegation, kind and badge (counted once).
    Kind is kind_counted: the organisation's kind, or for a delegate with no organisation the
    role rule's kind from the title or department (decided 2026-11-29; both count)."""
    d = full[full["counted_once"]].copy()
    d["kind"] = d["kind_counted"].replace(CHART_KIND)
    d["party"] = (d["badge"] == "Party").astype(int)
    d["overflow"] = 1 - d["party"]
    g = d.groupby(["delegation", "kind"])[["party", "overflow"]].sum().reset_index()
    return [{"delegation": SHORT.get(r["delegation"], r["delegation"].split(" (")[0]),
             "kind": r["kind"], "codebook": "", "party": int(r["party"]),
             "overflow": int(r["overflow"]), "delegates": int(r["party"] + r["overflow"])}
            for r in g.to_dict("records")]


def _read(name: str) -> list[dict]:
    with open(OUT / name, newline="") as f:
        return list(csv.DictReader(f))


def funnel_rows(funnel: list[dict]) -> list[tuple[int, str, int, bool]]:
    """(indent, label, delegates, is_gap) from funnel_PROVISIONAL.csv."""
    n = {r["what"]: int(r["delegates"]) for r in funnel}
    role = "no organisation, kind from title or department (role rule): "
    no_kind = n[role + "none inferred"]
    no_org = n["no organisation given (person lookup: not yet applied)"]
    return [
        (0, "Delegates (Parties and Party overflow, each counted once)", n["delegates counted"], False),
        (1, "No organisation given", no_org, True),
        (2, "kind from title or department (role rule, counted)",
         no_org - no_kind, False),
        (2, "nothing to go on yet (person lookup not done)", no_kind, True),
        (1, "Organisation given", n["organisation given"], False),
        (2, "kind from a classified record (web evidence)",
         n["kind from a classified record (organisation search or code route)"], False),
        (2, "kind from a name rule (name only, not checked)", n["kind from a name rule only"], False),
        (2, "kind not yet known", n["kind not yet known"], True),
        (1, "Business (of those with a kind)", n["business"], False),
        (2, "fossil: fits a tier", n["business, fossil: tier"], False),
        (2, "fossil: no link found", n["business, fossil: none found"], False),
        (2, "fossil: searched, neither yes nor no", n["business, fossil: unknown"], True),
        (2, "fossil: not yet searched", n["business, fossil: not yet assessed"], True),
    ]


def _frame(n_rows: int, width: float = 8.2):
    fig, ax = plt.subplots(figsize=(width, 0.32 * n_rows + 1.9), dpi=200)
    fig.patch.set_facecolor(SURFACE)
    ax.set_facecolor(SURFACE)
    ax.axis("off")
    return fig, ax


def _close(fig, title: str, note: str, path: Path) -> None:
    h = fig.get_figheight()
    fig.text(0.02, 1 - 0.12 / h, title, fontsize=10, color=INK, weight="bold", va="top")
    fig.text(0.02, 0.08 / h, note, fontsize=6.5, color=MUTED, va="bottom", linespacing=1.4)
    fig.savefig(path, facecolor=SURFACE)
    plt.close(fig)
    print(path)


def draw_funnel(rows, path: Path) -> None:
    """Rows down to "Business" are drawn as a share of all delegates; the fossil rows below it as
    a share of business delegates, after a gap, so the small fossil bars stay visible."""
    fig, ax = _frame(len(rows) + 1)
    top = rows[0][2]
    biz = next(i for i, r in enumerate(rows) if r[1].startswith("Business"))
    for i, (ind, lab, n, gap) in enumerate(rows):
        y = i + (1 if i > biz else 0)
        if i == biz + 1:
            ax.text(-2, y - 1, "fossil answer, as a share of business delegates:", ha="right",
                    va="center", fontsize=7, color=MUTED, style="italic")
        w = 100 * n / (rows[biz][2] if i > biz else top)
        ax.barh(y, w, height=0.62, color=GAP if gap else KNOWN, edgecolor=SURFACE, lw=1.5)
        ax.text(-2 + 0 * ind, y, ("    " * ind) + lab, ha="right", va="center", fontsize=7.5,
                color=INK, weight="bold" if ind < 2 else "normal")
        ax.text(w + 1, y, f"{n:,}", ha="left", va="center", fontsize=7.5, color=INK)
    ax.set_xlim(-95, 112)
    ax.set_ylim(len(rows) + 0.6, -0.6)
    ax.legend(handles=[Patch(facecolor=KNOWN, label="answered (inferred or found)"),
                       Patch(facecolor=GAP, label="gap: not yet known or not searched")],
              loc="upper left", bbox_to_anchor=(0, 0), ncol=2, frameon=False, fontsize=7.5,
              labelcolor=MUTED)
    fig.subplots_adjust(left=0.02, right=0.98, top=1 - 0.45 / fig.get_figheight(),
                        bottom=0.95 / fig.get_figheight())
    _close(fig, "How far each delegate got. PROVISIONAL",
           "Bar length: share of all delegates; the fossil rows: share of business delegates. "
           "Business counts only delegates whose organisation has a kind.\nKinds and fossil answers come from several codebook "
           "versions (0.16-0.21); see the fossil chart for the split. Not checked by the expert.",
           path)


def fossil_rows(detail: list[dict]) -> tuple[list[tuple[str, dict]], int]:
    """[(version, {result: delegates})] in version order, and the delegates not yet assessed."""
    per: dict = {}
    pending = 0
    for r in detail:
        if r["section"] != "result":
            continue
        if r["category"] == "not yet assessed":
            pending += int(r["delegates"])
            continue
        per.setdefault(r["codebook_version"], {})[r["category"]] = int(r["delegates"])
    order = sorted(per, key=lambda v: tuple(int(x) for x in v.split(".")))
    return [(v, per[v]) for v in order], pending


def draw_fossil(rows, pending: int, path: Path) -> None:
    fig, ax = _frame(len(rows) + 1)
    for y, (v, bar) in enumerate(rows):
        total, left = sum(bar.values()), 0.0
        for key, _, colour, ink in FOSSIL_SEG:
            n = bar.get(key, 0)
            if n:
                w = 100 * n / total
                ax.barh(y, w, left=left, height=0.62, color=colour, edgecolor=SURFACE, lw=1.5)
                if w >= 6:
                    ax.text(left + w / 2, y, f"{n:,}", ha="center", va="center", fontsize=7,
                            color=ink)
                left += w
        ax.text(-2, y, f"codebook {v} ({total:,})", ha="right", va="center", fontsize=8,
                color=INK)
    ax.set_xlim(-30, 101)
    ax.set_ylim(len(rows) - 0.4, -0.6)
    ax.legend(handles=[Patch(facecolor=c, edgecolor=GREY, label=lab)
                       for _, lab, c, _ in FOSSIL_SEG],
              loc="upper left", bbox_to_anchor=(0, 0), ncol=3, frameon=False, fontsize=7.5,
              labelcolor=MUTED)
    fig.subplots_adjust(left=0.02, right=0.98, top=1 - 0.45 / fig.get_figheight(),
                        bottom=1.15 / fig.get_figheight())
    _close(fig, "Business delegates: is the organisation fossil-linked? By codebook version. "
                "PROVISIONAL",
           "One bar per codebook version; versions are not added together. Bar: delegates of "
           "business organisations classified with that version.\n"
           f"Not drawn: {pending:,} business delegates not yet searched (kind from the name "
           "only). \"No link found\" is mostly the P1 proxy (absence of\nevidence in a "
           "register), which is not yet approved. Not checked by the expert.", path)


def main() -> None:
    full, _, _, _ = F.build()
    r = kind_rows(full)
    n, nd = sum(x["delegates"] for x in r), len({x["delegation"] for x in r})
    WP.draw_kind(r, f"All {nd} Party delegations: who the {n:,} delegates represent. "
                    "PROVISIONAL",
                 "Kind from a classified record (web evidence + classifier) where one exists,\n"
                 "otherwise from the name rules (name only) or, with no organisation, the title\n"
                 "or department (role rules); inferred kinds are not checked. Not identified = no "
                 "kind yet. Hatched = Party "
                 "overflow badge.\nA person on both badges is counted once. Not checked by the "
                 "expert.", OUT / "kind_by_delegation_PROVISIONAL.png")
    draw_funnel(funnel_rows(_read("funnel_PROVISIONAL.csv")), OUT / "funnel_PROVISIONAL.png")
    fr, pending = fossil_rows(_read("fossil_detail_PROVISIONAL.csv"))
    draw_fossil(fr, pending, OUT / "business_fossil_PROVISIONAL.png")


if __name__ == "__main__":
    main()
