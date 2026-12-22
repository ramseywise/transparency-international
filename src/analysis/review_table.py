"""Every data point made for each organisation, in one long CSV for the lead researcher. PROVISIONAL.

One row per organisation and attribute (kind, business type, state ownership, each fossil tier, the
three confidence summaries, ...), with: the value the classifier gave, the codebook rule, its
confidence, why it is unknown, the source URL and quote, the level of that source in the codebook's
order of evidence, the value inferred beside it (proxy or limited evidence) and how, the second
run's value where one was made, the citation check where the case was sampled, and the schema
check. Rows added by code, not the classifier, say so in `made_by`: the sector grouping and fuels
(analysis.sector), tier 3 (analysis.tier3_draft) and the fossil summary used in the charts.
Person look-ups (an employer found for a delegate with no organisation on the list) are rows of
their own: employer and source only, no names (CLAUDE.md rule 8). A name match on the UNFCCC
admitted-NGO list (cleaning.sample_references) is a row too: a registration fact, never evidence
of a fossil link (G2), and not used to set any value.

The same records as analysis.all_progress: country tests at codebook 0.13, waves at their own
version; organisations of a wave not yet classified are left out and counted on screen.

Writes outputs/draft-codebook/review/review_table_<scope>_PROVISIONAL.csv.
Run from unfccc/:  PYTHONPATH=src uv run python -I -m analysis.review_table [Delegation ...]
(no delegation: every one done so far)
"""
import csv
import json
import sys
from pathlib import Path

import pandas as pd

from analysis import all_progress as A
from analysis import wave_progress as W

BASE = A.BASE
OUT = W.ROOT / "outputs" / "draft-codebook" / "review"
ORGS = W.ROOT / "data" / "processed" / "organisations_eu.parquet"
REFS = W.ROOT / "data" / "processed" / "sample_references.csv"
NGO_PAGE = ("https://unfccc.int/process/parties-non-party-stakeholders/non-party-stakeholders/"
            "admitted-ngos/list-of-admitted-ngos")

COLS = ("run", "codebook", "delegation", "case", "org_id", "name_in_list", "spellings_in_list",
        "delegates", "party", "overflow", "matched_entity", "identity_status", "identity_note",
        "attribute", "made_by", "label", "rule", "confidence", "unknown_reason",
        "source_url", "quote", "evidence_level", "source_type",
        "inferred_label", "inferred_basis", "inferred_rule", "inferred_confidence",
        "inferred_from", "second_run_label", "runs_agree", "citation_check",
        "schema_check", "model", "run_date", "client")


def _load(p: Path) -> dict:
    return json.loads(p.read_text()) if p.exists() else {}


def spellings() -> dict:
    """{org_id: (canonical name, raw spellings joined)} from the cleaning step."""
    d = pd.read_parquet(ORGS, columns=["org_id", "canonical_name", "raw_spellings"])
    return {r.org_id: (r.canonical_name, " | ".join(list(r.raw_spellings)))
            for r in d.itertuples()}


def evidence_level(ev: dict, url: str | None, quote: str | None) -> tuple[str, str]:
    """Level and source type of the stored evidence item a value cites: the item with the same
    URL and quote, else the strongest (lowest level) item with the same URL."""
    items = [i for i in ev.get("evidence") or [] if url and i.get("source_url") == url]
    exact = [i for i in items if quote and i.get("quote") == quote]
    best = exact or sorted(items, key=lambda i: i.get("level") or 99)
    if not best:
        return "", ""
    return str(best[0].get("level", "")), best[0].get("source_type", "") or ""


def identity(ev: dict) -> tuple[str, str]:
    """Evidence status and note. The 0.13 tests stored these as status_by_source and notes."""
    if ev.get("status"):
        return ev["status"], ev.get("status_note") or ev.get("status_reason") or ""
    by_src = ev.get("status_by_source")
    status = "; ".join(f"{k}: {v}" for k, v in by_src.items()) if isinstance(by_src, dict) else ""
    return status, ev.get("notes") or ""


