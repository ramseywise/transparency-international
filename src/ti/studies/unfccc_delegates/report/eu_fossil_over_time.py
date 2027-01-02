"""Fossil-potential organisations on EU delegations, COP28 to COP31: who returns, with whom, from which state.

PROVISIONAL and exploratory (decisions.md, 2027-01-02): a working file for the study team, not a report table.
Writes `data/output/groups/eu/over-time/fossil/`: the workbook `cop-eu-fossil.xlsx` (one tab per COP, one over
time, member states, the check against TI's published list, what was left out), the tables behind it and two charts.

Rows are the Party and Party overflow badges of the 28 EU delegations (`over_time.load_cop`). Labels: COP28-30
from `eu_over_time.cop_table` (carried from COP31 by name, or the EU look-ups); COP31 from the snapshot of the
Drive review sheet in `data/processed/review-eu/`. Spellings are grouped into one organisation by ALIAS.

Status of an organisation, in this order:
1. a decision recorded in `data/processed/review-eu/eu-fossil-confirmed.json` (Ramsey, chat, 2027-01-02): a tier
   confirmed on a source whose quote code found on the page, "left out" with the reason, or "open";
2. our own confirmed label (the COP31 label when it is at COP31, else the strongest earlier label);
3. a reference list (Ramsey, 2027-01-02: a tier on a reference list counts as confirmed): TI's published
   three-tier list, the Banking on Climate Chaos company list, its bank table. Not the codebook's rule for banks
   outside the twelve (0.26: "for review"), so `codebook_status` keeps the label without the reference lists;
4. "ready to confirm": our look-up gave tier 1 or 2 and its quote was found on the page. Still a researcher's call;
5. open.
A financial body gets a tier only if it is on the bank table (Ramsey, 2027-01-02); the others are not on the list
and are written, with everything else left out by a decision, to the tab "Left out".
No person's name is written: people are compared across years by the hash `load_cop` makes.

Run: uv run python -I -m ti.studies.unfccc_delegates.report.eu_fossil_over_time
"""

from __future__ import annotations

import json
import re
import sys
import unicodedata
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from openpyxl.styles import Alignment, Font, PatternFill  # noqa: E402
from openpyxl.utils import get_column_letter  # noqa: E402

from ti import layout  # noqa: E402
from ti.studies.unfccc_delegates.report import earlier_years as EY  # noqa: E402
from ti.studies.unfccc_delegates.report import eu_over_time as E  # noqa: E402
from ti.studies.unfccc_delegates.report import over_time as O  # noqa: E402
from ti.studies.unfccc_delegates.report import report_final as R  # noqa: E402

OUT = E.OUT / "fossil"
COP31_LABELS = layout.DATA / "review-eu" / "eu-cop31-labels-2027-01-02.csv"
ORGS = layout.DATA / "organisations.csv"
RECORDS = [EY.OUT / "eu-cop28-29-records", EY.OUT / "eu-cop30-records"]
LIT_TABLES = layout.STUDY / "data/literature/unfccc-literature/processed/tables"
BANK_TABLE = LIT_TABLES / "bankingonclimatechaos-sector-tables-2026.csv"
BANK_TWELVE = LIT_TABLES / "bankingonclimatechaos-top12-2026.csv"
DECIDED = layout.DATA / "review-eu" / "eu-fossil-confirmed.json"
COPS = ["COP28", "COP29", "COP30", "COP31"]

TRANSLIT = str.maketrans(
    {"ø": "o", "Ø": "O", "æ": "ae", "Æ": "AE", "ß": "ss", "ł": "l", "Ł": "L", "đ": "d"}
)


def norm(s: str) -> str:
    s = (
        unicodedata.normalize("NFKD", str(s).translate(TRANSLIT))
        .encode("ascii", "ignore")
        .decode()
        .lower()
    )
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", s)).strip()


