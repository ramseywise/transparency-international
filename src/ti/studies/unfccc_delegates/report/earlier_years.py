"""Earlier COPs by hard rules only, no web search. PROVISIONAL, exploratory.
Decision of 2026-12-22 (`docs/delegates/decisions.md`), fixed before any count was made.

For the Parties and Party overflow badges of each COP on-site list, each delegate falls in one group:
  A  no organisation given (the cleaning rule `no_org_reason`): the non-disclosure measure;
  B  organisation given and kind known by a hard rule: (1) the organisation matches the carry-forward
     reference (COP31 results with a stored quote), else (2) a name rule (`ti.studies.unfccc_delegates.rules.name_rules.kind`);
  C  organisation given, kind not known: a web search could settle it.
Matching to the reference, exact only, first that fits:
  exact key | word order | machine translation (Bagozzi) | part of the name (brackets, " - ") |
  acronym (a short all-capital name equal to the initials of exactly one reference organisation that
  delegates of the same Party named).
Fossil, two columns never added together: our COP31 result carried from the reference (tier 1 or tier 2),
and the Banking on Climate Chaos 2026 expansion list by exact key (proposed tier).
Repeaters: fossil-linked entities at two or more COPs, and fossil-linked delegates (opaque person key,
name and Party) seen at another COP. Counts only; no name of a person is written anywhere.

Presence (`presence`): every sheet of the four on-site lists and the COP31 provisional list, organisation columns only;
for each Party-badge unknown, where else it appears and any self-declared type (a lead, never a label).

Run from unfccc/:  uv run python -I -m ti.studies.unfccc_delegates.report.earlier_years [presence] [fossil]
`fossil` also writes lead_organisations.csv and, once `presence` has run, search_queue.json (for
`ti.studies.unfccc_delegates.lookups.one_pass run`; held keys left out).
Writes layout.CARRY_FORWARD/earlier-years/. Prints counts only.
"""

from __future__ import annotations

import datetime as dt
import json
import re
import sys
from collections import Counter, defaultdict

import pandas as pd

from ti import layout
from ti.studies.unfccc_delegates.prepare.clean import COUNTRY_ALIASES, clean_text, person_key
from ti.studies.unfccc_delegates.prepare.orgs import no_org_reason, normalise_org_name
from ti.studies.unfccc_delegates.report import carry_forward as CF
from ti.studies.unfccc_delegates.rules import name_rules as N

RAW = layout.STUDY / "data/raw/cop-delegates"
COPS = {
    "COP28": "COP28%20FLOP%20On-site.xlsx",
    "COP29": "COP29_FLOP_On-site.xlsx",
    "COP30": "COP30_Onsite_FLOP.xlsx",
    "COP31": "COP31_Onsite_FLOP.xlsx",
}
BOCC = layout.DATA / "reference/bocc_expansion_companies_2026.csv"
OUT = layout.CARRY_FORWARD / "earlier-years"

# One Party, several spellings across the years; the COP31 spelling is kept.
PARTY_ALIASES = {
    "Netherlands ( Kingdom of the)": "Netherlands",
    "Netherlands (Kingdom of the)": "Netherlands",
    "Nauru": "Naoero",
}
COLUMN_ALIASES = {
    "Nominator": "Nominated by",
    "Organization": "Home organization",
}  # the COP28 file
# The host country's delegation, shown apart in the non-disclosure split (the host sends the largest delegation).
HOSTS = {
    "COP28": "United Arab Emirates",
    "COP29": "Azerbaijan",
    "COP30": "Brazil",
    "COP31": "Türkiye",
}
SHEETS = {"Parties": "Party", "Party overflow": "Party overflow"}

BUSINESS = "business_and_commercial"
FOSSIL_TIERS = {"tier 1", "tier 2"}  # our result counts as fossil-linked; drafts do not
NO_LINK = ("none found", "one pass: no")  # our result: searched, no link found
STOP = {
    "of",
    "and",
    "the",
    "de",
    "la",
    "le",
    "les",
    "des",
    "du",
    "del",
    "di",
    "et",
    "y",
    "e",
    "da",
    "do",
    "der",
    "die",
    "und",
    "for",
    "pour",
    "para",
    "en",
    "in",
    "on",
    "to",
    "a",
    "an",
    "al",
    "el",
    "los",
    "las",
}
ACRONYM = re.compile(r"^[A-Z][A-Z0-9&]{1,7}$")

A, B, C = "A no organisation given", "B kind known", "C organisation given, kind unknown"


def _s(v) -> str:
    return CF._s(v)


def party(p) -> str:
    p = clean_text(_s(p) or None) or ""
    return PARTY_ALIASES.get(p, p)


