"""The EU over COP28-COP31, and the EU at COP30 in the form of report charts 4-7. PROVISIONAL, exploratory.
Decision of 2026-12-22 (`docs/unfccc-delegates/decisions.md`, "The EU over time and the EU at COP30"), fixed before
any EU count beyond the section 5.12 group table was made.

EU: the report's 28 EU delegations (27 member states and the European Union), Party and Party overflow badges.
Labels, BoCC column and name hash as in `over_time` (section 5.12). No web search; no name is written to a
published table (organisation names only in the git-ignored search list).

Run from the workspace root:  uv run python -I -m ti.studies.unfccc_delegates.report.eu_over_time
Writes data/output/groups/eu/over-time/ (charts and tables), data/output/groups/eu-cop30/ (charts 4-7)
and data/processed/carry-forward/earlier-years/eu_cop30_search_queue.json.
"""

from __future__ import annotations

import json
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

from ti import layout  # noqa: E402
from ti.studies.unfccc_delegates.prepare.clean import COUNTRY_ALIASES, clean_text  # noqa: E402
from ti.studies.unfccc_delegates.prepare.orgs import no_org_reason, normalise_org_name  # noqa: E402
from ti.studies.unfccc_delegates.report import carry_forward as CF  # noqa: E402
from ti.studies.unfccc_delegates.report import earlier_years as EY  # noqa: E402
from ti.studies.unfccc_delegates.report import group_report as G  # noqa: E402
from ti.studies.unfccc_delegates.report import over_time as O  # noqa: E402
from ti.studies.unfccc_delegates.report import report_final as R  # noqa: E402
from ti.studies.unfccc_delegates.rules import name_rules as N  # noqa: E402

OUT = layout.GROUP_REPORTS / "eu" / "over-time"
TAB, CH = OUT / "tables", OUT / "charts"
QUEUE = EY.OUT / "eu_cop30_search_queue.json"
PB = ["Party", "Party overflow"]
NOT_SEARCHED = "open: not searched at COP30"
BOTH, ONLY = (
    "organisation on the EU lists of both COP30 and COP31",
    "organisation on this COP's EU list only",
)


def eu_members() -> list[str]:
    b = pd.read_csv(R.BLOCS_FILE)
    return sorted(b.delegation[b.bloc == "EU"])


# --- the COP30 table in the form of delegates.csv ------------------------------------------------------


def carried_fields(d31: pd.DataFrame) -> dict[str, dict]:
    """Per organisation key of the COP31 report: kind, sector and fossil category, when every COP31 row of the
    key carries the same fossil label (as section 5.12; otherwise the key is not used)."""
    x = d31[d31.organization.notna()].copy()
    x["k"] = [CF.org_key(o, s) for o, s in zip(x.organization, x.delegation, strict=False)]
    x = x[x.k != ""]
    x["lab"] = x.energy.fillna("")
    out = {}
    for k, g in x.groupby("k"):
        if g.lab.nunique() != 1:
            continue
        t = g.groupby(
            ["kind", "sector_code", "sector_name", "energy_category", "identified_by"], dropna=False
        ).size()
        kind, code, name, cat, how = t.idxmax()
        out[k] = {
            "kind": kind,
            "sector_code": code,
            "sector_name": name,
            "energy_category": cat,
            "how": how,
        }
    return out


def cop30_table(d31: pd.DataFrame) -> pd.DataFrame:
    return cop_table(d31, "COP30")


