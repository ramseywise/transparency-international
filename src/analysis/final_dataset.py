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
                                        sector_final, fossil_final, renewable_final ("unknown" =
                                        applies, not answered; blank = not applicable, a known
                                        non-business), and review_json: for each, how it was made
                                        (rule or search, confidence, quote, evidence, reasoning)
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
from analysis import external_findings as X
from analysis import fossil_detail as FD
from analysis import gap_fill as GF
from analysis import name_rules as N
from analysis import not_a_body as NB
from analysis import one_pass as OP
from analysis import outside_kinds as OK
from analysis import parties_workbook as P
from analysis import reference_kinds as RK
from analysis import person_search as PS
from analysis import role_rules as RR
from analysis import sector as S
from analysis import wave_progress as WP
from cleaning.clean import person_key

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "unfcc-full-2026.csv"
BASE = ROOT / "data" / "processed" / "draft-codebook"
# Wave cases named after a place, not an organisation (decisions.md, 2026-12-02): early waves
# (W6, W12) built these cases straight from a "Home organization" value that was actually a
# city/country name for Saudi Arabia delegates, blocking the real Department-column match.
PLACE_NAME_CASES = {
    "W6-002", "W6-020", "W12-0068", "W12-0323", "W12-0578", "W12-0579", "W12-0580",
}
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
            "codebook_version", "model", "run_date", "next_step", *OK.COLS, *NB.COLS,
            *GF.KIND_COLS,
            "org_fossil_inferred", "org_fossil_inferred_rule", "org_none_basis",
            "org_unknown_settle", "org_renewable_signal", "org_fossil_proposed",
            "org_fossil_proposed_rule", "org_fossil_proposed_basis", "org_queue")
DETAIL_COLS = ORG_COLS[-9:]
# delegates_PROVISIONAL.csv: one row per sheet row, no names of people (rule 8)
# what is known and what is not, side by side: the summary columns first, then the detail behind
# them (rule 5), then the open question and who answers it. Detail joined from the organisation
# row by case (each case has one set of values).
CASE_COLS = (*DETAIL_COLS, "researcher_queue")
# delegates_PROVISIONAL.csv (Ramsey, 2026-12-01): the imputed values only, one column each, and
# one JSON per delegate (review_json) with how each was made: rule, search, evidence, reasoning,
# confidence. The wide working table stays in memory (delegate_table) for the charts.
DELEGATE_COLS = ("badge", "sheet_row", "delegation", "Home organization", "counted_once",
                 "no_org_given", "identified_by", "kind_final", "sector_final", "sector_inferred",
                 "fossil_final", "renewable_final", "review_json")
ROLE_OUT = ("role_kind", "role_kind_confidence", "role_rule", "role_energy_signal")
# what an accepted person search said about a business employer (2026-12-01): leads from an
# outside model, unverified, used for sector, fossil and renewable only where nothing else is known
PS_OUT = ("ps_sector", "ps_sector_group", "ps_fossil", "ps_fossil_quote", "ps_fossil_url",
          "ps_renewable", "ps_renewable_quote", "ps_renewable_url")
FROM_TIER = "fossil search (tier found; kind inferred as business, B1, low)"
PS_FOSSIL = "lead: fossil link named (person search, unverified)"
PS_RENEWABLE = "renewables named (person search, unverified)"
# an outside model's finding whose page a checker re-opened (analysis.external_findings; Ramsey,
# 2026-12-03). Not a codebook tier: the value says so, and org_fossil_result keeps our own answer.
X_FOSSIL = "outside model: "
X_RENEWABLE = "renewables named (outside model, unverified)"
# the single lookup per organisation (analysis.one_pass; Ramsey, 2026-12-03): fills a gap only,
# and only where code found the quote on the page. Not expert-checked.
OP_FOSSIL = "one pass: "
OP_RENEWABLE = "renewables named (one pass, quote on page)"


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
    attrs_raw = WP.attrs_of(rec)
    if rec and attrs_raw:
        a = WP.with_tier3(attrs_raw, t3)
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


def _snapshot_entries() -> dict:
    """case -> entry, from organisation_searches_PROVISIONAL.json, for waves whose folder on
    disk is gone (data/processed/draft-codebook/wave1-5,7,9,12,15 deleted 2026-12-02, see
    decisions.md). The snapshot keeps the identity, evidence, reasoning, kind and fossil result
    for every case, so none of that work is lost - but it was written with ``_input`` stripped
    out, so this rebuilds a best-effort stand-in for it: ``nominated_by`` becomes the snapshot's
    ``delegations`` (the same list in practice), and ``org_id``/``source`` are left blank, which
    only means case_index falls back to matching by delegation and name rather than org_id, and
    employer_case's person-search join (line ~564) skips these cases rather than matching them."""
    data = _load(OUT / "organisation_searches_PROVISIONAL.json")
    if not data:
        return {}
    out = {}
    for e in data.get("organisations", []):
        e = dict(e)
        e["_input"] = {"case": e["case"], "org_id": "", "name": e["name_as_written"],
                       "other_spellings": e.get("other_spellings") or [],
                       "nominated_by": e["delegations"], "wave_delegations": e["delegations"],
                       "source": ""}
        out[e["case"]] = e
    return out


