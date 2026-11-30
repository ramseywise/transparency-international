"""The consolidated result for every Party delegation: one table and one JSON. PROVISIONAL.

Covers every row of the published Parties and Party overflow sheets. An overflow row whose person
is also on the Party badge of the same delegation is counted once (rule D6, as cleaning.clean).

Each row gets its organisation's labels from, in order:
  1. a classified record from the waves (organisation search + classifier, or the code route),
     joined by org_id for the EU waves (1-5) and by delegation + organisation name as written
     (or one of its other spellings) for the other waves (6 and up). Where several records
     cover one organisation, the latest codebook version wins, then the latest wave;
  2. a name rule (analysis.name_rules): kind only, confidence low or medium, never fossil;
  3. nothing: blank means "not yet assessed". "unknown" means searched and the evidence was not
     enough; "not searched" means left out of the fossil search by choice. Never merged.

Delegates with no organisation get a kind inferred from their functional title or department
(analysis.role_rules) in separate role_* columns, never in org_kind. Business organisations get
the fossil detail (analysis.fossil_detail) in separate columns: tiers 2 inferred "not met" beside
the strict label (rule 5), what a "none found" rests on, what could settle an "unknown", and any
renewable signal (also from renewable words in the stored evidence). None of these feed the
fossil result. Proposed results from rules not yet approved (R-NF, R-T1, R-2) sit beside the strict
label in org_fossil_proposed*. researcher_queue says, for each unknown, whether it is the lead
researcher's (a rule to approve, a decision) or still open (a new search, an agent run).

Every row carries the codebook version and model of its record. Results made under different
versions sit side by side and are labelled; they are not pooled into one figure here.

Writes to outputs/final/ (no names of people):
  delegates_PROVISIONAL.csv             one row per sheet row (no person names): kind_final,
                                        sector_final, fossil_final ("unknown" = applies, not
                                        answered; blank = not applicable, a known non-business)
  organisations_PROVISIONAL.csv         one row per organisation within a delegation, with the
                                        same three columns
  delegations_PROVISIONAL.csv           counts per delegation by kind and by fossil result
  fossil_detail_PROVISIONAL.csv         business counts by fossil section, per codebook version
  organisation_searches_PROVISIONAL.json one entry per searched organisation: identity, labels
                                        with rule and confidence, and the evidence items
                                        (page, URL, quote, date, level)
The organisations table names organisations with a fossil tier: publication-sensitive (rule 7).

Run from unfccc/: PYTHONPATH=src uv run python -I -m analysis.final_dataset
"""
from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd

from analysis import all_progress as A
from analysis import fossil_detail as FD
from analysis import name_rules as N
from analysis import parties_workbook as P
from analysis import reference_kinds as RK
from analysis import person_search as PS
from analysis import role_rules as RR
from analysis import wave_progress as WP
from cleaning.clean import person_key

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "unfcc-full-2026.csv"
BASE = ROOT / "data" / "processed" / "draft-codebook"
# The EU waves (1-5) were built on the EU cleaning's org_ids, so they are joined on that file.
# The all-country delegates.parquet gives one org_id to a generic name across countries
# ("Presidency of the Republic"), which would carry an EU record to another country's body.
DELEGATES = ROOT / "data" / "processed" / "delegates_eu.parquet"
OUT = ROOT / "outputs" / "final"
SHEETS = {"Parties": "Party", "Party overflow": "Party overflow"}
STATUS = "PROVISIONAL: automatic checks only, nothing checked by the expert yet"
ORG_COLS = ("delegation", "organisation", "other_spellings", "party", "overflow", "delegates",
            "org_kind", "org_kind_confidence", "org_kind_rule", "org_business_sector",
            "org_fossil_result", "org_fossil_tiers", "org_fossil_basis", "label_source", "case",
            "codebook_version", "model", "run_date", "next_step",
            "org_fossil_inferred", "org_fossil_inferred_rule", "org_none_basis",
            "org_unknown_settle", "org_renewable_signal", "org_fossil_proposed",
            "org_fossil_proposed_rule", "org_fossil_proposed_basis", "org_queue")
