"""The report pipeline: every table, count and chart of the report, from one file.

    data/processed/delegates.csv   (the FINAL COP31 list, condensed by src/ti/studies/unfccc_delegates/prepare/delegates_share.py)
        -> docs/delegates/tables/*.csv      the tables behind every number in the report
        -> docs/delegates/charts/*.png      the charts of docs/delegates/cop31-insights-report.md
        -> docs/delegates/numbers.md        the headline counts, old (provisional list, draft v18) beside new
        -> docs/delegates/numbers_old_to_new.csv   every cell of every table that draft v18 also had

The folders are named once, in src/ti/layout.py. The report and what it rests on sit together in docs/delegates/
and are overwritten at each run (Ramsey, 2026-12-09): no versioned copies, no outputs/report.

Run from the study folder (unfccc/):
    uv run python -I -m ti.studies.unfccc_delegates.report.report_final

Nothing else is read except, for the old-to-new comparison only, the draft v18 tables in docs/archived/outputs/report/previous-draft-v18/.
The definitions are those of draft v18 (the retired figures_v17.py and figures_v18.py), restated here in one
place so the chain of older scripts is no longer needed:
  delegates     each person once: an overflow row whose person is also on the Party badge is left out
                (the file already holds one row per person: delegates_share.py).
  kind          column `kind`. A blank kind (organisation new on the final list, never looked up) is counted
                with "kind not identified".
  no usable organisation   identified_by starts "no usable organisation" (blank, place name, job title, placeholder, too vague).
  business      kind == business_and_commercial.
  fossil labels column energy_category, read strictly: tier 1, tier 2, draft tier 3, renewables named only,
                no link found after the full search; every value starting "proposed neither" is counted as no
                fossil link (another sector, or a look-up that found no fossil activity), in a group of its
                own so the reading stays visible; every value starting "open" is open. Ramsey's instruction
                of 2026-12-08 (docs/delegates/decisions.md, "Open group"), NOT approved by the lead researcher. The
                strict count, where both are open, is "open under the strict reading" in totals.
  relation      the list's relation column grouped into six groups (function `relation_group`).
  pattern       a delegation is High business if business is over 15% of its identified delegates, else High
                civil society if civil society is over 15%, else High public office (parties_clusters_v2).
Every count is provisional: labels are unvalidated and tier 3 is a draft rule. No table holds a person's name
or an organisation's name.
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import Patch

from ti import layout
from ti.studies.unfccc_delegates import tables

STUDY = layout.STUDY
SOURCE = tables.DELEGATES
OLD = layout.REPORT_OLD_TABLES
OUT = layout.REPORT_DIR
TAB, CH = layout.REPORT_TABLES, layout.REPORT_CHARTS

BIZ_KIND = "business_and_commercial"
F1, F2, F3 = "fossil link, tier 1", "fossil link, tier 2", "fossil link, draft tier 3"
REN_L, NONE_L, OPEN_L = "renewables named only", "no link found after the full search", "open"
NEI_L = "no link: another sector or look-up"
# A business delegate whose fossil question was open and whose organisation sits in one of PROPOSE_CODES: counted
# as a fossil link with tier 1 and 2 (Ramsey, 2026-12-08, decisions.md). Inferred from the sector code alone, so it
# keeps its own label and column everywhere; energy_category in delegates.csv still says "open".
FSC = "fossil link, from the sector code"
E = [F1, F2, FSC, F3, REN_L, NONE_L, NEI_L, OPEN_L]
P_NEI, P_OPEN, E7 = NEI_L, OPEN_L, E
STRICT_OPEN = "open under the strict reading"
U_NAMED, U_NOORG = (
    "kind not identified, organisation named",
    "kind not identified, no usable organisation",
)
K6 = [
    "public office",
    "civil society",
    "intergovernmental, media and other",
    "business",
    U_NAMED,
    U_NOORG,
]
D3 = [
    "organisation named, kind identified or set by rule",
    "organisation named, kind not identified",
    "no usable organisation",
]
REL = [
    "paid by the nominating entity",
    "paid by an affiliate or member",
    "guest of the nominating entity",
    "unpaid adviser, partner or stakeholder",
    "chose not to disclose",
    "other or blank",
]
NOT_EST, OTHER_S, MIN_SECTOR = (
    "Sector not established",
    "Other sectors (fewer than 10 business delegates each)",
    10,
)
GROUPS_FILE = (
    STUDY / "data/literature/unfccc-literature/processed/tables/regional-groups-2026-12-04.csv"
)
BLOCS_FILE = STUDY / "data/literature/unfccc-literature/processed/tables/blocs-2026-12-09.csv"
# Negotiating groups with a sourced member list (BLOCS_FILE; each row carries its source and the basis of the
# list). They overlap: a least developed small island state in Africa counts in four or more. The LMDC has no
# sourced member list and is not shown; its members fall in a listed group or in NO_BLOC (decisions.md, 2026-12-09).
GORDER = [
    "G-77 and China",
    "African Group",
    "LDC",
    "LLDC",
    "AOSIS",
    "CfRN",
    "Arab Group",
    "ALBA",
    "AILAC",
    "Group SUR",
    "BASIC",
    "Mountain Group",
    "EIG",
    "Umbrella Group",
    "EU",
]
NO_BLOC = "In none of the listed groups"
EU_ROW, ALL_ROW = "EU", "All delegations"
# How the kind of body was established, read from identified_by (decisions.md, 2026-12-09).
R_RULE, R_WEB, R_FOSSIL = (
    "set by a rule from the list entry",
    "identified by web search",
    "inferred from the fossil search",
)
R_TRIED, R_RULE_NONE, R_NONE = (
    "searched, still not identified",
    "rule applied, no kind set",
    "not searched",
)
ROUTES = [R_RULE, R_WEB, R_FOSSIL, R_TRIED, R_RULE_NONE, R_NONE]
# A delegation is "mostly declared" when the list entry itself gives the kind of body (a rule could read it) for
# DECLARED or more of its delegates (parties_clusters_v2, Ramsey 2026-11-29).
DECLARED = 0.80
DECL_HI, DECL_LO = "mostly declared", "less declared"
PATTERNS = ["High public office", "High civil society", "High business"]
# A delegation with no delegate of an identified kind has no shares to compare. It is not "High public
# office": that would turn "not known" into a finding (rules 3 and 4). No COP31 delegation is in this case
# (0 of 194, data/tables/by_delegation.csv, 2026-12-24); the label is here for a group or a year that has one.
NO_PATTERN = "Not known: no delegate identified"
TIE_Y, TIE_N = "fossil tie", "no fossil tie"
FOS_L, NOLINK = "fossil link (any tier)", "no fossil link"
C4 = [FOS_L, REN_L, NOLINK, OPEN_L]
NO_BIZ = "no business delegate"
SMALL_BASE, HIGH_SHARE = 5, 25.0
TIE_HI, TIE_LO = (
    "fossil tie, 25% or more of business delegates",
    "fossil tie, under 25% of business delegates",
)
G5 = {
    F1: "tier 1 or 2",
    F2: "tier 1 or 2",
    FSC: "tier 1 or 2",
    F3: "draft tier 3",
    REN_L: REN_L,
    NONE_L: NONE_L,
    NEI_L: NEI_L,
    OPEN_L: OPEN_L,
}
G5O = ["tier 1 or 2", "draft tier 3", REN_L, NONE_L, NEI_L, OPEN_L]
HIGH = 0.15
ALLB = "All business delegates"
# Sector blocks and the sector-code proposal (decisions.md, 2026-12-08; rule R-T1 of fossil_detail.py).
FOSSIL_CODES = ("B05", "B06", "B09", "C19", "G46.81", "H49.5")
PROPOSE_CODES = ("B05", "B06", "C19", "H49.5")
PIPELINES = "H49.5"
BLOCK_F, BLOCK_E, BLOCK_O = (
    "Fossil fuel sectors",
    "Energy supply (mixed)",
    "Professional and other services",
)
BLOCK_I, BLOCK_FIN = "Industry, transport and trade", "Finance and holding companies"
INDUSTRY_CODES = ("07-08", "10-33", "41-43", "45-47", "49-53")
FINANCE_CODES = ("64-66", "holding")
BLOCKS = [BLOCK_F, BLOCK_E, BLOCK_I, BLOCK_FIN, BLOCK_O, NOT_EST]
PROP_L = FSC
STRICT_NO_SC = "tier 1 and 2 without the sector-code delegates"
STRICT_NO_PIPE = "tier 1 and 2 with the sector-code delegates, without pipelines"


def sector_block(code) -> str:
    """Fossil fuel sectors, energy supply (every D35 code), industry that runs on fuel (mining, manufacturing,
    construction, trade, transport), finance and holding companies, services and the rest, or not established."""
    if not isinstance(code, str) or code.strip() in ("", "null", "NaN"):
        return NOT_EST
    return (
        BLOCK_F
        if code in FOSSIL_CODES
        else BLOCK_E
        if code.startswith("D35")
        else BLOCK_I
        if code in INDUSTRY_CODES
        else BLOCK_FIN
        if code in FINANCE_CODES
        else BLOCK_O
    )


def route(kind, identified_by) -> str:
    """How a delegate's kind of body was established."""
    x = str(identified_by)
    if kind == "unknown":
        return R_TRIED if "3 searched" in x else R_RULE_NONE if "by rule" in x else R_NONE
    return R_RULE if "by rule" in x else R_WEB if "web search" in x else R_FOSSIL


def sector_proposed(business, energy, code):
    """Open business delegates in a sector code that rule R-T1 reads as fossil. `energy` is the label before the
    sector code is applied."""
    return business & (energy == OPEN_L) & code.isin(PROPOSE_CODES)


def pct(a, base):
    return round(100 * a / base, 1) if base else 0.0


def relation_group(x: str) -> str:
    x = str(x).lower()
    if "not to disclose" in x:
        return REL[4]
    if "guest" in x:
        return REL[2]
    if "paid" in x and "unpaid" not in x:
        return REL[1] if ("affiliate" in x or "member" in x) else REL[0]
    if "unpaid" in x or "partner" in x or "sponsor" in x or "stakeholder" in x:
        return REL[3]
    return REL[5]


def proposed_group(x: str) -> str:
    return P_NEI if x.startswith("proposed neither") else P_OPEN if x.startswith("open") else x


# ====================================================================================================
# 1. load
# ====================================================================================================
def load(source=None) -> pd.DataFrame:
    """delegates.csv (COP31), or a table of the same form given as `source` (eu_over_time: COP30)."""
    raw = (
        source.copy()
        if isinstance(source, pd.DataFrame)
        else pd.read_csv(source or SOURCE, low_memory=False)
    )
    d = raw.copy()
    d["delegation"] = d.state
    d["badge2"] = d.badge.map({"Party": "Party", "Party overflow": "overflow"})
    d["kind"] = d.kind.fillna("unknown")
    d["unusable"] = d.identified_by.fillna("").str.startswith("no usable organisation")
    d["never_looked_up"] = raw.kind.isna()[d.index] & ~d.unusable
    d["business"] = d.kind == BIZ_KIND
    unk = d.kind == "unknown"
    d["unk_named"], d["unk_noorg"] = unk & ~d.unusable, unk & d.unusable
    d["k6"] = d.kind.map(
        {
            "public_sector": K6[0],
            "civil_society_and_other_non_state": K6[1],
            "other": K6[2],
            "media": K6[2],
            BIZ_KIND: K6[3],
        }
    )
    d.loc[d.unk_named, "k6"], d.loc[d.unk_noorg, "k6"] = K6[4], K6[5]
    d["d3"] = D3[0]
    d.loc[d.unk_named, "d3"] = D3[1]
    d.loc[d.unusable, "d3"] = D3[2]
    second = d.energy_category.fillna("")
    d["energy7"] = second.map(proposed_group).where(d.business)
    d["proposed"] = sector_proposed(d.business, d.energy7, d.sector_code)
    d["energy_before_sector_code"] = d.energy7
    d["energy7"] = d.energy7.mask(d.proposed, FSC)
    d["energy"] = d.energy7
    d["strict"] = d.energy.isin([F1, F2, FSC])
    d["fossil"] = d.energy.isin([F1, F2, FSC, F3])
    name = d.sector_name.fillna(NOT_EST).replace({"null": NOT_EST, "NaN": NOT_EST})
    d["block"] = d.sector_code.map(sector_block).where(d.business)
    cnt = name[d.business & (d.block == BLOCK_O)].value_counts()
    small = set(cnt[cnt < MIN_SECTOR].index) - {NOT_EST}
    assert (
        not (d.proposed & (d.block != BLOCK_F)).any()
        and ((name == NOT_EST) == (d.block == NOT_EST))[d.business].all()
    )
    d["sector"] = name.map(lambda s: OTHER_S if s in small else s).where(d.business)
    blocs = pd.read_csv(BLOCS_FILE)
    assert set(GORDER) <= set(blocs.bloc)
    for k in GORDER:
        d["bloc: " + k] = d.delegation.isin(set(blocs.delegation[blocs.bloc == k]))
    d["eu"] = d["bloc: EU"]
    d["route"] = [route(k, i) for k, i in zip(d.kind, d.identified_by.fillna(""), strict=False)]
    d["declared"] = d.identified_by.fillna("").str.contains("by rule")
    assert d.route.isin(ROUTES).all()
    d["relation"] = d.relation.fillna("").map(relation_group)
    assert d.badge2.notna().all() and d.k6.notna().all()
    assert d.energy[d.business].isin(E).all() and d.energy[~d.business].isna().all()
    assert d.energy7[d.business].isin(E7).all() and d.sector[d.business].notna().all()
    return d