def cop_table(d31: pd.DataFrame, cop: str) -> pd.DataFrame:
    """The EU-chart table for one earlier COP list: kinds, sectors and fossil labels carried from COP31 by
    organisation name, then the COP30 look-up (confirmed tiers only) by delegation and organisation name, else
    the name rule. The same rule for every year, so the years can be compared."""
    fields = carried_fields(d31)
    ref = pd.DataFrame(
        {
            "ref_id": [f"r{i}" for i in range(len(fields))],
            "org_id": list(fields),
            "keys": list(fields),
            "kind": "",
            "fossil": "",
            "fossil_tier": "",
            "keys_translated": "",
            "keys_translated_source": "",
        }
    )
    _, parties = O.tier_reference(d31)
    m = EY.Matcher(ref, parties)
    frames = []
    for sheet, badge in EY.SHEETS.items():
        d = pd.read_excel(EY.RAW / EY.COPS[cop], sheet_name=sheet, dtype=str).rename(
            columns=EY.COLUMN_ALIASES
        )
        d = d[["Nominated by", "Name", "Home organization", "Relation"]].copy()
        d.insert(0, "badge", badge)
        frames.append(d)
    d = EY.prepare(pd.concat(frames, ignore_index=True))  # rule D6; Name dropped
    ck = {
        normalise_org_name(x, strip_legal=False)
        for x in set(d["Nominated by"].dropna()) | set(COUNTRY_ALIASES)
    }
    cache, rows = {}, []
    for raw, p in zip(d["Home organization"], d.party, strict=False):
        c = (EY._s(raw), p)
        if c not in cache:
            cache[c] = one_row(c[0], p, m, fields, ck, cop)
        rows.append(cache[c])
    t = pd.concat([d.reset_index(drop=True), pd.DataFrame(rows)], axis=1)
    t = apply_lookup(t)
    biz = t.kind == R.BIZ_KIND
    t.loc[biz & t.energy_category.isna(), "energy_category"] = NOT_SEARCHED
    t.loc[~biz, ["energy_category"]] = None
    t.loc[biz & t.sector_name.isna(), "sector_name"] = R.NOT_EST
    return pd.DataFrame(
        {
            "badge": t.badge,
            "state": t.party,
            "organization": t["Home organization"],
            "relation": t.Relation,
            "kind": t.kind,
            "identified_by": t.identified_by,
            "sector_code": t.sector_code,
            "sector_name": t.sector_name,
            "energy_category": t.energy_category,
            "carried": t.carried,
        }
    )


LOOKUP_BY = "2 identified by web search, COP30 look-up"
LOOKUP_TIER = "open: look-up points to a fossil link, to confirm"
LOOKUP_NONE = "proposed neither: look-up found no fossil activity"


CONFIRMED = (
    EY.OUT / "eu-cop30-confirmed.json"
)  # researcher-approved look-up tiers (rule 7), keyed by look-up key
CONFIRMED_TIER = {"tier_1": R.F1, "tier_2": R.F2, "tier_3": R.F3}


def lookup_fields(rec: dict, confirmed: dict | None = None) -> dict:
    """What one COP30 look-up record adds (decisions.md, look-up of the EU COP30 unknowns). Only records whose
    quote was found on the page count. A tier is applied only when a researcher has confirmed it (rule 7):
    `confirmed` is that record's entry in CONFIRMED; otherwise the tier stays open."""
    if not rec or rec.get("check") != "quote on page" or rec.get("kind") in (None, "", "unknown"):
        return {}
    out = {"kind": rec["kind"], "identified_by": LOOKUP_BY}
    if rec["kind"] == R.BIZ_KIND:
        f = str(rec.get("fossil") or "unknown")
        out["sector_name"] = None
        if confirmed and confirmed.get("tier") in CONFIRMED_TIER:
            out["energy_category"] = CONFIRMED_TIER[confirmed["tier"]]
        else:
            out["energy_category"] = (
                LOOKUP_TIER
                if f.startswith("tier")
                else LOOKUP_NONE
                if f == "none_found"
                else R.REN_L
                if rec.get("renewable") == "yes"
                else None
            )
    return out


def load_confirmed(path=CONFIRMED) -> dict:
    return json.loads(path.read_text()) if path.exists() else {}


LOOKUP_BY_NAME = LOOKUP_BY + ", same name in another delegation"


def name_index(records: dict, names: dict, confirmed: dict | None = None) -> dict:
    """Look-up keys by normalised organisation name, for a row whose own delegation and name were never
    searched (decisions.md, 2026-12-22, COP30 results by name). `names` maps a look-up key to the name that
    was searched. A name counts only when every saved record for it adds the same fields, so one name with
    different results in two delegations is left open rather than guessed."""
    confirmed = confirmed or {}
    by: dict[str, list[str]] = {}
    for k, name in names.items():
        if k in records and isinstance(name, str):
            by.setdefault(N.norm(name), []).append(k)
    out = {}
    for n, ks in by.items():
        adds = [lookup_fields(records[k], confirmed.get(k)) for k in ks]
        if adds[0] and all(a == adds[0] for a in adds):
            out[n] = ks[0]
    return out