DETAIL_COLS = ORG_COLS[-9:]
# delegates_PROVISIONAL.csv: one row per sheet row, no names of people (rule 8)
DELEGATE_COLS = ("badge", "sheet_row", "delegation", "Home organization", "counted_once",
                 "kind_final", "sector_final", "fossil_final", "kind_counted_from", "org_kind",
                 "org_kind_rule", "label_source", "role_kind", "role_rule", "case",
                 "codebook_version", "model")
ROLE_OUT = ("role_kind", "role_kind_confidence", "role_rule", "role_energy_signal")


def _version(v: str) -> tuple:
    try:
        return tuple(int(x) for x in v.split("."))
    except ValueError:
        return ()


def _load(p: Path):
    return json.loads(p.read_text()) if p.exists() else None


# ---- the sheet rows --------------------------------------------------------------------------

def sheet_rows(path: Path = RAW) -> pd.DataFrame:
    """Parties and Party overflow rows, with badge, sheet_row (1-based within the sheet) and
    counted_once (False for an overflow row whose person is also on the Party badge)."""
    c = pd.read_csv(path, dtype=str, keep_default_na=False, low_memory=False)
    parts = []
    for sheet, badge in SHEETS.items():
        p = c[c["sheet"] == sheet].reset_index(drop=True)
        p.insert(0, "sheet_row", range(1, len(p) + 1))
        p.insert(0, "badge", badge)
        parts.append(p)
    d = pd.concat(parts, ignore_index=True)
    key = [person_key(n, x) for n, x in zip(d["Name"], d["Nominated by"])]
    on_party = {k for k, b in zip(key, d["badge"]) if b == "Party" and k}
    d["counted_once"] = [not (b == "Party overflow" and k in on_party)
                         for k, b in zip(key, d["badge"])]
    d["delegation"] = d["Nominated by"].str.strip()
    return d


# ---- the searched organisations --------------------------------------------------------------

def fossil(a: dict) -> tuple[str, str, str]:
    """(result, tiers met joined by +, basis) from a record's attributes, as the charts count it
    (wave_progress.fossil_key): established labels first, then inferred ones with their basis."""
    key = WP.fossil_key(a)
    head, _, basis = key.partition(":")
    if head == "tier":
        if basis == "established":
            met = [t for t in WP.TIERS if a[t]["label"] == "met"]
        else:
            met = [t for t in WP.TIERS if (a[t].get("inferred") or {}).get("label") == "met"]
        return "tier", " + ".join(met) or "tier not named", basis
    if head == "none":
        return "none found", "", basis
    return "unknown", "", ""


_RANK = {"high": 3, "medium": 2, "low": 1}


def link_status(rec: dict) -> str:
    """The record's status by codebook 6.3, computed by code from the kind of link.

    The classifier prompts of waves 2-12 told the model to copy the evidence (identity) status
    into `status` (prompt point [b2]), so `record_status` says whether the right organisation was
    found, not how settled the fossil link is. This is the 6.3 status, kept beside it (rule 5):
    failed where the look-up failed; abstained where the kind of link is unknown for any other
    reason; confirmed negative for "none established"; otherwise confident where the lowest of
    the link's confidence and the three Q1 confidences is high, else uncertain."""
    a = rec.get("attributes") or {}
    f = a.get("fossil_link_kind") or {}
    if rec.get("status") == "failed" or f.get("unknown_reason") == "lookup failed":
        return "failed"
    if f.get("label") in (None, "unknown"):
        return "abstained"
    if f.get("label") == "none_established":
        return "confirmed negative"
    cs = [x.get("confidence") for x in (f, *(a.get(k) or {} for k in
          ("identity_confidence", "activity_confidence", "rule_confidence")))]
    ranks = [_RANK[c] for c in cs if c in _RANK]
    return "confident" if ranks and min(ranks) == 3 else "uncertain"


def evidence_items(ev: dict) -> list[dict]:
    keep = ("source_url", "page", "quote", "date", "level", "source_type")
    return [{k: e[k] for k in keep if e.get(k) not in (None, "")}
            for e in (ev or {}).get("evidence") or []]


def _attr(x: dict | None) -> dict:
    keep = ("label", "rule", "confidence", "source_url", "quote", "unknown_reason", "inferred")
    return {k: x[k] for k in keep if (x or {}).get(k) not in (None, "", {})}