def load(path) -> pd.DataFrame:
    """Parties and Party overflow rows; each person once (an overflow row whose person is on the Party badge
    of the same delegation is dropped, rule D6). Adds badge, party and person_key; Name is then dropped."""
    frames = []
    for sheet, badge in SHEETS.items():
        d = pd.read_excel(path, sheet_name=sheet, dtype=str).rename(columns=COLUMN_ALIASES)
        d = d[["Nominated by", "Name", "Home organization"]].copy()
        d.insert(0, "badge", badge)
        frames.append(d)
    return prepare(pd.concat(frames, ignore_index=True))


def prepare(d: pd.DataFrame) -> pd.DataFrame:
    d = d.copy()
    d["party"] = [party(p) for p in d["Nominated by"]]
    d["person_key"] = [
        person_key(_s(n) or None, p) for n, p in zip(d["Name"], d["party"], strict=False)
    ]
    on_party = set(d.loc[d["badge"] == "Party", "person_key"].dropna())
    d = d[~((d["badge"] == "Party overflow") & d["person_key"].isin(on_party))]
    return d.drop(columns=["Name"]).reset_index(drop=True)


def initials(key: str) -> str:
    return "".join(t[0] for t in key.split() if t not in STOP and t[0].isalpha())


def sorted_key(k: str) -> str:
    key, scope = k.rsplit("|", 1)
    return " ".join(sorted(set(key.split()))) + "|" + scope


class Matcher:
    """Exact matching of a name and Party to reference rows; returns (ref_ids, method) or ([], "")."""

    def __init__(self, ref: pd.DataFrame, parties_of: dict[str, set[str]]):
        self.ref = ref.set_index("ref_id")
        self.idx = CF.index(ref)
        self.tr = CF.index_translated(ref)
        self.sorted = defaultdict(set)
        for k, rids in self.idx.items():
            self.sorted[sorted_key(k)].update(rids)
        self.by_initials = defaultdict(set)  # (initials, Party) -> org_ids
        for oid, ks in zip(ref["org_id"], ref["keys"], strict=False):
            for k in filter(None, ks.split(" ; ")):
                ini = initials(k.rsplit("|", 1)[0])
                if len(ini) >= 2:
                    for p in parties_of.get(oid, ()):
                        self.by_initials[(ini, p)].add(oid)
        self.org_refs = ref.groupby("org_id")["ref_id"].apply(list).to_dict()

    def _exact(self, raw, p):
        k = CF.org_key(raw, p)
        if not k:
            return [], ""
        if k in self.idx:
            return self.idx[k], "exact key"
        if sorted_key(k) in self.sorted:
            return sorted(self.sorted[sorted_key(k)]), "word order"
        if k in self.tr:
            return self.tr[k], "machine translation"
        return [], ""

    def find(self, raw: str, p: str):
        rids, how = self._exact(raw, p)
        if rids:
            return rids, how
        text = clean_text(_s(raw) or None) or ""
        parts = []
        m = re.match(r"^(.*?)\s*\(([^()]+)\)\s*$", text)
        if m:
            parts += [m.group(1), m.group(2)]
        if re.search(r"\s[-–—]\s", text):
            parts += re.split(r"\s[-–—]\s", text, maxsplit=1)
        found = set()
        for part in filter(None, (x.strip() for x in parts)):
            r2, _ = self._exact(part, p)
            found.update(r2)
            if ACRONYM.match(part):
                found.update(self._acronym(part, p))
        if found:
            return sorted(found), "part of the name"
        if ACRONYM.match(text):
            r3 = self._acronym(text, p)
            if r3:
                return r3, "acronym"
        return [], ""

    def _acronym(self, text: str, p: str) -> list[str]:
        oids = self.by_initials.get((text.lower().replace("&", ""), p), set())
        return self.org_refs[next(iter(oids))] if len(oids) == 1 else []

    def labels(self, rids: list[str]) -> dict | None:
        """One consistent organisation and label set, else None (a conflict: not used)."""
        r = self.ref.loc[rids]
        if (
            r["org_id"].nunique() != 1
            or len(
                {
                    (a, b, c)
                    for a, b, c in zip(r["kind"], r["fossil"], r["fossil_tier"], strict=False)
                }
            )
            != 1
        ):
            return None
        x = r.iloc[0]
        return {
            "org_id": x["org_id"],
            "kind": x["kind"],
            "fossil": x["fossil"],
            "fossil_tier": x["fossil_tier"],
        }


def bocc_index(bocc: pd.DataFrame) -> dict[str, tuple[str, str]]:
    """Normalised key (and its word-order form) -> (issuer, proposed tier), from the issuer name and the
    name without brackets. A key two issuers share is left out."""
    seen = defaultdict(set)
    for issuer, nb, tier in zip(
        bocc["issuer_name"], bocc["name_no_bracket"], bocc["proposed_tier"], strict=False
    ):
        for n in {_s(issuer), _s(nb)} - {""}:
            k = normalise_org_name(n)
            if k:
                seen[k].add((_s(issuer), _s(tier)))
                seen[" ".join(sorted(set(k.split())))].add((_s(issuer), _s(tier)))
    return {k: next(iter(v)) for k, v in seen.items() if len(v) == 1}