# Spellings of one organisation (on the normalised name). The assistant's reading; listed in names_as_listed.
ALIAS = [
    (r"^a p moll?er capital", "A.P. Moller Capital"),
    (r"^a2a\b", "A2A"),
    (r"^acea (spa|s p a)$|^acea$", "ACEA"),
    (r"^ardian", "Ardian"),
    (r"^bnpp? (paribas )?asset management|^bnp paribas am$", "BNP Paribas Asset Management"),
    (r"^bnp paribas$", "BNP Paribas"),
    (r"^bulgarian energy holding", "Bulgarian Energy Holding"),
    (r"^bulgartransgaz", "Bulgartransgaz"),
    (r"^copelouzos", "Copelouzos Group"),
    (r"^credit agricole|^amundi", "Crédit Agricole (incl. Amundi)"),
    (r"^desfa", "DESFA"),
    (r"^depa\b", "DEPA"),
    (r"^e on\b", "E.ON"),
    (r"^edf\b|^electricite de france", "EDF"),
    (r"^edp\b|^energias de portugal", "EDP"),
    (r"^egis\b", "Egis"),
    (r"^elia\b", "Elia Group"),
    (r"^electrica\b|^s e electrica", "Electrica"),
    (r"^enel\b", "Enel"),
    (r"^engie|^tractebel", "ENGIE"),
    (r"^eni( spa| s p a)?$|^enilive", "Eni group (incl. Enilive)"),
    (r"^edison\b", "Edison"),
    (r"^fidelidade", "Fidelidade"),
    (r"^fluxys", "Fluxys"),
    (r"^fortum", "Fortum"),
    (r"^france gaz", "France Gaz"),
    (r"^glavbolgarstroy", "Glavbolgarstroy"),
    (r"^grundfos", "Grundfos"),
    (r"^ilx\b", "ILX"),
    (r"^ing( goup| groep| bank| group)?( n v| nv)?$", "ING"),
    (r"^italgas", "Italgas"),
    (r"^jp ?morgan", "JPMorgan Chase"),
    (r"^mol( group| azerbaijan)", "MOL Group"),
    (r"^mvm\b", "MVM Group"),
    (r"^neste\b", "Neste"),
    (r"^pfa\b", "PFA"),
    (r"^pka\b", "PKA"),
    (r"^ppc\b", "PPC"),
    (r"^ren$|^ren redes|^redes energeticas", "REN"),
    (r"^saint gobain", "Saint-Gobain"),
    (r"^siemens energy", "Siemens Energy"),
    (r"^siemens\b", "Siemens (other units)"),
    (r"^snam\b", "Snam"),
    (r"^st1\b", "St1 Nordic"),
    (r"^stockholm exergi", "Stockholm Exergi"),
    (r"^tokyo gas", "Tokyo Gas"),
    (r"^total ?energies", "TotalEnergies"),
    (r"^unicredit", "UniCredit"),
    (r"^utilitas", "Utilitas"),
    (r"^veolia", "Veolia"),
    (r"^rabobank", "Rabobank"),
    (r"^danske bank", "Danske Bank"),
    (r"^axa\b", "AXA"),
    (r"^indorama", "Indorama Ventures"),
    (r"^(haldor )?topsoe", "Topsoe"),
    (r"^globoplast", "Globoplast"),
    (
        r"^apip\b|^associacao portuguesa da industria de plasticos",
        "APIP (Portuguese plastics industry association)",
    ),
    (r"^blackrock", "BlackRock"),
    (r"^(group )?maire\b", "MAIRE"),
    (r"^gasgrid", "Gasgrid Finland"),
    (r"^statkraft", "Statkraft"),
    (r"^octopus energy", "Octopus Energy"),
    (r"^iren\b", "Iren"),
    (r"^gestore dei servizi energetici|^gse\b", "GSE"),
    (r"^esb$|^electricity supply board", "ESB"),
    (r"^ebn$|^energie beheer", "EBN"),
    (r"^trans anatolian|^tanap", "TANAP"),
    (r"^vinci$", "Vinci"),
    (r"^galp", "Galp"),
    (r"^copenhagen infrastructure", "Copenhagen Infrastructure Partners"),
    (r"^hsbc\b", "HSBC"),
    (r"^intesa sanpaolo", "Intesa Sanpaolo"),
]
ALIAS = [(re.compile(p), e) for p, e in ALIAS]

# TI's published list: "Fossil fuel-linked entities across three tiers",
# https://images.transparencycdn.org/images/Fossil-Fuel-Linked-entities.pdf (library record
# transparencycdn-fossil-fuel-linked-entities). Entity: (TI's tier, delegates, delegation as TI gives it).
TI_SOURCE = "TI's published three-tier list (COP30)"
TI = {
    "ENGIE": ("tier 1", 6, "France (5), Belgium (1)"),
    "Edison": ("tier 1", 1, "Italy (1)"),
    "Fluxys": ("tier 1", 1, "Belgium (1)"),
    "Indorama Ventures": ("tier 1", 1, "Greece (1)"),
    "REN": ("tier 1", 1, "Portugal (1)"),
    "St1 Nordic": ("tier 1", 2, "Finland (2)"),
    "TotalEnergies": ("tier 1", 5, "France (5)"),
    "APIP (Portuguese plastics industry association)": ("tier 2", 4, "Portugal (4)"),
    "E.ON": ("tier 2", 4, "Sweden (4)"),
    "EDP": ("tier 2", 6, "Portugal (6)"),
    "Enel": ("tier 2", 5, "Italy (5)"),
    "Globoplast": ("tier 2", 1, "Portugal (1)"),
    "Siemens Energy": ("tier 2", 4, "Sweden (4)"),
    "Topsoe": ("tier 2", 2, "Denmark (2)"),
    "AXA": ("tier 3", 4, "France (4)"),
    "BNP Paribas": ("tier 3", 5, "France (5)"),
    "Crédit Agricole (incl. Amundi)": ("tier 3", 6, "France (6)"),
    "Danske Bank": ("tier 3", 1, "Denmark (1)"),
    "ING": ("tier 3", 1, "Netherlands (1)"),
    "JPMorgan Chase": ("tier 3", 1, "France (1)"),
    "Rabobank": ("tier 3", 2, "Netherlands (2)"),
}
# A list name that more than one company carries: the reference is not applied until someone says which it is.
HOLD = {
    "eqt": "the name on the company list is shared with another company; which one this is, is not established"
}