# ====================================================================================================
# 2. tables
# ====================================================================================================
def uncertainty_delegate_rows(d):
    """The delegate rows of kinds_of_uncertainty. A delegate with no usable organisation can still have a kind
    set by a rule, so "identified or set by rule" is every known kind and overlaps the "missing" row."""
    n, known = len(d), d.kind != "unknown"
    return [
        (row, "delegates", int(m), n)
        for row, m in [
            ("all delegates", n),
            ("missing in the source: no usable organisation on the list", d.unusable.sum()),
            ("  of which: kind of body set by a rule all the same", (d.unusable & known).sum()),
            ("organisation named, kind of body not identified", d.unk_named.sum()),
            (
                "  of which: organisation new on the final list, never looked up",
                (d.unk_named & d.never_looked_up).sum(),
            ),
            ("kind of body identified or set by rule", known.sum()),
        ]
    ]


def sector_order(b):
    """Sectors block by block (fossil fuel, energy, other, not established), by number of business delegates
    within a block; the folded small groups close the "other" block."""
    c = b.groupby(["block", "sector"]).size()
    out = []
    for k in BLOCKS:
        if k in c.index.get_level_values(0):
            names = list(c[k].sort_values(ascending=False, kind="stable").index)
            out += [x for x in names if x != OTHER_S] + [x for x in names if x == OTHER_S]
    return out


def group_masks(d):
    """The negotiating groups (overlapping), the delegations in none of them, and everyone."""
    cols = ["bloc: " + k for k in GORDER]
    return [(k, d[c]) for k, c in zip(GORDER, cols, strict=False)] + [
        (NO_BLOC, ~d[cols].any(axis=1)),
        (ALL_ROW, pd.Series(True, index=d.index)),
    ]


BADGES = (("Party badge", "Party"), ("Party overflow badge", "overflow"))


def energy_badge_row(d, m, **first):
    """Energy labels of the business delegates in mask m. Counts only; the badge says nothing of who negotiated."""
    x = d[m & d.business]
    e_ = x.energy.value_counts().reindex(E, fill_value=0)
    strict = int(e_[F1] + e_[F2] + e_[FSC])
    return dict(
        **first,
        delegates=int(m.sum()),
        business=len(x),
        business_pct_of_delegates=pct(len(x), m.sum()),
        tier_1=int(e_[F1]),
        tier_2=int(e_[F2]),
        from_sector_code=int(e_[FSC]),
        tier_1_and_2=strict,
        draft_tier_3=int(e_[F3]),
        renewables_only=int(e_[REN_L]),
        no_fossil_link=int(e_[NONE_L] + e_[NEI_L]),
        open=int(e_[OPEN_L]),
        tier_1_and_2_without_sector_code=int(e_[F1] + e_[F2]),
        tier_1_and_2_pct_of_business=pct(strict, len(x)),
        open_pct_of_business=pct(e_[OPEN_L], len(x)),
        delegations_with_business=int(x.delegation.nunique()),
        delegations_with_tier_1_or_2=int(x.delegation[x.strict].nunique()),
    )


def energy_by_badge(d):
    rows = [energy_badge_row(d, d.badge2 == v, badge=lab) for lab, v in BADGES]
    return pd.DataFrame(
        rows + [energy_badge_row(d, pd.Series(True, index=d.index), badge="Both badges")]
    )


def energy_by_group_badge(d):
    return pd.DataFrame(
        [
            energy_badge_row(d, m & (d.badge2 == v), group=k, badge=lab)
            for k, m in group_masks(d)
            for lab, v in BADGES
        ]
    )


def strict_by_delegation_badge(d):
    """Per delegation: business delegates and tier 1 and 2 delegates on each badge."""
    b = d[d.business]
    t = pd.DataFrame(
        {
            "business, Party": b[b.badge2 == "Party"].groupby("delegation").size(),
            "business, overflow": b[b.badge2 == "overflow"].groupby("delegation").size(),
            "tier 1 and 2, Party": b[(b.badge2 == "Party") & b.strict].groupby("delegation").size(),
            "tier 1 and 2, overflow": b[(b.badge2 == "overflow") & b.strict]
            .groupby("delegation")
            .size(),
        }
    )
    t = t.reindex(sorted(d.delegation.unique())).fillna(0).astype(int)
    return (
        t.sort_values(
            ["tier 1 and 2, Party", "tier 1 and 2, overflow"], ascending=False, kind="stable"
        )
        .rename_axis("delegation")
        .reset_index()
    )


def energy_by_delegation_badge(d):
    """Per delegation and badge: business delegates with a documented tier 1, tier 2 or draft tier 3 link, or with
    renewables named only. The sector-code delegates are not in these columns (decisions.md, 2026-12-09)."""
    b = d[d.business]
    cols = {}
    for lab, e in (
        ("tier_1", F1),
        ("tier_2", F2),
        ("draft_tier_3", F3),
        ("renewables_only", REN_L),
    ):
        for v in ("Party", "overflow"):
            cols[f"{lab}, {v}"] = b[(b.energy == e) & (b.badge2 == v)].groupby("delegation").size()
    t = pd.DataFrame(cols).reindex(sorted(d.delegation.unique())).fillna(0).astype(int)
    t["tier_1_and_2_documented"] = t[[c for c in t if c.startswith(("tier_1,", "tier_2,"))]].sum(
        axis=1
    )
    return (
        t.sort_values("tier_1_and_2_documented", ascending=False, kind="stable")
        .rename_axis("delegation")
        .reset_index()
    )


def relation_by_fossil_badge(d):
    """Business delegates by relation to the nominating entity and badge: how many have a tier 1 or 2 link."""
    b = d[d.business]
    rows = []
    for rel in REL + [ALLB]:
        m = pd.Series(True, index=b.index) if rel == ALLB else b.relation == rel
        for lab, bm in (
            ("Party", b.badge2 == "Party"),
            ("overflow", b.badge2 == "overflow"),
            ("both", pd.Series(True, index=b.index)),
        ):
            x = b[m & bm]
            rows.append(
                dict(
                    relation=rel,
                    badge=lab,
                    business=len(x),
                    tier_1=int((x.energy == F1).sum()),
                    tier_2=int((x.energy == F2).sum()),
                    from_sector_code=int(x.proposed.sum()),
                    tier_1_and_2=int(x.strict.sum()),
                    tier_1_and_2_pct_of_business=pct(x.strict.sum(), len(x)),
                    tier_1_and_2_without_sector_code=int((x.strict & ~x.proposed).sum()),
                )
            )
    return pd.DataFrame(rows)


def paid_fossil_by_delegation(d):
    """Per delegation: business delegates the list says are paid (by the nominating entity or by an affiliate or
    member), and how many of them have a tier 1 or tier 2 link, by badge."""
    b = d[d.business & d.relation.isin(REL[:2])]
    cols = {"paid business": b.groupby("delegation").size()}
    for lab, m in (
        ("tier_1", b.energy == F1),
        ("tier_2", b.energy == F2),
        ("from_sector_code", b.proposed),
    ):
        for v in ("Party", "overflow"):
            cols[f"{lab}, {v}"] = b[m & (b.badge2 == v)].groupby("delegation").size()
    t = pd.DataFrame(cols).reindex(sorted(d.delegation.unique())).fillna(0).astype(int)
    t["paid tier 1 and 2"] = t[[c for c in t if ", " in c]].sum(axis=1)
    t["business"] = (
        d[d.business].groupby("delegation").size().reindex(t.index).fillna(0).astype(int)
    )
    t["tier 1 and 2"] = (
        d[d.business & d.strict].groupby("delegation").size().reindex(t.index).fillna(0).astype(int)
    )
    t["paid_pct_of_tier_1_and_2"] = [
        pct(a, c) if c else np.nan
        for a, c in zip(t["paid tier 1 and 2"], t["tier 1 and 2"], strict=False)
    ]
    return (
        t.sort_values(["paid tier 1 and 2", "paid business"], ascending=False, kind="stable")
        .rename_axis("delegation")
        .reset_index()
    )


def group_profile(d, g):
    """One row per negotiating group: what is known (business delegates with a fossil or renewables label) beside
    what the list or the search leaves open. Every share is of the group's pooled delegates; groups overlap."""
    rows = []
    for k, m in group_masks(d):
        x, n_ = d[m], int(m.sum())
        b = x[x.business]
        e_ = b.energy.value_counts().reindex(E, fill_value=0)
        dl = g.loc[sorted(x.delegation.unique())]
        paid = int(b.relation.isin(REL[:2]).sum())
        known_f = int(e_[F1] + e_[F2] + e_[FSC])
        opn = (
            x.business & (x.energy == OPEN_L) & ~x.unusable
        )  # the three parts of "not known" do not overlap
        unknown = int((x.unusable | x.unk_named | opn).sum())
        assert unknown == int(x.unusable.sum() + x.unk_named.sum() + opn.sum())

        def per(v, n_=n_):
            return (
                round(1000 * v / n_, 1) if n_ else np.nan
            )  # a listed group with no delegate present

        rows.append(
            dict(
                group=k,
                delegations=len(dl),
                delegates=n_,
                business=len(b),
                business_pct_of_delegates=pct(len(b), n_),
                tier_1=int(e_[F1]),
                tier_2=int(e_[F2]),
                from_sector_code=int(e_[FSC]),
                tier_1_and_2=known_f,
                draft_tier_3=int(e_[F3]),
                renewables_only=int(e_[REN_L]),
                no_fossil_link=int(e_[NONE_L] + e_[NEI_L]),
                business_open=int(opn.sum()),
                no_usable_organisation=int(x.unusable.sum()),
                named_not_identified=int(x.unk_named.sum()),
                not_known=unknown,
                tier_1_per_1000=per(e_[F1]),
                tier_2_per_1000=per(e_[F2]),
                from_sector_code_per_1000=per(e_[FSC]),
                tier_1_and_2_per_1000=per(known_f),
                renewables_only_per_1000=per(e_[REN_L]),
                no_usable_pct=pct(x.unusable.sum(), n_),
                named_not_identified_pct=pct(x.unk_named.sum(), n_),
                business_open_pct_of_delegates=pct(opn.sum(), n_),
                not_known_pct=pct(unknown, n_),
                tier_1_and_2_pct_of_business=pct(known_f, len(b)),
                renewables_only_pct_of_business=pct(e_[REN_L], len(b)),
                open_pct_of_business=pct(e_[OPEN_L], len(b)),
                not_known_per_known_fossil=round(unknown / known_f, 1) if known_f else np.nan,
                overflow_pct_of_business=pct((b.badge2 == "overflow").sum(), len(b)),
                paid_pct_of_business=pct(paid, len(b)),
                tier_1_and_2_on_party_badge=int((b.strict & (b.badge2 == "Party")).sum()),
                delegations_with_tier_1_or_2=int((dl.strict_links > 0).sum()),
                high_public_office=int((dl.pattern == "High public office").sum()),
                high_civil_society=int((dl.pattern == "High civil society").sum()),
                high_business=int((dl.pattern == "High business").sum()),
            )
        )
    return pd.DataFrame(rows)


def delegation_profile(d, g, k=24):
    """The k delegations with the most tier 1 and 2 business delegates: their groups, what is known, what is open."""
    t = g.sort_values(["strict_links", "business"], ascending=False, kind="stable").head(k)
    b = d[d.business]
    out = pd.DataFrame(
        {
            "delegates": t.delegates,
            "business": t.business,
            "tier_1": b[b.energy == F1].groupby("delegation").size(),
            "tier_2": b[b.energy == F2].groupby("delegation").size(),
            "from_sector_code": b[b.proposed].groupby("delegation").size(),
            "renewables_only": t.renewables_only,
            "business_open": b[(b.energy == OPEN_L) & ~b.unusable].groupby("delegation").size(),
            "no_usable_organisation": t.no_usable_organisation,
            "named_not_identified": d[d.unk_named].groupby("delegation").size(),
        }
    ).reindex(t.index)
    out = out.fillna(0).astype(int)
    out["not_known"] = out.business_open + out.no_usable_organisation + out.named_not_identified
    out["not_known_pct"] = (100 * out.not_known / out.delegates).round(1)
    for x in GORDER:
        out["bloc: " + x] = t["bloc: " + x]
    out["groups"] = t.groups
    return out.rename_axis("delegation").reset_index()