def searches() -> dict:
    """case -> entry, for every wave input with an evidence or classified record. Waves no
    longer on disk fall back to the consolidated snapshot (_snapshot_entries), so deleting a
    wave folder never drops its organisations from the live pipeline."""
    out = {}
    on_disk = set(A.waves())
    for n in on_disk:
        f = BASE / f"wave{n}"
        t3 = (_load(f / "tier3_run.json") or {}).get("results", {})
        rows = {r["case"]: r for r in WP.rows(n)}
        for inp in json.loads((f / "inputs.json").read_text()):
            rec = _load(f / "classified" / f"{inp['case']}.json")
            ev = _load(f / "evidence" / f"{inp['case']}.json")
            if rec or ev:
                out[inp["case"]] = case_entry(n, inp, rows[inp["case"]], rec, ev,
                                              t3.get(inp["case"])) | {"_input": inp}
    for case, e in _snapshot_entries().items():
        if e.get("wave") not in on_disk:
            out.setdefault(case, e)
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
            out |= _left_out(ref["kind"], row)
        elif (reg := _by_name(_reg(), row["delegation"], row["Home organization"])):
            # Wikidata "instance of", inferred, low (register_prepass; Ramsey, 2026-11-30)
            out |= {"org_kind": reg["kind"], "org_kind_confidence": "low", "org_kind_rule": "",
                    "label_source": f"register: Wikidata ({reg['url']})",
                    "next_step": "" if reg["kind"] != "business_and_commercial" or reg.get(
                        "commercial_bank") else "organisation search: fossil"}
            if reg["kind"] != "business_and_commercial":
                out |= {"org_fossil_result": "", "org_fossil_basis": ""}
                out |= _left_out(reg["kind"], row)
    return out


def _left_out(kind: str, row: dict) -> dict:
    """A non-business kind from a reference list or register: left out of the sector and fossil
    search like one from a name rule, so its fossil cell says "not searched" (never a finding)."""
    why = P.excluded(kind, row["Home organization"], row.get("Functional title", ""))
    return {"org_fossil_result": P.EXCLUDED, "org_fossil_basis": f"excluded: {why}",
            "next_step": f"excluded from search: {why}"} if why else {}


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
    records, cases, fixed = rows.to_dict("records"), [], []
    for r in records:
        # "Department" fallback (2026-12-02, decisions.md): a few Saudi Arabia wave cases
        # (W6/W12) were created from a Home organization value that is a place name, not an
        # organisation ("Riyadh", "Dammam", ...), which otherwise matches before the real
        # organisation recorded in Department is ever tried. Skip only those known place-name
        # cases, then fall back to a Department-column match.
        home_case = (by_key.get((r["delegation"], N.norm(r["Home organization"])))
                     or by_loose.get((r["delegation"], loose(r["Home organization"]))))
        if home_case in PLACE_NAME_CASES:
            home_case = None
        home_case = NB.department_case(
            r["Home organization"], home_case,
            by_key.get((r["delegation"], N.norm(r["Department"])))
            or by_loose.get((r["delegation"], loose(r["Department"]))), entries)
        by_id = by_org.get(org_of.get((r["badge"], r["sheet_row"]), ""))
        case = (by_id
                or home_case
                or by_key.get((r["delegation"], N.norm(r["Department"])))
                or by_loose.get((r["delegation"], loose(r["Department"]))))
        cases.append(case)
        fixed.append(bool(by_id))
    cases = GF.spelling_cases(
        [r["delegation"] for r in records], [r["Home organization"] for r in records], cases,
        [label(r, entries.get(c) if c else None)["org_kind"] for r, c in zip(records, cases)],
        fixed, entries, _rank)
    for r, case in zip(records, cases):
        e = entries.get(case) if case else None
        labels.append(label(r, e))
        if e and r["counted_once"]:
            used[case] += 1
    lab = pd.DataFrame(labels)
    full = pd.concat([rows[["badge", "sheet_row", "delegation", "Home organization",
                            "counted_once"]], lab], axis=1)
    full = OK.apply(with_roles(full, rows, by_key, entries), rows)
    full = with_status(GF.held_kinds(
        NB.route(NB.infer(full), rows, by_key, by_loose, loose), rows, entries))
    for case in full.loc[full["counted_once"], "role_rule"].str.extract(
            r"^department search (\S+):")[0].dropna():
        used[case] += 1
    for case in full.loc[full["counted_once"], "role_rule"].str.extract(EMPLOYER_SEARCH)[
            0].dropna():
        used[case] += 1
    orgs = with_queue(GF.sectors(with_one_pass(OP.columns(with_external(X.columns(
        with_status(with_detail(organisations(full)))))))))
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
    if "kind_counted" not in t and "kind_outside" in t:   # organisation rows: as on the delegates
        k = k.where(~k.isin(["", "unknown"]) | (t["kind_outside"].fillna("") == ""),
                    t["kind_outside"])
    inferred = t["kind_inferred"].fillna("") if "kind_inferred" in t else pd.Series("", t.index)
    if "kind_counted" not in t:
        k = k.where(~k.isin(["", "unknown"]) | (inferred == ""), inferred)
    held = t["kind_held"].fillna("") if "kind_held" in t else pd.Series("", t.index)
    if "kind_counted" not in t:
        k = k.where(~k.isin(["", "unknown"]) | (held == ""), held)
    k = k.where(~k.isin(["", "unknown"]), "unknown")
    # a kind written out in words by a search ("Business and commercial", "civil society and
    # other non-state") is the same kind: one spelling in kind_final, the original stays in its
    # own column
    k = k.map(lambda v: v.strip().lower().replace("-", "_").replace(" ", "_"))
    res =t["org_fossil_result"].fillna("")
    # a body of unknown kind whose search found a fossil tier is a business (2026-12-01): only a
    # company or a state-owned company (B1) produces, sells or carries fossil fuels. Beside
    # org_kind, never over it (rule 5); "none found" settles nothing about kind.
    from_tier = (k == "unknown") & (res == "tier")
    k = k.where(~from_tier, BUSINESS)
    t["kind_final"] = k
    if "kind_counted" in t:
        t.loc[from_tier, "kind_counted"] = BUSINESS
        t.loc[from_tier, "kind_counted_from"] = FROM_TIER
    open_ = k.isin([BUSINESS, "unknown"])
    sec = t["org_business_sector"].fillna("")
    ps_sec = t["ps_sector_group"].fillna("") if "ps_sector_group" in t else pd.Series("", t.index)
    sec = sec.where(sec != "", ps_sec)
    t["sector_final"] = sec.where((k == BUSINESS) & (sec != ""), "unknown").where(open_)
    # a kind read from the name of a body never identified cannot carry a "none found"
    known = res.isin(["tier", "none found"]) & (k == BUSINESS) & (inferred == "") & (held == "")
    tiers = t["org_fossil_tiers"].fillna("")
    shown = (res + ": " + tiers).where(tiers != "", res)
    ps_f = t["ps_fossil"].fillna("") if "ps_fossil" in t else pd.Series("", t.index)
    shown = shown.where(known, PS_FOSSIL)
    known = known | ((k == BUSINESS) & (ps_f == "yes"))
    t["fossil_final"] = shown.where(known, "unknown").where(open_)
    t["sector_inferred"] = sector_from_tier(t["sector_final"], res, tiers)
    return t


