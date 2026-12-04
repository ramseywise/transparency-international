"""The charts that answer the research questions, drawn from the final dataset. PROVISIONAL.

Reads analysis.final_dataset and writes to outputs/final/:
  Q1, who the state delegates represent
    kind_by_delegation      one row per Party delegation, Party badge solid, overflow hatched
    kind_cluster_matrix     the six groups (declaration x constituency), with the delegates
                            still not identified per cell (+ kind_clusters csv)
  Q2 and Q3, the business delegates: sector and energy interest. One bar throughout, each
  delegate placed once: fossil tier | grey area | renewable signal (see ENERGY)
    business_by_delegation  the 30 delegations with the most business delegates (+ csv)
    business_by_sector      one row per sector code (+ csv)
    fossil_cluster          the six groups of the kind matrix (+ fossil_clusters csv)
All file names end in _PROVISIONAL. Counts only, no names. parties_fossil_tiers (its own
module) splits the fossil answers by codebook version.
Run from unfccc/: PYTHONPATH=src uv run python -I -m analysis.final_charts
"""
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402
import pandas as pd  # noqa: E402

from analysis import final_dataset as F  # noqa: E402
from analysis import wave_progress as WP  # noqa: E402
from analysis.country_charts import GREY, INK, MUTED, NO_EVIDENCE, SURFACE  # noqa: E402

OUT = F.OUT
SHORT = {"United Kingdom of Great Britain and Northern Ireland": "United Kingdom",
         "Democratic People's Republic of Korea": "DPR Korea",
         "Democratic Republic of the Congo": "DR Congo",
         "Lao People's Democratic Republic": "Lao PDR",
         "Saint Vincent and the Grenadines": "St Vincent and the Grenadines",
         "United Republic of Tanzania": "Tanzania"}
CHART_KIND = {"media": "other", "unknown": "not_identified", "": "not_identified"}
KNOWN, GAP = "#3987e5", GREY
FOSSIL_SEG = (("tier", "Fits a fossil tier", "#ad3f14", "white"),
              ("none found", "No link found", "#104281", "white"),
              ("unknown", "Searched, neither yes nor no", NO_EVIDENCE, INK))


def kind_rows(full, split_searched: bool = False) -> list[dict]:
    """Rows for wave_progress.draw_kind: delegates by delegation, kind and badge (counted once).
    Kind is kind_counted: the organisation's kind, or for a delegate with no organisation the
    role rule's kind from the title or department (decided 2026-11-29; both count).
    split_searched: a delegate not identified who was not searched yet (final_dataset.
    identified_by: waiting for the organisation search or the person search, or excluded by
    role) becomes "not_run"; the rest of not identified were searched (organisation search,
    or person search that found no employer kind). Column "identified_by" is used if given."""
    d = full[full["counted_once"]].copy()
    d["kind"] = d["kind_counted"].fillna("").replace(CHART_KIND)
    if split_searched:
        if "identified_by" not in d:
            d["identified_by"] = F.identified_by(d)
        searched = d["identified_by"].astype(str).str[0].isin(["2", "3"])
        d.loc[(d["kind"] == "not_identified") & ~searched, "kind"] = WP.NOT_RUN[0]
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
           "versions (0.16-0.22); see the fossil chart for the split. Not checked by the expert.",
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


BUSINESS_KIND = "business_and_commercial"
RENEWABLE = "#1baf7a"  # validated against FOSSIL_SEG tier (deutan dE 15.7); counts always printed


# ---- clusters: the six v2 groups (parties_clusters_v2), drawn from the final data ---------------
# list   = what the published list itself settles: kinds identified by rule (name, role, register,
#          reference list); everything else counts as not stated on the list
# search = the kind as now known (rule or web search); unknown counts as not identified
# Thresholds and group rules unchanged from v2 (HIGH 0.15, DECLARED 0.80).

def cluster_table(full) -> "pd.DataFrame":
    import pandas as pd
    from analysis import parties_clusters_v2 as V2
    from analysis import parties_kind_stages as ST
    n = full[full["counted_once"]].copy()
    k = n["kind_final"].fillna("unknown").replace(CHART_KIND)
    by_rule = F.identified_by(n).str.startswith("1")
    n["list"] = k.where(by_rule, "not_identified")
    n["search"] = k
    t = pd.DataFrame({"delegates": n.groupby("delegation").size()})
    for col in ("list", "search"):
        x = pd.crosstab(n["delegation"], n[col]).reindex(columns=list(ST.KINDS), fill_value=0)
        t = t.join(x.add_prefix(f"{col}_"))
    t = t.fillna(0).astype(int).reset_index()
    t["identified_after"] = t["delegates"] - t["search_not_identified"]
    if "no_org_given" in n:   # of the not identified: those whose list entry names no organisation
        no_org = n["no_org_given"].fillna(False).astype(str).str.lower().eq("true")
        t["not_identified_no_org"] = t["delegation"].map(
            n[(k == "not_identified") & no_org].groupby("delegation").size()
        ).fillna(0).astype(int)
    t["searched_delegates"] = 0   # no star: every delegation now includes web search results
    t = V2.groups(t)
    t["label"] = t["delegation"].map(lambda d: SHORT.get(d, d.split(" (")[0]))
    return t


def _group_names():
    from analysis import parties_clusters_v2 as V2
    return ({("constituency", k): v for k, v in V2.CONSTITUENCY.items()} |
            {("declaration", k): v for k, v in V2.DECLARATION.items()})