def searched_names() -> dict:
    """Look-up key -> the organisation name searched, from the COP30 and COP28-29 queues and the COP31
    one-pass records (whose `organisation` is the name searched; decisions.md, 2026-12-23)."""
    from ti.studies.unfccc_delegates.lookups import one_pass as OP
    from ti.studies.unfccc_delegates.report import eu_cop30_lookup as LK
    from ti.studies.unfccc_delegates.report import eu_earlier_lookup as EL

    out = {
        k: r["organisation"]
        for k, r in OP.load(OP.RECORDS).items()
        if isinstance(r.get("organisation"), str)
    }
    for path in (LK.QUEUE, EL.QUEUE):
        if path.exists():
            out.update({r["key"]: r["organisation"] for r in json.loads(path.read_text())})
    return out


def apply_lookup(
    t: pd.DataFrame,
    records: dict | None = None,
    confirmed: dict | None = None,
    names: dict | None = None,
) -> pd.DataFrame:
    """Fold saved look-up records into rows that carried nothing from COP31: first by delegation and name,
    else by name alone when that name has one consistent result (name_index). Sector words from the look-up
    are free text, not a codebook sector, so the sector stays 'not established' in the charts."""
    from ti.studies.unfccc_delegates.lookups import one_pass as OP
    from ti.studies.unfccc_delegates.report import eu_cop30_lookup as LK
    from ti.studies.unfccc_delegates.report import eu_earlier_lookup as EL

    held = OP.holds(OP.RECORDS)  # the study's one hold file covers the earlier-year folders too
    records = (
        {
            **OP.reviewed(OP.RECORDS, held),
            **OP.reviewed(EL.RECORDS, held),
            **OP.reviewed(LK.RECORDS, held),
        }
        if records is None
        else records
    )
    confirmed = load_confirmed() if confirmed is None else confirmed
    by_name = name_index(records, searched_names() if names is None else names, confirmed)
    t = t.copy()
    for i, (org, p, car) in enumerate(
        zip(t["Home organization"], t.party, t.carried, strict=False)
    ):
        if car or not isinstance(org, str):
            continue
        k = OP.key(p, org)
        add = lookup_fields(records.get(k), confirmed.get(k))
        if not add and k not in records and (alt := by_name.get(N.norm(org))):
            add = {
                **lookup_fields(records[alt], confirmed.get(alt)),
                "identified_by": LOOKUP_BY_NAME,
            }
        for f, v in add.items():
            t.at[t.index[i], f] = v
    return t


def one_row(raw: str, p: str, m: EY.Matcher, fields: dict, ck, cop: str = "COP30") -> dict:
    out = {
        "kind": None,
        "identified_by": f"not searched at {cop}",
        "sector_code": None,
        "sector_name": None,
        "energy_category": None,
        "carried": "",
    }
    reason = no_org_reason(clean_text(raw or None), raw or None, ck)
    if reason:
        return {**out, "identified_by": f"no usable organisation: {reason}"}
    rids, how = m.find(raw, p)
    lab = m.labels(rids) if rids else None
    if lab:
        f = fields[lab["org_id"]]
        out.update(
            carried=how,
            sector_code=f["sector_code"],
            sector_name=f["sector_name"],
            energy_category=f["energy_category"],
            identified_by=f"carried from COP31 by name ({how}); COP31: {f['how']}",
        )
        if f["kind"] != "unknown":
            out["kind"] = f["kind"]
            return out
    k, _ = N.kind(raw, p)
    if k:
        out.update(
            kind=k,
            identified_by=(
                "1 identified by rule (name rule, COP30)"
                if not out["carried"]
                else out["identified_by"] + "; kind by rule (name rule, COP30)"
            ),
        )
    return out


# --- EU over time ----------------------------------------------------------------------------------------

BIZ_OTHER = "business, not shown to be fossil-linked"
KIND_CATS = O.LABELS + [BIZ_OTHER] + [k for k in R.K6 if k != "business"]
KIND_COLOUR = {
    **{l: O.COLOUR[l] for l in O.LABELS},
    BIZ_OTHER: R.BIZ,
    **{k: c for k, c in zip(R.K6, R.KCOL, strict=False) if k != "business"},
}
KIND_SHORT = {
    **{l: O.SHORT[l] for l in O.LABELS},
    BIZ_OTHER: "Business, not shown to be fossil-linked",
    **{k: R.KSHORT[k] for k in R.K6 if k != "business"},
}
K6_OF = {
    "public_sector": R.K6[0],
    "civil_society_and_other_non_state": R.K6[1],
    "other": R.K6[2],
    "media": R.K6[2],
    R.BIZ_KIND: "business",
}