def cluster_summary(g, by):
    """Delegations pooled by a cluster column: every share is of the cluster's pooled delegates, not a mean."""
    paid = g["business, " + REL[0]] + g["business, " + REL[1]]
    rows = []
    for k, x in g.assign(_paid=paid).groupby(by, sort=False):
        nb_ = x.business.sum()
        rows.append(
            {
                by: k,
                "delegations": len(x),
                "delegates": int(x.delegates.sum()),
                "business": int(nb_),
                "no_usable_pct": pct(x.no_usable_organisation.sum(), x.delegates.sum()),
                "declared_pct": pct(x.declared_delegates.sum(), x.delegates.sum()),
                "public_pct_of_identified": pct(x["public office"].sum(), x.identified.sum()),
                "civil_pct_of_identified": pct(x["civil society"].sum(), x.identified.sum()),
                "business_pct_of_identified": pct(nb_, x.identified.sum()),
                "overflow_pct_of_business": pct(x.business_overflow.sum(), nb_),
                "paid_pct_of_business": pct(x._paid.sum(), nb_),
                "guest_pct_of_business": pct(x["business, " + REL[2]].sum(), nb_),
                "tier_1_and_2": int(x.strict_links.sum()),
                "tier_1_and_2_pct_of_business": pct(x.strict_links.sum(), nb_),
                "renewables_only_pct_of_business": pct(x.renewables_only.sum(), nb_),
                "open_pct_of_business": pct(x.fossil_open.sum(), nb_),
            }
        )
    return pd.DataFrame(rows)


def fossil_tie_class(t):
    """Any tier 1 or 2 business delegate makes a fossil tie (strong at HIGH_SHARE or more of business delegates);
    a delegation with none takes its largest remaining class. Draft tier 3 does not set the class."""
    rest = pd.DataFrame(
        {
            REN_L: t.renewables_only,
            NOLINK: t.neither_full_search + t.proposed_neither,
            OPEN_L: t.fossil_open,
        }
    ).idxmax(axis=1)
    share = 100 * t.strict_links / t.business.where(t.business > 0)
    out = rest.where(t.strict_links == 0, TIE_LO).where(
        ~((t.strict_links > 0) & (share >= HIGH_SHARE)), TIE_HI
    )
    return out.where(t.business > 0, NO_BIZ)


def pattern_of(bs, cs, identified):
    """The delegation pattern from the business and civil society shares of identified delegates."""
    known = np.where(
        bs > HIGH, "High business", np.where(cs > HIGH, "High civil society", "High public office")
    )
    return np.where(np.asarray(identified) > 0, known, NO_PATTERN)


def by_delegation(d):
    t = pd.crosstab(d.delegation, d.k6).reindex(columns=K6, fill_value=0)
    t["delegates"] = t.sum(axis=1)
    t["identified"] = t[K6[:4]].sum(axis=1)
    ida = t.identified.where(t.identified > 0)
    bs, cs = (t["business"] / ida).fillna(0), (t["civil society"] / ida).fillna(0)
    t["pattern"] = pattern_of(bs, cs, t.identified)
    t["business_share_of_identified"] = (100 * bs).round(1)
    t["civil_share_of_identified"] = (100 * cs).round(1)

    def count(mask):
        return d[mask].groupby("delegation").size().reindex(t.index, fill_value=0)

    t["no_usable_organisation"] = count(d.unusable)
    for e, c in zip(
        E,
        [
            "tier_1",
            "tier_2",
            "from_sector_code",
            "draft_tier_3",
            "renewables_only",
            "neither_full_search",
            "proposed_neither",
            "fossil_open",
        ],
        strict=False,
    ):
        t[c] = count(d.energy == e)
    t["still_open"] = count(d.energy7 == P_OPEN)
    t["strict_links"] = t.tier_1 + t.tier_2 + t.from_sector_code
    t["fossil_links"] = t.strict_links + t.draft_tier_3
    t["business_party"] = count(d.business & (d.badge2 == "Party"))
    t["business_overflow"] = count(d.business & (d.badge2 == "overflow"))
    for v in REL:
        t["business, " + v] = count(d.business & (d.relation == v))
    t["not_identified"] = t[U_NAMED] + t[U_NOORG]
    t["not_identified_pct"] = (100 * t.not_identified / t.delegates).round(1)
    t["no_usable_pct"] = (100 * t.no_usable_organisation / t.delegates).round(1)
    t["business_pct_of_delegates"] = (100 * t.business / t.delegates).round(1)
    bz = t.business.where(t.business > 0)
    t["fossil_pct_of_business"] = (100 * t.fossil_links / bz).round(1)
    t["strict_pct_of_business"] = (100 * t.strict_links / bz).round(1)
    bl = d.groupby("delegation")[["bloc: " + k for k in GORDER]].first().reindex(t.index)
    for k in GORDER:
        t["bloc: " + k] = bl["bloc: " + k]
    t["eu"] = t["bloc: EU"]
    t["groups"] = [
        ", ".join(k for k in GORDER if r["bloc: " + k]) or NO_BLOC for _, r in bl.iterrows()
    ]
    t["declared_delegates"] = count(d.declared)
    t["declared_pct"] = (100 * t.declared_delegates / t.delegates).round(1)
    t["declared"] = np.where(t.declared_delegates / t.delegates >= DECLARED, DECL_HI, DECL_LO)
    t["cluster_declared"] = t.pattern + ", " + t.declared
    t["business_paid_pct"] = (
        100 * (t["business, " + REL[0]] + t["business, " + REL[1]]) / bz
    ).round(1)
    t["business_guest_pct"] = (100 * t["business, " + REL[2]] / bz).round(1)
    t["business_overflow_pct"] = (100 * t.business_overflow / bz).round(1)
    t["fossil_tie"] = np.where(t.strict_links > 0, TIE_Y, TIE_N)
    t["final_cluster"] = t.pattern + ", " + t.fossil_tie
    c4 = pd.DataFrame(
        {
            FOS_L: t.fossil_links,
            REN_L: t.renewables_only,
            NOLINK: t.neither_full_search + t.proposed_neither,
            OPEN_L: t.fossil_open,
        }
    )
    t["leading_energy"] = c4.idxmax(axis=1).where(
        t.business > 0, NO_BIZ
    )  # a tie goes to the class listed first
    t["fossil_tie_class"] = fossil_tie_class(t)
    t = t.sort_values(["business", "delegates"], ascending=False)
    assert t.delegates.sum() == len(d) and t.business.sum() == d.business.sum()
    return t


def concentration(g):
    def one(col):
        s = g[col].sort_values(ascending=False)
        cum = s.cumsum() / s.sum()
        return dict(
            measure=col,
            total=int(s.sum()),
            delegations=len(s),
            with_one_or_more=int((s > 0).sum()),
            with_none=int((s == 0).sum()),
            delegations_for_50pct=int((cum >= 0.5).values.argmax() + 1),
            delegations_for_75pct=int((cum >= 0.75).values.argmax() + 1),
            top_10_pct=pct(s.iloc[:10].sum(), s.sum()),
            top_25_pct=pct(s.iloc[:25].sum(), s.sum()),
            median_all=float(s.median()),
            median_with_one_or_more=float(s[s > 0].median()),
            largest=int(s.iloc[0]),
        )

    return pd.DataFrame(
        [one(c) for c in ("business", "fossil_links", "strict_links", "no_usable_organisation")]
    )


def correlations(g):
    rows = []

    def corr(name, sub, x, y):
        s = sub[[x, y]].dropna()
        ok = len(s) > 2
        rows.append(
            dict(
                relation=name,
                x=x,
                y=y,
                delegations=len(s),
                spearman=round(s[x].corr(s[y], method="spearman"), 2) if ok else np.nan,
                pearson=round(s[x].corr(s[y], method="pearson"), 2) if ok else np.nan,
            )
        )

    for y in ("fossil_links", "strict_links"):
        corr("count on count, every delegation", g, "business", y)
        corr(
            "count on count, delegations with a business delegate", g[g.business > 0], "business", y
        )
        corr(
            "count on count, without delegations over 25% not identified",
            g[g.not_identified_pct <= 25],
            "business",
            y,
        )
    for cut in (5, 10, 20, 50):
        for y in ("fossil_pct_of_business", "strict_pct_of_business"):
            corr(
                f"share on share, {cut} or more business delegates",
                g[g.business >= cut],
                "business_share_of_identified",
                y,
            )
    corr(
        "share on share, 20 or more business delegates, without delegations over 25% not identified",
        g[(g.business >= 20) & (g.not_identified_pct <= 25)],
        "business_share_of_identified",
        "fossil_pct_of_business",
    )
    big = g[g.delegates >= 20]
    corr(
        "disclosure on business share, 20 or more delegates",
        big,
        "no_usable_pct",
        "business_share_of_identified",
    )
    corr(
        "disclosure on business share, 20 or more delegates",
        big,
        "not_identified_pct",
        "business_share_of_identified",
    )
    corr("disclosure on business count, 20 or more delegates", big, "no_usable_pct", "business")
    corr("disclosure on delegation size, every delegation", g, "no_usable_pct", "delegates")
    for cut in (5, 10, 20):
        for x in ("business_paid_pct", "business_guest_pct", "business_overflow_pct"):
            corr(
                f"relation or badge share on tier 1 and 2 share, {cut} or more business delegates",
                g[g.business >= cut],
                x,
                "strict_pct_of_business",
            )
    return pd.DataFrame(rows)


def cross(b, rows, order, name):
    """Business delegates: `rows` against the fossil label, one denominator per row."""
    s = pd.crosstab(rows, b.energy.map(G5)).reindex(index=order, columns=G5O, fill_value=0)
    s.loc[ALLB] = s.sum()
    s["business"] = s.sum(axis=1)
    s["pct_of_business_delegates"] = [pct(a, len(b)) for a in s.business]
    s["strict_pct_of_row"] = [
        pct(a, n_) for a, n_ in zip(s["tier 1 or 2"], s.business, strict=False)
    ]
    s["open_pct_of_row"] = [pct(a, n_) for a, n_ in zip(s[OPEN_L], s.business, strict=False)]
    return s.rename_axis(name)