T1, T2, T3 = "tier 1", "tier 2", "tier 3"
READY = "ready to confirm: our look-up gives a tier, quote found on the page"
OPEN_L = "open: look-up points to a fossil link"
OPEN_C = "open: label to confirm"
LIST_ONLY = "name on a reference list, company not established"
ORDER = [T1, T2, T3, READY, OPEN_L, OPEN_C, LIST_ONLY]
# label on file -> (band, rank: lower is stronger)
BAND = {
    "fossil link, tier 1": T1,
    "fossil link, tier 2": T2,
    "open: on the bank table, tier 3 for review": "tier 3 for review (bank table)",
    "fossil link, draft tier 3": "draft tier 3",
    "open: look-up points to a fossil link, to confirm": OPEN_L,
    "open: label to confirm": OPEN_C,
}
BAND_ORDER = [
    T1,
    T2,
    "tier 3 (bank table, among the twelve)",
    "tier 3 for review (bank table)",
    "draft tier 3",
    OPEN_L,
    OPEN_C,
]
NOT_POTENTIAL = {"open: still unknown", "open: sector not established"}
OUR = "our label"
CONFIRMED = "confirmed by Ramsey, 2 Jan 2027, on the source in lookup_url"
LEFT_FIN = "financial body not on the bank table: no tier"
REF_TI, REF_CO, REF_BANK = (
    "reference: " + TI_SOURCE,
    "reference: Banking on Climate Chaos 2026, company list (name match)",
    "reference: Banking on Climate Chaos 2026, bank table",
)
G4 = {T1: T1, T2: T2, T3: T3}
GREY = "open"
G4L = [T1, T2, T3, GREY]
COL = dict(zip(G4L, [R.T1, R.T2, R.T3, "#9a9a9a"], strict=True))


def entity_of(n: str) -> str | None:
    for p, e in ALIAS:
        if p.search(n):
            return e
    return None


def bank_names(table=BANK_TABLE, twelve=BANK_TWELVE) -> tuple[set, set]:
    """Normalised names of the banks on the sector tables, and of the twelve largest."""
    return (
        {norm(b) for b in pd.read_csv(table, dtype=str).bank.dropna()},
        {norm(b) for b in pd.read_csv(twelve, dtype=str).bank.dropna()},
    )


def bank_hit(names: set[str], banks: set[str]) -> str:
    """The bank whose whole name opens one of the organisation's names (a unit or branch counts)."""
    for n in sorted(names):
        for b in sorted(banks, key=len, reverse=True):
            if n == b or n.startswith(b + " "):
                return b
    return ""


def lookup_index(folders=RECORDS, orgs=ORGS) -> dict[str, dict]:
    """Normalised organisation name -> the look-up's tier with its page and quote, only where the quote was found
    on the page (earlier-year records), or the evidence on file for the COP31 organisation."""
    out = {}
    for folder in folders:
        for p in sorted(folder.glob("*.json")) if folder.exists() else []:
            r = json.loads(p.read_text())
            f = str(r.get("fossil") or "")
            if f.startswith("tier") and r.get("check") == "quote on page":
                out.setdefault(
                    norm(r.get("organisation") or ""),
                    {
                        "tier": f.replace("_", " "),
                        "url": r.get("url") or "",
                        "quote": r.get("quote") or "",
                        "from": folder.name,
                    },
                )
    if orgs.exists():
        o = pd.read_csv(orgs, dtype=str).fillna("")
        o = o[(o.evidence_tier != "") & (o.fossil_quote != "")]
        for _, r in o.iterrows():
            tier = "tier 1" if r.evidence_tier.startswith("tier_1") else "tier 2"
            rec = {
                "tier": tier,
                "url": r.fossil_url,
                "quote": r.fossil_quote,
                "from": "organisations.csv",
            }
            for n in {r.organisation, *r.spellings.split("|")}:
                out.setdefault(norm(n), rec)
            out.setdefault("org_id:" + r.org_id, rec)
    return out


def load_rows() -> pd.DataFrame:
    """EU Party and overflow rows of the four lists with the label on file for each row."""
    eu = E.eu_members()
    d31 = R.load()
    ref, parties = O.tier_reference(d31)
    m = EY.Matcher(ref, parties)
    bocc = EY.bocc_index(pd.read_csv(EY.BOCC, dtype=str))
    a = pd.concat([O.load_cop(c, m, bocc, keep_home=True) for c in COPS], ignore_index=True)
    a = a[a.badge.isin(E.PB) & a.delegation.isin(eu)].reset_index(drop=True)
    a["org"] = a["Home organization"].fillna("").str.strip()
    lab = {}
    for cop in COPS[:3]:
        t = E.cop_table(d31, cop)
        t = t[t.state.isin(eu)].assign(org=lambda x: x.organization.fillna("").str.strip())
        g = t.groupby(["state", "org"], dropna=False).agg(
            v=("energy_category", "first"), k=("kind", "first"), how=("identified_by", "first")
        )
        for (s, o), r in g.iterrows():
            lab[(cop, s, o)] = (r.v, r.k, r.how, "")
    x = pd.read_csv(COP31_LABELS, dtype=str).fillna("")
    for r in x.itertuples():
        lab[("COP31", r.delegation, r.organisation_as_listed.strip())] = (
            r.fossil_label,
            r.kind,
            "COP31 review sheet",
            r.org_id,
        )
    got = [
        lab.get((c, s, o), (None, None, None, ""))
        for c, s, o in zip(a.cop, a.delegation, a.org, strict=True)
    ]
    a["lab2"], a["kind"], a["how"], a["oid"] = zip(*got, strict=True)
    return a.drop(columns=["Home organization"])