def case_entry(wave: int, inp: dict, row: dict, rec: dict | None, ev: dict | None,
               t3: dict | None) -> dict:
    """One organisation search: what was found, how it was labelled, and the evidence."""
    e = {"case": inp["case"], "wave": wave, "name_as_written": inp["name"],
         "other_spellings": inp.get("other_spellings") or [],
         "delegations": inp["wave_delegations"],
         "matched_entity": (rec or ev or {}).get("matched_entity") or "",
         "search_status": (ev or {}).get("status") or "",
         "search_note": (ev or {}).get("status_note") or "",
         "searches_run": len((ev or {}).get("searches") or []),
         "evidence": evidence_items(ev), "classified": bool(rec)}
    if rec:
        a = WP.with_tier3(rec["attributes"], t3)
        res, tiers, basis = fossil(a)
        e |= {"codebook_version": rec.get("codebook_version", ""), "model": rec.get("model", ""),
              "run_date": rec.get("run_date", ""), "client": rec.get("client", ""),
              "record_status": rec.get("status", ""), "link_status": link_status(rec),
              "reasoning": rec.get("reasoning", ""),
              "kind": _attr(a["kind"]),
              "business_sector": {k: row[k] for k in row if k.startswith("sector_") and row[k]},
              "fossil": {"result": res, "tiers": tiers, "basis": basis,
                         "link_kind": _attr(a["fossil_link_kind"]),
                         "by_tier": {t: _attr(a[t]) for t in WP.TIERS},
                         "public_body_fossil_role": _attr(a.get("public_body_fossil_role")),
                         "inferred_beside_strict": FD.infer(a, rec.get("codebook_version", ""))},
              "expert_checked": "no"}
    return e


def searches() -> dict:
    """case -> entry, for every wave input with an evidence or classified record."""
    out = {}
    for n in A.waves():
        f = BASE / f"wave{n}"
        t3 = (_load(f / "tier3_run.json") or {}).get("results", {})
        rows = {r["case"]: r for r in WP.rows(n)}
        for inp in json.loads((f / "inputs.json").read_text()):
            rec = _load(f / "classified" / f"{inp['case']}.json")
            ev = _load(f / "evidence" / f"{inp['case']}.json")
            if rec or ev:
                out[inp["case"]] = case_entry(n, inp, rows[inp["case"]], rec, ev,
                                              t3.get(inp["case"])) | {"_input": inp}
    return out


def _rank(e: dict) -> tuple:
    return (e["classified"], _version(e.get("codebook_version", "")), e["wave"])


def case_index(entries: dict) -> tuple[dict, dict]:
    """org_id -> best case; (delegation, normalised name) -> best case."""
    by_org, by_key = defaultdict(list), defaultdict(list)
    for case, e in entries.items():
        inp = e["_input"]
        if inp.get("org_id"):
            by_org[inp["org_id"]].append(case)
        else:
            for d in inp["nominated_by"]:
                for s in [inp["name"], *(inp.get("other_spellings") or [])]:
                    by_key[(d.strip(), N.norm(s))].append(case)
    best = lambda cs: max(cs, key=lambda c: _rank(entries[c]))  # noqa: E731
    return ({k: best(v) for k, v in by_org.items()}, {k: best(v) for k, v in by_key.items()})


# ---- the looser same-delegation key (2026-11-30) --------------------------------------------

_LEGAL = re.compile(r"\b(the|ltd|pty|inc|llc|gte|t a|ta|co)\b")


def loose(name) -> str:
    """Name as a key that ignores what does not change the body: case, accents, brackets, "the",
    legal endings, punctuation and word order ("Ministry of Environment (MoE)" = "Environment
    Ministry of")."""
    s = re.sub(r"\([^)]*\)", " ", N.norm(name))
    s = _LEGAL.sub(" ", re.sub(r"[^a-z ]", " ", s))
    return " ".join(sorted(s.split()))


def loose_index(exact: dict) -> dict:
    """(delegation, loose name) -> value, from a dict keyed by (delegation, normalised name).
    Kept only where every exact key that falls on it gives the same value: a looser key never
    picks between two bodies."""
    vals = defaultdict(set)
    for (d, n), v in exact.items():
        vals[(d, loose(n))].add(json.dumps(v, sort_keys=True, default=str))
    return {k: json.loads(next(iter(v))) for k, v in vals.items() if len(v) == 1 and k[1]}