def draw_kind_matrix(t, path: Path, b=None) -> None:
    """The kind matrix; with b (business_frame) each cell also gets the energy-signal bar and
    the sector bar of the business delegates of its delegations, pooled."""
    from analysis import parties_clusters_chart as CH
    from analysis import parties_clusters_v2 as V2
    shown = int((t["constituency_group"] > 0).sum())
    extra = handles = None
    if b is not None:
        def extra(ax, x, y, m):
            g = b[b["delegation"].isin(m["delegation"])]
            if not len(g):
                ax.text(x, y + 0.02, "no business delegates", fontsize=6.8, color=MUTED,
                        va="center", ha="left")
                return
            r = energy_counts(g) | sector_counts(g)
            ax.text(x, y + 0.02, f"{len(g):,} business delegates: tier 1 · 2 · 3 "
                    + " · ".join(f"{r[k]:,}" for k in TIER_KEYS)
                    + f", renewable {r['renewable word'] + r['renewables named']:,}",
                    fontsize=6.8, color=INK, va="center", ha="left")
            for k, (lab, parts) in enumerate((("energy", energy_parts()),
                                              ("sector", sector_parts()))):
                yy = y + 0.13 + 0.13 * k
                ax.text(x, yy, lab, fontsize=6.8, color=INK, va="center", ha="left")
                bar_parts(ax, x + 0.26, yy, r, parts, 0.66, 0.1, labels=False)
        handles = energy_handles() + sector_handles()
    CH.draw_matrix(
        t, V2.profiles(t), path, _group_names(),
        f"Who the delegates represent: {shown} Party delegations in six groups. PROVISIONAL",
        "Rows: share of delegates the published list itself places in a kind (name, role, "
        f"register rules), {V2.DECLARED:.0%} or more = mostly declared. Columns: who the "
        "identified delegates represent (rule or web search), business above "
        f"{V2.HIGH:.0%} first, then civil society above {V2.HIGH:.0%}, else public.",
        csv="kind_clusters_PROVISIONAL.csv", margins=False, unknown=True, cell_note=_gap_note,
        star_note="Every delegation includes web search results where a search ran; delegates "
                  "still not identified are left out of the column shares, so a share and a "
                  "delegation's column can move as they are identified. Line above the bars: "
                  "the cell's delegates still not identified, and how many of those have no "
                  "organisation on the list (a search by organisation cannot reach them)."
                  + (" Bottom two bars: the cell's business delegates pooled (not averaged "
                     "over delegations), energy signal and sector as in business_by_sector; "
                     "fossil signals are not checked by the expert." if b is not None else ""),
        extra=extra, extra_h=0.36 if b is not None else 0.0, extra_handles=handles)


def _gap_note(m) -> str:
    u, n = int(m["search_not_identified"].sum()), int(m["delegates"].sum())
    return (f"Not identified {u:,} of {n:,} ({u / n:.0%}), "
            f"{int(m['not_identified_no_org'].sum()):,} with no organisation")


FOSSIL_CAT = (  # (key, label, colour, ink); left of zero: a tier; right: none found, then grey
    ("tier 1", "Fits tier 1: fossil production is the core business", "#6e2206", "white"),
    ("tier 2", "Fits tier 2: utility with fossil supply or dependence", "#ad3f14", "white"),
    ("none found", "Searched: no fossil link found", "#3987e5", "white"),
    ("evidence not enough", "Searched: evidence not enough to say", "#c9c8c2", INK),
    ("not assessed", "Searched, fossil link not assessed (by a rule)", NO_EVIDENCE, INK),
    ("not searched", "Fossil link not yet searched", SURFACE, MUTED))


def fossil_cat(result: str, tiers: str, settle: str) -> str:
    result, tiers, settle = (str(x) if x == x else "" for x in (result, tiers, settle))
    if result == "tier":   # the headline tier (codebook: first met of 1, 2A, 2B-O); 2B-S alone,
        if "tier_1" in tiers:   # the wider variant (decision 35), sets no tier on the charts
            return "tier 1"
        if "tier_2A" in tiers or "tier_2B_O" in tiers:
            return "tier 2"
        return "evidence not enough"
    if result == "none found":
        return "none found"
    if result == "unknown":
        return "not assessed" if settle.startswith("decision: not assessed") else \
            "evidence not enough"
    return "not searched"



# ---- energy interest: one bar, drawn per delegation, per sector and per group -------------------
# Every business delegate is placed once, left to right: tier 1, tier 2, tier 3 scope; grey
# (searched, not determined); sand (not assessed by rule); white (not searched); a renewable signal without a
# tier. A delegate with both stays on the tier side and is counted in "both". Integrated
# (Ramsey, 2026-12-01, PROVISIONAL): tier 1 and 2 include the proposed sector-code rule (R-T1 /
# R-2, not approved; the CSV keeps "tier 1 met" / "tier 2 met" apart, rule 5); tier 3 scope is
# the finance sector (codebook: banks, insurers, investors are in scope; met only for a top-12
# bank, none so far). The renewable split (word, named) is a chart convention.
NOT_ASSESSED = "#e8dcb0"   # pale sand: set apart from grey (searched) and white (not searched)
ENERGY = (  # (key, legend label, colour, ink); CSV columns use the keys
    ("tier 1", "Tier 1, fossil production is the core business: met, or a tier-1 sector code "
     "(extraction, refining, pipelines, fuel wholesale; proposed)", "#6e2206", "white"),
    ("tier 2", "Tier 2, utility with fossil supply: met, or gas supply, fossil generation or "
     "fuels named (proposed)", "#ad3f14", "white"),
    ("tier 3", "Tier 3 scope, finance and insurance: fossil finance not yet assessed (met only "
     "for a top-12 fossil bank)", "#3987e5", "white"),
    ("none found", "Searched, not determined: no fossil link found", GREY, INK),
    ("undetermined", "Searched, not determined: evidence not enough either way", GREY, INK),
    ("not assessed", "Searched, not assessed by rule: consultancy, law firm or cross-sector "
     "association (codebook 0.12)", NOT_ASSESSED, INK),
    ("not searched", "Not searched yet (waves 12 and 14 cover most)", SURFACE, MUTED),
    ("renewable word", "Renewable signal, word: a renewable word in the evidence", "#9ad9bd",
     INK),
    ("renewables named", "Renewable signal, named: renewables named in the evidence", RENEWABLE,
     "white"))