def classify(d: pd.DataFrame, m: Matcher, bocc: dict, country_keys: set[str]) -> pd.DataFrame:
    """One row per delegate: group, kind, how, entity, our fossil result and the BoCC tier."""
    cache = {}
    rows = []
    for raw, p in zip(d["Home organization"], d["party"], strict=False):
        ck = (raw if isinstance(raw, str) else "", p)
        if ck not in cache:
            cache[ck] = one(ck[0], p, m, bocc, country_keys)
        rows.append(cache[ck])
    return pd.concat([d.reset_index(drop=True), pd.DataFrame(rows)], axis=1)


def one(raw: str, p: str, m: Matcher, bocc: dict, country_keys) -> dict:
    out = {
        "group": "",
        "no_org_reason": "",
        "kind": "",
        "kind_how": "",
        "entity": "",
        "ours_fossil": "",
        "bocc_tier": "",
        "bocc_issuer": "",
        "conflict": False,
    }
    reason = no_org_reason(clean_text(raw or None), raw or None, country_keys)
    if reason:
        return {**out, "group": A, "no_org_reason": reason}
    rids, how = m.find(raw, p)
    lab = m.labels(rids) if rids else None
    if rids and lab is None:
        out["conflict"] = True
    if lab:
        out["entity"] = lab["org_id"]
        t = lab["fossil_tier"]
        out["ours_fossil"] = (
            ("linked: " + t)
            if t in FOSSIL_TIERS
            else ("no link found" if lab["fossil"].startswith(NO_LINK) else "")
        )
        if lab["kind"]:
            out.update(kind=lab["kind"], kind_how="reference: " + how)
    if not out["kind"]:
        k, rid = N.kind(raw, p)
        if k:
            out.update(kind=k, kind_how="name rule")
    key = normalise_org_name(clean_text(raw) or "")
    hit = bocc.get(key) or bocc.get(" ".join(sorted(set(key.split()))))
    if hit:
        out.update(bocc_issuer=hit[0], bocc_tier=hit[1])
    out["group"] = B if out["kind"] else C
    return out


def fossil_entity(r) -> str:
    """The entity a fossil-linked delegate is counted under: our org_id, else the BoCC issuer."""
    if r["ours_fossil"].startswith("linked"):
        return r["entity"]
    return ("bocc:" + r["bocc_issuer"]) if r["bocc_issuer"] else ""