def _by_name(table: dict, delegation: str, name: str):
    """A "delegation||norm(name)" table entry, by the exact key, else the looser key."""
    hit = table.get(f"{delegation}||{N.norm(name)}")
    if hit is not None:
        return hit
    lk = id(table)
    if _LOOSE.get(lk, (None,))[0] is not table:
        exact = {tuple(k.split("||", 1)): v for k, v in table.items() if "||" in k}
        _LOOSE[lk] = (table, loose_index(exact))
    return _LOOSE[lk][1].get((delegation, loose(name)))


_LOOSE: dict = {}


# ---- labels per row --------------------------------------------------------------------------

def label(row: dict, e: dict | None) -> dict:
    """The organisation's labels for one sheet row."""
    if e and e["classified"]:
        k, f = e["kind"], e["fossil"]
        res, tiers, basis = f["result"], f["tiers"], f["basis"]
        why = P.excluded(k.get("label", ""), row["Home organization"],
                         row.get("Functional title", "")) if res == "unknown" else ""
        if why:
            res, basis = P.EXCLUDED, f"excluded: {why}"
        sec = e["business_sector"].get("sector_group", "")
        return {"org_kind": k.get("label", ""), "org_kind_confidence": k.get("confidence", ""),
                "org_kind_rule": k.get("rule", ""), "org_business_sector": sec,
                "org_fossil_result": res, "org_fossil_tiers": tiers, "org_fossil_basis": basis,
                "label_source": "code route" if e["model"] == "code" else "organisation search",
                "case": e["case"], "codebook_version": e["codebook_version"],
                "model": e["model"], "run_date": e["run_date"],
                "next_step": ("organisation search: kind" if k.get("label") == "unknown" else
                              f"excluded from search: {why}" if why else
                              "organisation search: fossil" if res == "unknown" else "")}
    p = P.label(row, None, None)
    rid = p["label_source"].removeprefix("name rule ").removesuffix(", kind open") if p[
        "label_source"].startswith("name rule") else ""
    out = {"org_kind": p["org_kind"], "org_kind_confidence": p["org_kind_confidence"],
           "org_kind_rule": rid, "org_business_sector": "",
           "org_fossil_result": p["org_fossil_tier"], "org_fossil_tiers": "",
           "org_fossil_basis": p["org_fossil_confidence"], "label_source": p["label_source"],
           "case": "", "codebook_version": "", "model": "", "run_date": "",
           "next_step": p["next_step"]}
    if e:  # evidence gathered, not yet classified
        out |= {"case": e["case"], "next_step": "classify from stored evidence"}
    elif out["org_kind"] in ("", "unknown"):
        ref = _by_name(_ref()["orgs"], row["delegation"], row["Home organization"])
        if ref and ref["kind"]:  # admitted-NGO list, constituency (Ramsey, 2026-11-30)
            out |= {"org_kind": ref["kind"], "org_kind_confidence": ref["confidence"],
                    "org_kind_rule": "", "org_fossil_result": "", "org_fossil_basis": "",
                    "label_source": f"reference list: {ref['source']}", "next_step": ""}
        elif (reg := _by_name(_reg(), row["delegation"], row["Home organization"])):
            # Wikidata "instance of", inferred, low (register_prepass; Ramsey, 2026-11-30)
            out |= {"org_kind": reg["kind"], "org_kind_confidence": "low", "org_kind_rule": "",
                    "label_source": f"register: Wikidata ({reg['url']})",
                    "next_step": "" if reg["kind"] != "business_and_commercial" or reg.get(
                        "commercial_bank") else "organisation search: fossil"}
            if reg["kind"] != "business_and_commercial":
                out |= {"org_fossil_result": "", "org_fossil_basis": ""}
    return out


_REG: dict = {}


def _reg() -> dict:
    """Register kinds of every wave (register_prepass kinds), by "delegation||norm(name)"."""
    if not _REG:
        for p in sorted(BASE.glob("wave*/register_kinds.json")):
            _REG.update({v["key"]: v for v in json.loads(p.read_text()).values()
                         if v.get("key") and v.get("kind")})
    return _REG


_REF: dict = {}


def _ref() -> dict:
    if not _REF:
        _REF.update(RK.load())
    return _REF