FOSSIL_KEYS = ("tier 1", "tier 2")
TIER_KEYS = FOSSIL_KEYS + ("tier 3",)
# drawn: grey joins its two parts (they stay separate in the CSV)
ENERGY_DRAWN = (
    *((k, *ENERGY[i][1:], (k,)) for i, k in enumerate(TIER_KEYS)),
    ("searched", "Searched, not determined: no fossil link found, or evidence not enough",
     GREY, INK, ("none found", "undetermined")),
    *((k, *ENERGY[i][1:], (k,)) for i, k in ((5, "not assessed"), (6, "not searched"),
                                              (7, "renewable word"), (8, "renewables named"))))
ENERGY_NOTE = (
    "Each business delegate (Party and overflow badges, a person on both counted once) is placed "
    "once, so the parts of a bar add up to the number after the name. Tier 1 and 2: met in the "
    "codebook ({met:,}), or proposed from the sector code or the classified record ({prop:,}; "
    "R-T1 / R-2, not approved, publication-sensitive; separate columns in the CSV). Generic "
    "electricity (35.1, no fuel named) sets no tier. Tier 3 scope: every finance or insurance "
    "business; none meets tier 3 yet ({tier3} wait on the bank-table decision). {open}\n"
    "Renewable signal: words in the stored evidence, low confidence, not a codebook category. "
    "{both:,} delegates with a tier also show a renewable signal; they are counted on the tier "
    "side only.\n"
    "Latest codebook rules first, gaps filled from evidence of any version (decisions.md "
    "2026-12-03). Not checked "
    "by the expert.")
RENEW_KEY = {"renewables named": "renewables named", "renewable word in evidence": "renewable word",
             F.X_RENEWABLE: "renewables named"}
# The business charts split the part of the bar with no tier and no renewable signal by the
# sector of the organisation (Ramsey, 2026-12-03, a chart convention, PROVISIONAL): the codebook's
# tiers apply to fossil, electricity and finance businesses, so an open case there is a different
# thing from an open case at a law firm or a media company. The CSVs keep the ENERGY keys too.
OPEN_FROM = ("none found", "undetermined", "not assessed", "not searched")
OPEN = (  # (key, legend label, colour, ink)
    ("open: energy sector", "Fossil, electricity or finance business, no tier shown yet: "
     "searched without enough evidence, or not searched (the open cases that matter most)",
     "#e0915f", INK),
    ("open: other sector", "Other known sector (associations, industry, trade, consultancy, law, "
     "media, IT): no tier 1 or 2 shown; the tiers are not written for these sectors",
     "#7a6fd6", "white"),
    ("open: sector not known", "Sector not known or only a head office, searched: no tier shown",
     GREY, INK),
    ("open: not searched", "Sector not known, not searched yet", SURFACE, MUTED))
OPEN_ENERGY, OPEN_OTHER = ("fossil", "electricity", "finance"), ("associations", "industry",
                                                               "services")
# validated with the dataviz validator (light): #ad3f14, #3987e5, #e0915f, #7a6fd6, #1baf7a in bar
# order pass every check (adjacent CVD dE >= 20, normal >= 26); grey and white are neutrals
ENERGY_SPLIT = (
    *((k, *ENERGY[i][1:], (k,)) for i, k in enumerate(TIER_KEYS)),
    *((k, lab, c, ink, (k,)) for k, lab, c, ink in OPEN),
    *((k, *ENERGY[i][1:], (k,)) for i, k in ((7, "renewable word"), (8, "renewables named"))))
SPLIT_NOTE = (
    "The part of the bar with no tier and no renewable signal is split by the organisation's "
    "sector: orange = fossil, electricity or finance business with no tier shown yet "
    "({energy:,}); violet = another known sector ({other:,}; not a finding of \"no fossil "
    "link\"); grey = sector not known, searched ({unknown:,}); white = sector not known, not "
    "searched ({ns:,}). {outside:,} delegates sit on a tier from an outside model's finding with "
    "a checked web page (unverified, not counted as met). ")


def open_cat(energy: str, sg: str) -> str:
    """The OPEN key of a delegate whose energy category is none of a tier or a renewable signal
    (else ""), from the sector group."""
    if energy not in OPEN_FROM:
        return ""
    if sg in OPEN_ENERGY:
        return "open: energy sector"
    if sg in OPEN_OTHER:
        return "open: other sector"
    return "open: not searched" if energy == "not searched" else "open: sector not known"


def outside_cat(fc: str, final) -> str:
    """fossil_cat after an outside model's finding with a checked page (fossil_final starts with
    F.X_FOSSIL): tier 1 and tier 2A are shown as tier 1 and tier 2; a tier 2B or a link with no
    tier is not placed on a tier and reads as evidence not enough. Our own tier always stays."""
    final = final if isinstance(final, str) else ""
    if fc in FOSSIL_KEYS:
        return fc
    if final.startswith(F.OP_FOSSIL):   # the single lookup, quote found on the page
        return "tier 1" if "tier_1" in final else "tier 2" if "tier_2" in final else \
            "none found" if "none found" in final else fc
    if not final.startswith(F.X_FOSSIL):
        return fc
    return "tier 1" if "tier_1" in final else "tier 2" if "tier_2A" in final else \
        "evidence not enough"
# validated with the dataviz validator (light; adjacent CVD dE >= 17, normal >= 19)
SECTOR_SEG = (("fossil", "Fossil-relevant: extraction, refining, pipelines, fuel wholesale, gas "
               "supply, fossil generation", "#ad3f14"),
              ("electricity", "Electricity or heat: renewable, grids, or source not known",
               "#e0915f"),
              ("finance", "Finance and insurance", "#3987e5"),
              ("associations", "Business associations", "#00a888"),
              ("industry", "Manufacturing, construction, mining, transport, trade", "#6a4ce2"),
              ("services", "Consultancy, law, IT, media and other services", "#ee7fac"),
              ("holding", "Holding or head office (activity not said)", "#f2a600"),
              ("unknown", "Sector not known", GREY))