def build_tables(d):
    b = d[d.business]
    n, nb = len(d), len(b)
    g = by_delegation(d)
    T = {"by_delegation": g.reset_index()}

    c1d = pd.crosstab(d.delegation, d.d3).reindex(columns=D3, fill_value=0)
    c1d["delegates"] = c1d.sum(axis=1)
    c1d["no_usable_pct"] = (100 * c1d[D3[2]] / c1d.delegates).round(1)
    c1d["named_not_identified_pct"] = (100 * c1d[D3[1]] / c1d.delegates).round(1)
    for k, short in ((D3[2], "no usable"), (D3[1], "not identified")):
        for v in ("Party", "overflow"):
            c1d[f"{short}, {v}"] = (
                d[(d.d3 == k) & (d.badge2 == v)]
                .groupby("delegation")
                .size()
                .reindex(c1d.index, fill_value=0)
            )
    T["disclosure_by_delegation"] = c1d.sort_values(D3[2], ascending=False).reset_index()

    def d3_row(label, m, **more):
        c = d.d3[m].value_counts().reindex(D3, fill_value=0)
        by = {
            f"{short}, {v}": int((m & (d.d3 == k) & (d.badge2 == v)).sum())
            for k, short in ((D3[2], "no usable"), (D3[1], "not identified"))
            for v in ("Party", "overflow")
        }
        return dict(
            row=label,
            **more,
            **{k: int(v) for k, v in c.items()},
            delegates=int(m.sum()),
            no_usable_pct=pct(c[D3[2]], m.sum()),
            named_not_identified_pct=pct(c[D3[1]], m.sum()),
            **by,
        )

    T["disclosure_by_badge"] = pd.DataFrame(
        [d3_row("All delegates", pd.Series(True, index=d.index))]
        + [
            d3_row(lab, d.badge2 == v)
            for lab, v in (("Party badge", "Party"), ("Party overflow badge", "overflow"))
        ]
    )
    T["disclosure_by_group"] = pd.DataFrame(
        [d3_row(k, m, delegations=int(d.delegation[m].nunique())) for k, m in group_masks(d)]
    ).rename(columns={"row": "group"})
    rows = []
    for k, m in group_masks(d):
        x = d[m & d.business]
        e_ = x.energy.value_counts().reindex(E, fill_value=0)
        rows.append(
            dict(
                group=k,
                delegations=int(d.delegation[m].nunique()),
                delegates=int(m.sum()),
                business=len(x),
                tier_1=int(e_[F1]),
                tier_2=int(e_[F2]),
                from_sector_code=int(e_[FSC]),
                strict_links=int(e_[F1] + e_[F2] + e_[FSC]),
                draft_tier_3=int(e_[F3]),
                renewables_only=int(e_[REN_L]),
                no_fossil_link=int(e_[NONE_L] + e_[NEI_L]),
                open=int(e_[OPEN_L]),
                business_pct_of_delegates=pct(len(x), m.sum()),
                strict_pct_of_business=pct(e_[F1] + e_[F2] + e_[FSC], len(x)),
                delegations_with_a_strict_link=int(x.delegation[x.strict].nunique()),
            )
        )
    T["energy_by_group"] = pd.DataFrame(rows)

    rows = []
    for v in ("Party", "overflow"):
        m = d.badge2 == v
        rows.append(
            dict(
                badge=v,
                delegates=int(m.sum()),
                business=int((m & d.business).sum()),
                business_pct_of_badge=pct((m & d.business).sum(), m.sum()),
                pct_of_all_business=pct((m & d.business).sum(), nb),
                strict_links=int((m & d.strict).sum()),
                from_sector_code=int((m & d.proposed).sum()),
                draft_tier_3=int((m & (d.energy == F3)).sum()),
                open=int((m & (d.energy == OPEN_L)).sum()),
                no_usable_organisation=int((m & d.unusable).sum()),
                no_usable_pct=pct((m & d.unusable).sum(), m.sum()),
            )
        )
    T["business_by_badge"] = pd.DataFrame(rows)
    T["energy_by_badge"] = energy_by_badge(d)
    T["energy_by_group_badge"] = energy_by_group_badge(d)
    T["strict_by_delegation_badge"] = strict_by_delegation_badge(d)
    T["energy_by_delegation_badge"] = energy_by_delegation_badge(d)
    T["relation_by_fossil_badge"] = relation_by_fossil_badge(d)
    T["paid_fossil_by_delegation"] = paid_fossil_by_delegation(d)
    T["group_profile"] = group_profile(d, g)
    T["delegation_profile"] = delegation_profile(d, g)

    kr = pd.concat(
        [pd.crosstab(d.k6, d.route).reindex(index=K6, columns=ROUTES, fill_value=0)]
        + [
            pd.crosstab(d.k6[d.badge2 == v], d.route[d.badge2 == v])
            .reindex(index=K6, columns=ROUTES, fill_value=0)
            .add_suffix(", " + v)
            for v in ("Party", "overflow")
        ],
        axis=1,
    )
    kr.loc["All delegates"] = kr.sum()
    kr["delegates"] = kr[ROUTES].sum(axis=1)
    T["kind_by_route"] = kr.rename_axis("kind").reset_index()
    rows = []
    for k, m in group_masks(d):
        c = d.k6[m].value_counts().reindex(K6, fill_value=0)
        ident = int(c[K6[:4]].sum())
        rows.append(
            dict(
                group=k,
                delegations=int(d.delegation[m].nunique()),
                delegates=int(m.sum()),
                **{x: int(v) for x, v in c.items()},
                identified=ident,
                **{x + ", pct of identified": pct(c[x], ident) for x in K6[:4]},
                declared_pct=pct(d.declared[m].sum(), m.sum()),
            )
        )
    T["kind_by_group"] = pd.DataFrame(rows)
    C6 = [f"{p_}, {q}" for q in (DECL_HI, DECL_LO) for p_ in PATTERNS]
    CF = [f"{p_}, {q}" for p_ in PATTERNS for q in (TIE_Y, TIE_N)]
    gm = [(k, g["bloc: " + k]) for k in GORDER] + [
        (NO_BLOC, g.groups == NO_BLOC),
        (ALL_ROW, pd.Series(True, index=g.index)),
    ]
    T["clusters_declared_by_group"] = pd.DataFrame(
        [
            dict(
                group=k,
                delegations=int(m.sum()),
                **g.cluster_declared[m].value_counts().reindex(C6, fill_value=0).astype(int),
            )
            for k, m in gm
        ]
    )
    T["clusters_final_by_group"] = pd.DataFrame(
        [
            dict(
                group=k,
                delegations=int(m.sum()),
                **g.final_cluster[m].value_counts().reindex(CF, fill_value=0).astype(int),
            )
            for k, m in gm
        ]
    )
    fc = (
        cluster_summary(g, "final_cluster").set_index("final_cluster").reindex(CF).dropna(how="all")
    )
    allrow = cluster_summary(g.assign(final_cluster=ALL_ROW), "final_cluster").set_index(
        "final_cluster"
    )
    T["final_clusters"] = pd.concat([fc, allrow]).reset_index()
    T["clusters_declared"] = (
        cluster_summary(g, "cluster_declared")
        .set_index("cluster_declared")
        .reindex(C6)
        .dropna(how="all")
        .reset_index()
    )

    kinds = pd.crosstab(d.k6, d.badge2).reindex(K6, fill_value=0)
    kinds["all"] = kinds.sum(axis=1)
    kinds["pct_of_delegates"] = [pct(a, n) for a in kinds["all"]]
    T["kind_of_body"] = kinds.rename_axis("kind").reset_index()

    SORDER = sector_order(b)
    s5 = cross(b, b.sector, SORDER, "sector")
    T["sector_by_fossil"] = s5.reset_index()
    c5 = pd.crosstab(b.sector, b.energy7).reindex(index=SORDER, columns=E7, fill_value=0)
    c5.loc[ALLB] = c5.sum()
    c5["business delegates"] = c5.sum(axis=1)
    c5.insert(0, "block", b.groupby("sector").block.first().reindex(c5.index).fillna("all"))
    for v in ("Party", "overflow"):
        c5["business, " + v] = (
            b[b.badge2 == v].sector.value_counts().reindex(c5.index).fillna(0).astype(int)
        )
        c5.loc[ALLB, "business, " + v] = int((b.badge2 == v).sum())
    blk = pd.crosstab(b.block, b.energy7).reindex(index=BLOCKS, columns=E7, fill_value=0)
    blk["business delegates"] = blk.sum(axis=1)
    blk["tier 1 and 2"] = blk[F1] + blk[F2] + blk[FSC]
    blk["tier 1 and 2, pct of block"] = [
        pct(a, n_) for a, n_ in zip(blk["tier 1 and 2"], blk["business delegates"], strict=False)
    ]
    blk["open, pct of block"] = [
        pct(a, n_) for a, n_ in zip(blk[OPEN_L], blk["business delegates"], strict=False)
    ]
    T["sector_block_by_energy"] = blk.rename_axis("block").reset_index()
    T["sector_by_energy"] = c5.rename_axis("sector").reset_index()

    s4 = cross(b, b.relation, REL, "relation")
    for v in ("Party", "overflow"):
        s4["business, " + v] = (
            b[b.badge2 == v].relation.value_counts().reindex(s4.index).fillna(0).astype(int)
        )
        s4.loc[ALLB, "business, " + v] = int((b.badge2 == v).sum())
    T["relation_by_fossil"] = s4.reset_index()
    rel_all = pd.crosstab(d.relation, d.k6).reindex(index=REL, columns=K6, fill_value=0)
    rel_all["delegates"] = rel_all.sum(axis=1)
    T["relation_by_kind"] = rel_all.rename_axis("relation").reset_index()

    T["concentration"] = concentration(g)
    T["correlations"] = correlations(g)

    rows = []
    ident = g.identified > 0
    for cut in (10, 15, 20):
        hb = ident & (g.business_share_of_identified > cut)
        hc = ident & ~hb & (g.civil_share_of_identified > cut)
        rows.append(
            dict(
                threshold_pct=cut,
                high_business=int(hb.sum()),
                high_civil_society=int(hc.sum()),
                high_public_office=int((~hb & ~hc).sum()),
                business_in_high_business=int(g.business[hb].sum()),
                pct_of_business=pct(g.business[hb].sum(), nb),
                fossil_links_in_high_business=int(g.fossil_links[hb].sum()),
                strict_links_in_high_business=int(g.strict_links[hb].sum()),
            )
        )
    T["pattern_rule_thresholds"] = pd.DataFrame(rows)
    pat = (
        g.groupby("pattern")
        .agg(
            delegations=("delegates", "size"),
            delegates=("delegates", "sum"),
            business=("business", "sum"),
            strict_links=("strict_links", "sum"),
            fossil_links=("fossil_links", "sum"),
        )
        .reset_index()
    )
    T["patterns"] = pat

    op = b.energy == OPEN_L
    u = uncertainty_delegate_rows(d) + [
        ("business delegates", "business delegates", nb, nb),
        (
            "fossil question settled with a label (any tier, renewables only, no link after the full search, or "
            "no link by sector or look-up)",
            "business delegates",
            int((~op).sum()),
            nb,
        ),
        ("fossil question open", "business delegates", int(op.sum()), nb),
    ]
    u += [
        ("open, of which: " + k, "business delegates", int(v), nb)
        for k, v in b.energy_category[op].value_counts().items()
    ]
    nei = b.energy == NEI_L
    u += [("no link by sector or look-up", "business delegates", int(nei.sum()), nb)]
    u += [
        ("no link by sector or look-up, of which: " + k, "business delegates", int(v), nb)
        for k, v in b.energy_category[nei].value_counts().items()
    ]
    u += [
        (
            FSC + " (" + ", ".join(PROPOSE_CODES) + "), open before",
            "business delegates",
            int(b.proposed.sum()),
            nb,
        )
    ]
    u += [
        (f"  {FSC}: {k}", "business delegates", int(v), nb)
        for k, v in b[b.proposed].sector_name.value_counts().items()
    ]
    u += [
        (f"  {FSC}, label before: {k}", "business delegates", int(v), nb)
        for k, v in b[b.proposed].energy_category.value_counts().items()
    ]
    u += [
        (
            STRICT_OPEN + " (open and no link by sector or look-up)",
            "business delegates",
            int((op | nei).sum()),
            nb,
        )
    ]
    s7 = pd.DataFrame(u, columns=["row", "base", "count", "base_count"])
    s7["pct_of_base"] = [pct(a, c) for a, c in zip(s7["count"], s7.base_count, strict=False)]
    T["kinds_of_uncertainty"] = s7

    e = b.energy.value_counts().reindex(E, fill_value=0)
    sb = g.strict_links
    tot = {
        "delegates": n,
        "delegations": d.delegation.nunique(),
        "delegates, Party": int((d.badge2 == "Party").sum()),
        "delegates, overflow": int((d.badge2 == "overflow").sum()),
        "no usable organisation": int(d.unusable.sum()),
        "organisation named, kind not identified": int(d.unk_named.sum()),
        "kind not identified, no usable organisation": int(d.unk_noorg.sum()),
        "no usable organisation or kind not identified": int((d.unusable | d.unk_named).sum()),
        "delegations with a usable organisation for every delegate": int(
            (g.no_usable_organisation == 0).sum()
        ),
        "business": nb,
        "business, Party": int((b.badge2 == "Party").sum()),
        "business, overflow": int((b.badge2 == "overflow").sum()),
        "fossil links": int(b.fossil.sum()),
        **{k: int(v) for k, v in e.items()},
        "strict fossil links (tier 1 and 2)": int(b.strict.sum()),
        "fossil question settled": int((~op).sum()),
        FSC + ", pipelines only": int((b.proposed & (b.sector_code == PIPELINES)).sum()),
        STRICT_NO_SC: int((b.strict & ~b.proposed).sum()),
        STRICT_NO_PIPE: int((b.strict & ~(b.proposed & (b.sector_code == PIPELINES))).sum()),
        "fossil links without the sector-code delegates": int((b.fossil & ~b.proposed).sum()),
        "open before the sector code was applied": int((op | b.proposed).sum()),
        "delegations with a strict fossil link, without the sector-code delegates": int(
            b.delegation[b.strict & ~b.proposed].nunique()
        ),
        STRICT_OPEN: int((op | nei).sum()),
        "delegations with a business delegate": int((g.business > 0).sum()),
        "delegations with a fossil link": int((g.fossil_links > 0).sum()),
        "delegations with a strict fossil link": int((sb > 0).sum()),
        "high-business delegations": int((g.pattern == "High business").sum()),
        "business in high-business delegations": int(
            g.business[g.pattern == "High business"].sum()
        ),
        "fossil links in high-business delegations": int(
            g.fossil_links[g.pattern == "High business"].sum()
        ),
        "strict links in high-business delegations": int(sb[g.pattern == "High business"].sum()),
        "high-public-office delegations": int((g.pattern == "High public office").sum()),
        "business in high-public-office delegations": int(
            g.business[g.pattern == "High public office"].sum()
        ),
        "strict links in high-public-office delegations": int(
            sb[g.pattern == "High public office"].sum()
        ),
        "organisation new on the final list, never looked up (rows)": int(d.never_looked_up.sum()),
    }
    T["totals"] = pd.Series(tot, name="value").rename_axis("count").reset_index()
    assert (
        tot["fossil question settled"] + tot[OPEN_L] == nb
        and tot[STRICT_OPEN] == tot[NEI_L] + tot[OPEN_L]
    )
    assert (
        tot["strict fossil links (tier 1 and 2)"]
        == tot[F1] + tot[F2] + tot[FSC]
        == tot[STRICT_NO_SC] + tot[FSC]
    )
    return T


# ====================================================================================================
# 3. charts (the style of outputs/paper/charts_v18.py; one colour, one meaning)
# ====================================================================================================
INK, MUTED, GRID = "#191919", "#666666", "#e7e7e7"
UNK, NO_ORG, HATCH, PROP = "#cfcfcf", "#3d3d3d", "#f4f4f4", "#f6d3dc"
BIZ, LIGHT = "#8a2fc9", "#c59be6"
T1, T2, T3, REN, NEITHER = "#9c1f45", "#e8601c", "#e0b000", "#27a877", "#ffffff"
SHORT = {
    "United Republic of Tanzania": "Tanzania",
    "Democratic Republic of the Congo": "DR Congo",
    "Republic of Korea": "Rep. of Korea",
    "United Arab Emirates": "UAE",
    "Russian Federation": "Russian Fed.",
    "Dominican Republic": "Dominican Rep.",
    "United Kingdom of Great Britain and Northern Ireland": "United Kingdom",
    "Bolivia (Plurinational State of)": "Bolivia",
    "Venezuela (Bolivarian Republic of)": "Venezuela",
    "Iran (Islamic Republic of)": "Iran",
    "Lao People's Democratic Republic": "Lao PDR",
}
SRC = (
    "Source: UNFCCC final list of registered participants, COP31, Party and Party overflow sheets. "
)