def decisions(path=DECIDED) -> dict[str, dict]:
    """Decisions recorded per organisation (normalised name): a confirmed tier, "left out" with its reason, or
    "open" with what is missing. Each carries its source, who approved it and the date."""
    if not Path(path).exists():
        return {}
    return {norm(k): v for k, v in json.loads(Path(path).read_text()).items()}


def classify(
    a: pd.DataFrame, banks: set, twelve: set, look: dict, decided: dict | None = None
) -> tuple[pd.DataFrame, list[str]]:
    """Keep the rows of fossil-potential organisations and give each organisation one status.
    Needs columns cop, delegation, org, lab2, kind, bocc. Returns the rows and the organisations dropped because
    their COP31 label is not a fossil potential. A recorded decision comes first. Organisations a decision leaves
    out, and financial bodies not on the bank table, are listed in the frame's attrs["left_out"]."""
    decided = decided or {}
    a = a[(a.org != "") & ~a.org.map(norm).str.contains("foundation")].copy()
    a["n"] = a.org.map(norm)
    a["entity"] = a.n.map(entity_of)
    a["band"] = a.lab2.map(BAND)
    a.loc[(a.cop == "COP31") & (a.lab2 == "fossil link, draft tier 3"), "band"] = BAND_ORDER[2]
    # confirmed in the log on 2026-12-23 ("confirm ICGB and Galp as tier 1"); the label did not reach the year table
    a.loc[a.entity == "Galp", "band"] = T1
    a["bocc_ok"] = (a.bocc.fillna("") != "") & (a.kind.fillna("") != "public_sector")
    rowq = a.band.notna() | a.bocc_ok | a.entity.isin(TI)
    sel = a.entity.isna() & a.n.isin(set(a.n[a.entity.isna() & rowq]))
    a.loc[sel, "entity"] = a.n[sel]
    a = a[a.entity.notna()].copy()
    rows, dropped, left = [], [], []
    for e, g in a.groupby("entity"):
        g31 = g[g.cop == "COP31"]
        src = g31 if len(g31) else g
        bands = [b for b in BAND_ORDER if b in set(src.band.dropna())]
        own = bands[0] if bands else None
        names = set(g.n) | {norm(e)}
        bank = bank_hit(names, banks)
        co = sorted(set(g.bocc[g.bocc_ok]))
        rec = next(
            (
                look[k]
                for k in [
                    *("org_id:" + i for i in sorted(set(g.oid.fillna("")) - {""})),
                    *sorted(names),
                ]
                if k in look
            ),
            None,
        )
        held = next((HOLD[n] for n in names if n in HOLD), "")
        open31 = (
            len(g31) and not set(g31.lab2.dropna()) - {""} - NOT_POTENTIAL
        )  # at COP31 with no label against it
        if own is None and len(g31) and not open31 and e not in TI:
            dropped.append(e)
            continue
        dec = next((decided[n] for n in sorted(names) if n in decided), None)
        if dec and dec.get("url"):
            rec = {"tier": dec["decision"], "url": dec["url"], "quote": dec.get("quote", "")}
        who = {
            "entity": e,
            "delegates": len(g),
            "cops": " ".join(c for c in COPS if c in set(g.cop)),
            "rows31": sorted(set(zip(g31.delegation, g31.org, strict=True))),
        }
        if dec and dec["decision"] == "left out":
            left.append(
                {
                    **who,
                    "reason": dec["reason"],
                    "source": dec.get("url", ""),
                    "quote": dec.get("quote", ""),
                }
            )
            continue
        if dec and dec["decision"] in (T1, T2):
            status, basis = dec["decision"], dec.get("basis", CONFIRMED)
        elif dec and dec["decision"] == "open":
            status, basis = OPEN_L, dec["reason"]
        elif own in (T1, T2):
            status, basis = own, OUR
        elif own == BAND_ORDER[2] or (bank and bank in twelve):
            status, basis = T3, OUR if own == BAND_ORDER[2] else REF_BANK
        elif e in TI:
            status, basis = TI[e][0], REF_TI
        elif co and not held:
            status, basis = co[0], REF_CO
        elif bank:
            status, basis = T3, REF_BANK
        elif own == OPEN_L and rec and rec["tier"] in (T1, T2):
            status, basis = READY, f"look-up: {rec['tier']}"
        elif own == "draft tier 3" or (own == OPEN_L and rec and rec["tier"] == T3):
            left.append(
                {
                    **who,
                    "reason": LEFT_FIN,
                    "source": rec["url"] if rec else "",
                    "quote": rec["quote"] if rec else "",
                }
            )
            continue
        elif own in (OPEN_L, OPEN_C):
            status, basis = own, OUR
        elif co:
            status, basis = LIST_ONLY, held
        else:
            dropped.append(e)
            continue
        cb = own if own else ("name on a reference list only" if (co or e in TI) else "")
        rows.append(
            {
                "entity": e,
                "status": status,
                "status_basis": basis,
                "codebook_status": cb,
                "bank_table": bank,
                "lookup_tier": rec["tier"] if rec else "",
                "lookup_url": rec["url"] if rec else "",
                "lookup_quote": rec["quote"] if rec else "",
            }
        )
    disp = a.groupby("entity").org.agg(lambda s: s.value_counts().index[0])
    for x in left:
        x["entity"] = x["entity"] if x["entity"] != norm(x["entity"]) else disp[x["entity"]]
    a = a.merge(pd.DataFrame(rows), on="entity")
    a["entity"] = [e if e != norm(e) else disp[e] for e in a.entity]
    a.attrs["left_out"] = left
    return a, sorted(dropped)