# the sector chart's two blocks: sectors that can carry a fossil tier, then the rest
SECTION = {"fossil": "ENERGY-RELEVANT SECTORS: fossil, electricity, finance (tiers 1-3)",
           "associations": "OTHER SECTORS: no fossil tier from the sector"}
SECTOR_INK = {"fossil": "white", "finance": "white", "industry": "white"}
INDUSTRY = ("01-03", "07-08", "10-33", "36-39", "41-43", "45-47", "49-53")


def sector_group(code) -> str:
    from analysis import sector as S
    code = code if isinstance(code, str) else "unknown"
    if code in ("unknown", "holding"):
        return code
    if code in ("D35.1", "D35.3", "D35.1R", "D35.1N"):
        return "electricity"
    if code == "64-66":
        return "finance"
    if code in S.FOSSIL_RELEVANT:
        return "fossil"
    if code in ("94.1", "94-96"):
        return "associations"
    return "industry" if code in INDUSTRY else "services"


def code_signal(code, proposed):
    """'tier 1' / 'tier 2' where a proposed rule (fossil_detail R-T1 / R-2) would make the
    organisation a tier 1 or tier 2A candidate, from its classified record or from the sector
    code alone (also a person search's sector, unverified); else None."""
    from analysis import fossil_detail as FD
    proposed = proposed if isinstance(proposed, str) else ""
    if "tier_1" in proposed or code in FD.T1_GROUPS:
        return "tier 1"
    if "tier_2A" in proposed or code in FD.T2_CODE_GROUPS:
        return "tier 2"
    return None


def energy_cat(fossil: str, renewable, signal=None, finance: bool = False) -> str:
    """The ENERGY key for one business delegate, from fossil_cat, renewable_final, code_signal
    and whether the sector is finance."""
    if fossil in ("tier 1", "tier 2"):
        return fossil
    if fossil == "none found":
        return "none found"
    if signal:
        return signal
    if finance:
        return "tier 3"
    if renewable in RENEW_KEY:
        return RENEW_KEY[renewable]
    return {"none found": "none found", "evidence not enough": "undetermined",
            "not assessed": "not assessed"}.get(fossil, "not searched")


def business_frame(d):
    """Business delegates (counted once) with the sector group (the one a met tier implies
    where the sector is unknown, flagged in sg_from_tier), the energy category, whether a tier
    is met, the both-sides flag and whether the case waits on the tier 3 decision."""
    b = d[d["counted_once"] & (d["kind_final"] == BUSINESS_KIND)].copy()
    res = b["org_fossil_result"]
    for col in ("kind_inferred", "kind_held"):   # business by name only: no "none found"
        if col in b:
            res = res.mask((b[col].fillna("") != "") & (res == "none found"), "unknown")
    own = [fossil_cat(*x) for x in zip(res, b["org_fossil_tiers"],
                                       b["org_unknown_settle"])]
    final = b["fossil_final"] if "fossil_final" in b else [None] * len(b)
    fc = [outside_cat(f, x) for f, x in zip(own, final)]
    b["sg"] = b["sector_final"].map(sector_group)
    inf = b["sector_inferred"] if "sector_inferred" in b else pd.Series(pd.NA, index=b.index)
    blank = pd.Series("", index=b.index)
    named = b.get("sector_inferred_from", blank).fillna("") != ""
    inf = inf.mask(named, inf[named].map(sector_group))   # from a name: a code, not a group
    filled = b["sg"].isin(["unknown", "holding"]) & inf.notna()
    b["sg"] = b["sg"].where(~filled, inf)
    b["sg_from_tier"] = filled & ~named
    # a sector from held look-up wording or from the name never moves a fossil category
    text = b.get("sector_final_from", blank).fillna("") != ""
    new = text | (filled & named)
    sig = [code_signal(c, p) for c, p in zip(b["sector_final"].mask(text, "unknown"),
                                             b["org_fossil_proposed"])]
    b["energy"] = [energy_cat(f, r, g, s == "finance" and not n)
                   for f, r, g, s, n in zip(fc, b["renewable_final"], sig, b["sg"], new)]
    b["open"] = [open_cat(e, s) for e, s in zip(b["energy"], b["sg"])]
    b["tier_met"] = [f in FOSSIL_KEYS for f in own]
    b["tier_outside"] = [f in FOSSIL_KEYS and o not in FOSSIL_KEYS for f, o in zip(fc, own)]
    b["both"] = [e in TIER_KEYS and r in RENEW_KEY for e, r in zip(b["energy"],
                                                                   b["renewable_final"])]
    b["tier3_pending"] = b["org_unknown_settle"].fillna("").astype(str).str.startswith(
        "decision: tier 3")
    return b


def energy_counts(g) -> dict:
    r = {"n": len(g)} | {k: int((g["energy"] == k).sum()) for k, *_ in ENERGY}
    assert sum(r[k] for k, *_ in ENERGY) == len(g)
    met = {f"{k} met": int(((g["energy"] == k) & g["tier_met"]).sum()) for k in FOSSIL_KEYS}
    op = {k: int((g["open"] == k).sum()) for k, *_ in OPEN}
    assert sum(op.values()) == sum(r[k] for k in OPEN_FROM)
    return r | met | op | {"both": int(g["both"].sum()),
                           "tier outside": int(g["tier_outside"].sum())}


def sector_counts(g) -> dict:
    """Sector groups (a group a met tier implies counted in it); how many came from a tier."""
    r = {f"sector {s}": int((g["sg"] == s).sum()) for s, *_ in SECTOR_SEG}
    assert sum(r.values()) == len(g)
    return r | {"sector from tier": int(g["sg_from_tier"].sum())}