def with_external(t: pd.DataFrame) -> pd.DataFrame:
    """fossil_final from an outside model's finding (X.COLS) where our own search set no tier:
    "outside model: tier_1 (unverified)". Only for a business or a body of unknown kind; our own
    tier stays; org_fossil_result is not touched (rule 5)."""
    if not {"org_fossil_external", "fossil_final", "kind_final"} <= set(t.columns):
        return t
    t = t.copy()
    x = t["org_fossil_external"].fillna("")
    ours = t["fossil_final"].fillna("").str.startswith("tier")
    use = (x != "") & t["kind_final"].isin([BUSINESS, "unknown"]) & ~ours
    t.loc[use, "fossil_final"] = x[use].str.replace("fossil link: ", X_FOSSIL) + " (unverified)"
    return t


SECTOR_FROM_TIER = (("tier_1", "fossil"), ("tier_2", "electricity"), ("tier_3", "finance"))


def sector_from_tier(sector: pd.Series, res: pd.Series, tiers: pd.Series) -> pd.Series:
    """Beside sector_final, never over it (rule 5; Ramsey 2026-12-01, PROVISIONAL, not approved):
    where the sector is unknown or only a holding / head office code (70.1, activity not said;
    Ramsey 2026-12-01) and the organisation fits a fossil tier, the sector group the tier
    implies - tier 1 fossil production, tier 2 a utility (electricity), tier 3 finance. Blank
    where the sector is known or no tier is met. A group, not a register code; low confidence."""
    out = pd.Series(pd.NA, index=sector.index, dtype="object")
    gap = sector.isin(["unknown", "holding"]) & (res == "tier")
    for tier, group in reversed(SECTOR_FROM_TIER):   # tier 1 wins over tier 2 over tier 3
        out = out.where(~(gap & tiers.str.contains(tier, regex=False)), group)
    return out


def no_org(full: pd.DataFrame) -> pd.Series:
    return (full["label_source"] == "no organisation given") | full["label_source"].str.contains(
        "N-DESC-ROLE")