def citation_notes(folder: Path) -> dict:
    """{(case, attribute): "verdict: note"} from the folder's citation_check.json, if any."""
    out = {}
    for c in _load(folder / "citation_check.json").get("checked", []):
        for item in c.get("items", []):
            for att in item.get("attributes", []):
                out[(c["case"], att)] = f"{item.get('verdict', '')}: {item.get('note', '')}"
    return out


def schema_issues(verify: dict, case: str) -> str:
    rec = (verify.get("records") or {}).get(case)
    if not rec:
        return "not checked" if verify else ""
    issues = [f"{k}: {m}" for k in ("evidence", "classified") for m in rec.get(k) or []]
    return " | ".join(issues) if issues else rec.get("outcome", "passed")


def attribute_rows(base: dict, rec: dict, ev: dict, second: dict, cites: dict,
                   t3: dict | None) -> list[dict]:
    attrs = W.with_tier3(rec["attributes"], t3)
    second_attrs = (second or {}).get("attributes") or {}
    out = []
    for name, a in attrs.items():
        if not isinstance(a, dict):
            continue
        inf = a.get("inferred") or {}
        lvl, stype = evidence_level(ev, a.get("source_url"), a.get("quote"))
        s2 = second_attrs.get(name) or ""
        s2 = s2.get("label", "") if isinstance(s2, dict) else str(s2)  # Germany run 2: plain labels
        out.append(base | {
            "attribute": name,
            "made_by": "code (tier 3 rules)" if name == "tier_3" and t3 else "classifier",
            "label": a.get("label", ""), "rule": a.get("rule") or a.get("step") or "",
            "confidence": a.get("confidence") or "", "unknown_reason": a.get("unknown_reason") or "",
            "source_url": a.get("source_url") or "", "quote": a.get("quote") or "",
            "evidence_level": lvl, "source_type": stype,
            "inferred_label": inf.get("label", ""), "inferred_basis": inf.get("basis", ""),
            "inferred_rule": inf.get("rule", ""), "inferred_confidence": inf.get("confidence", ""),
            "inferred_from": inf.get("from_attribute", ""),
            "second_run_label": s2,
            "runs_agree": ("yes" if s2 == a.get("label") else "no") if s2 else "",
            "citation_check": cites.get((base["case"], name), "")})
    return out


def admitted() -> dict:
    """{org_id: match row} from cleaning.sample_references, for organisations whose name is on
    the UNFCCC admitted-NGO list (retrieved 2026-11-25). The contact person is never read."""
    if not REFS.exists():
        return {}
    with open(REFS, newline="", encoding="utf-8") as fh:
        return {r["org_id"]: r for r in csv.DictReader(fh) if r["admitted_match"] != "none"}


def admitted_rows(base: dict, ref: dict | None) -> list[dict]:
    """The admitted-list match as its own row. A registration fact only: never evidence of a
    fossil link (codebook G2), and not used to set kind; no match shows nothing."""
    if not ref:
        return []
    blank = {c: "" for c in COLS if c not in base}
    many = int(ref.get("admitted_rows_with_this_name") or 0) > 1
    return [base | blank | {
        "attribute": "admitted NGO list (registration)",
        "made_by": f"code (name match: {ref['admitted_match']})",
        "label": ref["admitted_constituency"], "rule": "registration fact, G2",
        "source_url": NGO_PAGE, "quote": ref["admitted_official_name"],
        "source_type": "UNFCCC admitted-NGO list", "run_date": "2026-11-25",
        "unknown_reason": f"{ref['admitted_rows_with_this_name']} list rows share this name"
        if many else "",
        "identity_note": f"matched spelling: {ref['admitted_matched_spelling']}; "
                         f"country on list: {ref['admitted_country']}"}]