def summarise(all_: pd.DataFrame) -> dict[str, pd.DataFrame]:
    t = {}
    rows = []
    for cop, g in all_.groupby("cop"):
        n = len(g)
        ours = g["ours_fossil"].str.startswith("linked")
        bocc = g["bocc_tier"] != ""
        biz = g["kind"] == BUSINESS
        rows.append(
            {
                "cop": cop,
                "delegates": n,
                "A_no_org": int((g.group == A).sum()),
                "B_kind_known": int((g.group == B).sum()),
                "B_by_reference": int(g.kind_how.str.startswith("reference").sum()),
                "B_by_name_rule": int((g.kind_how == "name rule").sum()),
                "C_searchable": int((g.group == C).sum()),
                "pct_A": round(100 * (g.group == A).mean(), 1),
                "pct_B": round(100 * (g.group == B).mean(), 1),
                "pct_C": round(100 * (g.group == C).mean(), 1),
                "matched_to_reference": int((g.entity != "").sum()),
                "reference_conflicts": int(g.conflict.sum()),
                "business": int(biz.sum()),
                "fossil_ours": int(ours.sum()),
                "fossil_bocc": int(bocc.sum()),
                "fossil_both": int((ours & bocc).sum()),
                "fossil_either": int((ours | bocc).sum()),
                "business_fossil_searchable": int(
                    (biz & ~ours & ~bocc & (g.ours_fossil != "no link found")).sum()
                ),
                "parties": int(g.party.nunique()),
            }
        )
    t["summary_by_cop"] = pd.DataFrame(rows)
    nd = (
        all_[all_.group == A]
        .groupby(["cop", "badge", "no_org_reason"])
        .size()
        .rename("delegates")
        .reset_index()
    )
    tot = all_.groupby(["cop", "badge"]).size().rename("badge_total").reset_index()
    t["nondisclosure"] = nd.merge(tot, on=["cop", "badge"]).assign(
        pct=lambda x: (100 * x.delegates / x.badge_total).round(1)
    )
    t["nondisclosure_by_badge"] = (
        all_.assign(a=all_.group == A)
        .groupby(["cop", "badge"])["a"]
        .agg(delegates="size", no_org="sum")
        .reset_index()
        .assign(pct=lambda x: (100 * x.no_org / x.delegates).round(1))
    )
    t["nondisclosure_host_split"] = (
        all_.assign(
            a=all_.group == A,
            host=[p == HOSTS.get(c) for p, c in zip(all_.party, all_.cop, strict=False)],
        )
        .groupby(["cop", "host", "badge"])["a"]
        .agg(delegates="size", no_org="sum")
        .reset_index()
        .assign(pct=lambda x: (100 * x.no_org / x.delegates).round(1))
    )
    t["kind_how_by_cop"] = (
        all_.groupby(["cop", "kind_how"]).size().rename("delegates").reset_index()
    )
    t["kind_by_cop"] = (
        all_[all_.group == B].groupby(["cop", "kind"]).size().rename("delegates").reset_index()
    )

    f = all_.assign(fe=[fossil_entity(r) for r in all_.to_dict("records")])
    f = f[f.fe != ""]
    ent = (
        f.groupby("fe")
        .agg(
            cops=("cop", lambda s: " ".join(sorted(set(s)))),
            n_cops=("cop", "nunique"),
            delegates=("cop", "size"),
            parties=("party", "nunique"),
        )
        .reset_index()
    )
    t["fossil_entities"] = ent.rename(columns={"fe": "entity"})  # org ids / issuers: files only
    t["fossil_entity_repeaters"] = (
        ent.groupby("n_cops")
        .agg(entities=("fe", "size"), delegates=("delegates", "sum"))
        .reset_index()
    )
    # People: opaque keys only, counts only.
    pk = all_[all_.person_key.notna()]
    cops_of = pk.groupby("person_key")["cop"].apply(set).to_dict()
    fk = f[f.person_key.notna()]
    fcops = fk.groupby("person_key")["cop"].apply(set).to_dict()
    fent = defaultdict(lambda: defaultdict(set))  # person -> entity -> COPs
    for k, e, c in zip(fk.person_key, fk.fe, fk.cop, strict=False):
        fent[k][e].add(c)
    prow = []
    for cop, g in fk.groupby("cop"):
        keys = set(g.person_key)
        prow.append(
            {
                "cop": cop,
                "fossil_linked_delegates": len(keys),
                "seen_at_another_cop_any_org": sum(len(cops_of[k]) > 1 for k in keys),
                "fossil_linked_at_another_cop": sum(len(fcops[k]) > 1 for k in keys),
            }
        )
    multi = [k for k, c in fcops.items() if len(c) > 1]
    prow.append(
        {
            "cop": "all",
            "fossil_linked_delegates": len(fcops),
            "seen_at_another_cop_any_org": sum(len(cops_of[k]) > 1 for k in fcops),
            "fossil_linked_at_another_cop": len(multi),
            "same_entity_at_two_or_more_cops": sum(
                any(len(c) > 1 for c in fent[k].values()) for k in multi
            ),
        }
    )
    t["fossil_person_repeaters"] = pd.DataFrame(prow)
    np_ = Counter(len(c) for c in cops_of.values())
    t["person_repeaters_all"] = pd.DataFrame(
        [{"n_cops": k, "persons": v} for k, v in sorted(np_.items())]
    )
    return t


def parties_of(working: pd.DataFrame) -> dict[str, set[str]]:
    w = working.fillna("")
    out = defaultdict(set)
    for oid, p in zip(w["org_id"], w["Nominated by"], strict=False):
        if oid:
            out[oid].add(party(p))
    return out


# --- Presence across all sheets and years (decision of 2026-12-22, organisation level only) ------------

PRECONF = {
    "COP31 registered": "Physical%20LOP%20%28all%20registered%29.xlsx"
}  # the provisional list
DECLARED = "Type of home organization"  # self-declared on the COP30 and COP31 observer sheets
ORG_COLUMNS = {"Nominated by", "Home organization", DECLARED} | set(COLUMN_ALIASES)


def sheet_group(sheet: str) -> str:
    s = sheet.lower()
    if s.startswith(("parties", "party overflow")):
        return "Party"
    for word, g in (
        ("observer state", "observer state"),
        ("un secr", "UN and agencies"),
        ("spec", "UN and agencies"),
        ("intergovernmental", "IGO"),
        ("non-governmental", "NGO"),
        ("global climate", "global climate action"),
        ("media", "media"),
    ):
        if word in s:
            return g
    return "other"


def load_orgs(path) -> pd.DataFrame:
    """Every sheet, organisation columns only (no Name is read)."""
    x = pd.ExcelFile(path)
    frames = []
    for sheet in x.sheet_names:
        d = pd.read_excel(
            x, sheet_name=sheet, dtype=str, usecols=lambda c: c in ORG_COLUMNS
        ).rename(columns=COLUMN_ALIASES)
        if DECLARED not in d:
            d[DECLARED] = ""
        badge = SHEETS.get(sheet, sheet_group(sheet))  # Party and Party overflow kept apart
        frames.append(
            d[["Nominated by", "Home organization", DECLARED]].assign(
                sheet_group=sheet_group(sheet), badge=badge
            )
        )
    return pd.concat(frames, ignore_index=True)