def countries(g, k: int = 4) -> str:
    """The delegations contributing most delegates to `g`, with their counts."""
    v = g["delegation"].map(lambda x: SHORT.get(x, x.split(" (")[0])).value_counts()
    more = len(v) - k
    return ", ".join(f"{n} {c}" for n, c in v.head(k).items()) + \
        (f" + {more} more" if more > 0 else "")


def _all_row(b, what: str) -> dict:
    return {"label": f"All {what}", "bold": True} | energy_counts(b) | sector_counts(b)


def delegation_rows(b, top: int = 30) -> list[dict]:
    """All business delegates, then the `top` delegations with the most, sorted by delegates
    with a fossil signal: the energy bar and the sector groups."""
    rows = [{"label": SHORT.get(k, k.split(" (")[0])} | energy_counts(g) | sector_counts(g)
            for k, g in b.groupby("delegation")]
    rows = sorted(rows, key=lambda r: -r["n"])[:top]
    rows = sorted(rows, key=lambda r: (-sum(r[k] for k in FOSSIL_KEYS), -r["n"]))
    rows[0]["gap"] = 0.5
    return [_all_row(b, f"{b['delegation'].nunique()} delegations")] + rows


def sector_rows(b, min_n: int = 10) -> list[dict]:
    """All business delegates, then one row per sector code, in the order of the sector groups
    (codebook order within a group). Codes outside the fossil-relevant list with fewer than
    min_n delegates fold into one row per group; a sector not known but implied by a met tier is
    its own row in the group it implies. Under each row: the delegations contributing most."""
    from analysis import sector as S
    b = b.assign(sec=b["sector_final"].fillna("unknown"))
    n = b["sec"].value_counts()
    keep = lambda c: c in S.FOSSIL_RELEVANT or c.startswith("D35") or c == "unknown" or \
        n.get(c, 0) >= min_n
    row = [f"tier:{g}" if t else c if keep(c) else f"small:{g}"
           for c, g, t in zip(b["sec"], b["sg"], b["sg_from_tier"])]
    b = b.assign(row=row)
    have = set(b["row"])
    rank = {c: i for i, (c, _) in enumerate(S.GROUPS)}
    order = []
    for grp, *_ in SECTOR_SEG:
        codes = sorted({c for c in have if not c.startswith(("tier:", "small:"))
                        and sector_group(c) == grp}, key=lambda c: rank.get(c, 999))
        order += codes + [x for x in (f"small:{grp}", f"tier:{grp}") if x in have]
    out = [_all_row(b, "sectors") | {"sector": "all"}]
    was = None
    for code in order:
        g = b[b["row"] == code]
        grp = g["sg"].iloc[0]
        if code.startswith("small:"):
            folded = sorted(set(g["sec"]))
            label = f"Other {grp} ({len(folded)} code{'s' if len(folded) > 1 else ''}, each < {min_n})"
        elif code.startswith("tier:"):
            t = {"fossil": "tier 1", "electricity": "tier 2", "finance": "tier 3"}.get(grp, grp)
            label = f"Sector not known or head office; {t} met, so {grp} (proposed)"
        else:
            label = S.LABEL.get(code, code) if code != "unknown" else "Sector not known"
        out.append({"label": label, "sector": code, "group": grp,
                    "fossil_relevant": code in S.FOSSIL_RELEVANT,
                    "sub": countries(g), "countries": countries(g, 10),
                    "gap": (1.4 if grp in SECTION else 0.5) if grp != was else 0,
                    "section": SECTION.get(grp) if grp != was else None}
                   | energy_counts(g) | sector_counts(g))
        was = grp
    assert sum(r["n"] for r in out[1:]) == len(b)
    for k, *_ in ENERGY:
        assert sum(r[k] for r in out[1:]) == out[0][k]
    return out


def group_rows(b, t) -> list[dict]:
    """All business delegates, then the six groups of the kind matrix, in matrix order."""
    from analysis import parties_clusters_v2 as V2
    b = b.join(t.set_index("delegation")[["declaration_group", "constituency_group"]],
               on="delegation")
    out = [_all_row(b, "groups")]
    for r in sorted(V2.DECLARATION):
        for c in sorted(V2.CONSTITUENCY):
            m = b[(b["declaration_group"] == r) & (b["constituency_group"] == c)]
            if not len(m):
                continue
            k = int(((t["declaration_group"] == r) & (t["constituency_group"] == c)).sum())
            out.append({"label": f"{V2.DECLARATION[r]} · {V2.CONSTITUENCY[c]}",
                        "sub": f"{k} delegations: {countries(m, 3)}",
                        "countries": countries(m, 10), "gap": 0.5 if len(out) == 1 else 0}
                       | energy_counts(m) | sector_counts(m))
    assert sum(r["n"] for r in out[1:]) == out[0]["n"]
    return out


def _sector_keys() -> list[str]:
    return [f"sector {k}" for k, *_ in SECTOR_SEG]


def _wrap(label: str, w: int = 62) -> str:
    import textwrap
    return "\n".join(textwrap.wrap(label, w))


def sector_handles(w: int = 62) -> list:
    return [Patch(facecolor=c, edgecolor=GREY, label=_wrap(lab, w)) for _, lab, c in SECTOR_SEG]


def energy_handles(w: int = 62, drawn=None) -> list:
    return [Patch(facecolor=c, edgecolor=GREY, label=_wrap(lab, w))
            for k, lab, c, _, _ in drawn or ENERGY_SPLIT]