def with_roles(full: pd.DataFrame, rows: pd.DataFrame, by_key: dict | None = None,
               entries: dict | None = None) -> pd.DataFrame:
    """role_* columns for rows with no organisation; blank elsewhere. org_kind is untouched."""
    full = full.copy()
    for c in (*ROLE_OUT, *PS_OUT):
        full[c] = ""
    m = no_org(full)
    if m.any():
        r = RR.infer(rows.loc[m, ["Functional title", "Department", "delegation", "Relation"]])
        full.loc[m, list(ROLE_OUT)] = r[list(ROLE_OUT)].to_numpy()
        # organisation named in the Department column, searched and classified (wave 13,
        # 2026-11-30); joined by delegation and name, where the title or department gave no kind
        for i in full.index[m] if by_key and entries else []:
            case = by_key.get((rows.at[i, "delegation"], N.norm(rows.at[i, "Department"])))
            e = entries.get(case) if case else None
            if not (e and e["classified"]) or full.at[i, "role_kind"]:
                continue
            k = e["kind"].get("label", "")
            if k and k != "unknown":
                full.loc[i, ["role_kind", "role_kind_confidence", "role_rule"]] = [
                    k, e["kind"].get("confidence", ""), f"department search {case}: {k}"]
            else:
                full.at[i, "role_rule"] = f"department search {case}: kind unknown"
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
        found, by_loose = PS.results(), None
        for i in full.index[m]:
            r = found.get((full.at[i, "badge"], int(full.at[i, "sheet_row"])))
            if r and not full.at[i, "role_kind"]:
                full.loc[i, ["role_kind", "role_kind_confidence", "role_rule"]] = [
                    r["ps_kind"], "low",
                    f"person search: employer {r['employer']}, {r['employer_url']} "
                    f"({r['ps_kind_basis']}; external model, unverified)"]
                if r["ps_kind"] == BUSINESS:
                    full.loc[i, list(PS_OUT)] = ps_leads(r)
                if by_key and entries:
                    by_loose = by_loose if by_loose is not None else loose_index(by_key)
                    employer_case(full, i, rows.at[i, "delegation"], r["employer"], by_key, by_loose,
                                  entries)
            elif r and full.at[i, "role_kind"] == BUSINESS and \
                    not full.at[i, "role_rule"].startswith(("person ", "department search")):
                # business by a title or department rule, then person-searched (2026-12-01): the
                # kind and its confidence stay; the employer adds sector and energy leads only
                same = r["ps_kind"] == BUSINESS
                full.at[i, "role_rule"] += (
                    f"; person search: employer {r['employer']}, {r['employer_url']} "
                    + ("" if same else f"says {r['ps_kind']}, kind not changed ")
                    + "(external model, unverified)")
                if same:
                    full.loc[i, list(PS_OUT)] = ps_leads(r)
                    if by_key and entries:
                        by_loose = by_loose if by_loose is not None else loose_index(by_key)
                        employer_case(full, i, rows.at[i, "delegation"], r["employer"], by_key,
                                      by_loose, entries, keep_kind=True)
    return counted_kind(full)


EMPLOYER_SEARCH = re.compile(r"; employer search (\S+):")


def employer_case(full: pd.DataFrame, i, d: str, employer: str, by_key: dict, by_loose: dict,
                  entries: dict,
                  keep_kind: bool = False) -> None:
    """The organisation search of an employer the person search named (wave 15, 2026-12-01),
    joined by delegation and employer name, only to cases opened from the person search. The
    kind, sector and a fossil tier found by our own search replace the outside model's leads;
    "none found" and failed searches carry nothing, so fossil stays unknown. The link from the
    delegate to the employer is still the outside model's, so the confidence stays low and the
    rule still starts with "person search". Home organization stays blank (rule 5)."""
    case = by_key.get((d, N.norm(employer))) or by_loose.get((d, loose(employer)))
    e = entries.get(case) if case else None
    if not e or not str(e["_input"].get("source", "")).startswith("person search"):
        return
    k = e["kind"].get("label", "") if e["classified"] else ""
    known = bool(k) and k != "unknown"
    full.at[i, "role_rule"] += f"; employer search {case}: {k if known else 'kind unknown'}"
    if not known or (keep_kind and k != BUSINESS):
        return
    full.at[i, "role_kind"] = k
    if k != BUSINESS:
        full.loc[i, list(PS_OUT)] = ""
        return
    g = e["business_sector"].get("sector_group", "")
    if g and g != "unknown":
        full.at[i, "ps_sector_group"] = g
    f = e["fossil"]
    hit = next((a for a in f["by_tier"].values() if a.get("quote") and a.get("source_url")),
               None) if f["result"] == "tier" else None
    if hit:
        full.loc[i, ["ps_fossil", "ps_fossil_quote", "ps_fossil_url"]] = [
            "yes", hit["quote"], hit["source_url"]]


def _yes(x) -> bool:
    return str(x or "").strip().lower() == "yes"