def kind_category(raw, p: str, fossil: str, m: EY.Matcher, ck, cache: dict) -> str:
    """One delegate's category for the kind flow chart: the fossil label if there is one; else the kind of body
    carried from COP31 by name, else the name rule's kind (as for the COP30 table, one_row); else kind unknown,
    split into named and no usable organisation."""
    if fossil in O.LABELS:
        return fossil
    c = (EY._s(raw), p)
    if c not in cache:
        if no_org_reason(clean_text(raw or None), raw or None, ck):
            cache[c] = R.U_NOORG
        else:
            rids, _ = m.find(raw, p)
            lab = m.labels(rids) if rids else None
            k = (
                lab["kind"]
                if lab and lab["kind"] not in (None, "", "unknown")
                else (N.kind(raw, p)[0] or "")
            )
            cache[c] = K6_OF.get(k, R.U_NAMED)
    k = cache[c]
    return BIZ_OTHER if k == "business" else k


def with_kinds(a: pd.DataFrame, m: EY.Matcher) -> pd.DataFrame:
    ck = {
        normalise_org_name(x, strip_legal=False)
        for x in set(a.delegation.dropna()) | set(COUNTRY_ALIASES)
    }
    cache = {}
    return a.assign(
        label=[
            kind_category(h, p, l, m, ck, cache)
            for h, p, l in zip(a["Home organization"], a.delegation, a.label, strict=False)
        ]
    )


def attendance(a: pd.DataFrame, eu: set) -> pd.DataFrame:
    """Delegates per COP and badge, EU member states and all other delegations, with their fossil-linked
    delegates (our labels) and BoCC matches: is the dip at COP29-COP30 an EU pattern or everyone's?"""
    a = a.assign(
        group=[
            "EU" if d in eu else "other delegations" if b != "observer" else "observers"
            for d, b in zip(a.delegation, a.badge, strict=False)
        ]
    )
    g = a.groupby(["cop", "group", "badge"])
    return pd.DataFrame(
        {
            "delegates": g.size(),
            "delegations": g.delegation.nunique(),
            "fossil_linked": g.label.apply(lambda s: int(s.isin(O.LABELS).sum())),
            "bocc": g.bocc.apply(lambda s: int((s != "").sum())),
        }
    ).reset_index()


def kind_nodes(ak: pd.DataFrame):
    """Nodes and flows for EU-1 panel A, every delegate coloured by kind of body, fossil tiers inside business;
    writes their tables."""
    fl = O.flows(ak)
    t = ak.groupby(["cop", "badge", "label"]).size()
    t.unstack("label", fill_value=0).reindex(columns=KIND_CATS, fill_value=0).reset_index().to_csv(
        TAB / "eu_by_badge_kind.csv", index=False
    )
    fl.to_csv(TAB / "eu_flows_kind.csv", index=False)
    return {k: int(v) for k, v in t.items()}, fl


def doubling(a: pd.DataFrame) -> pd.DataFrame:
    """Fossil-linked EU delegates at COP30 and COP31, our labels and BoCC, split by whether the organisation
    (key) is on the EU list of the other COP."""
    rows = []
    keys = {c: set(a.org_key[(a.cop == c) & (a.org_key != "")]) for c in ("COP30", "COP31")}
    for src, hit in (("our labels", a.label.isin(O.LABELS)), ("BoCC list", a.bocc != "")):
        for c, other in (("COP30", "COP31"), ("COP31", "COP30")):
            x = a[(a.cop == c) & hit]
            both = x.org_key.isin(keys[other]) & (x.org_key != "")
            for status, s in ((BOTH, x[both]), (ONLY, x[~both])):
                rows.append(
                    {
                        "source": src,
                        "cop": c,
                        "status": status,
                        "delegates": len(s),
                        "organisations": s.org_key.nunique(),
                        "delegates_on_list": int((a.cop == c).sum()),
                    }
                )
    return pd.DataFrame(rows)