def build(path: Path = RAW) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, dict]:
    rows = sheet_rows(path)
    entries = searches()
    by_org, by_key = case_index(entries)
    by_loose = loose_index(by_key)
    eu = pd.read_parquet(DELEGATES, columns=["badge_type", "sheet_row", "org_id"])
    org_of = {(b, int(s)): o for b, s, o in eu.itertuples(index=False) if o}
    labels, used = [], Counter()
    for r in rows.to_dict("records"):
        case = by_org.get(org_of.get((r["badge"], r["sheet_row"]), "")) or by_key.get(
            (r["delegation"], N.norm(r["Home organization"]))) or by_loose.get(
            (r["delegation"], loose(r["Home organization"])))
        e = entries.get(case) if case else None
        labels.append(label(r, e))
        if e and r["counted_once"]:
            used[case] += 1
    lab = pd.DataFrame(labels)
    full = pd.concat([rows[["badge", "sheet_row", "delegation", "Home organization",
                            "counted_once"]], lab], axis=1)
    full = with_status(with_roles(full, rows))
    orgs = with_queue(with_status(with_detail(organisations(full))))
    return full, orgs, delegations(full), {c: entries[c] for c in sorted(used)}


BUSINESS = "business_and_commercial"
STATUS_COLS = ("kind_final", "sector_final", "fossil_final")


def with_status(t: pd.DataFrame) -> pd.DataFrame:
    """Three summary columns beside the detailed ones (rule 5), for reading the whole picture:
      kind_final    the kind as counted, or "unknown" where none is known yet;
      sector_final  the business sector; "unknown" for a business with no sector yet or a body
                    of unknown kind; blank (NaN) for a known non-business body: not applicable;
      fossil_final  the fossil result (tier, none found); "unknown" for a business with no
                    answer yet (unknown, not yet assessed, excluded, cannot be searched) or a body
                    of unknown kind; blank (NaN) for a known non-business body.
    "unknown" never means "no": it means the question applies and is not answered."""
    t = t.copy()
    k = (t["kind_counted"] if "kind_counted" in t else t["org_kind"]).fillna("")
    k = k.where(~k.isin(["", "unknown"]), "unknown")
    t["kind_final"] = k
    open_ = k.isin([BUSINESS, "unknown"])
    sec = t["org_business_sector"].fillna("")
    t["sector_final"] = sec.where((k == BUSINESS) & (sec != ""), "unknown").where(open_)
    res = t["org_fossil_result"].fillna("")
    known = res.isin(["tier", "none found"]) & (k == BUSINESS)
    tiers = t["org_fossil_tiers"].fillna("")
    shown = (res + ": " + tiers).where(tiers != "", res)
    t["fossil_final"] = shown.where(known, "unknown").where(open_)
    return t


def no_org(full: pd.DataFrame) -> pd.Series:
    return (full["label_source"] == "no organisation given") | full["label_source"].str.contains(
        "N-DESC-ROLE")


def with_roles(full: pd.DataFrame, rows: pd.DataFrame) -> pd.DataFrame:
    """role_* columns for rows with no organisation; blank elsewhere. org_kind is untouched."""
    full = full.copy()
    for c in ROLE_OUT:
        full[c] = ""
    m = no_org(full)
    if m.any():
        r = RR.infer(rows.loc[m, ["Functional title", "Department", "delegation", "Relation"]])
        full.loc[m, list(ROLE_OUT)] = r[list(ROLE_OUT)].to_numpy()
        # employer from the admitted-NGO contact list (person lookup, 2026-11-30), where the
        # title or department gave no kind; Home organization stays blank (rule 5)
        persons = _ref()["persons"]
        for i in full.index[m]:
            ref = persons.get(f"{full.at[i, 'badge']}||{full.at[i, 'sheet_row']}")
            if ref and ref["kind"] and not full.at[i, "role_kind"]:
                full.loc[i, ["role_kind", "role_kind_confidence", "role_rule"]] = [
                    ref["kind"], ref["confidence"],
                    f"person lookup: employer {ref['ngo']}, {ref['source']}"]
        # employer found by an outside web-search model, name-checked (person_search,
        # 2026-11-30); confidence low, the pages not re-opened by us
        found = PS.results()
        for i in full.index[m]:
            r = found.get((full.at[i, "badge"], int(full.at[i, "sheet_row"])))
            if r and not full.at[i, "role_kind"]:
                full.loc[i, ["role_kind", "role_kind_confidence", "role_rule"]] = [
                    r["ps_kind"], "low",
                    f"person search: employer {r['employer']}, {r['employer_url']} "
                    f"({r['ps_kind_basis']}; external model, unverified)"]
    return counted_kind(full)