def ps_leads(r: dict) -> list[str]:
    """PS_OUT values from one accepted person-search row about a business employer. The sector
    group is set by the same word match as for searched organisations (sector.sector) on the
    model's sector words; words with no match leave the group blank (sector stays unknown).
    A fossil or renewable "yes" counts only with a quote and a page."""
    words = str(r.get("sector") or "").strip()
    g = S.sector("", {"evidence": [{"quote": words, "source_url": r.get("employer_url", "")}]},
                 None)["group"] if words and words.lower() != "unknown" else ""
    fy = _yes(r.get("fossil_link")) and r.get("fossil_quote") and r.get("fossil_url")
    ry = _yes(r.get("renewable_link")) and r.get("renewable_quote") and r.get("renewable_url")
    return [words, "" if g == "unknown" else g,
            "yes" if fy else "", r.get("fossil_quote", "") if fy else "",
            r.get("fossil_url", "") if fy else "",
            "yes" if ry else "", r.get("renewable_quote", "") if ry else "",
            r.get("renewable_url", "") if ry else ""]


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
    dept = use_role & full.get("role_rule", pd.Series("", index=full.index)).fillna("").astype(str).str.startswith("department search")
    full.loc[dept, "kind_counted_from"] = "organisation search (department)"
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
        srow = srows.get(row["case"])
        if attrs is None:   # wave folder gone: read back from the consolidated search file
            attrs, ev, srow = FD.snapshot_load(row["case"])
        if attrs is None:
            orgs.loc[i, "org_renewable_signal"] = FD.snapshot_renewable(row["case"])
            continue
        d = FD.detail(attrs, ev, srow, row)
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
    d["_key"] = d["case"].where(d["case"] != "", d["Home organization"].map(GF.key))
    looked_up = set(OP.load())
    d["party"] = (d["badge"] == "Party").astype(int)
    d["overflow"] = 1 - d["party"]
    lab = [c for c in ORG_COLS if c not in ("delegation", "organisation", "other_spellings",
                                            "party", "overflow", "delegates", *DETAIL_COLS)]
    # The labels are part of the key: if delegates of one organisation carry different labels
    # (a classified record for some, a name rule for others), they become separate rows, so the
    # kind and fossil totals here equal those at the delegate level (review N-S3, 2026-11-29).
    d[lab] = d[lab].fillna("")
    g = d.groupby(["delegation", "_key", *lab], sort=True)
    names = {}   # the spelling a single look-up was made for, else the commonest
    for k, part in g:
        s = part["Home organization"]
        had = [x for x in [*s.mode(), *sorted(set(s))] if OP.key(k[0], x) in looked_up]
        names[k] = had[0] if had else s.mode().iloc[0]
    o = g.agg(other_spellings=("Home organization", lambda s: len(set(s)) - 1),
              party=("party", "sum"), overflow=("overflow", "sum")
              )
    o.insert(0, "organisation", pd.Series(names).reindex(o.index))
    o = o.reset_index().drop(columns="_key")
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
        *[("2", f"kind as counted: from an {s}", int((n["kind_counted_from"] == s).sum()))
          for s in (OK.LOOKED_UP, OK.OUTSIDE)],
        ("2", f"kind as counted: from a {NB.NAME_RULE}",
         int((n["kind_counted_from"] == NB.NAME_RULE).sum())),
        ("2", f"kind as counted: from a {OK.RULING}",
         int((n["kind_counted_from"] == OK.RULING).sum())),
        *[("2", f"kind as counted: from {s}", int((n["kind_counted_from"] == s).sum()))
          for s in (*GF.RULE_METHODS, GF.M_QUOTE)],
        ("2", "kind as counted: none yet", int((n["kind_counted"] == "").sum())),
        ("4", "business by title or department, no organisation (fossil: cannot be searched)",
         int((n["kind_counted_from"].eq("role rule (title or department)")
              & n["kind_counted"].eq("business_and_commercial")).sum())),
        ("4", "not a business (fossil: not searched)", len(kinded) - len(biz)),
        ("4", "business", len(biz)),
        *[("5", f"business, fossil: {k}", int(v)) for k, v in res.value_counts().items()],
    ]
    return pd.DataFrame(steps, columns=["step", "what", "delegates"])


RULE_FROM = (OK.RULING, "name rule", "role rule (title or department)", "register", "reference list",
             "person lookup (admitted-NGO list)", NB.NAME_RULE, *GF.RULE_METHODS)
WEB_FROM = ("organisation search", "code route", "organisation record",
            "organisation search (department)", "person search (external model, unverified)",
            OK.LOOKED_UP, OK.OUTSIDE, GF.M_QUOTE)


def identified_by(full: pd.DataFrame) -> pd.Series:
    """Where each delegate stands in the countdown (Ramsey, 2026-11-30). A delegate left out of
    the search by a service role (interpretation, security, protocol...) counts as settled by rule,
    though its kind stays blank: the role rule decides it is not searched, not what it is."""
    src = full["kind_counted_from"].fillna("")
    step = full["next_step"].fillna("").astype(str)
    rr = full["role_rule"].fillna("").astype(str)
    out = pd.Series("", index=full.index)
    out[src.isin(RULE_FROM)] = "1 identified by rule"
    out[(out == "") & step.str.startswith("excluded from search")] = "1 identified by rule"
    out[src.isin(WEB_FROM)] = "2 identified by web search"
    # a searched name that is no organisation: the search still to do is another one
    redo = (step == NB.DEPT_STEP) | ((step == NB.PERSON_STEP) & (full["case"].fillna("") != ""))
    rest = (out == "") & ~redo
    out[rest & ((full["case"].fillna("") != "") | rr.str.contains("kind unknown")
                | step.eq(OK.NOT_FOUND_STEP))] = \
        "3 searched, still unknown"
    out[(out == "") & step.str.startswith("person search") & ps_searched(full)] = \
        "3 searched, still unknown"
    out[(out == "") & step.str.startswith("person search")] = "5 needs person search"
    out[out == ""] = "4 needs organisation search"
    return out