def num(x):
    return f"{int(round(x)):,}"


def on(c):
    r, g, b = (int(c[i : i + 2], 16) for i in (1, 3, 5))
    return "white" if 0.299 * r + 0.587 * g + 0.114 * b < 150 else INK


def fig_(w, h, title, sub="", items=None):
    fig = plt.figure(figsize=(w, h))
    fig._left = 0.15 / w
    fig.text(fig._left, 1 - 0.2 / h, title, fontsize=12.5, fontweight="bold", va="top")
    fig.text(fig._left, 1 - 0.47 / h, sub, fontsize=9, color=MUTED, va="top", linespacing=1.35)
    top = 0.78 + 0.2 * sub.count("\n")
    if items:
        items = [(*i, False)[:3] for i in items]
        hs = [
            Patch(
                facecolor=c,
                edgecolor=hatch_ink(c)
                if h
                else T1
                if c == PROP
                else INK
                if c == NEITHER
                else "none",
                linewidth=0 if h else 0.6 if c == PROP else 0.8,
                hatch="////" if h else None,
                label=l,
            )
            for l, c, h in items
        ]
        ncol = min(len(items), 4)
        fig.legend(
            handles=hs,
            loc="upper left",
            bbox_to_anchor=(fig._left - 0.005, 1 - (top - 0.12) / h),
            ncol=ncol,
            frameon=False,
            fontsize=8.3,
            handlelength=1.1,
            handleheight=0.9,
            columnspacing=1.2,
            handletextpad=0.5,
        )
        top += 0.24 * -(-len(items) // ncol) + 0.1
    fig._top = top
    return fig


def axes(fig, left, right, top_extra, bottom, title=None, height=None):
    """An axis placed in inches: left and right edges from the figure's left, below the title band."""
    w, h = fig.get_size_inches()
    t = fig._top + top_extra
    hh = height if height else h - t - bottom
    ax = fig.add_axes([left / w, (h - t - hh) / h, (right - left) / w, hh / h])
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.tick_params(length=0)
    ax.xaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    if title:
        ax.set_title(title, loc="left", fontsize=9, fontweight="bold", pad=6)
    return ax


def hatch_ink(c):
    return "white" if on(c) == "white" else "#5a5a5a"


def seg(ax, y, left, width, colour, label=None, height=0.64, minw=0, size=8, hatched=False):
    """One bar segment. hatched=True marks the Party overflow badge: the same colour with diagonal lines."""
    if width <= 0:
        return
    out = colour in (NEITHER, PROP)
    ax.barh(
        y,
        width,
        left=left,
        height=height * (0.93 if out else 1),
        color=colour,
        edgecolor=T1 if colour == PROP else INK if out else "white",
        linewidth=0.6 if out else 1.0,
        zorder=3,
    )
    if hatched:
        ax.barh(
            y,
            width,
            left=left,
            height=height,
            color="none",
            edgecolor=hatch_ink(colour),
            linewidth=0,
            hatch="////",
            zorder=3.1,
        )
    if label and abs(width) >= minw:
        ax.text(
            left + width / 2,
            y,
            label,
            ha="center",
            va="center",
            color=on(colour),
            fontsize=size,
            zorder=4,
            bbox=dict(facecolor=colour, edgecolor="none", pad=1.0) if hatched else None,
        )


def seg2(ax, y, left, party, overflow, colour, minw=None, **k):
    """Party badge plain, then overflow badge hatched, in one colour; returns the right edge."""
    lab = (lambda v: num(v)) if minw is not None else (lambda v: None)
    seg(ax, y, left, party, colour, lab(party), minw=minw or 0, **k)
    seg(ax, y, left + party, overflow, colour, lab(overflow), minw=minw or 0, hatched=True, **k)
    return left + party + overflow


def stack(ax, y, vals, cols, minw, fmt=num, **k):
    x = 0
    for v, c in zip(vals, cols, strict=False):
        seg(ax, y, x, v, c, fmt(v), minw=minw, **k)
        x += v


def note(fig, text):
    fig.text(
        fig._left,
        0.06 / fig.get_figheight(),
        text,
        fontsize=8,
        color=MUTED,
        va="bottom",
        linespacing=1.35,
    )


def save(fig, name):
    fig.savefig(CH / name, dpi=170, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def ylab(ax, labels, bold=()):
    ax.set_yticks(range(len(labels)))
    ax.set_yticklabels([SHORT.get(l, l) for l in labels], fontsize=8.5)
    for i, tl in enumerate(ax.get_yticklabels()):
        if i in bold:
            tl.set_fontweight("bold")
    ax.set_ylim(len(labels) - 0.4, -0.6)


IDENT, NOLINK_C, OPEN_C = "#5b8db8", "#bdbdbd", "#3d3d3d"
ECOL = [T1, T2, T3, REN, NOLINK_C, OPEN_C]
ELEG = [
    ("Fossil link, tier 1", T1),
    ("Fossil link, tier 2", T2),
    ("Fossil link, draft tier 3", T3),
    ("Renewables named only", REN),
    ("No fossil link", NOLINK_C),
    ("Open: not known", OPEN_C),
]
GSHORT = {
    "G-77 and China": "G-77 and China",
    "African Group": "African Group",
    "LDC": "Least developed countries (LDC)",
    "LLDC": "Landlocked developing (LLDC)",
    "AOSIS": "Small island states (AOSIS)",
    "CfRN": "Rainforest nations (CfRN)",
    "Arab Group": "Arab Group",
    "ALBA": "ALBA",
    "AILAC": "AILAC",
    "Group SUR": "Group SUR",
    "BASIC": "BASIC",
    "Mountain Group": "Mountain Group",
    "EIG": "Environmental Integrity Group",
    "Umbrella Group": "Umbrella Group",
    "EU": "EU and its member states",
    NO_BLOC: "In none of the listed groups",
    ALL_ROW: "All delegations",
}
BADGE_KEY = [("Party badge: plain", "#8c8c8c"), ("Overflow badge: hatched", "#8c8c8c", True)]
ROUTE_RULE, ROUTE_WEB = "#2a78d6", "#e8a13a"
KCOL = ["#2a78d6", "#0aa3a3", "#b5651d", BIZ, UNK, NO_ORG]
KSHORT = dict(
    zip(
        K6,
        [
            "Public office",
            "Civil society",
            "Intergovernmental, media, other",
            "Business",
            "Kind not identified, organisation named",
            "No usable organisation",
        ],
        strict=False,
    )
)


SC_LEG = ("Fossil link, from the sector code", PROP)
ELEG7 = ELEG[:2] + [SC_LEG] + ELEG[2:]
ECOL7 = [T1, T2, PROP, T3, REN, NOLINK_C, OPEN_C]
SECSHORT = {}


def block_rows(s5, first=()):
    """Row positions for a sector chart in blocks: [(y, sector)], [(y, block heading)]."""
    rows, heads, y = [(i, s) for i, s in enumerate(first)], [], len(first)
    last = None
    for s in s5.index:
        k = s5.loc[s, "block"]
        if s == ALLB:
            continue
        if k != last and k != NOT_EST:
            heads.append((y + 0.15, k))
            y += 1
        elif k != last:
            y += 0.5
        rows.append((y, s))
        y += 1
        last = k
    return rows, heads


def ylab_blocks(ax, rows, heads, labels, bold=()):
    ax.set_yticks([y for y, _ in rows])
    ax.set_yticklabels(labels, fontsize=8.5)
    for i, tl in enumerate(ax.get_yticklabels()):
        if i in bold:
            tl.set_fontweight("bold")
    for y, k in heads:
        ax.text(
            -0.012,
            y,
            k.upper(),
            transform=ax.get_yaxis_transform(),
            ha="right",
            va="center",
            fontsize=7.8,
            fontweight="bold",
            color=MUTED,
        )
    ax.set_ylim(rows[-1][0] + 0.6, -0.6)


def e6(r):
    """The six energy segments of a table row, no fossil link merged."""
    return [r[F1], r[F2], r[F3], r[REN_L], r[NONE_L] + r[NEI_L], r[OPEN_L]]


def vline(ax, x, text, n):
    ax.axvline(x, color=INK, linewidth=1.1, linestyle=(0, (4, 2)), zorder=5)
    if text:
        ax.text(
            x,
            n - 0.45,
            " " + text,
            fontsize=8,
            color=INK,
            va="bottom",
            ha="left",
            zorder=6,
            bbox=dict(facecolor="white", edgecolor="none", pad=1),
        )


def place_labels(ax, items, dots, size=7.4, keep_clear_y=()):
    """Put each label near its dot at the first position that overlaps no dot and no earlier label; a label that
    has to sit away from its dot gets a thin leader line."""
    fig = ax.figure
    fig.canvas.draw()
    rend = fig.canvas.get_renderer()
    k = fig.dpi / 72
    frame = ax.get_window_extent(rend)
    taken, texts, lines = [], [], []
    for x, y in dots:
        px, py = ax.transData.transform((x, y))
        taken.append((px - 4 * k, py - 4 * k, px + 4 * k, py + 4 * k))
    for y in keep_clear_y:
        py = ax.transData.transform((1, y))[1]
        taken.append((frame.x0, py - 2 * k, frame.x1, py + 2 * k))

    def hit(a, b):
        return not (a[2] < b[0] or b[2] < a[0] or a[3] < b[1] or b[3] < a[1])

    spots = [
        (dx * r, dy * r, ha, va)
        for r in (6, 14, 24, 36, 50, 66, 84)
        for dx, dy, ha, va in [
            (1, 0, "left", "center"),
            (-1, 0, "right", "center"),
            (0.7, 0.7, "left", "bottom"),
            (-0.7, 0.7, "right", "bottom"),
            (0.7, -0.7, "left", "top"),
            (-0.7, -0.7, "right", "top"),
            (0, 1, "center", "bottom"),
            (0, -1, "center", "top"),
        ]
    ]

    def put(text, x, y, spot):
        dx, dy, ha, va = spot
        far = max(abs(dx), abs(dy)) > 8
        t = ax.annotate(
            text,
            (x, y),
            xytext=(dx, dy),
            textcoords="offset points",
            ha=ha,
            va=va,
            fontsize=size,
            zorder=6,
            arrowprops=dict(arrowstyle="-", color=MUTED, linewidth=0.5, shrinkA=1, shrinkB=3)
            if far
            else None,
        )
        t.update_positions(rend)
        e = matplotlib.text.Text.get_window_extent(t, rend)  # the text alone, not its leader line
        box = (e.x0 - 2 * k, e.y0 - k, e.x1 + 2 * k, e.y1 + k)
        inside = e.x0 >= frame.x0 and e.x1 <= frame.x1 and e.y0 >= frame.y0 and e.y1 <= frame.y1
        line = []
        if far:  # the leader line, as a chain of small boxes from the dot to the nearest point of the text
            px, py = ax.transData.transform((x, y))
            tx, ty = min(max(px, e.x0), e.x1), min(max(py, e.y0), e.y1)
            line = [
                (
                    px + (tx - px) * f - k,
                    py + (ty - py) * f - k,
                    px + (tx - px) * f + k,
                    py + (ty - py) * f + k,
                )
                for f in np.linspace(0.15, 0.95, 12)
            ]
        bad = (
            sum(hit(box, o) for o in taken)
            + sum(hit(box, o) for o in lines)
            + sum(any(hit(b, o) for b in line) for o in texts + lines[::4])
        )
        return t, box, line, bad + (0 if inside else 100)

    for text, x, y in items:
        best = None
        for i, spot in enumerate(spots):
            t, box, line, bad = put(text, x, y, spot)
            t.remove()
            if best is None or bad < best[0]:
                best = (bad, i)
            if bad == 0:
                break
        t, box, line, _ = put(
            text, x, y, spots[best[1]]
        )  # the clear spot, or the one with the fewest overlaps
        taken.append(box)
        texts.append(box)
        lines.extend(line)


OWN_CHARTS = range(
    1, 13
)  # charts 1-12 are drawn here; 13-15 belong to ti.studies.unfccc_delegates.report.over_time


def own_charts(folder: Path) -> list[Path]:
    """The chart files this module draws, and so may replace. Another module's charts are left alone."""
    import re

    return sorted(
        p
        for p in folder.glob("chart*.png")
        if (m := re.match(r"chart(\d+)_", p.name)) and int(m.group(1)) in OWN_CHARTS
    )


def build_charts(T):
    CH.mkdir(parents=True, exist_ok=True)
    for old in own_charts(CH):
        old.unlink()
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "text.color": INK,
            "axes.labelcolor": INK,
            "xtick.color": MUTED,
            "ytick.color": INK,
            "axes.edgecolor": GRID,
            "hatch.linewidth": 0.7,
        }
    )
    g = T["by_delegation"].set_index("delegation")
    tot = T["totals"].set_index("count").value
    n, nb = tot["delegates"], tot["business"]

    def pc(v, _=None):
        return f"{v:.0f}%"

    GALL = GORDER + [NO_BLOC]
    GNOTE = (
        "Groups: negotiating groups with a sourced member list; they overlap, so a delegation can count in "
        "more than one. The Like-Minded Developing Countries are not shown: no member list is held."
    )

    # 1. disclosure, all delegates by badge
    db = T["disclosure_by_badge"]
    fig = fig_(
        9.6,
        2.95,
        "One delegate in nine is listed with no usable organisation",
        f"Share of delegates by what the list says about their organisation, by badge. {num(n)} delegates.",
        [
            ("Organisation named, kind of body identified", IDENT),
            ("Organisation named, kind not identified", UNK),
            ("No usable organisation on the list", NO_ORG),
            BADGE_KEY[1],
        ],
    )
    ax = axes(fig, 2.3, 9.3, 0.05, 0.62)
    for i, r in db.iterrows():
        x = 0
        for k, c in zip(D3, (IDENT, UNK, NO_ORG), strict=False):
            w = 100 * r[k] / r.delegates
            seg(
                ax,
                i,
                x,
                w,
                c,
                f"{num(r[k])} ({w:.0f}%)" if w >= 11 else f"{w:.0f}%",
                minw=4,
                hatched="overflow" in r.row,
            )
            x += w
    ylab(ax, [f"{r.row} ({num(r.delegates)})" for r in db.itertuples()], bold=(0,))
    ax.set_xlim(0, 100)
    ax.xaxis.set_major_formatter(pc)
    note(fig, SRC + "Provisional.")
    save(fig, "chart1_disclosure_all.png")

    # 2. disclosure by negotiating group and by delegation, each segment split by badge
    dg = T["disclosure_by_group"].set_index("group")
    dd = T["disclosure_by_delegation"]
    dd = dd[dd.delegates >= 20].sort_values("no_usable_pct", ascending=False).head(28)
    allv = dg.loc[ALL_ROW, "no_usable_pct"]
    nr = len(dd)
    fig = fig_(
        11.6,
        0.26 * nr + 2.3,
        "Where the organisation is missing: by negotiating group and by delegation",
        "Share of each group's or delegation's delegates. The dashed line is the share for all delegates.\n"
        f"Right: the {nr} delegations with the largest share, among those with 20 or more delegates.",
        [
            ("No usable organisation on the list", NO_ORG),
            ("Organisation named, kind not identified", UNK),
        ]
        + BADGE_KEY,
    )
    hgt = 0.26 * nr
    axl = axes(fig, 2.45, 5.3, 0.3, 0.6, "Negotiating groups", height=hgt)
    axr = axes(fig, 6.9, 11.3, 0.3, 0.6, "Delegations", height=hgt)
    for ax, tab, labels in (
        (axl, dg.loc[GALL], [GSHORT[k] for k in GALL]),
        (axr, dd.set_index("delegation"), None),
    ):
        for i, (_k, r) in enumerate(tab.iterrows()):
            x = 0
            for short, c in (("no usable", NO_ORG), ("not identified", UNK)):
                x = seg2(
                    ax,
                    i,
                    x,
                    100 * r[short + ", Party"] / r.delegates,
                    100 * r[short + ", overflow"] / r.delegates,
                    c,
                )
            ax.text(
                x + 1,
                i,
                f"{num(r[D3[2]])} of {num(r.delegates)}",
                va="center",
                fontsize=7.6,
                color=MUTED,
                zorder=7,
                bbox=dict(facecolor="white", edgecolor="none", pad=0.8),
            )
        ylab(ax, labels or list(tab.index))
        ax.set_ylim(nr - 0.4, -0.6)
        ax.xaxis.set_major_formatter(pc)
        vline(ax, allv, f"all delegates {allv:.0f}%" if ax is axl else None, nr)
    axl.set_xlim(0, max(45, axl.get_xlim()[1]))
    axr.set_xlim(0, 118)
    axr.set_xticks(range(0, 101, 20))
    note(
        fig,
        SRC
        + "The grey label gives delegates with no usable organisation of all the delegation's delegates.\n"
        + GNOTE
        + " Provisional.",
    )
    save(fig, "chart2_disclosure_groups_delegations.png")

    # 3. how the kind of body was established
    kr = T["kind_by_route"].set_index("kind")
    al = kr.loc["All delegates"]
    RC = [
        (R_RULE, ROUTE_RULE, [R_RULE]),
        (R_WEB, ROUTE_WEB, [R_WEB, R_FOSSIL]),
        (R_TRIED, UNK, [R_TRIED]),
        (R_NONE, NO_ORG, [R_RULE_NONE, R_NONE]),
    ]
    fig = fig_(
        10.4,
        3.9,
        "How the kind of body was established: half from the list entry, two in five by web search",
        f"Delegates by kind of body and by how the kind was established. {num(n)} delegates: "
        f"{num(al[R_RULE])} set by a rule, {num(al[R_WEB] + al[R_FOSSIL])} by web search,\n"
        f"{num(al[R_TRIED])} searched and still not identified, {num(al[R_RULE_NONE] + al[R_NONE])} not searched.",
        [
            ("Kind set by a rule from the list entry", ROUTE_RULE),
            ("Kind identified by web search", ROUTE_WEB),
            ("Searched, kind still not identified", UNK),
            ("Not searched", NO_ORG),
        ],
    )
    ax = axes(fig, 3.2, 10.1, 0.05, 0.75)
    mx = kr.loc[K6, "delegates"].max()
    for i, k in enumerate(K6):
        r = kr.loc[k]
        vals = [sum(r[c] for c in cols) for _, _, cols in RC]
        stack(ax, i, vals, [c for _, c, _ in RC], minw=mx * 0.055, size=7.6)
        ax.text(r.delegates + mx * 0.012, i, num(r.delegates), va="center", fontsize=8, color=MUTED)
    ylab(ax, [KSHORT[k] for k in K6])
    ax.set_xlim(0, mx * 1.08)
    ax.xaxis.set_major_formatter(lambda v, _=None: num(v))
    note(
        fig,
        SRC
        + "The grey number is the row total.\nBy rule: the entry itself says what the body is (a ministry, "
        f"a university). Web search includes {num(al[R_FOSSIL])} business delegates whose kind came from the fossil search.\n"
        f"Not searched includes {num(al[R_RULE_NONE])} delegates where a rule was applied and set no kind. "
        "Labels unvalidated. Provisional.",
    )
    save(fig, "chart3_kind_route.png")

    # 4. kind of body by negotiating group
    kg = T["kind_by_group"].set_index("group")
    rows = GALL + [ALL_ROW]
    fig = fig_(
        10.4,
        0.34 * len(rows) + 2.6,
        "Kind of body by negotiating group",
        "Share of each group's delegates by kind of body.",
        [(KSHORT[k], c) for k, c in zip(K6, KCOL, strict=False)],
    )
    ax = axes(fig, 3.3, 10.1, 0.05, 0.85)
    for i, k in enumerate(rows):
        r = kg.loc[k]
        stack(
            ax=ax,
            y=i,
            vals=[100 * r[x] / r.delegates for x in K6],
            cols=KCOL,
            minw=5,
            fmt=lambda v: f"{v:.0f}%",
            size=7.6,
        )
    ylab(
        ax,
        [
            f"{GSHORT[k]} ({num(kg.loc[k, 'delegations'])}; {num(kg.loc[k, 'delegates'])})"
            for k in rows
        ],
        bold=(len(rows) - 1,),
    )
    ax.set_xlim(0, 100)
    ax.xaxis.set_major_formatter(pc)
    note(
        fig,
        SRC
        + "In brackets: delegations; delegates.\n"
        + GNOTE
        + "\nLabels unvalidated. Provisional.",
    )
    save(fig, "chart4_kind_groups.png")

    # 5. business by badge: Party-heavy left, overflow-heavy right
    bb = T["business_by_badge"].set_index("badge")
    k = 25
    fig = fig_(
        11.6,
        0.26 * k + 2.2,
        "Business delegates by badge: who brings them on Party badges, who on overflow",
        f"Business delegates per delegation. Of {num(nb)} business delegates, {num(bb.business['Party'])} hold a Party "
        f"badge and {num(bb.business['overflow'])} an overflow badge.\nEach panel shows both badges; the left ranks "
        "by Party badges, the right by overflow badges.",
        [("Business delegate, Party badge", BIZ), ("Business delegate, overflow badge", BIZ, True)],
    )
    for ax_args, col, ttl in (
        ((2.0, 5.4), "business_party", f"Most business delegates on Party badges (top {k})"),
        ((7.3, 11.3), "business_overflow", f"Most business delegates on overflow badges (top {k})"),
    ):
        ax = axes(fig, *ax_args, 0.3, 0.6, ttl, height=0.26 * k)
        s = g.sort_values([col, "business"], ascending=False).head(k)
        for i, r in enumerate(s.itertuples()):
            seg2(
                ax,
                i,
                0,
                r.business_party,
                r.business_overflow,
                BIZ,
                minw=s.business.max() * 0.09,
                size=7.4,
            )
            ax.text(
                r.business + s.business.max() * 0.015,
                i,
                num(r.business),
                va="center",
                fontsize=7.6,
                color=MUTED,
            )
        ylab(ax, list(s.index))
        ax.set_xlim(0, s.business.max() * 1.12)
    note(fig, SRC + "The grey number is the delegation's total of business delegates. Provisional.")
    save(fig, "chart5_business_badge.png")

    # 6. sectors: how many business delegates (by badge), and beside it their energy link
    s5 = T["sector_by_energy"].set_index("sector")

    def lab(s):
        return "Other sectors (fewer than 10 each)" if s == OTHER_S else SECSHORT.get(s, s)

    rows, heads = block_rows(s5, first=(ALLB,))
    hgt = rows[-1][0] + 1
    al = s5.loc[ALLB]
    fig = fig_(
        12.6,
        0.27 * hgt + 2.75,
        "What the business delegates' organisations do, and where the fossil links sit",
        f"Left: business delegates by sector of their organisation (NACE groups) and badge. {num(nb)} business "
        "delegates.\nRight: share of each sector's business delegates by energy link.",
        [
            ("Business delegates, Party badge", BIZ),
            ("Business delegates, overflow badge", BIZ, True),
        ]
        + ELEG7,
    )
    axl = axes(fig, 4.2, 7.0, 0.3, 0.8, "Business delegates")
    axr = axes(fig, 7.45, 12.3, 0.3, 0.8, "Share by energy link")
    body = [s for _, s in rows if s != ALLB]
    mx = s5.loc[body, "business delegates"].max()
    for y, s in rows:
        r = s5.loc[s]
        tt = r["business delegates"]
        if s == ALLB:
            axl.text(0, y, " " + num(tt), va="center", fontsize=8, fontweight="bold")
        else:
            seg2(
                axl,
                y,
                0,
                r["business, Party"],
                r["business, overflow"],
                UNK if s == NOT_EST else BIZ,
            )
            axl.text(
                tt + mx * 0.015,
                y,
                f"{num(tt)} ({100 * tt / nb:.0f}%)" if tt / nb >= 0.005 else num(tt),
                va="center",
                fontsize=7.8,
                color=INK,
            )
        vals = [r[F1], r[F2], r[FSC], r[F3], r[REN_L], r[NONE_L] + r[NEI_L], r[OPEN_L]]
        stack(
            axr, y, [100 * v / tt for v in vals], ECOL7, minw=6, fmt=lambda v: f"{v:.0f}%", size=7.2
        )
    ylab_blocks(axl, rows, heads, [lab(s) for _, s in rows], bold=(0,))
    axl.set_xlim(0, mx * 1.25)
    axl.xaxis.set_major_formatter(lambda v, _=None: num(v))
    axr.set_yticks([])
    axr.set_ylim(*axl.get_ylim())
    axr.set_xlim(0, 100)
    axr.xaxis.set_major_formatter(pc)
    note(
        fig,
        SRC
        + "Sector from the organisation's main activity; grey bar: no sector could be established.\n"
        f"No fossil link: {num(al[NONE_L])} after the full search and {num(al[NEI_L])} by sector or a single look-up. "
        f"From the sector code: {num(al[FSC])} delegates in coal mining, oil and gas extraction,\nrefining and pipelines, "
        "counted with tier 1 and 2; no page was read for them. Labels unvalidated; tier 3 is a draft rule. Provisional.",
    )
    save(fig, "chart6_sectors_fossil.png")

    # 7. documented fossil links left, renewables right, by badge: groups and delegations
    eb = T["energy_by_delegation_badge"].set_index("delegation")
    ecols = [c for c in eb.columns if ", " in c]
    k = 30
    top = eb.head(k)
    gl = pd.DataFrame(
        {
            x: eb.loc[g.index[g["bloc: " + x] if x in GORDER else g.groups == NO_BLOC], ecols].sum()
            for x in GALL
        }
    ).T
    fig = fig_(
        12.6,
        0.3 * k + 2.95,
        "Fossil links and renewables, by negotiating group and by delegation",
        "Business delegates with a documented link. Fossil links run to the left of zero, renewables to the right.\n"
        f"Right: the {k} delegations with the most tier 1 and 2 delegates.",
        [
            ("Fossil link, tier 1", T1),
            ("Fossil link, tier 2", T2),
            ("Fossil link, draft tier 3", T3),
            ("Renewables named only", REN),
        ]
        + BADGE_KEY,
    )
    axl = axes(fig, 2.45, 5.9, 0.3, 1.25, "Negotiating groups", height=0.3 * k)
    axr = axes(fig, 7.5, 12.3, 0.3, 1.25, "Delegations", height=0.3 * k)
    FOS = (("tier_1", T1), ("tier_2", T2), ("draft_tier_3", T3))
    for ax, tab, labels in ((axl, gl, [GSHORT[x] for x in gl.index]), (axr, top, None)):
        fos = tab[[f"{a}, {v}" for a, _ in FOS for v in ("Party", "overflow")]].sum(axis=1)
        ren = tab["renewables_only, Party"] + tab["renewables_only, overflow"]
        mx = max(fos.max(), ren.max())
        mw = mx * (0.1 if ax is axl else 0.07)
        for i, (_, r) in enumerate(tab.iterrows()):
            x = 0
            for a, c in FOS:
                for v in ("Party", "overflow"):
                    w = r[f"{a}, {v}"]
                    seg(ax, i, x - w, w, c, num(w), minw=mw, size=7.2, hatched=v == "overflow")
                    x -= w
            seg2(
                ax,
                i,
                0,
                r["renewables_only, Party"],
                r["renewables_only, overflow"],
                REN,
                minw=mw,
                size=7.2,
            )
        ylab(ax, labels or list(tab.index))
        ax.set_ylim(k - 0.4, -0.6)
        ax.set_xlim(-fos.max() * 1.05, ren.max() * 1.25)
        ax.axvline(0, color=INK, linewidth=0.8, zorder=5)
        ax.xaxis.set_major_formatter(lambda v, _: num(abs(v)))
    note(
        fig,
        SRC
        + "Counts of business delegates; the two panels have different scales.\n"
        + GNOTE
        + f"\nNot shown: the {num(al[FSC])} delegates counted as fossil-linked from the sector code alone. Renewables named "
        "only: the organisation names renewables and no fossil link was found;\nfossil-linked organisations that also "
        "work in renewables count on the fossil side. Labels unvalidated; tier 3 is a draft rule. Provisional.",
    )
    save(fig, "chart7_fossil_renewables.png")

    # 8. tier 1 and 2 delegates per delegation by badge: ranked by Party badges left, overflow right
    sd = T["strict_by_delegation_badge"].set_index("delegation")
    ebb = T["energy_by_badge"].set_index("badge")
    pb, ob = ebb.loc[BADGES[0][0]], ebb.loc[BADGES[1][0]]
    k = 20
    sd["both"] = sd["tier 1 and 2, Party"] + sd["tier 1 and 2, overflow"]
    fig = fig_(
        11.6,
        0.26 * k + 2.9,
        "Fossil-linked business delegates by badge: who brings them on Party badges, who on overflow",
        f"Business delegates with a tier 1 or 2 fossil link per delegation: {num(pb.tier_1_and_2)} of {num(pb.business)} "
        f"business delegates on Party badges ({pb.tier_1_and_2_pct_of_business:.0f}%),\n{num(ob.tier_1_and_2)} of "
        f"{num(ob.business)} on overflow badges ({ob.tier_1_and_2_pct_of_business:.0f}%). Each panel shows both "
        "badges; the left ranks by Party badges, the right by overflow badges.",
        [
            ("Fossil-linked business delegate, Party badge", T1),
            ("Fossil-linked business delegate, overflow badge", T1, True),
        ],
    )
    mx = sd.both.max()
    for ax_args, v, ttl in (
        ((2.0, 5.4), "Party", f"Most fossil-linked delegates on Party badges (top {k})"),
        ((7.3, 11.3), "overflow", f"Most fossil-linked delegates on overflow badges (top {k})"),
    ):
        ax = axes(fig, *ax_args, 0.3, 1.2, ttl, height=0.26 * k)
        col = "tier 1 and 2, " + v
        t = sd.sort_values([col, "both"], ascending=False, kind="stable").head(k)
        for i, (_name, r) in enumerate(t.iterrows()):
            seg2(
                ax,
                i,
                0,
                r["tier 1 and 2, Party"],
                r["tier 1 and 2, overflow"],
                T1,
                minw=mx * 0.09,
                size=7.4,
            )
            ax.text(
                r.both + mx * 0.015,
                i,
                f"{num(r[col])} of {num(r['business, ' + v])}",
                va="center",
                fontsize=7.6,
                color=MUTED,
            )
        ylab(ax, list(t.index))
        ax.set_xlim(0, mx * 1.22)
        ax.xaxis.set_major_formatter(lambda x, _=None: num(x))
    note(
        fig,
        SRC
        + "\nThe grey label gives the delegation's fossil-linked delegates on the ranked badge, of its business "
        "delegates on that badge. Tier 1 and 2 here include the delegates counted from the sector code.\nOverflow delegates "
        "cannot negotiate or speak for a country (Transparency International, 2026). "
        "The list shows the badge only, not who negotiated or what anyone did.\nLabels unvalidated. Provisional.",
    )
    save(fig, "chart8_fossil_by_badge.png")

    # 9. fossil links by stated relation and badge, tiers apart; beside it the delegations behind the paid ones
    rf = T["relation_by_fossil_badge"].set_index(["relation", "badge"])
    pf = T["paid_fossil_by_delegation"].set_index("delegation")
    rels = REL + [ALLB]
    FOS3 = (("tier_1", T1), ("tier_2", T2), ("from_sector_code", PROP))
    k = 16
    hgt = 0.62 * len(rels)
    pd_ = rf.loc[(REL[0], "Party")]
    paid_all = sum(rf.loc[(x, "both"), "tier_1_and_2"] for x in REL[:2])
    top = pf.head(k)
    fig = fig_(
        12.6,
        hgt + 3.0,
        "Fossil links are most frequent among business delegates paid by the nominating entity on a Party badge",
        f"Left: share of business delegates with a tier 1 or 2 fossil link, by the relation the list states and by "
        f"badge; {pd_.tier_1_and_2_pct_of_business:.0f}% of the {num(pd_.business)} paid by the\nnominating entity "
        f"on a Party badge. Right: the {k} delegations with the most paid business delegates with a fossil link; "
        f"they hold {num(top['paid tier 1 and 2'].sum())} of the {num(paid_all)}.",
        [("Fossil link, tier 1", T1), ("Fossil link, tier 2", T2), SC_LEG] + BADGE_KEY,
    )
    axl = axes(
        fig, 2.75, 6.7, 0.3, 1.0, "Share of business delegates, by relation and badge", height=hgt
    )
    for i, rel in enumerate(rels):
        for off, v in ((-0.19, "Party"), (0.19, "overflow")):
            r = rf.loc[(rel, v)]
            x = 0
            for col, c in FOS3:
                w = 100 * r[col] / r.business
                seg(axl, i + off, x, w, c, height=0.34, hatched=v == "overflow")
                x += w
            axl.text(
                x + 0.7,
                i + off,
                f"{x:.0f}%  ({num(r.tier_1)} + {num(r.tier_2)} + {num(r.from_sector_code)} of {num(r.business)})",
                va="center",
                fontsize=7.4,
                color=INK,
                zorder=6,
                bbox=dict(facecolor="white", edgecolor="none", pad=1.2),
            )
    ylab(
        axl,
        [
            f"{'All business delegates' if x == ALLB else x[0].upper() + x[1:]}\n({num(rf.loc[(x, 'both'), 'business'])})"
            for x in rels
        ],
        bold=(len(rels) - 1,),
    )
    axl.set_xlim(0, 68)
    axl.set_xticks(range(0, 51, 10))
    axl.xaxis.set_major_formatter(pc)
    axr = axes(
        fig,
        8.4,
        12.3,
        0.3,
        1.0,
        "Paid business delegates with a fossil link, by delegation",
        height=hgt,
    )
    mx = top["paid tier 1 and 2"].max()
    for i, (_name, r) in enumerate(top.iterrows()):
        x = 0
        for col, c in FOS3:
            for v in ("Party", "overflow"):
                w = r[f"{col}, {v}"]
                seg(axr, i, x, w, c, num(w), minw=mx * 0.07, size=7.2, hatched=v == "overflow")
                x += w
        axr.text(
            x + mx * 0.02,
            i,
            f"{num(x)} of {num(r['paid business'])} paid",
            va="center",
            fontsize=7.4,
            color=MUTED,
        )
    ylab(axr, list(top.index))
    axr.set_xlim(0, mx * 1.42)
    axr.xaxis.set_major_formatter(lambda v, _=None: num(v))
    note(
        fig,
        SRC
        + "Left, in brackets under the label: business delegates; beside the bar: tier 1 + tier 2 + "
        "from the sector code, of the business delegates on that badge.\nRight: paid means paid by the nominating entity "
        "or by an affiliate or member; the grey label gives the fossil-linked of the delegation's paid business "
        "delegates.\nThe relation is what the list states; it says nothing about what a delegate did. Labels "
        "unvalidated. Provisional.",
    )
    save(fig, "chart9_fossil_by_relation.png")

    # 10. business against fossil links: red for any tier 1 or 2 tie, else the largest remaining class
    CC = {TIE_HI: T1, TIE_LO: "#e48aa3", REN_L: REN, NOLINK: NOLINK_C, OPEN_L: OPEN_C}
    w = g[g.business > 0]
    sm = w[w.business >= SMALL_BASE]
    hi = sm[sm.strict_pct_of_business >= HIGH_SHARE]
    fig = fig_(
        11.6,
        6.6,
        "More business delegates, more fossil links; but some small groups are mostly fossil",
        "One dot per delegation. Red: one or more business delegates with a tier 1 or 2 fossil link.",
        [
            (f"Fossil tie, {HIGH_SHARE:.0f}% or more of business delegates", T1),
            ("Fossil tie, a smaller share", CC[TIE_LO]),
            ("No tie: mostly renewables", REN),
            ("No tie: mostly no fossil link", NOLINK_C),
            ("No tie: mostly open", OPEN_C),
        ],
    )
    axa = axes(
        fig, 0.75, 5.4, 0.35, 0.95, f"A. Counts: the {len(w)} delegations with a business delegate"
    )
    axb = axes(
        fig,
        6.5,
        11.3,
        0.35,
        0.95,
        f"B. Shares: the {len(sm)} delegations with {SMALL_BASE} or more business delegates",
    )
    for ax in (axa, axb):
        ax.yaxis.grid(True, color=GRID, linewidth=0.8)
        ax.set_xscale("log")
        ax.xaxis.set_major_formatter(lambda v, _: num(v))

    def dots(ax, t, y):
        for cls in (NOLINK, OPEN_L, REN_L, TIE_LO, TIE_HI):
            s = t[t.fossil_tie_class == cls]
            ax.scatter(
                s.business, s[y], s=34, color=CC[cls], edgecolor="white", linewidth=0.8, zorder=3
            )
        e = t[t.eu]
        ax.scatter(e.business, e[y], s=70, facecolor="none", edgecolor=INK, linewidth=0.9, zorder=4)

    dots(axa, w, "strict_links")
    axa.set_yscale("symlog", linthresh=1, linscale=0.5)
    axa.set_yticks([0, 1, 2, 5, 10, 20, 50, 100])
    axa.yaxis.set_major_formatter(lambda v, _: num(v))
    axa.set_ylim(-0.4, w.strict_links.max() * 1.5)
    axa.set_xlabel("Business delegates (log scale)", fontsize=8.5)
    axa.set_ylabel("Tier 1 and 2 delegates (log scale)", fontsize=8.5)
    top = w.sort_values("strict_links", ascending=False).head(6)
    laba = pd.concat(
        [top, hi[~hi.index.isin(top.index)].sort_values("strict_links", ascending=False)]
    )
    place_labels(
        axa,
        [(SHORT.get(name, name), r.business, r.strict_links) for name, r in laba.iterrows()],
        list(zip(w.business, w.strict_links, strict=False)),
    )
    dots(axb, sm, "strict_pct_of_business")
    axb.axhline(HIGH_SHARE, color=INK, linewidth=0.9, linestyle=(0, (4, 2)), zorder=2)
    axb.set_ylim(-3, max(100, sm.strict_pct_of_business.max()) + 14)
    axb.set_yticks(range(0, 101, 20))
    axb.yaxis.set_major_formatter(pc)
    axb.set_xlabel("Business delegates (log scale)", fontsize=8.5)
    axb.set_ylabel("Tier 1 and 2 share of business delegates", fontsize=8.5)
    eu_top = sm[sm.eu].sort_values("strict_pct_of_business", ascending=False).head(2)
    lab = pd.concat([hi, eu_top[~eu_top.index.isin(hi.index)]])
    lab = lab.sort_values(
        "strict_pct_of_business"
    )  # the crowded ones by the dashed line are placed first
    place_labels(
        axb,
        [
            (
                f"{SHORT.get(name, name)} {int(r.strict_links)}/{int(r.business)}",
                r.business,
                r.strict_pct_of_business,
            )
            for name, r in lab.iterrows()
        ],
        list(zip(sm.business, sm.strict_pct_of_business, strict=False)),
        keep_clear_y=(HIGH_SHARE,),
    )
    note(
        fig,
        SRC
        + f"Named: delegations where tier 1 and 2 are {HIGH_SHARE:.0f}% or more of\n{SMALL_BASE} or more "
        "business delegates (dashed line); panel A adds the six largest counts, panel B the two highest EU "
        "delegations (tier 1 and 2 delegates of all business\ndelegates). A ring marks the EU and its member states. "
        "Draft tier 3 does not set the colour. Labels unvalidated. Provisional.",
    )
    save(fig, "chart10_business_vs_fossil.png")

    # 11. the negotiating groups: what is known beside what is not
    gp = T["group_profile"].set_index("group")
    rows = GALL + [ALL_ROW]
    nr = len(rows)
    hgt = 0.34 * nr
    al = gp.loc[ALL_ROW]
    NK = (
        ("no_usable_organisation", NO_ORG),
        ("named_not_identified", UNK),
        ("business_open", LIGHT),
    )
    NK_LEG = [
        ("Not known: no usable organisation on the list", NO_ORG),
        ("Not known: organisation named, kind not identified", UNK),
        ("Not known: business, energy link still open", LIGHT),
    ]
    KN_LEG = [
        ("Known fossil link, tier 1", T1),
        ("Known fossil link, tier 2", T2),
        SC_LEG,
        ("Renewables named only", REN),
    ]
    fig = fig_(
        12.6,
        hgt + 3.25,
        "Every negotiating group has more delegates whose interests are not known than known fossil links",
        f"Left: business delegates with a known fossil link or with renewables only, per 1,000 of the group's "
        f"delegates. Right: share of the group's delegates for whom the question\ncannot be answered. All "
        f"delegations: {num(al.tier_1_and_2)} known fossil links beside {num(al.not_known)} delegates not known.",
        KN_LEG + NK_LEG,
    )
    axl = axes(
        fig,
        2.95,
        7.3,
        0.3,
        1.15,
        "Known: fossil link (left of zero), renewables only (right)",
        height=hgt,
    )
    axr = axes(fig, 7.9, 12.3, 0.3, 1.15, "Not known: could hide more", height=hgt)
    fmax = gp.loc[rows, "tier_1_and_2_per_1000"].max()
    rmax = gp.loc[rows, "renewables_only_per_1000"].max()
    for i, k in enumerate(rows):
        r = gp.loc[k]
        x = 0
        for col, c in FOS3:
            w = 1000 * r[col] / r.delegates
            seg(axl, i, x - w, w, c)
            x -= w
        axl.text(
            x - fmax * 0.03,
            i,
            num(r.tier_1_and_2),
            va="center",
            ha="right",
            fontsize=7.6,
            color=MUTED,
        )
        w = 1000 * r.renewables_only / r.delegates
        seg(axl, i, 0, w, REN)
        axl.text(w + fmax * 0.03, i, num(r.renewables_only), va="center", fontsize=7.6, color=MUTED)
        x = 0
        for col, c in NK:
            w = 100 * r[col] / r.delegates
            seg(axr, i, x, w, c, f"{w:.0f}%", minw=3.2, size=7.2)
            x += w
        ratio = (
            ""
            if pd.isna(r.not_known_per_known_fossil)
            else f"; {r.not_known_per_known_fossil:.0f} per known fossil link"
        )
        axr.text(x + 0.6, i, f"{num(r.not_known)}{ratio}", va="center", fontsize=7.4, color=MUTED)
    ylab(
        axl,
        [
            f"{GSHORT[k]} ({num(gp.loc[k, 'delegations'])}; {num(gp.loc[k, 'delegates'])})"
            for k in rows
        ],
        bold=(nr - 1,),
    )
    axl.set_xlim(-fmax * 1.22, max(rmax * 1.5, fmax * 0.5))
    axl.axvline(0, color=INK, linewidth=0.8, zorder=5)
    axl.xaxis.set_major_formatter(lambda v, _: num(abs(v)))
    axr.set_yticks([])
    axr.set_ylim(nr - 0.4, -0.6)
    axr.set_xlim(0, gp.loc[rows, "not_known_pct"].max() * 1.62)
    axr.xaxis.set_major_formatter(pc)
    note(
        fig,
        SRC
        + "In brackets: delegations; delegates. Grey numbers: delegates (left), and delegates not known with "
        "their number for each known tier 1 or 2 link (right).\n"
        + GNOTE
        + " The two panels have different units.\n"
        "Not known does not mean fossil-linked: it is the part of each group where the list or the search gives no "
        "answer. Labels unvalidated. Provisional.",
    )
    save(fig, "chart11_groups_known_not_known.png")

    # 12. the delegations behind the group figures: group membership, known links, what is not known
    dp = T["delegation_profile"].set_index("delegation")
    nr = len(dp)
    hgt = 0.3 * nr
    GCOL = dict(
        zip(
            GORDER,
            [
                "G-77",
                "African",
                "LDC",
                "LLDC",
                "AOSIS",
                "CfRN",
                "Arab",
                "ALBA",
                "AILAC",
                "SUR",
                "BASIC",
                "Mountain",
                "EIG",
                "Umbrella",
                "EU",
            ],
            strict=False,
        )
    )
    fig = fig_(
        12.6,
        hgt + 3.75,
        "The delegations behind the group figures: which groups they sit in, what is known, what is not",
        f"The {nr} delegations with the most business delegates with a tier 1 or 2 fossil link. A dot marks "
        "membership of a negotiating group.",
        KN_LEG + NK_LEG,
    )
    axm = axes(fig, 1.55, 5.05, 0.85, 1.0, height=hgt)
    axf = axes(
        fig,
        5.6,
        9.1,
        0.85,
        1.0,
        "Known: fossil link (left of zero), renewables only (right)",
        height=hgt,
    )
    axu = axes(fig, 9.6, 12.3, 0.85, 1.0, "Not known, share of delegates", height=hgt)
    axm.xaxis.grid(False)
    for sp in axm.spines.values():
        sp.set_visible(False)
    for i, (_name, r) in enumerate(dp.iterrows()):
        axm.axhline(i, color=GRID, linewidth=0.8, zorder=1)
        for j, x in enumerate(GORDER):
            on_ = bool(r["bloc: " + x])
            axm.scatter(j, i, s=34 if on_ else 9, color=INK if on_ else "#d9d9d9", zorder=3)
        x = 0
        for col, c in FOS3:
            seg(
                axf,
                i,
                x - r[col],
                r[col],
                c,
                num(r[col]),
                minw=dp[["tier_1", "tier_2"]].sum(axis=1).max() * 0.07,
                size=7.2,
            )
            x -= r[col]
        seg(axf, i, 0, r.renewables_only, REN, num(r.renewables_only), minw=4, size=7.2)
        x = 0
        for col, c in NK:
            w = 100 * r[col] / r.delegates
            seg(axu, i, x, w, c, f"{w:.0f}%", minw=6, size=7.2)
            x += w
        axu.text(x + 1, i, num(r.not_known), va="center", fontsize=7.4, color=MUTED)
    ylab(axm, list(dp.index))
    axm.set_xlim(-0.6, len(GORDER) - 0.4)
    axm.xaxis.tick_top()
    axm.set_xticks(range(len(GORDER)))
    axm.set_xticklabels([GCOL[x] for x in GORDER], rotation=60, ha="left", fontsize=7.6, color=INK)
    fm = (dp.tier_1 + dp.tier_2 + dp.from_sector_code).max()
    axf.set_yticks([])
    axf.set_ylim(nr - 0.4, -0.6)
    axf.set_xlim(-fm * 1.05, max(dp.renewables_only.max() * 1.15, fm * 0.4))
    axf.axvline(0, color=INK, linewidth=0.8, zorder=5)
    axf.xaxis.set_major_formatter(lambda v, _: num(abs(v)))
    axu.set_yticks([])
    axu.set_ylim(nr - 0.4, -0.6)
    axu.set_xlim(0, max(60, dp.not_known_pct.max() * 1.2))
    axu.xaxis.set_major_formatter(pc)
    note(
        fig,
        SRC
        + "Middle: counts of business delegates. Right: share of all the delegation's delegates; the grey "
        "number is the count.\nGroups: negotiating groups with a sourced member list; no member list is held for the "
        "Like-Minded Developing Countries. A row with no dot sits in none of the listed groups.\nLabels unvalidated. "
        "Provisional.",
    )
    save(fig, "chart12_delegations_groups.png")