def _people(g: pd.DataFrame) -> set:
    return set(g.name_hash.dropna())


def _where(x: pd.DataFrame) -> str:
    return " | ".join(f"{k} ({v})" for k, v in x.delegation.value_counts().sort_index().items())


def over_time(a: pd.DataFrame) -> pd.DataFrame:
    """One row per organisation: status, which COPs, how many, which delegations, same people or not."""
    rank = {s: i for i, s in enumerate(ORDER)}
    rows = []
    for e, g in a.groupby("entity"):
        att = [c for c in COPS if (g.cop == c).any()]
        r = {
            "organisation": e,
            "status": g.status.iloc[0],
            "status_from": g.status_basis.iloc[0],
            "label_without_reference_lists": g.codebook_status.iloc[0],
            "on_TI_list": TI[e][0] if e in TI else "",
            "bank_climate_chaos_company_list": "|".join(sorted(set(g.bocc.fillna("")) - {""})),
            "bank_climate_chaos_bank_table": g.bank_table.iloc[0],
            "cops_attended": len(att),
            "attended": " ".join(c[3:] if c in att else "–" for c in COPS),
            "pattern": (
                "every year"
                if len(att) == 4
                else "one year only"
                if len(att) == 1
                else "continuing (at COP31 and earlier)"
                if "COP31" in att
                else "earlier years only, not at COP31"
            ),
        }
        for c in COPS:
            x = g[g.cop == c]
            ov = x.badge == "Party overflow"
            r[c + " delegates"], r[c + " Party"], r[c + " overflow"] = (
                len(x),
                int((~ov).sum()),
                int(ov.sum()),
            )
        for c in COPS:
            r[c + " delegation"] = _where(g[g.cop == c])
        r["delegations_used"] = g.delegation.nunique()
        sets = {frozenset(g[g.cop == c].delegation) for c in att}
        r["same_delegation_each_year"] = (
            "" if len(att) < 2 else "yes" if len(sets) == 1 else "no, changes"
        )
        per = [_people(g[g.cop == c]) for c in att]
        allp = set().union(*per)
        rep = sum(1 for p in allp if sum(p in v for v in per) >= 2)
        r["different_people_in_total"], r["people_at_2_or_more_cops"] = len(allp), rep
        r["same_people"] = (
            ""
            if len(att) < 2
            else "different people each year"
            if rep == 0
            else "mostly the same people"
            if rep >= len(allp) / 2
            else "some of the same people"
        )
        r["lookup_tier"], r["lookup_url"], r["lookup_quote"] = (
            g.lookup_tier.iloc[0],
            g.lookup_url.iloc[0],
            g.lookup_quote.iloc[0],
        )
        r["labels_on_file"] = " | ".join(sorted(set(g.lab2.dropna()) - {""}))
        r["names_as_listed"] = " | ".join(sorted(set(g.org)))
        rows.append(r)
    sm = pd.DataFrame(rows)
    sm["_r"] = sm.status.map(rank)
    return sm.sort_values(
        ["_r", "cops_attended", "organisation"], ascending=[True, False, True]
    ).drop(columns="_r")