def counted_kind(full: pd.DataFrame) -> pd.DataFrame:
    """kind_counted: the kind used in counts. The organisation's kind where known; for a delegate
    with no organisation, the role rule's kind from the title or department (decided 2026-11-29:
    name-rule and role-rule kinds both count, each on its own line). Beside org_kind and
    role_kind, never over them (rule 5)."""
    full = full.copy()
    role = full["role_kind"].fillna("") if "role_kind" in full else pd.Series("", full.index)
    has_org = ~full["org_kind"].fillna("").isin(["", "unknown"])
    use_role = ~has_org & no_org(full) & (role != "")
    full["kind_counted"] = full["org_kind"].where(has_org, role.where(use_role, ""))
    full["kind_counted_from"] = ""
    full.loc[has_org, "kind_counted_from"] = full.loc[has_org, "label_source"].str.extract(
        r"^(organisation search|code route|name rule|reference list|register)")[0].fillna("organisation record")
    full.loc[use_role, "kind_counted_from"] = "role rule (title or department)"
    looked_up = use_role & full.get("role_rule", pd.Series("", index=full.index)).fillna("").astype(str).str.startswith("person lookup")
    full.loc[looked_up, "kind_counted_from"] = "person lookup (admitted-NGO list)"
    searched = use_role & full.get("role_rule", pd.Series("", index=full.index)).fillna("").astype(str).str.startswith("person search")
    full.loc[searched, "kind_counted_from"] = "person search (external model, unverified)"
    return full


def with_detail(orgs: pd.DataFrame, srows: dict | None = None) -> pd.DataFrame:
    """Fossil detail columns for business organisations with a classified record."""
    orgs = orgs.copy()
    for c in DETAIL_COLS:
        orgs[c] = ""
    srows = FD.sector_rows() if srows is None else srows
    b = (orgs["org_kind"] == "business_and_commercial") & (orgs["case"] != "")
    for i in orgs.index[b]:
        row = orgs.loc[i].to_dict()
        attrs, ev = FD.load(row["case"])
        if attrs is None:
            continue
        d = FD.detail(attrs, ev, srows.get(row["case"]), row)
        inf = d.get("inferred") or {}
        nb = d.get("none") or {}
        orgs.loc[i, list(DETAIL_COLS)] = [
            ("not_met: " + " + ".join(inf)) if inf else "",
            next(iter(inf.values()))["rule"] if inf else "",
            "; ".join(x for x in (nb.get("basis"), nb.get("scope"), nb.get("check")) if x),
            d.get("settle", ""), d.get("renewable", ""),
            *((d.get("proposed") or {}).get(k, "") for k in ("result", "rule", "basis")),
            d.get("queue", "")]
    return orgs


def with_queue(orgs: pd.DataFrame) -> pd.DataFrame:
    """``researcher_queue`` for every organisation whose fossil_final is "unknown": a rule to
    approve or a decision (the lead researcher's), or still open (a new search or an agent run,
    not hers). Blank where fossil_final is known or not applicable."""
    o = orgs.copy()
    q = o["org_queue"].fillna("")
    unk = o["fossil_final"].eq("unknown")
    step = o["next_step"].fillna("")
    biz = o["kind_final"].eq(BUSINESS)
    fill = pd.Series("", index=o.index)
    fill[biz & step.eq("classify from stored evidence")] = "open: classify from stored evidence (agent run)"
    fill[biz & o["case"].fillna("").eq("")] = "open: never searched (kind by name rule only)"
    fill[~biz] = "open: kind unknown, needs a search"
    rest = biz & fill.eq("")
    fill[rest] = "open: " + step[rest].where(step[rest] != "", "no fossil result recorded")
    o["researcher_queue"] = q.where(q != "", fill).where(unk, "")
    return o