def chart_flow(a: pd.DataFrame, fl: pd.DataFrame, ak: pd.DataFrame):
    t = O.by_badge(a)
    nodes = {(r.cop, r.badge, l): r[l] for _, r in t.iterrows() for l in O.LABELS + [O.GREY_L]}
    knodes, kfl = kind_nodes(ak)
    fig = R.fig_(
        12.6,
        9.85,
        "The EU: who came back, all delegates and fossil-linked delegates, COP28 to COP31",
        "The 27 member states and the European Union, Party and Party overflow badges. Colour: the COP31 "
        "report's fossil label for the delegate's organisation and,\nin panel A, the kind of body of the others. "
        "Ribbons join the same name in two consecutive EU lists, coloured by the later category.",
        [(KIND_SHORT[l], KIND_COLOUR[l]) for l in KIND_CATS],
    )
    tot = max(sum(v for (c, _, _), v in nodes.items() if c == cop) for cop in O.YEARS)
    ax1 = R.axes(fig, 0.4, 12.2, 0.35, 0, "A. All EU delegates", height=4.0)
    O.alluvial(
        ax1, knodes, kfl, False, gap=tot * 0.04, badges=PB, cats=KIND_CATS, colours=KIND_COLOUR
    )
    ax1.set_ylim(tot * 1.08, 0)
    fos = max(
        sum(v for (c, _, l), v in nodes.items() if c == cop and l in O.LABELS) for cop in O.YEARS
    )
    ax2 = R.axes(
        fig,
        0.4,
        12.2,
        5.15,
        0.9,
        f"B. Fossil-linked EU delegates only (enlarged about {round(tot / fos / 10) * 10}-fold)",
    )
    O.alluvial(ax2, nodes, fl, True, gap=fos * 0.15, badges=PB)
    ax2.set_ylim(fos * 1.3, 0)
    R.note(
        fig,
        O.SRC
        + "Rule D6. A ribbon is a name in both lists, not a verified person. Our labels reach only "
        "organisations that came to COP31,\nso COP28-COP30 are undercounted by the method: read the rise into "
        "COP31 with chart EU-3. Kinds: carried from the COP31 report, else the name rule. No web search. Provisional.",
    )
    fig.savefig(
        CH / "chart_eu1_flow_over_time.png", dpi=170, bbox_inches="tight", facecolor="white"
    )
    plt.close(fig)


def chart_members(dl: pd.DataFrame, tot: pd.DataFrame):
    d = dl.groupby(["delegation", "cop"])[["fossil_linked", "bocc"]].sum()
    keep = d.groupby("delegation")[["fossil_linked", "bocc"]].sum().sum(axis=1)
    order = keep[keep > 0].sort_values(ascending=False).index.tolist()
    order = ["EU total"] + order
    tab = {}
    for (k, c), r in d.iterrows():
        tab[(k, c, "ours")], tab[(k, c, "bocc")] = r.fossil_linked, r.bocc
    for c, r in tot.groupby("cop")[["fossil_linked", "bocc"]].sum().iterrows():
        tab[("EU total", c, "ours")], tab[("EU total", c, "bocc")] = r.fossil_linked, r.bocc
    h = 0.3 * len(order)
    fig = R.fig_(
        12.6,
        h + 2.3,
        "Fossil-linked delegates of the EU member states, COP28 to COP31",
        "Party and Party overflow badges, delegates. Left: our labels (the COP31 report's fossil labels, "
        "carried by name). Right: the Banking on Climate Chaos\n(BoCC) expansion list, which does not depend "
        "on who came to COP31. One dot per COP; delegations with none at any COP are left out.",
        [(c, colr) for c, colr in zip(O.YEARS, O.COPC, strict=False)],
    )
    xmax = max(tab.values()) * 1.08
    for side, (l, r), title in (
        ("ours", (2.3, 7.1), "Our labels"),
        ("bocc", (7.7, 12.4), "BoCC list"),
    ):
        ax = R.axes(fig, l, r, 0.3, 0.75, title, height=h)
        O.dots(
            ax,
            {(k, c): tab.get((k, c, side), 0) for k in order for c in O.YEARS},
            side,
            order,
            bold=(0,),
        )
        ax.set_xlim(-xmax * 0.02, xmax)
        ax.xaxis.set_major_formatter(lambda v, _: R.num(v))
        if side == "bocc":
            ax.set_yticklabels([])
    R.note(
        fig,
        O.SRC
        + "The European Union is a delegation of its own. Same scale on both sides. Our labels reach "
        "only organisations that came to COP31:\nCOP28-COP30 are undercounted by the method. No web search. "
        "Provisional.",
    )
    fig.savefig(
        CH / "chart_eu2_member_states_over_time.png",
        dpi=170,
        bbox_inches="tight",
        facecolor="white",
    )
    plt.close(fig)