def code_rows(base: dict, summary: dict) -> list[dict]:
    """Values set by code from the stored records, as in the charts."""
    if not summary:
        return []
    blank = {c: "" for c in COLS if c not in base}
    return [
        base | blank | {"attribute": "sector_group", "made_by": "code (sector word match)",
                        "label": summary.get("sector_group", ""), "rule": summary.get("sector_code", ""),
                        "confidence": summary.get("sector_confidence", ""),
                        "unknown_reason": summary.get("sector_reason", ""),
                        "source_url": summary.get("sector_source", ""),
                        "quote": summary.get("sector_word", ""),
                        "inferred_basis": summary.get("sector_basis", "")},
        base | blank | {"attribute": "fuels_named", "made_by": "code (sector word match)",
                        "label": summary.get("fuels_named", ""),
                        "source_url": summary.get("fuels_source", ""),
                        "quote": summary.get("fuels_quote", ""),
                        "inferred_basis": summary.get("fuels_basis", "")},
        base | blank | {"attribute": "fossil_summary", "made_by": "code (chart rule, codebook 5.5)",
                        "label": summary.get("fossil", ""),
                        "unknown_reason": summary.get("fossil_unknown_reason", "")},
    ]


def evidence_rows(base: dict, ev: dict, classified: bool) -> list[dict]:
    """What the web step stored: one row for the identity search, then one per evidence item
    (every item, not only those a value cites). A case with no classification record gets its
    identity row only from here, so a search that found nothing is still on the sheet."""
    blank = {c: "" for c in COLS if c not in base}
    searches = ev.get("searches") or []
    queries = "; ".join(s.get("query", "") if isinstance(s, dict) else str(s) for s in searches)
    out = [base | blank | {
        "attribute": "identity (web search)", "made_by": "evidence-finder",
        "label": base["identity_status"] or "no status stored",
        "unknown_reason": "" if classified else "not sent to the classifier",
        "quote": f"{len(searches)} searches: {queries}" if searches else ""}]
    for i in ev.get("evidence") or []:
        out.append(base | blank | {
            "attribute": "evidence item", "made_by": "evidence-finder",
            "label": i.get("page", ""), "source_url": i.get("source_url", ""),
            "quote": i.get("quote", ""), "evidence_level": str(i.get("level", "")),
            "source_type": i.get("source_type", ""), "run_date": i.get("date", "")})
    return out


def lookup_rows(folder: Path, run: str, codebook: str, delegation_of) -> list[dict]:
    """Person look-ups: the employer found and its source. No names, and not the same-person
    reasoning, which quotes them (rule 8)."""
    out = []
    for p in sorted((folder / "person-lookup").glob("*.json")):
        r = json.loads(p.read_text())
        if not isinstance(r, dict) or "case" not in r:  # verify.json and the like
            continue
        prov = r.get("_provenance") or {}
        out.append({c: "" for c in COLS} | {
            "run": run, "codebook": codebook, "delegation": delegation_of(r), "case": r["case"],
            "attribute": "employer (person look-up)", "made_by": "evidence-finder (person look-up)",
            "label": r.get("employer_found") or "", "unknown_reason": r.get("reason") or "",
            "identity_status": r.get("status", ""), "source_url": r.get("source_url") or "",
            "quote": r.get("quote") or "", "citation_check": r.get("quote_check", ""),
            "identity_note": f"badge: {r.get('badge_type', '')}",
            "model": prov.get("model", ""), "run_date": r.get("accessed", ""),
            "client": prov.get("client", "")})
    return out


def _base(run, codebook, delegation, case, org_id, names, counts, rec, ev, verify) -> dict:
    status, note = identity(ev)
    prov = rec.get("_provenance") or {}
    name, spell = names.get(org_id, (rec.get("name", ""), ""))
    return {"run": run, "codebook": codebook, "delegation": delegation, "case": case,
            "org_id": org_id, "name_in_list": name, "spellings_in_list": spell,
            "delegates": counts[0], "party": counts[1], "overflow": counts[2],
            "matched_entity": rec.get("matched_entity") or ev.get("matched_entity") or "",
            "identity_status": status, "identity_note": note,
            "schema_check": schema_issues(verify, case),
            "model": rec.get("model") or prov.get("model", ""),
            "run_date": rec.get("run_date") or prov.get("date", ""),
            "client": rec.get("client") or prov.get("client", "")}