# ====================================================================================================
# 4. old (provisional list, draft v18) beside new (final list)
# ====================================================================================================
PAIRS = [
    ("totals", "totals_v18", "count"),
    ("business_by_badge", "s8_business_by_badge", "badge"),
    ("concentration", "s2_concentration", "measure"),
    ("sector_by_fossil", "s5_sector_by_fossil", "sector"),
    ("relation_by_fossil", "s4_relation_by_fossil", "relation"),
    ("pattern_rule_thresholds", "s6_pattern_rule_thresholds", "threshold_pct"),
    ("kinds_of_uncertainty", "s7_kinds_of_uncertainty", "row"),
    ("correlations", "s3_correlations", ("relation", "x", "y")),
]
RENAME = {
    "strict_pct_of_sector": "strict_pct_of_row",
    "open_pct_of_sector": "open_pct_of_row",
    "strict_pct_of_business": "strict_pct_of_row",
    "open_pct_of_business": "open_pct_of_row",
}


def old_to_new(T):
    out = []
    for new_name, old_name, key in PAIRS:
        f = OLD / f"{old_name}.csv"
        if not f.exists():
            continue
        key = list(key) if isinstance(key, tuple) else [key]
        old = pd.read_csv(f)
        if new_name in ("sector_by_fossil", "relation_by_fossil"):
            old = old.rename(columns=RENAME)

        def long(t, key=key):
            t = t.copy()
            label = t[key].astype(str).agg(" | ".join, axis=1).str.strip()
            t = t.drop(columns=key)
            t.insert(0, "_row", label)
            m = t.melt(id_vars="_row", var_name="column", value_name="_v").rename(
                columns={"_row": "row"}
            )
            m["value"] = pd.to_numeric(m.pop("_v"), errors="coerce")
            return m[m.value.notna()]

        m = long(old).merge(
            long(T[new_name]),
            on=["row", "column"],
            how="outer",
            suffixes=("_provisional_v18", "_final"),
        )
        m.insert(0, "table", new_name)
        out.append(m)
    c = pd.concat(out, ignore_index=True) if out else pd.DataFrame()
    if len(c):
        c["change"] = (c.value_final - c.value_provisional_v18).round(2)
    return c