def ps_searched(full: pd.DataFrame) -> pd.Series:
    """True where a person search answered the row with no accepted kind (person_search.searched)."""
    if not {"badge", "sheet_row"} <= set(full.columns):
        return pd.Series(False, index=full.index)
    done = PS.searched()
    return pd.Series([(b, int(s)) in done for b, s in zip(full["badge"], full["sheet_row"])],
                     index=full.index)


def countdown(full: pd.DataFrame) -> pd.DataFrame:
    n = full[full["counted_once"]]
    b = identified_by(n)
    detail = n["kind_counted_from"].fillna("").where(
        n["kind_counted_from"].fillna("") != "",
        n["next_step"].fillna("").astype(str).str.replace(r"^excluded from search: .*",
                                                          "left out by role", regex=True))
    detail[(b == "3 searched, still unknown") & ps_searched(n)
           & n["next_step"].fillna("").astype(str).str.startswith("person search")] = \
        "person search: no employer found"
    t = pd.DataFrame({"bucket": b, "detail": detail}).value_counts().rename("delegates")
    return t.reset_index().sort_values(["bucket", "delegates"], ascending=[True, False])


def delegate_table(full: pd.DataFrame, orgs: pd.DataFrame) -> pd.DataFrame:
    """The delegate rows with identified_by, no_org_given and the case detail joined."""
    o = orgs[orgs["case"].fillna("") != ""].drop_duplicates("case")
    d = full.drop(columns=[c for c in CASE_COLS if c in full]).merge(
        o[["case", *CASE_COLS]], on="case", how="left")
    d = d.assign(identified_by=identified_by(d), no_org_given=no_org(d))
    d = GF.sectors(with_one_pass(external_cols(with_external(external_cols(d, orgs)), orgs, OP.COLS)))
    return d.assign(renewable_final=renewable_final(d))


def with_one_pass(t: pd.DataFrame) -> pd.DataFrame:
    """Fill the gaps from the single lookup (Ramsey, 2026-12-03: the latest codebook's rules
    first, then any evidence held): fossil_final only where it is still "unknown" for a business,
    and only from a record whose quote code found on its page. The lookup's own answer stays in
    org_onepass_fossil, and nothing of ours is replaced (rule 5)."""
    if not {"org_onepass_fossil", "fossil_final", "kind_final"} <= set(t.columns):
        return t
    t = t.copy()
    x = t["org_onepass_fossil"].fillna("")
    use = x.isin(["tier_1", "tier_2", "tier_3", "none_found"]) & (t["kind_final"] == BUSINESS) \
        & (t["fossil_final"] == "unknown")
    t.loc[use, "fossil_final"] = OP_FOSSIL + x[use].str.replace("none_found", "none found")
    return t


def external_cols(d: pd.DataFrame, orgs: pd.DataFrame, cols=X.COLS) -> pd.DataFrame:
    """cols (X.COLS, or OP.COLS) on the delegate rows, from the organisation row: by case, or by delegation and
    the organisation's normalised name where it was never searched."""
    cols = list(cols)
    d = d.drop(columns=[c for c in cols if c in d])
    if not set(cols) <= set(orgs.columns):
        return d.assign(**{c: "" for c in cols})
    o = orgs[(orgs[cols].fillna("") != "").any(axis=1)].fillna("")
    by = {(r["delegation"], r["case"] or GF.key(r["organisation"])): [r[c] for c in cols]
          for r in o.to_dict("records")}
    keys = zip(d["delegation"], d["case"].fillna(""), d["Home organization"].fillna(""))
    vals = [by.get((g, c or GF.key(h)), [""] * len(cols)) for g, c, h in keys]
    return d.assign(**dict(zip(cols, zip(*vals)))) if len(d) else d.assign(
        **{c: "" for c in cols})


def renewable_final(d: pd.DataFrame) -> pd.Series:
    """A renewable signal beside the fossil result (never feeding it), for business delegates:
    "renewables named" (a 2B-S-only utility, sector D35.1R, or renewables named as fuels),
    "renewable word in evidence" (a word only, low), "no signal in stored evidence" (searched,
    nothing found: not a finding of no renewable activity), "unknown" (business never searched or
    a body of unknown kind). Blank for a known non-business, as sector_final and fossil_final."""
    s = d["org_renewable_signal"].fillna("").astype(str)
    biz = d["kind_final"] == BUSINESS
    searched = d["case"].fillna("") != ""
    out = pd.Series("unknown", index=d.index)
    if "kind_inferred" in d:   # searched, but the body was never identified
        searched &= d["kind_inferred"].fillna("") == ""
    if "kind_held" in d:
        searched &= d["kind_held"].fillna("") == ""
    out[searched & biz] = "no signal in stored evidence"
    out[biz & s.str.startswith("renewable word")] = "renewable word in evidence"
    out[biz & (s != "") & ~s.str.startswith("renewable word")] = "renewables named"
    if "ps_renewable" in d:
        out[biz & (d["ps_renewable"].fillna("") == "yes")] = PS_RENEWABLE
    if "org_renewable_external" in d:   # ours, where we named renewables, stays
        out[biz & (d["org_renewable_external"].fillna("") != "") & (out != "renewables named")] = \
            X_RENEWABLE
    if "org_onepass_renewable" in d:   # fills a gap only
        out[biz & (d["org_onepass_renewable"].fillna("") == "yes")
            & out.isin(["unknown", "no signal in stored evidence"])] = OP_RENEWABLE
    return out.where(d["kind_final"].isin([BUSINESS, "unknown"]))