def cop_tabs(a: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """One table per COP: organisation by delegation."""
    rank = {s: i for i, s in enumerate(ORDER)}
    tabs = {}
    for i, c in enumerate(COPS):
        out = []
        for (e, d), g in a[a.cop == c].groupby(["entity", "delegation"]):
            ge = a[a.entity == e]
            prev = COPS[i - 1] if i else None
            was = bool(prev) and (ge.cop == prev).any()
            ov = g.badge == "Party overflow"
            out.append(
                {
                    "organisation": e,
                    "status": g.status.iloc[0],
                    "status_from": g.status_basis.iloc[0],
                    "delegation": d,
                    "delegates": len(g),
                    "Party": int((~ov).sum()),
                    "Party overflow": int(ov.sum()),
                    "with_fossil_label_this_year": int(g.band.notna().sum()),
                    "label_on_file_this_year": " | ".join(sorted(set(g.lab2.dropna()) - {""})),
                    "how_labelled": " | ".join(sorted(set(g.how.dropna())))[:300],
                    "also_at_cop": " ".join(k[3:] for k in COPS if k != c and (ge.cop == k).any()),
                    "at_previous_cop": "" if not prev else "yes" if was else "no",
                    "same_delegation_as_previous_cop": ""
                    if not was
                    else "yes"
                    if d in set(ge[ge.cop == prev].delegation)
                    else "no",
                    "people_seen_for_it_at_an_earlier_cop": len(
                        _people(g) & _people(ge[ge.cop.isin(COPS[:i])])
                    )
                    if i
                    else "",
                    "names_as_listed": " | ".join(sorted(set(g.org))),
                }
            )
        t = pd.DataFrame(out)
        if t.empty:  # a COP at which none of these organisations appears
            tabs[c] = t
            continue
        t["_r"] = t.status.map(rank)
        tabs[c] = t.sort_values(["_r", "organisation", "delegation"]).drop(columns="_r")
    return tabs


def member_states(a: pd.DataFrame, allr: pd.DataFrame) -> pd.DataFrame:
    """Delegation by COP: delegates of these organisations by tier, beside all the delegation's delegates."""
    a = a.assign(g4=a.status.map(G4).fillna(GREY))
    tot = allr.groupby(["delegation", "cop"]).size().rename("all delegates")
    ms = (
        a.groupby(["delegation", "cop", "g4"])
        .size()
        .unstack("g4", fill_value=0)
        .reindex(columns=G4L, fill_value=0)
    )
    ms["fossil-potential delegates"] = ms.sum(axis=1)
    ms["organisations"] = a.groupby(["delegation", "cop"]).entity.nunique()
    ms = tot.to_frame().join(ms).fillna(0).astype(int).reset_index()
    eu = ms.groupby("cop").sum(numeric_only=True).reset_index()
    eu.insert(0, "delegation", "All EU delegations")
    eu["organisations"] = eu.cop.map(a.groupby("cop").entity.nunique()).fillna(0).astype(int)
    ms = pd.concat([ms.sort_values(["delegation", "cop"]), eu], ignore_index=True)
    ms["per 1,000 delegates"] = (
        1000 * ms["fossil-potential delegates"] / ms["all delegates"]
    ).round(1)
    return ms


def ti_check(a: pd.DataFrame) -> pd.DataFrame:
    """TI's published list beside our COP30 on-site list."""
    out = []
    for e, (tier, n, where) in TI.items():
        ge = a[a.entity == e]
        g = ge[ge.cop == "COP30"]
        out.append(
            {
                "TI_tier": tier,
                "organisation": e,
                "TI_delegates": n,
                "TI_delegation": where,
                "our_COP30_delegates": len(g),
                "our_COP30_delegation": _where(g),
                "difference": len(g) - n,
                "our_status": ge.status.iloc[0] if len(ge) else "not found on the lists",
                "our_status_from": ge.status_basis.iloc[0] if len(ge) else "",
                "at_COP31": int((ge.cop == "COP31").sum()),
            }
        )
    return pd.DataFrame(out)


ABOUT = [
    "Fossil-potential organisations on the Party and Party overflow badges of the 28 EU delegations, COP28 to COP31. "
    "Built by report/eu_fossil_over_time.py; codebook 0.26.",
    "PROVISIONAL and unchecked. Not approved by the lead researcher. Study team only.",
    "status: (1) a tier Ramsey confirmed on 2 Jan 2027 on a source whose quote code found on the page (lookup_url, "
    "lookup_quote); (2) our own confirmed label; (3) a tier on a reference list, counted as confirmed (Ramsey, "
    "2 Jan 2027): TI's published three-tier list, the Banking on Climate Chaos 2026 company list, its bank table; "
    "(4) open, with what is missing in status_from.",
    "Left out (own tab): a financial body gets a tier only if it is on the bank table (Ramsey, 2 Jan 2027), so the "
    "others are off the list; so are organisations whose look-up found no fossil activity, and contractors and "
    "equipment makers (codebook: selling services to fossil fuel companies is not a tier 1 activity). "
    "'No fossil activity found' is not proof of none.",
    "label_without_reference_lists keeps what the codebook alone gives. Codebook 0.26 puts a bank on the table "
    "outside the twelve largest 'for review'; here it is tier 3 by the reference. Where our label and TI's tier "
    "differ, ours is the status and TI's is in on_TI_list.",
    "LobbyMap and Kick Big Polluters Out: no list of organisations from either is on file, so neither confirms a "
    "row. LobbyMap scores lobbying, not a fossil tier.",
    "A company-list match is a match on the name only.",
    "Earlier years: labels carried from COP31 by organisation name, or from the EU COP28-30 look-ups. An organisation "
    "never looked up does not appear: the earlier years are undercounted.",
    "Spellings were grouped into one organisation by name (names_as_listed). The grouping is the assistant's reading.",
    "delegates = every delegate listed under the organisation's name; with_fossil_label_this_year = those whose own "
    "row carries a fossil label that year.",
    "People are compared across years by a hash of the listed name; no name is in this file. A name spelled "
    "differently in another year counts as a different person, so 'same people' is a lower bound.",
    "TI's list: 'Fossil fuel-linked entities across three tiers', "
    "images.transparencycdn.org/images/Fossil-Fuel-Linked-entities.pdf (17 + 26 + 20 = 63 delegates).",
    "Sources: UNFCCC on-site lists of participants COP28-COP31; COP31 labels from the Drive sheet COP31-EU as "
    "downloaded 2 Jan 2027.",
]


LEFT_COLS = ["entity", "reason", "delegates", "cops", "source", "quote"]


def left_out(a: pd.DataFrame) -> pd.DataFrame:
    """Organisations looked at and left off the list, with the reason and the source."""
    t = pd.DataFrame(a.attrs.get("left_out", []), columns=LEFT_COLS)
    return t.sort_values(["reason", "entity"]).rename(
        columns={"entity": "organisation", "delegates": "delegates_all_cops", "cops": "attended"}
    )


def write_workbook(path, sm, tabs, ms, tc, lo) -> None:
    with pd.ExcelWriter(path, engine="openpyxl") as w:
        sm.to_excel(w, sheet_name="Over time", index=False)
        for c in COPS:
            tabs[c].to_excel(w, sheet_name=c, index=False)
        ms.to_excel(w, sheet_name="Member states", index=False)
        tc.to_excel(w, sheet_name="TI list check", index=False)
        lo.to_excel(w, sheet_name="Left out", index=False)
        pd.DataFrame({"note": ABOUT}).to_excel(w, sheet_name="About", index=False)
        for ws in w.book.worksheets:
            ws.freeze_panes = "B2"
            for cell in ws[1]:
                cell.font = Font(bold=True)
                cell.fill = PatternFill("solid", fgColor="DDDDDD")
                cell.alignment = Alignment(wrap_text=True, vertical="top")
            for i, col in enumerate(ws.iter_cols(min_row=1, max_row=min(ws.max_row, 80)), 1):
                width = max(len(str(c.value)) if c.value is not None else 0 for c in col)
                ws.column_dimensions[get_column_letter(i)].width = (
                    110 if ws.title == "About" else max(8, min(width + 2, 38))
                )
            if ws.title != "About":
                ws.auto_filter.ref = ws.dimensions


NOTE = "Provisional, unchecked; not approved. Tier 1 to 3: our label, a reference list or a confirmed source."


def chart_member_states(ms: pd.DataFrame, path) -> None:
    st = ms[ms.delegation != "All EU delegations"]
    tot = st.groupby("delegation")["fossil-potential delegates"].sum().sort_values(ascending=False)
    order = [d for d in tot.index if tot[d] > 0]
    ncol = 5
    nrow = -(-len(order) // ncol)
    fig, axs = plt.subplots(nrow, ncol, figsize=(13, 2.1 * nrow + 1.2), sharey=True, squeeze=False)
    axs = axs.ravel()
    for ax, d in zip(axs, order, strict=False):
        x = st[st.delegation == d].set_index("cop").reindex(COPS).fillna(0)
        b = 0
        for g in G4L:
            ax.bar(
                range(4), x[g], bottom=b, color=COL[g], width=0.7, edgecolor="white", linewidth=0.5
            )
            b = b + x[g]
        for i, v in enumerate(b):
            if v:
                ax.text(i, v + 0.6, int(v), ha="center", fontsize=8, color="#333333")
        ax.set_title(d, fontsize=10, loc="left", color="#191919")
        ax.set_xticks(range(4))
        ax.set_xticklabels([c[3:] for c in COPS])
        ax.grid(axis="y", color="#e6e6e6", linewidth=0.6)
        ax.set_axisbelow(True)
        ax.tick_params(length=0)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
    for ax in axs[len(order) :]:
        ax.axis("off")
    axs[0].set_ylim(0, st["fossil-potential delegates"].max() * 1.15)
    fig.legend(
        handles=[plt.Rectangle((0, 0), 1, 1, color=COL[g]) for g in G4L],
        labels=G4L,
        loc="upper left",
        bbox_to_anchor=(0.01, 0.945),
        ncol=4,
        frameon=False,
    )
    fig.suptitle(
        "Delegates of fossil-potential organisations on EU delegations, COP28 to COP31, by member state",
        x=0.01,
        ha="left",
        fontsize=13,
        fontweight="bold",
    )
    fig.text(
        0.01,
        0.01,
        NOTE
        + " Party and Party overflow badges. Earlier years are undercounted (only organisations labelled at "
        "COP31 or looked up).\n"
        f"Delegations with no such delegate in any year are not shown ({st.delegation.nunique() - len(order)}). "
        "Source: UNFCCC on-site lists of participants, COP28-COP31.",
        fontsize=8,
        color="#666666",
    )
    fig.tight_layout(rect=(0, 0.045, 1, 0.91))
    fig.savefig(path, dpi=170)
    plt.close(fig)


ISO = {
    "Austria": "AT", "Belgium": "BE", "Bulgaria": "BG", "Croatia": "HR", "Cyprus": "CY",
    "Czechia": "CZ", "Czech Republic": "CZ", "Denmark": "DK", "Estonia": "EE", "Finland": "FI",
    "France": "FR", "Germany": "DE", "Greece": "GR", "Hungary": "HU", "Ireland": "IE",
    "Italy": "IT", "Latvia": "LV", "Lithuania": "LT", "Luxembourg": "LU", "Malta": "MT",
    "Netherlands": "NL", "Poland": "PL", "Portugal": "PT", "Romania": "RO", "Slovakia": "SK",
    "Slovenia": "SI", "Spain": "ES", "Sweden": "SE", "European Union": "EU",
}  # fmt: skip


def state_codes(r, most: int = 4) -> str:
    """Two-letter codes of every delegation the organisation was on, in any year."""
    seen = []
    for c in COPS:
        v = r[c + " delegation"]
        for part in str(v).split(" | ") if isinstance(v, str) else []:
            name = part.rsplit(" (", 1)[0].strip()
            code = ISO.get(name) or ISO.get(name.split(" (")[0]) or name[:3]
            if code not in seen:
                seen.append(code)
    more = f" +{len(seen) - most}" if len(seen) > most else ""
    return " ".join(seen[:most]) + more


def change_at_last_cop(r) -> str:
    """COP31 delegates against the last earlier COP the organisation attended."""
    now = int(r[COPS[-1] + " delegates"])
    before = [int(r[c + " delegates"]) for c in COPS[:-1] if r[c + " delegates"]]
    if not now:
        return "not at COP31"
    if not before:
        return "new"
    d = now - before[-1]
    return "same" if d == 0 else (f"▲ +{d}" if d > 0 else f"▼ −{-d}")


def chart_who_returns(sm: pd.DataFrame, path) -> None:
    rank = {s: i for i, s in enumerate(ORDER)}
    g = sm[sm.cops_attended >= 2].copy()
    g["_r"] = g.status.map(rank)
    g = g.sort_values(["_r", "cops_attended"], ascending=[True, False])
    fig, ax = plt.subplots(figsize=(8.5, 0.22 * len(g) + 1.6))
    labels = []
    for y, (_, r) in enumerate(g.iterrows()):
        col = COL[G4.get(r.status, GREY)]
        xs = [i for i, c in enumerate(COPS) if r[c + " delegates"]]
        ax.plot([min(xs), max(xs)], [y, y], color=col, linewidth=1, alpha=0.5, zorder=2)
        for x in xs:
            n = r[COPS[x] + " delegates"]
            ax.scatter(x, y, s=40 + 28 * n, color=col, zorder=3)
            star = " ★" if r[COPS[x] + " Party"] else ""
            ax.text(x + 0.17, y, f"{int(n)}{star}", va="center", fontsize=7.5, color="#333333")
        ax.text(3.72, y, change_at_last_cop(r), va="center", fontsize=7.5, color="#333333")
        labels.append(f"{state_codes(r)}  {r.organisation[:38]}")
    ax.text(3.72, -0.75, "COP31 against\nlast time", fontsize=7, color="#666666", va="bottom")
    ax.set_yticks(range(len(g)))
    ax.set_yticklabels(labels, fontsize=8)
    ax.set_xticks(range(4))
    ax.set_xticklabels(COPS)
    ax.xaxis.tick_top()
    ax.set_xlim(-0.4, 4.25)
    ax.set_ylim(len(g) - 0.3, -0.8)
    ax.tick_params(length=0)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.grid(axis="y", color="#eeeeee", linewidth=0.6)
    ax.set_axisbelow(True)
    ax.legend(
        handles=[plt.Line2D([], [], marker="o", linestyle="", color=COL[k]) for k in G4L],
        labels=G4L,
        loc="lower center",
        bbox_to_anchor=(0.4, -0.06 - 1.2 / max(len(g), 1)),
        ncol=2,
        frameon=False,
        fontsize=8,
    )
    fig.suptitle(
        "Who comes back: fossil-potential organisations on EU delegations\n"
        "at two or more COPs (dot size and number: delegates; ★ = at least one Party badge,\n"
        "otherwise all Party overflow; letters: the member state delegations it was on)",
        x=0.02,
        ha="left",
        fontsize=11,
        fontweight="bold",
    )
    fig.text(0.02, 0.004, NOTE + " Spellings grouped by name.", fontsize=7.5, color="#666666")
    fig.tight_layout(rect=(0, 0.03, 1, 0.955))
    fig.savefig(path, dpi=170)
    plt.close(fig)


def main(argv: list[str]) -> None:
    tab, ch = OUT / "tables", OUT / "charts"
    for p in (tab, ch):
        p.mkdir(parents=True, exist_ok=True)
    allr = load_rows()
    banks, twelve = bank_names()
    a, dropped = classify(allr, banks, twelve, lookup_index(), decisions())
    sm, tabs, ms, tc, lo = (
        over_time(a),
        cop_tabs(a),
        member_states(a, allr),
        ti_check(a),
        left_out(a),
    )
    lo.to_csv(tab / "left_out.csv", index=False)
    sm.to_csv(tab / "over_time.csv", index=False)
    ms.to_csv(tab / "member_states.csv", index=False)
    tc.to_csv(tab / "ti_list_check.csv", index=False)
    for c in COPS:
        tabs[c].to_csv(tab / f"{c.lower()}.csv", index=False)
    write_workbook(OUT / "cop-eu-fossil.xlsx", sm, tabs, ms, tc, lo)
    chart_member_states(ms, ch / "cop-eu-fossil-member-states.png")
    chart_who_returns(sm, ch / "cop-eu-fossil-who-returns.png")
    print(
        "PROVISIONAL. Organisations:",
        len(sm),
        "| dropped (COP31 label is not a fossil potential):",
        dropped,
    )
    print(sm.groupby(["status", "status_from"]).size().to_string())
    print("left out:", lo.reason.value_counts().to_dict())
    print(sm.pattern.value_counts().to_string())
    print(ms[ms.delegation == "All EU delegations"].to_string(index=False))
    print(OUT)


if __name__ == "__main__":
    main(sys.argv[1:])