def bar_parts(ax, x0, y, r, parts, width, height, labels: bool = True, min_w: float = 8):
    """One 100% bar of `parts` [(count key or keys, colour, ink, hatch)] for row r, from x0,
    `width` long."""
    left = x0
    for keys, colour, ink, hatch in parts:
        v = sum(r[k] for k in keys)
        if not v:
            continue
        w = width * v / r["n"]
        plain = colour == SURFACE
        ax.add_patch(matplotlib.patches.Rectangle(
            (left, y - height / 2), w, height, facecolor=colour, hatch=hatch,
            edgecolor=GREY if plain else SURFACE, lw=0.7 if plain else 1.0))
        if hatch:   # the hatch is drawn in the edge colour; redraw the edge in the surface
            ax.add_patch(matplotlib.patches.Rectangle(
                (left, y - height / 2), w, height, fill=False, edgecolor=SURFACE, lw=1.0))
        if labels and w >= min_w * width / 100 and not hatch:
            ax.text(left + w / 2, y, f"{v:,}", ha="center", va="center", fontsize=6.3,
                    color=ink)
        left += w


def energy_parts(drawn=None):
    return [(keys, c, ink, None) for k, _, c, ink, keys in drawn or ENERGY_SPLIT]


def sector_parts():
    return [((f"sector {k}",), c, SECTOR_INK.get(k, INK), None) for k, _, c in SECTOR_SEG]


def draw_energy_chart(rows, path: Path, title: str, note: str, sector: bool = True,
                      label_w: float = 50, width: float = 11.5, row_h: float = 1.0,
                      drawn=None) -> None:
    """One row per entry of `rows`: a 100% bar of sector groups, then the energy-signal bar
    (100% of the row's business delegates) with the counts beside it (tier 1 · tier 2
    · tier 3 on the left, renewable word · named on the right, then both). `drawn`: the
    segments of the energy bar (ENERGY_SPLIT; ENERGY_DRAWN for rows without the OPEN keys)."""
    import textwrap
    drawn = drawn or ENERGY_SPLIT
    ys, y = [], 0.0
    for r in rows:
        y += r.get("gap", 0)
        ys.append(y)
        y += row_h
    leg_rows = 2 * max(len(drawn), len(SECTOR_SEG) if sector else 0)  # wrapped lines
    fig, ax = _frame(y + 4 + 0.45 * leg_rows, width=width)
    e0 = 128 if sector else 14         # left edge of the energy bar, in % units
    for yy, r in zip(ys, rows):
        bold = "bold" if r.get("bold") or r.get("fossil_relevant") else "normal"
        ax.text(-2, yy, f"{r['label']}  ({r['n']:,})", ha="right",
                va="center" if not r.get("sub") else "bottom", fontsize=7.5, color=INK,
                weight=bold)
        if r.get("section"):
            ax.text(-2, yy - 0.95, r["section"], ha="right", va="bottom", fontsize=7.8,
                    color=INK, weight="bold")
            ax.plot([-label_w + 1, e0 + 141], [yy - 0.75] * 2, color=GREY, lw=0.6)
        if r.get("sub"):
            ax.text(-2, yy + 0.05, r["sub"], ha="right", va="top", fontsize=6.3, color=MUTED)
        if not r["n"]:
            continue
        if sector:
            bar_parts(ax, 0, yy, r, sector_parts(), 100, 0.66, min_w=9)
        bar_parts(ax, e0, yy, r, energy_parts(drawn), 100, 0.66)
        f = sum(r[k] for k in TIER_KEYS)
        ax.text(e0 - 1.5, yy, " · ".join(f"{r[k]:,}" for k in TIER_KEYS) if f else "–",
                ha="right", va="center", fontsize=6.8, color=INK if f else MUTED)
        rw = r["renewable word"] + r["renewables named"]
        ax.text(e0 + 101.5, yy, f"{r['renewable word']:,} · {r['renewables named']:,}"
                if rw else "–", ha="left", va="center", fontsize=6.8, color=INK if rw else MUTED)
        ax.text(e0 + 141, yy, f"{r['both']:,}" if r["both"] else "–", ha="right", va="center",
                fontsize=6.8, color=MUTED)
    hy = -0.75
    head = dict(fontsize=7, color=MUTED, va="bottom", linespacing=1.25)
    ax.text(e0 - 1.5, hy, "tier\n1 · 2 · 3", ha="right", **head)
    ax.text(e0 + 50, hy, "tier or renewable signal, else by sector:\norange · violet · grey · "
            "white (legend below)"
            if drawn is ENERGY_SPLIT else
            "grey: searched · sand: not assessed by rule\nwhite: not searched",
            ha="center", **head)
    ax.text(e0 + 101.5, hy, "renewable signal\nword · named", ha="left", **head)
    ax.text(e0 + 141, hy, "both", ha="right", **head)
    ax.text(e0 + 50, hy - 1.15, "ENERGY SIGNAL (share of the row's business delegates)",
            ha="center", fontsize=7.5, color=INK, weight="bold")
    if sector:
        ax.text(50, hy, "share of the row's business delegates", ha="center", **head)
        ax.text(50, hy - 1.15, "SECTOR OF THE ORGANISATION", ha="center", fontsize=7.5,
                color=INK, weight="bold")
    ax.set_xlim(-label_w, e0 + 143)
    ax.set_ylim(ys[-1] + row_h / 2 + 0.1, hy - 1.7)
    note = "\n".join(textwrap.fill(x, int(width * 19)) for x in note.split("\n"))
    # two legends: the sector legend under the sector bars, the energy legend under the energy
    # bars (x in axes fractions of the bars' left edges)
    x0, x1 = ax.get_xlim()
    frac = lambda x: (x - x0) / (x1 - x0)
    leg = dict(loc="upper left", ncol=1, frameon=False, fontsize=7, labelcolor=MUTED,
               handlelength=1.6, borderaxespad=0.2)
    if sector:
        ax.add_artist(ax.legend(handles=sector_handles(), bbox_to_anchor=(frac(0), 0), **leg))
    ax.legend(handles=energy_handles(drawn=drawn), bbox_to_anchor=(frac(e0), 0), **leg)
    _finish_two(fig, title, note, path, leg_rows)