def chart_doubling(db: pd.DataFrame):
    fig = R.fig_(
        12.6,
        3.9,
        "Did fossil-linked EU delegates double from COP30 to COP31? Two measures",
        "Fossil-linked EU delegates (Party and overflow), split by whether their organisation is also on "
        "the EU list of the other COP. Our labels cannot\nsee an organisation that came to COP30 but not to "
        "COP31; the BoCC list can. A rise is read only where both measures rise.",
        [(BOTH, R.T2), (ONLY, "#f4b183")],
    )
    ax = R.axes(fig, 2.4, 11.4, 0.1, 0.75)
    rows = [
        ("our labels", "COP30"),
        ("our labels", "COP31"),
        ("BoCC list", "COP30"),
        ("BoCC list", "COP31"),
    ]
    mx = db.groupby(["source", "cop"]).delegates.sum().max()
    for y, (src, c) in enumerate(rows):
        x = 0
        for status, colr in ((BOTH, R.T2), (ONLY, "#f4b183")):
            r = db[(db.source == src) & (db.cop == c) & (db.status == status)].iloc[0]
            R.seg(ax, y, x, r.delegates, colr, R.num(r.delegates), minw=mx * 0.04, size=8)
            x += r.delegates
        n = db[(db.source == src) & (db.cop == c)].iloc[0].delegates_on_list
        ax.text(
            x + mx * 0.01,
            y,
            f"{R.num(x)}  ({1000 * x / n:.1f} per 1,000)",
            va="center",
            fontsize=8.2,
            color=R.INK,
        )
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([f"{s}, {c}" for s, c in rows], fontsize=8.5)
    ax.set_ylim(len(rows) - 0.4, -0.6)
    ax.set_xlim(0, mx * 1.35)
    ax.xaxis.set_major_formatter(lambda v, _: R.num(v))
    n = db.groupby("cop").delegates_on_list.first()
    R.note(
        fig,
        O.SRC
        + "Organisation: the study's organisation key of the name as listed. EU delegates on the "
        f"list: COP30 {R.num(n['COP30'])}, COP31 {R.num(n['COP31'])} (rule D6). No web search. Provisional.",
    )
    fig.savefig(
        CH / "chart_eu3_cop30_vs_cop31.png", dpi=170, bbox_inches="tight", facecolor="white"
    )
    plt.close(fig)


# --- unknown at EU COP30 --------------------------------------------------------------------------------


def unknowns(
    t30: pd.DataFrame, eu: list[str], d31: pd.DataFrame
) -> tuple[pd.DataFrame, list[dict]]:
    from ti.studies.unfccc_delegates.lookups import one_pass as OP

    x = t30[t30.state.isin(eu)].copy()
    x["k"] = [CF.org_key(o, s) for o, s in zip(x.organization, x.state, strict=False)]
    k31 = {
        CF.org_key(o, s)
        for o, s in zip(d31.organization, d31.delegation, strict=False)
        if isinstance(o, str)
    }
    usable = ~x.identified_by.str.startswith("no usable organisation")
    kind_unknown = usable & x.kind.isna()
    biz_open = x.energy_category.eq(NOT_SEARCHED)
    rows = []
    for what, msk in (
        ("EU delegates", pd.Series(True, index=x.index)),
        ("no usable organisation", ~usable),
        ("organisation named, kind unknown", kind_unknown),
        ("business, fossil question not searched", biz_open),
        ("business, result carried from COP31", (x.kind == R.BIZ_KIND) & ~biz_open),
    ):
        s = x[msk]
        rows.append(
            {
                "count": what,
                "delegates": len(s),
                "organisations": s.k[s.k != ""].nunique(),
                "delegates_org_also_at_cop31": int(s.k.isin(k31).sum()),
                "delegates_org_not_at_cop31": int((~s.k.isin(k31)).sum()),
            }
        )
    held = OP.held_keys()
    q, seen = [], set()
    cand = (
        x[kind_unknown | biz_open]
        .groupby(["state", "organization"])
        .agg(
            delegates=("k", "size"),
            why=(
                "kind",
                lambda s: "business, fossil not searched" if s.notna().any() else "kind unknown",
            ),
            at_cop31=("k", lambda s: bool(s.isin(k31).any())),
        )
    )
    for (st, org), r in cand.sort_values("delegates", ascending=False).iterrows():
        key = OP.key(st, org)
        if key in held or key in seen:
            continue
        seen.add(key)
        q.append(
            {
                "key": key,
                "delegation": st,
                "organisation": org,
                "why": f"EU COP30: {r.why}",
                "delegates": int(r.delegates),
                "at_cop31": r.at_cop31,
            }
        )
    return pd.DataFrame(rows), q