def organisations(full: pd.DataFrame) -> pd.DataFrame:
    d = full[full["counted_once"]].copy()
    d["_key"] = d["case"].where(d["case"] != "", d["Home organization"].map(N.norm))
    d["party"] = (d["badge"] == "Party").astype(int)
    d["overflow"] = 1 - d["party"]
    lab = [c for c in ORG_COLS if c not in ("delegation", "organisation", "other_spellings",
                                            "party", "overflow", "delegates", *DETAIL_COLS)]
    # The labels are part of the key: if delegates of one organisation carry different labels
    # (a classified record for some, a name rule for others), they become separate rows, so the
    # kind and fossil totals here equal those at the delegate level (review N-S3, 2026-11-29).
    d[lab] = d[lab].fillna("")
    g = d.groupby(["delegation", "_key", *lab], sort=True)
    o = g.agg(organisation=("Home organization", lambda s: s.mode().iloc[0]),
              other_spellings=("Home organization", lambda s: len(set(s)) - 1),
              party=("party", "sum"), overflow=("overflow", "sum")
              ).reset_index().drop(columns="_key")
    o["delegates"] = o["party"] + o["overflow"]
    return o[[c for c in ORG_COLS if c in o]].sort_values(["delegation", "delegates"], ascending=[True, False])


def _fossil_cell(r) -> str:
    if r["org_kind"] != "business_and_commercial":
        return ""
    return r["org_fossil_result"] or "not yet assessed"


def delegations(full: pd.DataFrame) -> pd.DataFrame:
    d = full[full["counted_once"]].copy()
    d["kind"] = d["org_kind"].replace({"": "not yet assessed"})
    k = pd.crosstab(d["delegation"], d["kind"]).add_prefix("kind: ")
    d["fossil"] = d.apply(_fossil_cell, axis=1)
    f = pd.crosstab(d["delegation"], d["fossil"]).drop(columns="", errors="ignore")
    f = f.add_prefix("business, fossil: ")
    n = d.groupby("delegation").agg(party=("badge", lambda s: int((s == "Party").sum())),
                                    overflow=("badge", lambda s: int((s != "Party").sum())))
    n["delegates"] = n["party"] + n["overflow"]
    r = d[no_org(d)].assign(rk=lambda x: x["role_kind"].replace({"": "none inferred"}))
    rk = pd.crosstab(r["delegation"], r["rk"]).add_prefix("no organisation, role kind: ")
    v = d[d["codebook_version"] != ""].groupby("delegation")["codebook_version"].agg(
        lambda s: "; ".join(f"{x} ({c})" for x, c in sorted(Counter(s).items())))
    return n.join(k).join(f).join(rk).fillna(0).astype(
        {c: int for c in rk.columns}).join(v.rename("codebook_versions")).fillna(
        {"codebook_versions": ""}).reset_index()


def funnel(full: pd.DataFrame) -> pd.DataFrame:
    """The method as counts of delegates: from the sheet rows to a fossil result."""
    n = full[full["counted_once"]]
    no_o = no_org(n)
    org = n[~no_o]
    rk = n.loc[no_o, "role_kind"].replace("", "none inferred").value_counts()
    searched = org["label_source"].isin(["organisation search", "code route"])
    kinded = org[org["org_kind"].isin(["", "unknown"]) == False]  # noqa: E712
    biz = kinded[kinded["org_kind"] == "business_and_commercial"]
    res = biz["org_fossil_result"].replace("", "not yet assessed")
    steps = [
        ("1", "rows on the Parties and Party overflow sheets", len(full)),
        ("1", "overflow rows whose person is also on the Party badge (counted once)",
         int((~full["counted_once"]).sum())),
        ("1", "delegates counted", len(n)),
        ("2", "no organisation given (person lookup: not yet applied)", int(no_o.sum())),
        *[("2", f"no organisation, kind from title or department (role rule): {k}", int(v))
          for k, v in rk.items()],
        ("2", "no organisation, energy or fossil words in title or department",
         int((n.loc[no_o, "role_energy_signal"] != "").sum())),
        ("2", "organisation given", len(org)),
        ("3", "kind from a classified record (organisation search or code route)",
         int((searched & ~org["org_kind"].isin(["", "unknown"])).sum())),
        ("3", "kind from a name rule only", int((org["label_source"].str.startswith("name rule")
                                                & ~org["org_kind"].isin(["", "unknown"])).sum())),
        ("3", "kind from the admitted-NGO list (registration only, not checked)",
         int((org["label_source"].str.startswith("reference list")
              & ~org["org_kind"].isin(["", "unknown"])).sum())),
        ("3", "kind from Wikidata (register, inferred, not checked)",
         int((org["label_source"].str.startswith("register")
              & ~org["org_kind"].isin(["", "unknown"])).sum())),
        ("3", "kind not yet known", int(org["org_kind"].isin(["", "unknown"]).sum())),
        ("2", "kind as counted: from the organisation", int(n["kind_counted_from"].isin(
            ["organisation search", "code route", "name rule", "reference list", "register",
             "organisation record"]).sum())),
        ("2", "kind as counted: from title or department (no organisation)",
         int((n["kind_counted_from"] == "role rule (title or department)").sum())),
        ("2", "kind as counted: from a person lookup (no organisation)",
         int((n["kind_counted_from"] == "person lookup (admitted-NGO list)").sum())),
        ("2", "kind as counted: from a person search (external model, unverified)",
         int((n["kind_counted_from"] == "person search (external model, unverified)").sum())),
        ("2", "kind as counted: none yet", int((n["kind_counted"] == "").sum())),
        ("4", "business by title or department, no organisation (fossil: cannot be searched)",
         int((n["kind_counted_from"].eq("role rule (title or department)")
              & n["kind_counted"].eq("business_and_commercial")).sum())),
        ("4", "not a business (fossil: not searched)", len(kinded) - len(biz)),
        ("4", "business", len(biz)),
        *[("5", f"business, fossil: {k}", int(v)) for k, v in res.value_counts().items()],
    ]
    return pd.DataFrame(steps, columns=["step", "what", "delegates"])