def _finish_two(fig, title, note, path, legend_rows) -> None:
    """WP._finish, with the legends already placed on the axes."""
    h = fig.get_figheight()
    fig.subplots_adjust(left=0.02, right=0.98, top=1 - 0.45 / h,
                        bottom=(0.4 + 0.14 * note.count("\n") + 0.135 * legend_rows) / h)
    fig.text(0.02, 1 - 0.12 / h, title, fontsize=10, color=INK, weight="bold", va="top")
    fig.text(0.02, 0.08 / h, note, fontsize=6.5, color=MUTED, va="bottom", linespacing=1.4)
    fig.savefig(path, facecolor=SURFACE)
    plt.close(fig)
    print(path)


OPEN_JOINED = (
    "Grey joins \"no fossil link found\" ({none:,}, mostly the P1 register proxy, not yet "
    "approved) and \"evidence not enough\" ({und:,}). Sand: searched but not assessed by rule "
    "({na:,}); white: not searched yet ({ns:,}).")
OPEN_BY_SECTOR = (
    "By fossil result, the same orange, violet, grey and white part is: \"no fossil link found\" "
    "({none:,}, mostly the P1 register proxy, not yet approved), \"evidence not enough\" "
    "({und:,}), searched but not assessed by rule ({na:,}), not searched yet ({ns:,}; a few of "
    "these have a known sector, so white is smaller).")


def energy_note(r: dict, tier3: int, split: bool = False) -> str:
    """The footnote under an energy chart; split=True for the bar drawn with ENERGY_SPLIT."""
    met = r["tier 1 met"] + r["tier 2 met"]
    n = dict(none=r["none found"], und=r["undetermined"], na=r["not assessed"],
             ns=r["not searched"])
    return ENERGY_NOTE.format(met=met, prop=r["tier 1"] + r["tier 2"] - met, both=r["both"],
                              tier3=f"{tier3:,}",
                              open=(OPEN_BY_SECTOR if split else OPEN_JOINED).format(**n))


def split_note(r: dict) -> str:
    return SPLIT_NOTE.format(energy=r["open: energy sector"], other=r["open: other sector"],
                             unknown=r["open: sector not known"], ns=r["open: not searched"],
                             outside=r["tier outside"])


def sector_note_text(r: dict) -> str:
    return ("Sector bar: the sector code from the classified record or the person search "
            f"(unverified); where it is not known or only a head office but a tier is met ({r['sector from tier']:,}), "
            "the group the tier implies (tier 1 fossil, tier 2 electricity; proposed, not "
            "approved). ")


def signal_check(b) -> list[dict]:
    """Per delegation: business delegates in a fossil sector (sector_group fossil) against
    those with a fossil signal; the rows where the signal is below the sector, with why."""
    out = []
    for k, g in b.groupby("delegation"):
        sec = g["sg"] == "fossil"
        sig = g["energy"].isin(FOSSIL_KEYS)
        if sig.sum() < sec.sum():
            out.append({"delegation": k, "fossil sector": int(sec.sum()),
                        "fossil signal": int(sig.sum()),
                        "sector, no signal": g.loc[sec & ~sig, "energy"].value_counts()
                        .to_dict()})
    return out


def disclosure_rows(d, top: int = 15) -> tuple[list[dict], dict]:
    """Delegations with the most delegates (counted once) given no organisation: how many, how
    many the role rules could place from the title or department, and the share of the
    delegation. Second value: totals."""
    n = d[d["counted_once"]]
    no = n[n["no_org_given"]]
    size = n.groupby("delegation").size()
    g = no.groupby("delegation").agg(no_org=("badge", "size"),
                                     placed=("role_kind", lambda s: int(s.notna().sum())))
    g = g.sort_values("no_org", ascending=False)
    rows = [{"delegation": SHORT.get(k, k.split(" (")[0]), "no_org": int(r["no_org"]),
             "placed": int(r["placed"]), "size": int(size[k])}
            for k, r in g.head(top).iterrows()]
    tot = {"no_org": len(no), "delegations": len(g), "all": len(n),
           "placed": int(no["role_kind"].notna().sum()),
           "rest": int(g["no_org"].iloc[top:].sum()), "rest_n": max(len(g) - top, 0)}
    return rows, tot


def draw_disclosure(rows, tot, path: Path) -> None:
    fig, ax = _frame(len(rows) + 1, width=8.2)
    m = max(r["no_org"] for r in rows)
    for y, r in enumerate(rows):
        ax.barh(y, r["placed"], height=0.62, color=KNOWN, edgecolor=SURFACE, lw=1.5)
        ax.barh(y, r["no_org"] - r["placed"], left=r["placed"], height=0.62, color=GAP,
                edgecolor=SURFACE, lw=1.5)
        ax.text(r["no_org"] + m * 0.01, y,
                f"{r['no_org']:,}  ({100 * r['no_org'] / r['size']:.0f}% of {r['size']:,})",
                ha="left", va="center", fontsize=7, color=INK)
        ax.text(-m * 0.01, y, r["delegation"], ha="right", va="center", fontsize=7.5, color=INK)
    ax.set_xlim(-m * 0.3, m * 1.3)
    ax.set_ylim(len(rows) - 0.4, -0.6)
    ax.legend(handles=[Patch(facecolor=KNOWN, label="kind placed from title or department "
                                                    "(role rule, not checked)"),
                       Patch(facecolor=GAP, label="nothing to go on: kind unknown")],
              loc="upper left", bbox_to_anchor=(0, 0), ncol=2, frameon=False, fontsize=7.5,
              labelcolor=MUTED)
    fig.subplots_adjust(left=0.02, right=0.98, top=1 - 0.45 / fig.get_figheight(),
                        bottom=1.25 / fig.get_figheight())
    _close(fig, f"Delegates with no organisation given: {tot['no_org']:,} of {tot['all']:,}, in "
                f"{tot['delegations']} delegations (top {len(rows)}). PROVISIONAL",
           "Delegates counted once (Party and overflow badges). After each bar: delegates with no "
           "organisation, and their share of the delegation. No organisation = the cell is "
           "empty\nor a placeholder (\"-\"). Blue: the role rules placed a kind from the title or "
           f"department; grey: they could not. Not shown: {tot['rest']:,} delegates in "
           f"{tot['rest_n']} other delegations.\nA missing organisation is not evidence of "
           "anything about the person; it only says what the list did not disclose. "
           "Not checked by the expert.", path)