def main(argv: list[str]) -> None:
    for p in (TAB, CH):
        p.mkdir(parents=True, exist_ok=True)
    eu = eu_members()
    d31 = R.load()
    ref, parties = O.tier_reference(d31)
    m = EY.Matcher(ref, parties)
    bocc = EY.bocc_index(pd.read_csv(EY.BOCC, dtype=str))
    a = pd.concat([O.load_cop(c, m, bocc, keep_home=True) for c in O.YEARS], ignore_index=True)
    attendance(a, eu).to_csv(TAB / "attendance_by_year.csv", index=False)
    a = a[a.badge.isin(PB) & a.delegation.isin(eu)].reset_index(drop=True)
    print("EU delegations found:", a.delegation.nunique(), "of", len(eu))
    t = O.by_badge(a)
    fl = O.flows(a)
    dl, _ = O.by_group(a)
    db = doubling(a)
    t.to_csv(TAB / "eu_by_badge.csv", index=False)
    fl.to_csv(TAB / "eu_flows.csv", index=False)
    dl.to_csv(TAB / "eu_by_delegation.csv", index=False)
    db.to_csv(TAB / "eu_cop30_vs_cop31.csv", index=False)
    print(
        t[
            ["cop", "badge", "delegates", "fossil_linked", "per_1000", "bocc", "bocc_per_1000"]
        ].to_string(index=False)
    )
    print(db.to_string(index=False))
    chart_flow(a, fl, with_kinds(a, m))
    chart_members(dl, t)
    chart_doubling(db)

    t30 = cop30_table(d31)
    eu_t30 = t30[t30.state.isin(eu)]
    print("COP30 EU rows:", len(eu_t30), "carried:", int((eu_t30.carried != "").sum()))
    un, q = unknowns(t30, eu, d31)
    un.to_csv(TAB / "eu_cop30_unknowns.csv", index=False)
    QUEUE.write_text(json.dumps(q, ensure_ascii=False, indent=0))
    print(un.to_string(index=False))
    print(
        "EU COP30 search list:",
        len(q),
        "organisations;",
        sum(e["at_cop31"] for e in q),
        "also at COP31",
    )
    d30 = R.load(t30.drop(columns=["carried"]))
    src, G.R.SRC = (
        G.R.SRC,
        (
            "Source: UNFCCC on-site list of participants, COP30, Party and Party overflow sheets; kinds, "
            "sectors and fossil labels carried from COP31 by organisation name. "
        ),
    )
    out = G.run(
        group="EU",
        name="eu-cop30",
        d=d30,
        title="EU at COP30",
        source="COP30 on-site list (eu_over_time.cop30_table: carried from COP31 by name, else name rule)",
    )
    for cop in ("COP28", "COP29"):
        G.R.SRC = (
            f"Source: UNFCCC on-site list of participants, {cop}, Party and Party overflow sheets; kinds, "
            "sectors and fossil labels carried from COP31 and the COP30 look-up by organisation name. "
        )
        G.run(
            group="EU",
            name=f"eu-{cop.lower()}",
            d=R.load(cop_table(d31, cop).drop(columns=["carried"])),
            title=f"EU at {cop}",
            source=f"{cop} on-site list (eu_over_time.cop_table: carried from COP31 and the "
            "COP30 look-up by name, else name rule)",
        )
    G.R.SRC = src
    print((out / "numbers.md").read_text())


if __name__ == "__main__":
    main(sys.argv[1:])