def with_records(orgs: pd.DataFrame, entries: dict) -> pd.DataFrame:
    """Add ``record``: one JSON per organisation, the endnote for its labels.

    Searched (a case): the whole search entry, as in organisation_searches_PROVISIONAL.json
    (identity, searches run, evidence with URL, quote, date and level, reasoning, each label with
    rule and confidence, codebook version, model). Not searched: how the label was made instead
    (name rule, reference list or register), with ``searched: false`` and the next step.
    """
    def one(r) -> str:
        e = entries.get(r["case"]) if r["case"] else None
        if e:
            rec = {"searched": True} | {k: v for k, v in e.items() if k != "_input"}
        else:
            rec = {"searched": False, "label_source": r["label_source"],
                   "kind": {"label": r["org_kind"], "rule": r["org_kind_rule"],
                            "confidence": r["org_kind_confidence"]},
                   "next_step": r["next_step"]}
        return json.dumps(rec, ensure_ascii=False, default=str)
    g = orgs.fillna({"case": "", "label_source": "", "org_kind": "", "org_kind_rule": "",
                     "org_kind_confidence": "", "next_step": ""})
    return orgs.assign(record=[one(r) for r in g.to_dict("records")])


def main() -> None:
    full, orgs, dels, entries = build()
    OUT.mkdir(parents=True, exist_ok=True)
    funnel(full).to_csv(OUT / "funnel_PROVISIONAL.csv", index=False)
    with_records(orgs, entries).to_csv(OUT / "organisations_PROVISIONAL.csv", index=False)
    full[list(DELEGATE_COLS)].to_csv(OUT / "delegates_PROVISIONAL.csv", index=False)
    dels.to_csv(OUT / "delegations_PROVISIONAL.csv", index=False)
    FD.table(orgs.astype({"delegates": str}).fillna(""), FD.sector_rows()).to_csv(
        OUT / "fossil_detail_PROVISIONAL.csv", index=False)
    clean = [{k: v for k, v in e.items() if k != "_input"} for e in entries.values()]
    (OUT / "organisation_searches_PROVISIONAL.json").write_text(json.dumps({
        "status": STATUS,
        "counts": {"organisations": len(clean),
                   "classified": sum(e["classified"] for e in clean),
                   "by_codebook_version": dict(sorted(Counter(
                       e.get("codebook_version", "not classified") for e in clean).items()))},
        "organisations": clean}, ensure_ascii=False, indent=1))
    n = full[full["counted_once"]]
    print(len(full), "rows,", len(n), "delegates counted once,", len(orgs), "organisations,",
          len(clean), "searched")
    print(n["label_source"].str.extract(r"^(organisation search|code route|name rule|no )")[0]
          .fillna("other").value_counts().to_string())
    print(n["codebook_version"].replace("", "(none)").value_counts().to_string())


if __name__ == "__main__":
    main()