def presence_rows(d: pd.DataFrame, cop: str, country_keys: set[str]) -> pd.DataFrame:
    """One row per delegate and organisation role: pid (word-order key|scope), sheet group, role, declared type."""
    out = []
    for nom, home, dec, g in zip(
        d["Nominated by"],
        d["Home organization"],
        d[DECLARED].fillna(""),
        d["sheet_group"],
        strict=False,
    ):
        scope = party(nom) if g == "Party" else (clean_text(_s(nom) or None) or "")
        if not no_org_reason(clean_text(_s(home) or None), _s(home) or None, country_keys):
            k = CF.org_key(home, scope)
            if k:
                out.append((sorted_key(k), g, "home organisation", _s(dec)))
        if g != "Party":
            k = CF.org_key(nom, "")
            if k:
                out.append((sorted_key(k), g, "nominating body", ""))
    return pd.DataFrame(out, columns=["pid", "sheet_group", "role", "declared_type"]).assign(
        cop=cop
    )


def triangulate(all_: pd.DataFrame, pres: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """For each Party-badge organisation of group C (kind unknown) at an on-site COP: where else it appears."""
    onsite = pres[pres.cop.isin(COPS)]
    party_cops = onsite[onsite.sheet_group == "Party"].groupby("pid")["cop"].apply(set).to_dict()
    obs = onsite[onsite.sheet_group != "Party"]
    obs_groups = (
        obs.groupby("pid")["sheet_group"].apply(lambda s: " ; ".join(sorted(set(s)))).to_dict()
    )
    declared = (
        onsite[onsite.declared_type != ""]
        .groupby("pid")["declared_type"]
        .apply(lambda s: " ; ".join(f"{k} ({v})" for k, v in Counter(s).most_common(3)))
        .to_dict()
    )
    pre = set(pres[pres.cop.isin(PRECONF)].pid)
    c = all_[all_.group == C].copy()
    c["pid"] = [
        sorted_key(k) if (k := CF.org_key(h, p)) else ""
        for h, p in zip(c["Home organization"], c["party"], strict=False)
    ]
    names = (
        c.groupby(["cop", "party", "Home organization", "pid"])
        .size()
        .rename("delegates")
        .reset_index()
    )
    names["party_cops"] = [len(party_cops.get(pid, ())) for pid in names.pid]
    names["observer_sheets"] = [obs_groups.get(pid, "") for pid in names.pid]
    names["declared_type"] = [declared.get(pid, "") for pid in names.pid]
    names["on_cop31_provisional"] = [pid in pre for pid in names.pid]
    rows = []
    for cop, g in names.groupby("cop"):
        lead = (g.observer_sheets != "") | (g.declared_type != "")
        rows.append(
            {
                "cop": cop,
                "names": len(g),
                "delegates": int(g.delegates.sum()),
                "names_at_2plus_cops": int((g.party_cops >= 2).sum()),
                "delegates_at_2plus_cops": int(g.loc[g.party_cops >= 2, "delegates"].sum()),
                "names_at_3plus_cops": int((g.party_cops >= 3).sum()),
                "names_on_observer_sheets": int((g.observer_sheets != "").sum()),
                "names_with_declared_type": int((g.declared_type != "").sum()),
                "names_with_any_lead": int(lead.sum()),
                "delegates_with_any_lead": int(g.loc[lead, "delegates"].sum()),
            }
        )
    return names, pd.DataFrame(rows)


def coverage(pres: pd.DataFrame, m: Matcher) -> pd.DataFrame:
    """Share of distinct organisations per COP and sheet group that match the carry-forward reference."""
    p = pres[pres.role == "home organisation"].drop_duplicates(["cop", "sheet_group", "pid"])
    hit = {}
    for pid in p.pid.unique():
        key, scope = pid.rsplit("|", 1)
        hit[pid] = bool(m.sorted.get(pid)) or bool(m.idx.get(f"{key}|*"))
    p = p.assign(in_reference=p.pid.map(hit))
    return (
        p.groupby(["cop", "sheet_group"])["in_reference"]
        .agg(organisations="size", in_reference="sum")
        .reset_index()
        .assign(pct=lambda x: (100 * x.in_reference / x.organisations).round(1))
    )


# --- Fossil presence over the years: recurring, entering, leaving (decision of 2026-12-22) ------------

ORDER = {c: i for i, c in enumerate(COPS)}


def fossil_of(raw, scope: str, m: Matcher, bocc: dict) -> tuple[str, str]:
    """(our org_id if fossil-linked at tier 1 or 2, BoCC issuer) for one organisation name."""
    if not clean_text(_s(raw) or None):
        return "", ""
    rids, _ = m.find(raw, scope)
    lab = m.labels(rids) if rids else None
    ours = lab["org_id"] if lab and lab["fossil_tier"] in FOSSIL_TIERS else ""
    key = normalise_org_name(clean_text(_s(raw)) or "")
    hit = (bocc.get(key) or bocc.get(" ".join(sorted(set(key.split()))))) if key else None
    return ours, (hit[0] if hit else "")


def fossil_sheet_rows(d: pd.DataFrame, cop: str, m: Matcher, bocc: dict) -> pd.DataFrame:
    """One row per delegate: badge and the fossil link of the home organisation, else (observer sheets) of the
    nominating body. Columns: cop, badge, via, ours, bocc."""
    cache, out = {}, []
    for nom, home, g, badge in zip(
        d["Nominated by"], d["Home organization"], d["sheet_group"], d["badge"], strict=False
    ):
        scope = party(nom) if g == "Party" else (clean_text(_s(nom) or None) or "")
        ck = (_s(home), scope)
        if ck not in cache:
            cache[ck] = fossil_of(home, scope, m, bocc)
        ours, bc = cache[ck]
        via = "home organisation" if (ours or bc) else ""
        if not via and g != "Party":
            ck2 = (_s(nom), "")
            if ck2 not in cache:
                cache[ck2] = fossil_of(nom, "", m, bocc)
            ours, bc = cache[ck2]
            via = "nominating body" if (ours or bc) else ""
        if via:
            out.append((cop, badge, via, ours, bc))
    return pd.DataFrame(out, columns=["cop", "badge", "via", "ours", "bocc"])


def badge_mix(badges: set[str]) -> str:
    kinds = {
        "Party" if b == "Party" else "Party overflow" if b == "Party overflow" else "observer"
        for b in badges
    }
    return " + ".join(sorted(kinds))


def patterns(f: pd.DataFrame, col: str) -> pd.DataFrame:
    """Per organisation in one fossil column: COPs present, first, last, pattern, badges."""
    x = f[f[col] != ""]
    rows = []
    for e, g in x.groupby(col):
        cops = sorted(set(g.cop), key=ORDER.get)
        idx = [ORDER[c] for c in cops]
        last = len(COPS) - 1
        pat = (
            "all four"
            if len(cops) == len(COPS)
            else "intermittent"
            if idx[-1] - idx[0] + 1 != len(idx)
            else "leaving"
            if idx[0] == 0 and idx[-1] < last
            else "entering"
            if idx[0] > 0 and idx[-1] == last
            else "came and went"
        )
        rows.append(
            {
                "source": col,
                "entity": e,
                "cops": " ".join(cops),
                "n_cops": len(cops),
                "first": cops[0],
                "last": cops[-1],
                "pattern": pat,
                "badges": badge_mix(set(g.badge)),
                **{f"delegates_{c}": int((g.cop == c).sum()) for c in COPS},
            }
        )
    return pd.DataFrame(rows)


def flows(pat: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for src, g in pat.groupby("source"):
        for c in COPS:
            here = g[g.cops.str.split().map(lambda cs, c=c: c in cs)]
            later = [k for k in COPS if ORDER[k] > ORDER[c]]
            rows.append(
                {
                    "source": src,
                    "cop": c,
                    "present": len(here),
                    "first_seen_here": int((here["first"] == c).sum()) if ORDER[c] > 0 else None,
                    "not_seen_later": int((here["last"] == c).sum()) if later else None,
                    "delegates": int(here[f"delegates_{c}"].sum()),
                }
            )
    return pd.DataFrame(rows)


def person_paths(all_: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Party badges only, opaque keys, counts only. For each fossil-linked appearance, what the same person
    key shows at earlier and later COPs; and the badge mix of people fossil-linked at two or more COPs."""
    a = all_[all_.person_key.notna()].assign(
        fe=[fossil_entity(r) for r in all_[all_.person_key.notna()].to_dict("records")]
    )
    by_p = {k: g for k, g in a.groupby("person_key")}
    fos = a[a.fe != ""]
    counts = Counter()
    persons = defaultdict(set)
    for r in fos.itertuples():
        for o in by_p[r.person_key].itertuples():
            if o.cop == r.cop:
                continue
            when = "later COP" if ORDER[o.cop] > ORDER[r.cop] else "earlier COP"
            what = (
                "same organisation"
                if o.fe == r.fe
                else "another fossil-linked organisation"
                if o.fe
                else "no organisation given"
                if o.group == A
                else "kind unknown"
                if o.group == C
                else "non-fossil or unchecked, kind known"
            )
            counts[(when, what)] += 1
            persons[(when, what)].add(r.person_key)
    paths = pd.DataFrame(
        [
            {"direction": w, "seen_as": s, "appearances": n, "persons": len(persons[(w, s)])}
            for (w, s), n in sorted(counts.items())
        ]
    )
    multi = fos.groupby("person_key").agg(
        n=("cop", "nunique"), badges=("badge", lambda b: badge_mix(set(b)))
    )
    mix = multi[multi.n > 1].groupby("badges").size().rename("persons").reset_index()
    return paths, mix


def lead_orgs(all_: pd.DataFrame) -> pd.DataFrame:
    """The organisations (kind unknown, group C) that fossil-linked Party-badge delegates gave at a COP before
    their first or after their last fossil-linked appearance: organisation level only, no person key written.
    Columns: cop, party, Home organization, direction, delegates."""
    a = all_[all_.person_key.notna()]
    a = a.assign(fe=[fossil_entity(r) for r in a.to_dict("records")], o=a.cop.map(ORDER))
    fos = a[a.fe != ""].groupby("person_key").o.agg(["min", "max"])
    x = a[(a.group == C)].join(fos, on="person_key", how="inner")
    x["direction"] = [
        "earlier COP" if o < lo else "later COP" if o > hi else ""
        for o, lo, hi in zip(x.o, x["min"], x["max"], strict=False)
    ]
    x = x[x.direction != ""]
    return (
        x.groupby(["cop", "party", "Home organization", "direction"])
        .size()
        .rename("delegates")
        .reset_index()
    )


def search_queue(recurring: pd.DataFrame, leads: pd.DataFrame, held: set[str]) -> list[dict]:
    """The look-up list for ti.studies.unfccc_delegates.lookups.one_pass run: entries that carry their own delegation and organisation.
    Leads first, then the recurring unknowns by delegate count; held keys are never included."""
    from ti.studies.unfccc_delegates.lookups import one_pass as OP

    out, seen = [], set()
    for d in (leads, recurring):
        for p, o, why, n in zip(d.party, d["Home organization"], d.why, d.delegates, strict=False):
            k = OP.key(p, o)
            if k in held or k in seen:
                continue
            seen.add(k)
            out.append(
                {"key": k, "delegation": p, "organisation": o, "why": why, "delegates": int(n)}
            )
    return out


def main(argv: list[str]) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    ref = pd.read_csv(CF.OUT / "reference.csv", dtype=str).fillna("")
    m = Matcher(
        ref, parties_of(pd.read_csv(CF.WORKING, dtype=str, usecols=["org_id", "Nominated by"]))
    )
    bocc = bocc_index(pd.read_csv(BOCC, dtype=str))
    frames = []
    for cop, f in COPS.items():
        d = load(RAW / f)
        ck = {
            normalise_org_name(x, strip_legal=False)
            for x in set(d["Nominated by"].dropna()) | set(COUNTRY_ALIASES)
        }
        frames.append(classify(d, m, bocc, ck).assign(cop=cop))
    all_ = pd.concat(frames, ignore_index=True)
    tables = summarise(all_)
    for name, t in tables.items():
        t.to_csv(OUT / f"{name}.csv", index=False)
    # Organisation-level file (no person data) for review: one row per name, Party and COP.
    (
        all_[all_.group != A]
        .groupby(
            [
                "cop",
                "party",
                "Home organization",
                "group",
                "kind",
                "kind_how",
                "entity",
                "ours_fossil",
                "bocc_tier",
                "bocc_issuer",
                "conflict",
            ],
            dropna=False,
        )
        .size()
        .rename("delegates")
        .reset_index()
        .to_csv(OUT / "organisations_by_cop.csv", index=False)
    )
    (OUT / "run.json").write_text(
        json.dumps(
            {
                "reference_rows": len(ref),
                "files": COPS,
                "date": dt.date.today().isoformat(),
                "provisional": True,
            },
            indent=1,
        )
    )
    print(tables["summary_by_cop"].to_string(index=False))
    if "fossil" in argv:
        rows, totals = [], []
        for cop, f in COPS.items():
            d = load_orgs(RAW / f)
            totals.append(
                d.groupby("badge").size().rename("delegates_all").reset_index().assign(cop=cop)
            )
            rows.append(fossil_sheet_rows(d, cop, m, bocc))
        fr = pd.concat(rows, ignore_index=True)
        totals = pd.concat(totals, ignore_index=True)
        fr["either"] = [
            o or (f"bocc:{b}" if b else "") for o, b in zip(fr.ours, fr.bocc, strict=False)
        ]
        by = (
            fr.groupby(["cop", "badge"])
            .agg(
                delegates_either=("either", "size"),
                delegates_ours=("ours", lambda s: int((s != "").sum())),
                delegates_bocc=("bocc", lambda s: int((s != "").sum())),
                orgs_ours=("ours", lambda s: s[s != ""].nunique()),
                orgs_bocc=("bocc", lambda s: s[s != ""].nunique()),
                orgs_either=("either", "nunique"),
            )
            .reset_index()
        )
        by = by.merge(totals, on=["cop", "badge"], how="right").fillna(0)
        by.to_csv(OUT / "fossil_by_cop_badge.csv", index=False)
        # Per 1,000 delegates (sheet rows, as listed), Party badges together and observer sheets together.
        share = by.assign(
            side=["Party badges" if b in SHEETS.values() else "observer sheets" for b in by.badge]
        )
        share = share.groupby(["cop", "side"])[
            ["delegates_all", "delegates_ours", "delegates_bocc", "delegates_either"]
        ].sum()
        for c in ("ours", "bocc", "either"):
            share[f"per_1000_{c}"] = (1000 * share[f"delegates_{c}"] / share.delegates_all).round(1)
        share.reset_index().to_csv(OUT / "fossil_share_by_cop.csv", index=False)
        print(share.reset_index().to_string())
        pat = pd.concat([patterns(fr, c) for c in ("ours", "bocc", "either")], ignore_index=True)
        names = dict(zip(ref.org_id, ref.organisation, strict=False))
        pat.insert(2, "organisation", [names.get(e, e.removeprefix("bocc:")) for e in pat.entity])
        pat.to_csv(OUT / "fossil_patterns.csv", index=False)  # names organisations: never published
        summ = (
            pat.groupby(["source", "pattern", "badges"]).agg(orgs=("entity", "size")).reset_index()
        )
        summ.to_csv(OUT / "fossil_patterns_summary.csv", index=False)
        fl = flows(pat)
        fl.to_csv(OUT / "fossil_flows.csv", index=False)
        paths, mix = person_paths(all_)
        paths.to_csv(OUT / "fossil_person_paths.csv", index=False)
        mix.to_csv(OUT / "fossil_person_badges.csv", index=False)
        lo = lead_orgs(all_)
        lo.to_csv(OUT / "lead_organisations.csv", index=False)
        if (OUT / "unknowns_triangulated.csv").exists():
            from ti.studies.unfccc_delegates.lookups import one_pass as OP

            u = pd.read_csv(OUT / "unknowns_triangulated.csv", dtype={"party": str})
            rec = (
                u[u.cop.isin(["COP28", "COP29", "COP30"]) & (u.party_cops >= 2)]
                .sort_values("delegates", ascending=False)
                .drop_duplicates("pid")
                .assign(why="recurring unknown")
            )
            leads = (
                lo.groupby(["party", "Home organization"])
                .delegates.sum()
                .reset_index()
                .assign(why="other COP of a fossil-linked delegate")
            )
            q = search_queue(rec, leads, OP.held_keys())
            (OUT / "search_queue.json").write_text(json.dumps(q, ensure_ascii=False, indent=0))
            print(
                "search queue:",
                len(q),
                "organisations;",
                sum(e["why"] != "recurring unknown" for e in q),
                "from leads",
            )
        for t in (
            by,
            summ.pivot_table(index=["pattern"], columns="source", values="orgs", aggfunc="sum"),
            fl,
            paths,
            mix,
        ):
            print(t.to_string())
    if "presence" in argv:
        pres = []
        for cop, f in {**COPS, **PRECONF}.items():
            d = load_orgs(RAW / f)
            ck = {
                normalise_org_name(x, strip_legal=False)
                for x in set(d.loc[d.sheet_group == "Party", "Nominated by"].dropna())
                | set(COUNTRY_ALIASES)
            }
            pres.append(presence_rows(d, cop, ck))
        pres = pd.concat(pres, ignore_index=True)
        pt = (
            pres.groupby(["pid", "cop", "sheet_group", "role"])
            .size()
            .rename("delegates")
            .reset_index()
        )
        pt.to_csv(OUT / "presence.csv", index=False)
        names, leads = triangulate(all_, pres)
        names.to_csv(OUT / "unknowns_triangulated.csv", index=False)
        leads.to_csv(OUT / "unknowns_leads_by_cop.csv", index=False)
        e = names[names.cop.isin(["COP28", "COP29", "COP30"])]
        rec = e[e.party_cops >= 2]
        pd.DataFrame(
            [
                {
                    "scope": "COP28-COP30, Party badges, kind unknown",
                    "organisations": e.pid.nunique(),
                    "delegates": int(e.delegates.sum()),
                    "recurring_organisations": rec.pid.nunique(),
                    "recurring_delegates": int(rec.delegates.sum()),
                }
            ]
        ).to_csv(OUT / "unknowns_distinct.csv", index=False)
        cov = coverage(pres, m)
        cov.to_csv(OUT / "reference_coverage_by_sheet.csv", index=False)
        print(leads.to_string(index=False))
        print(cov.to_string(index=False))


if __name__ == "__main__":
    main(sys.argv[1:])