HEAD = [
    "delegates",
    "delegations",
    "no usable organisation",
    "organisation named, kind not identified",
    "business",
    "business, Party",
    "business, overflow",
    "delegations with a business delegate",
    "strict fossil links (tier 1 and 2)",
    F1,
    F2,
    F3,
    REN_L,
    NONE_L,
    NEI_L,
    "fossil question settled",
    OPEN_L,
    STRICT_OPEN,
    STRICT_NO_SC,
    STRICT_NO_PIPE,
    "delegations with a strict fossil link",
    "high-business delegations",
    "business in high-business delegations",
    "strict links in high-business delegations",
]


def numbers_md(T, cmp):
    tot = T["totals"].set_index("count").value
    old = (
        cmp[cmp.table == "totals"].set_index("row").value_provisional_v18
        if len(cmp)
        else pd.Series(dtype=float)
    )
    s2 = T["concentration"].set_index("measure")
    L = [
        "# Report numbers on the final COP31 list",
        "",
        "Written by `src/ti/studies/unfccc_delegates/report/report_final.py` from `data/processed/delegates.csv`. Every count is provisional:",
        'labels are unvalidated and tier 3 is a draft rule. "No link: another sector or look-up" is counted as',
        "no fossil link, and business delegates whose fossil question was open in sector codes B05, B06, C19 and",
        "H49.5 are counted with tier 1 and 2 from the sector code alone (both: Ramsey, 2026-12-08; the lead",
        "researcher's approval is not on record).",
        "Old = draft v18 on the provisional list. The full cell-by-cell comparison is `numbers_old_to_new.csv`.",
        "",
        "| Count | Old (provisional list) | New (final list) |",
        "|---|---:|---:|",
    ]
    for k in HEAD:
        o = f"{int(old[k]):,}" if k in old.index and pd.notna(old[k]) else ""
        L.append(f"| {k} | {o} | {int(tot[k]):,} |")
    L += [
        f"| delegations holding half of business delegates | | {int(s2.loc['business', 'delegations_for_50pct'])} |",
        f"| delegations listing no business delegate | | {int(s2.loc['business', 'with_none'])} |",
        f"| delegations holding half of tier 1 and 2 links | | {int(s2.loc['strict_links', 'delegations_for_50pct'])} |",
        f"| organisation new on the final list, never looked up (rows) | | {int(tot['organisation new on the final list, never looked up (rows)']):,} |",
    ]
    return "\n".join(L) + "\n"


def main():
    for p in (TAB, CH):
        p.mkdir(parents=True, exist_ok=True)
    d = load()
    T = build_tables(d)
    for name, t in T.items():
        t.to_csv(TAB / f"{name}.csv", index=False)
    build_charts(T)
    cmp = old_to_new(T)
    cmp.to_csv(OUT / "numbers_old_to_new.csv", index=False)
    (OUT / "numbers.md").write_text(numbers_md(T, cmp))
    print(f"{len(T)} tables, 11 charts -> {OUT.relative_to(STUDY)}")
    print((OUT / "numbers.md").read_text())


if __name__ == "__main__":
    main()