def _s(x) -> str:
    return "" if x is None or x != x else str(x)


def _drop_empty(x: dict) -> dict:
    return {k: v for k, v in x.items() if v not in ("", None, [], {})}


def review_record(r: dict, entries: dict) -> dict:
    """How each imputed value of one delegate was made, for the expert's review.

    kind, sector, fossil, renewable: value, method (rule or search), rule, confidence, and the
    quote and page the label rests on. search, reasoning and evidence: the organisation search
    behind them (identity, searches run, every evidence item with URL, quote, date and level),
    shared by the labels from that search. role: the title or department rule, for a delegate
    with no organisation. Nothing here is checked by the expert."""
    case = _s(r.get("case"))
    m = re.match(r"^department search (\S+):", _s(r.get("role_rule")))
    e = entries.get(case or (m.group(1) if m else "")) or {}
    cl = bool(e.get("classified"))
    how = _s(r.get("kind_counted_from")) or ("left out by role" if _s(r.get("next_step")).startswith(
        "excluded from search") else "none yet")
    from_role = how.startswith(("role rule", "person", "organisation search (department)"))
    kind = {"value": _s(r.get("kind_final")), "method": how,
            "label_source": _s(r.get("label_source")),
            "rule": _s(r.get("role_rule")) if from_role else _s(r.get("org_kind_rule")),
            "confidence": _s(r.get("role_kind_confidence")) if from_role
            else _s(r.get("org_kind_confidence"))}
    if cl and not from_role:
        kind |= {k: v for k, v in e["kind"].items() if k in ("quote", "source_url",
                                                               "unknown_reason")}
    if how in (OK.LOOKED_UP, OK.OUTSIDE):
        kind |= {"quote": _s(r.get("kind_outside_quote")),
                 "source_url": _s(r.get("kind_outside_url")), "rule": "", "confidence": "low"}
    if how == NB.NAME_RULE:
        kind |= {"rule": _s(r.get("kind_inferred_rule")), "quote": "", "source_url": "",
                 "confidence": _s(r.get("kind_inferred_confidence")),
                 "stored_search_result": _s(r.get("org_kind"))}
    if how.startswith(GF.PREFIX):
        kind |= _drop_empty({"taken_from": _s(r.get("kind_held_taken_from"))}) | {
            "rule": _s(r.get("kind_held_rule")), "quote": _s(r.get("kind_held_quote")),
            "source_url": _s(r.get("kind_held_url")),
            "confidence": _s(r.get("kind_held_confidence")),
            "stored_search_result": _s(r.get("org_kind"))}
        kind.pop("unknown_reason", None)
    biz = r.get("kind_final") == BUSINESS
    bs = e.get("business_sector") or {}
    sector = {"value": _s(r.get("sector_final")),
              "method": ("not applicable: not a business" if not _s(r.get("sector_final")) else
                         _s(r.get("sector_final_from")) if _s(r.get("sector_final_from")) else
                         "set by code from the search evidence" if bs else
                         "word match on the person search's sector words (unverified)"
                         if _s(r.get("ps_sector_group")) and biz else
                         "searched, no sector found" if cl and biz else
                         "kind unknown" if not biz else "never searched"),
              "group": bs.get("sector_group", ""), "basis": bs.get("sector_basis", ""),
              "confidence": bs.get("sector_confidence", ""), "word": bs.get("sector_word", ""),
              "source_url": bs.get("sector_source", ""),
              "inferred": _drop_empty({"value": _s(r.get("sector_inferred")),
                                       "method": _s(r.get("sector_inferred_from"))
                                       if _s(r.get("sector_inferred_from")) else
                                       "implied by the fossil tier (tier 1 fossil, "
                                                 "tier 2 electricity, tier 3 finance); proposed "
                                                 "2026-12-01, not approved; low"
                                       if _s(r.get("sector_inferred")) else ""})}
    f = e.get("fossil") or {}
    step = _s(r.get("next_step"))
    fossil = {"value": _s(r.get("fossil_final")),
              "method": ("not applicable: not a business" if not biz and r.get(
                  "kind_final") != "unknown" else
                         "kind unknown" if not biz else
                         f"left out of the search: {step.split(': ', 1)[-1]}"
                         if step.startswith("excluded") else
                         "outside model's finding, page re-opened by a checker; not a codebook "
                         "tier, not expert-checked" if _s(r.get("fossil_final")).startswith(X_FOSSIL)
                         else
                         "single lookup (org-lookup), quote found on the page by code; not "
                         "expert-checked" if _s(r.get("fossil_final")).startswith(OP_FOSSIL)
                         else
                         f"search + classifier (codebook {e.get('codebook_version', '?')})"
                         if cl else "person search lead (external model, unverified)"
                         if _s(r.get("ps_fossil")) else "never searched"),
              "result": _s(r.get("org_fossil_result")), "tiers": _s(r.get("org_fossil_tiers")),
              "basis": _s(r.get("org_fossil_basis")),
              "link_kind": f.get("link_kind") or {}, "by_tier": f.get("by_tier") or {},
              "public_body_fossil_role": f.get("public_body_fossil_role") or {},
              "inferred_beside_strict": _s(r.get("org_fossil_inferred")),
              "inferred_rule": _s(r.get("org_fossil_inferred_rule")),
              "none_found_rests_on": _s(r.get("org_none_basis")),
              "proposed": _drop_empty({"result": _s(r.get("org_fossil_proposed")),
                                       "rule": _s(r.get("org_fossil_proposed_rule")),
                                       "basis": _s(r.get("org_fossil_proposed_basis")),
                                       "status": "rule not yet approved"
                                       if _s(r.get("org_fossil_proposed")) else ""}),
              "what_would_settle": _s(r.get("org_unknown_settle")),
              "researcher_queue": _s(r.get("researcher_queue")), "next_step": step}
    if _s(r.get("ps_sector")):
        sector["person_search_words"] = _s(r.get("ps_sector"))
    if _s(r.get("ps_fossil")):
        fossil["person_search"] = {"quote": _s(r.get("ps_fossil_quote")),
                                   "source_url": _s(r.get("ps_fossil_url")),
                                   "status": "external model, unverified; not a tier"}
    renewable = {"value": _s(r.get("renewable_final")),
                 "signal": _s(r.get("org_renewable_signal")),
                 "person_search": _drop_empty({"quote": _s(r.get("ps_renewable_quote")),
                                               "source_url": _s(r.get("ps_renewable_url"))}),
                 "note": "beside the fossil result, never feeding it"}
    ext = _drop_empty({"quote": _s(r.get("org_external_quote")),
                       "source_url": _s(r.get("org_external_url")),
                       "page_check": _s(r.get("org_external_check")),
                       "source": _s(r.get("org_external_source"))})
    if _s(r.get("org_fossil_external")):
        fossil["outside_model"] = {"finding": _s(r.get("org_fossil_external"))} | ext
    if _s(r.get("org_renewable_external")):
        renewable["outside_model"] = {"finding": _s(r.get("org_renewable_external"))} | ext
    if _s(r.get("org_onepass_check")):
        fossil["one_pass"] = _drop_empty({
            "finding": _s(r.get("org_onepass_fossil")), "sector": _s(r.get("org_onepass_sector")),
            "renewable": _s(r.get("org_onepass_renewable")),
            "quote": _s(r.get("org_onepass_quote")), "source_url": _s(r.get("org_onepass_url")),
            "page_check": _s(r.get("org_onepass_check"))})
    out = {"expert_checked": "no", "kind": _drop_empty(kind), "sector": _drop_empty(sector),
           "fossil": _drop_empty(fossil), "renewable": _drop_empty(renewable)}
    if r.get("no_org_given"):
        out["role"] = _drop_empty({"kind": _s(r.get("role_kind")),
                                   "confidence": _s(r.get("role_kind_confidence")),
                                   "rule": _s(r.get("role_rule")),
                                   "energy_signal": _s(r.get("role_energy_signal"))})
    if e:
        out["search"] = _drop_empty({k: e.get(k) for k in (
            "case", "wave", "name_as_written", "matched_entity", "search_status", "search_note",
            "searches_run", "classified", "record_status", "link_status", "codebook_version",
            "model", "run_date", "client")})
        out["reasoning"] = e.get("reasoning", "")
        out["evidence"] = e.get("evidence") or []
    return _drop_empty(out)