def test_rows(only: set, names: dict, summaries: dict, refs: dict) -> list[dict]:
    out = []
    run = f"Country tests · codebook {A.TEST_VERSION}"
    for country, folder, stem in A.COUNTRY_TESTS:
        if only and country not in only:
            continue
        f = BASE / folder
        verify = _load(f / "verify.json")
        with open(f / f"{stem}_test_draw.csv", newline="") as fh:
            draw = list(csv.DictReader(fh))
        for d in draw:
            rec = _load(f / f"classified-{A.TEST_VERSION}" / f"{d['case']}.json")
            ev = _load(f / f"evidence-{A.TEST_VERSION}" / f"{d['case']}.json")
            if not rec and not ev:
                continue
            second = _load(f / "classified-run2" / f"{d['case']}.json")
            base = _base(run, A.TEST_VERSION, country, d["case"], d["org_id"], names,
                         (d["delegates"], d["party"], d["overflow"]), rec, ev, verify)
            out += evidence_rows(base, ev, bool(rec))
            out += admitted_rows(base, refs.get(d["org_id"]))
            if rec:
                out += attribute_rows(base, rec, ev, second, citation_notes(f), None)
                out += code_rows(base, summaries.get((run, d["case"]), {}))
        out += lookup_rows(f, run, A.TEST_VERSION, lambda r, c=country: c)
    return out


def wave_rows(only: set, names: dict, summaries: dict, refs: dict) -> tuple[list[dict], int]:
    out, pending = [], 0
    for n in A.waves():
        f = BASE / f"wave{n}"
        inputs = json.loads((f / "inputs.json").read_text())
        done = [r for r in W.rows(n) if r["kind"] != "not_run"]
        if not done:
            continue
        run = W.run_label(n, done)
        verify = _load(f / "verify.json")
        cites = citation_notes(f)
        t3_all = _load(f / "tier3_run.json").get("results", {})
        for r in inputs:
            delegation = "; ".join(r["wave_delegations"])
            if only and not only & set(r["wave_delegations"]):
                continue
            rec = _load(f / "classified" / f"{r['case']}.json")
            ev = _load(f / "evidence" / f"{r['case']}.json")
            if not rec and not ev:
                pending += 1
                continue
            second = _load(f / "run2" / f"{r['case']}.json")
            base = _base(run, rec.get("codebook_version", ""), delegation, r["case"],
                         r["org_id"], names, (r["delegates"], r["party"], r["overflow"]),
                         rec, ev, verify)
            out += evidence_rows(base, ev, bool(rec))
            out += admitted_rows(base, refs.get(r["org_id"]))
            if rec:
                out += attribute_rows(base, rec, ev, second, cites, t3_all.get(r["case"]))
                out += code_rows(base, summaries.get((run, r["case"]), {}))
        nominated = {x["case"]: x["nominated_by"] for x in _load_list(f / "no_organisation.json")}
        rows = lookup_rows(f, run, "", lambda x: nominated.get(x["case"], ""))
        out += [x for x in rows if not only or x["delegation"] in only]
    return out, pending


def _load_list(p: Path) -> list:
    return json.loads(p.read_text()) if p.exists() else []


def build(only: set) -> tuple[list[dict], int]:
    names = spellings()
    summaries = {(r["run"], r["case"]): r for r in A.all_rows()}
    refs = admitted()
    rows = test_rows(only, names, summaries, refs)
    more, pending = wave_rows(only, names, summaries, refs)
    return rows + more, pending


def main() -> None:
    only = set(sys.argv[1:])
    rows, pending = build(only)
    scope = "_".join(sorted(only)).lower().replace(" ", "-") if only else "all"
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"review_table_{scope}_PROVISIONAL.csv"
    with open(path, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, COLS)
        w.writeheader()
        w.writerows(rows)
    cases = {(r["run"], r["case"]) for r in rows}
    print(f"{path.relative_to(W.ROOT)}: {len(rows)} rows, {len(cases)} cases; "
          f"{pending} wave cases in scope not yet classified (left out)")


if __name__ == "__main__":
    main()