def main() -> None:
    import pandas as pd
    full, orgs, _, _ = F.build()
    r = kind_rows(full)
    n, nd = sum(x["delegates"] for x in r), len({x["delegation"] for x in r})
    WP.draw_kind(r, f"All {nd} Party delegations: who the {n:,} delegates represent. "
                    "PROVISIONAL",
                 "Kind from a classified record (web evidence + classifier) where one exists,\n"
                 "otherwise (also where a search did not settle it) from the name rules (name only) or, with no organisation, the title\n"
                 "or department (role rules); inferred kinds are not checked. Not identified = no "
                 "kind yet. Hatched = Party "
                 "overflow badge.\nA person on both badges is counted once. Grouped: high public "
                 "sector, then high public plus civil society, then mixed, then notable business, "
                 "then largely\nunidentified. Not checked by the expert.",
                 OUT / "kind_by_delegation_PROVISIONAL.png")
    r2 = kind_rows(full, split_searched=True)
    ns = sum(x["delegates"] for x in r2 if x["kind"] == WP.NOT_RUN[0])
    ni = sum(x["delegates"] for x in r2 if x["kind"] == "not_identified")
    WP.draw_kind(r2, f"{nd} Party delegations: not identified, searched ({ni:,}) "
                     f"or not searched yet ({ns:,}). PROVISIONAL",
                 "As kind_by_delegation, with the not-identified part split. Grey: the "
                 "organisation or the person was searched and the kind is still unknown,\nfor "
                 "example a city or a country written where the organisation should be. White: "
                 "not searched yet: waiting for the organisation search\nor the person search, "
                 "or excluded by role (interpretation, security, protocol). Hatched = Party "
                 "overflow badge. A person on both badges is counted once.\nGrouped: high public "
                 "sector, then high public plus civil society, then mixed, then notable business, "
                 "then largely unidentified. Not checked by\nthe expert.",
                 OUT / "kind_by_delegation_searched_PROVISIONAL.png",
                 labels={"not_identified": "Searched, not identified",
                         WP.NOT_RUN[0]: "Not searched yet"})
    # the wide working table (the CSV now holds only the final columns and review_json);
    # blanks as NaN, as when it was read back from the CSV
    d = F.delegate_table(full, orgs).replace("", pd.NA)
    t = cluster_table(d)
    t.drop(columns="label").to_csv(OUT / "kind_clusters_PROVISIONAL.csv", index=False)
    b = business_frame(d)
    draw_kind_matrix(t, OUT / "kind_cluster_matrix_PROVISIONAL.png", b)

    tier3 = int(b["tier3_pending"].sum())
    drop = lambda rows: pd.DataFrame(rows).drop(columns=["gap", "bold", "sub"], errors="ignore")
    dr = delegation_rows(b)
    sr = sector_rows(b)
    gr = group_rows(b, t)
    keys = ["n", "both", "tier 1 met", "tier 2 met", "tier outside"] + \
        [k for k, *_ in ENERGY + OPEN] + _sector_keys()
    for rows in (sr, gr):   # the same delegates, so the All rows agree
        assert all(rows[0][k] == dr[0][k] for k in keys), (rows[0], dr[0])
    note = split_note(dr[0]) + energy_note(dr[0], tier3, split=True)
    sector_note = sector_note_text(dr[0])
    drop(dr).to_csv(OUT / "business_by_delegation_PROVISIONAL.csv", index=False)
    draw_energy_chart(
        dr, OUT / "business_by_delegation_PROVISIONAL.png",
        f"Business delegates by delegation: sector and energy signal (the {len(dr) - 1} "
        "delegations with the most). PROVISIONAL",
        "After each name: business delegates. Sorted by delegates with a fossil signal. "
        + sector_note + note, label_w=58)
    drop(sr).to_csv(OUT / "business_by_sector_PROVISIONAL.csv", index=False)
    draw_energy_chart(
        sr, OUT / "business_by_sector_PROVISIONAL.png",
        f"All {len(b):,} business delegates by sector: sector and energy signal. PROVISIONAL",
        "After each sector: business delegates; under it, the delegations contributing most "
        "(all in the CSV). Bold: on the codebook's fossil-relevant list (electricity and "
        "finance included); a tier 1 or 2 code sets a proposed tier, generic electricity sets "
        "none, finance and insurance is tier 3 scope. " + sector_note + note,
        label_w=150, row_h=1.3)
    drop(gr).to_csv(OUT / "fossil_clusters_PROVISIONAL.csv", index=False)
    draw_energy_chart(
        gr, OUT / "fossil_cluster_PROVISIONAL.png",
        f"Business delegates ({len(b):,}) by delegation group: sector and energy signal. "
        "PROVISIONAL",
        "Groups as in the kind matrix (kind_cluster_matrix). After each group: business "
        "delegates; under it, the delegations contributing most. " + sector_note + note,
        label_w=118, row_h=1.5)
    low = signal_check(b)
    print(f"fossil signal below fossil sector in {len(low)} delegations"
          + "".join(f"\n  {x['delegation']}: sector {x['fossil sector']}, signal "
                    f"{x['fossil signal']}, {x['sector, no signal']}" for x in low[:15]))


if __name__ == "__main__":
    main()