def review_table(d: pd.DataFrame, entries: dict) -> pd.DataFrame:
    """delegates_PROVISIONAL.csv: the imputed columns and review_json, one row per sheet row."""
    js = [json.dumps(review_record(r, entries), ensure_ascii=False, default=str)
          for r in d.to_dict("records")]
    return d.assign(review_json=js)[list(DELEGATE_COLS)]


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
    full = delegate_table(full, orgs)
    review_table(full, entries).to_csv(
        OUT / "delegates_PROVISIONAL.csv", index=False)
    cd = countdown(full)
    cd.to_csv(OUT / "countdown_PROVISIONAL.csv", index=False)
    print(cd.groupby("bucket")["delegates"].sum().to_string())
    dels.to_csv(OUT / "delegations_PROVISIONAL.csv", index=False)
    X.write(orgs)
    FD.table(orgs.astype({"delegates": str}).fillna(""), FD.sector_rows()).to_csv(
        OUT / "fossil_detail_PROVISIONAL.csv", index=False)
    # every case with a classified or evidence record, not only the ones build() kept because
    # a delegate row resolved to them - a case a wave's own place-name handling (e.g. "Riyadh")
    # routes delegates away from is still real work, and once its wave folder is deleted this
    # file is the only place it survives (_snapshot_entries; decisions.md 2026-12-02).
    all_entries = searches()
    clean = [{k: v for k, v in e.items() if k != "_input"} for e in all_entries.values()]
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
