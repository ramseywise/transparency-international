"""A review workbook for every delegation with classified cases. PROVISIONAL.

  Delegates      one row per delegate: the row as in the UNFCCC list, then the organisation's
                 labels and confidence. org_id links to the organisation's row.
  Organisations  one row per organisation: the same labels, then JSON columns holding how each
                 was reached (rules, quotes, sources, inferred values, checks). The evidence the
                 web search stored is in identity_json, once per organisation; the other JSON
                 columns name the items by id.

Nothing from the list is overwritten (rule 5). No delegate in these delegations has a blank
Home organization, so no imputed column is shown; add one if a delegation with blanks is added.
Statuses come from the automatic checks only; no record has been checked by the expert yet.

The workbook holds names, so it is written under data/processed/ (gitignored, never served).
Run from unfccc/: PYTHONPATH=src uv run python -I -m analysis.review_workbook [Delegation ...]
"""
import json
import sys
from collections import Counter, defaultdict

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

from analysis import review_delegates as D
from analysis import review_table as R
from analysis.sector import GROUPS

LETTER = {"1": "A", "2": "B", "3": "C", "4": "D", "5": "E"}
LABELS = ("kind", "business_status", "business_type", "commercial_activity",
          "represents_commercial_interests", "state_ownership", "fossil_link_kind", "tier_1",
          "tier_2A", "tier_2B_O", "tier_2B_S", "tier_3", "unknown_class")
KIND_BASIS = ("business_status", "business_type", "commercial_activity",
              "represents_commercial_interests", "state_ownership", "utility")
TIERS = ("tier_1", "tier_1_any_activity", "tier_1_fuel", "tier_2A", "tier_2B_O", "tier_2B_S",
         "tier_3")
NA, MISSING = "nan", "null"     # sector: does not apply / not known
TIER_NAMES = ("tier_1", "tier_2A", "tier_2B_O", "tier_2B_S", "tier_3")
GROUP_NAME = dict(GROUPS)
FOSSIL = {"tier:established": "fits a tier: definitive evidence",
          "tier:limited_evidence": "fits a tier: some evidence",
          "tier:proxy": "fits a tier: by proxy",
          "none:established": "no link: definitive evidence",
          "none:limited_evidence": "no link found: some evidence",
          "none:proxy": "no link found: by proxy",
          "unknown": "unknown"}


def level(x: str) -> str:
    return f"{x} ({LETTER[x]})" if x in LETTER else x


def validation(case_rows: list[dict]) -> tuple[str, str]:
    """valid, valid_with_warnings, invalid or not_classified, and why."""
    by = {r["attribute"]: r for r in case_rows}
    if "kind" not in by:
        return "not_classified", "evidence gathered, not sent to the classifier"
    first = case_rows[0]
    unchecked = ("", "not checked", "could not check")
    if first["schema_check"] not in ("passed",) + unchecked:
        problems = first["schema_check"].split(" | ")
        more = f" (+{len(problems) - 1} more)" if len(problems) > 1 else ""
        return "invalid", f"format problem: {problems[0][:80]}{more} (see record_json, schema_check)"
    notes = []
    if first["schema_check"] in unchecked:
        notes.append("format not checked")
    if identity_status(first["identity_status"]) != "confident":
        notes.append(f"identity {identity_status(first['identity_status'])}")
    differ = [r["attribute"] for r in case_rows if r["runs_agree"] == "no"]
    if differ:
        notes.append("second run differs on " + ", ".join(differ))
    bad = [r["attribute"] for r in case_rows
           if r["citation_check"] and not r["citation_check"].startswith("supports")]
    if bad:
        notes.append("citation check failed on " + ", ".join(bad))
    weak = [a for a in LABELS if by.get(a, {}).get("evidence_level") == "5"
            and by[a]["label"] not in ("unknown", "")]
    if weak:
        notes.append("rests on level E only: " + ", ".join(weak))
    return ("valid_with_warnings" if notes else "valid"), "; ".join(notes)


def evidence(long: list[dict]) -> list[dict]:
    """Stored items with the attributes that cite them, then each inference on its own row."""
    out = []
    for case, rows in _by_case(long).items():
        cited = defaultdict(list)
        for r in rows:
            if r["made_by"] == "classifier" and r["source_url"]:
                cited[(r["source_url"], r["quote"])].append(r)
        items = [r for r in rows if r["attribute"] == "evidence item"]
        seen = set()
        for i, it in enumerate(items, 1):
            key = (it["source_url"], it["quote"])
            seen.add(key)
            out.append(_ev(case, i, it, cited.get(key, []), it["label"], "direct"))
        extra = [k for k in cited if k not in seen]
        for j, key in enumerate(extra, len(items) + 1):
            r = cited[key][0]
            out.append(_ev(case, j, r, cited[key], "", "direct (quote not among stored items)"))
        n = len(items) + len(extra)
        for r in rows:
            if r["inferred_label"]:
                n += 1
                out.append({"evidence_id": f"{case}-E{n}", "org_id": r["org_id"],
                            "dimension": r["attribute"],
                            "claim": f"{r['attribute']} = {r['inferred_label']} (inferred; the "
                                     f"label itself stays {r['label']})",
                            "source_url": "", "source_title": "", "quote": "",
                            "evidence_level": "", "source_type": "", "date": "",
                            "inference_type": f"{r['inferred_basis']} from {r['inferred_from']} "
                                              f"(rule {r['inferred_rule']})",
                            "confidence": r["inferred_confidence"],
                            "human_review_required": "yes",
                            "reviewer_note": "an inference, not a source"})
    return out


def _ev(case, i, src, cites, title, how):
    lvl = src["evidence_level"]
    weak = lvl == "5" and any(c["label"] not in ("unknown", "") for c in cites)
    checks = "; ".join(f"{c['attribute']}: {c['citation_check']}" for c in cites
                       if c["citation_check"])
    return {"evidence_id": f"{case}-E{i}", "org_id": src["org_id"],
            "dimension": ", ".join(c["attribute"] for c in cites) or "identity only (not cited)",
            "claim": "; ".join(f"{c['attribute']} = {c['label']}" for c in cites),
            "source_url": src["source_url"], "source_title": title, "quote": src["quote"],
            "evidence_level": level(lvl), "source_type": src["source_type"],
            "date": src["run_date"] if src["attribute"] == "evidence item" else "",
            "inference_type": how,
            "confidence": ", ".join(sorted({c["confidence"] for c in cites if c["confidence"]})),
            "human_review_required": "yes" if weak or (checks and "supports" not in checks) else "no",
            "reviewer_note": checks or ("level E backs a label" if weak else "")}


def _by_case(long):
    g = defaultdict(list)
    for r in long:
        if r["attribute"] != "employer (person look-up)":
            g[r["case"]].append(r)
    return g


LABEL_COLS = ("org_kind", "org_kind_confidence", "org_business_sector", "org_sector_confidence",
              "org_fossil_link")
DELEGATE_COLS = ("badge_type", "sheet_row", "Nominated by", "Name", "Functional title",
                 "Department", "Home organization", "org_id") + LABEL_COLS + ("needs_review",)
ORG_COLS = ("org_id", "org_canonical_name", "delegation", "delegates", "identity_status",
            "identity_json") + LABEL_COLS[:2] + ("kind_json",) + LABEL_COLS[2:4] + \
    ("sector_json", "org_fossil_link", "fossil_json", "needs_review", "record_json")
ORIGINAL = ("badge_type", "sheet_row", "Nominated by", "Name", "Functional title", "Department",
            "Home organization")


def write(path, delegates: list[dict], orgs: list[dict]) -> None:
    wb = Workbook()
    row_of = {o["org_id"]: i for i, o in enumerate(orgs, 2)}
    _sheet(wb.active, "Delegates", DELEGATE_COLS, delegates, "E2")
    _sheet(wb.create_sheet(), "Organisations", ORG_COLS, orgs, "C2")
    ws = wb["Delegates"]
    col = DELEGATE_COLS.index("org_id") + 1
    for i, r in enumerate(delegates, 2):
        if r["org_id"] in row_of:
            cell = ws.cell(i, col)
            cell.hyperlink = f"#Organisations!A{row_of[r['org_id']]}"
            cell.font = Font(color="1F4E99", underline="single")
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)


def _sheet(ws, title, cols, rows, freeze):
    ws.title = title
    ws.append(list(cols))
    for r in rows:
        ws.append([_cell(r.get(c, "")) for c in cols])
    for c in ws[1]:
        c.font = Font(bold=True)
        c.fill = PatternFill("solid", fgColor="DDE4EE")
    ws.freeze_panes = freeze
    ws.auto_filter.ref = ws.dimensions
    for i, c in enumerate(cols, 1):
        width = 60 if c.endswith("_json") else min(max(
            [len(str(r.get(c, ""))) for r in rows[:2000]] + [len(c)]) + 2, 45)
        ws.column_dimensions[get_column_letter(i)].width = width


def _cell(v):
    return v if isinstance(v, (int, float)) else str(v)


def identity_status(search: str) -> str:
    """Whether the web search pinned the listed name to one real organisation: confident,
    uncertain, abstained or failed. After a top-up search the last result counts."""
    last = search.split(";")[-1].split(":")[-1].strip()
    return last or "not recorded"


def _attr(r: dict | None) -> dict:
    if not r:
        return {}
    keys = ("label", "rule", "confidence", "unknown_reason", "evidence_level", "source_url",
            "quote", "runs_agree", "second_run_label", "citation_check")
    out = {k: level(r[k]) if k == "evidence_level" else r[k] for k in keys if r.get(k)}
    if r.get("inferred_label"):
        out["inferred"] = {k: r[f"inferred_{k}"] for k in ("label", "basis", "from", "rule",
                                                            "confidence") if r[f"inferred_{k}"]}
    return out


def _dumps(d: dict) -> str:
    return json.dumps(d, ensure_ascii=False) if d else ""


def _keep(d: dict) -> dict:
    return {k: v for k, v in d.items() if v not in ("", None, 0, {}, [])}


def sector(by: dict) -> tuple[str, str, dict]:
    """The NACE group for a business, set by code (analysis.sector).
    NA ('nan'): not a business, so no sector applies. MISSING ('null'): a business whose sector
    was not found, or an organisation whose kind is unknown or not classified yet."""
    s = by.get("sector_group", {})
    kind = by.get("kind", {}).get("label", "")
    if kind in ("", "unknown"):
        return MISSING, MISSING, {}
    if not kind.startswith("business"):
        return NA, NA, {}
    g = s.get("label") or "unknown"
    name = GROUP_NAME.get(g, g)
    code = s.get("rule", "")
    label = f"{name} (NACE {code})" if code and g != "unknown" else MISSING
    meta = {"nace_group": g, "nace_code": code, "basis": s.get("inferred_basis", ""),
            "source_url": s.get("source_url", ""), "word": s.get("quote", ""),
            "reason": s.get("unknown_reason", ""),
            "business_type": _attr(by.get("business_type")),
            "codebook_sector_label": by.get("sector", {}).get("label", ""),
            "note": "set by code from the stored evidence, not by the classifier; the codebook's "
                    "own sector label stays unknown until the sector list is chosen"}
    conf = MISSING if g == "unknown" else s.get("confidence", "") or MISSING
    return label, conf, _keep(meta)


def fossil(by: dict) -> tuple[str, dict]:
    """The summary as a readable category, naming the tiers met. Sub-questions (tier_1_fuel,
    tier_1_any_activity) stay in the JSON, except that fossil activity found with the tier not
    settled is said so."""
    raw = by.get("fossil_summary", {}).get("label", "") or "unknown"
    met = [t for t in TIER_NAMES if by.get(t, {}).get("label") in ("met", "yes")]
    label = FOSSIL.get(raw, raw) + (f" ({', '.join(met)})" if met else "")
    if raw == "unknown" and by.get("tier_1_any_activity", {}).get("label") in ("met", "yes"):
        label = "unknown (fossil activity found, tier not settled)"
    meta = {"summary_code": raw, "fossil_link_kind": _attr(by.get("fossil_link_kind")),
            "tiers": {t: _attr(by.get(t)) for t in TIERS if t in by},
            "unknown_class": _attr(by.get("unknown_class")),
            "fuels_named": by.get("fuels_named", {}).get("label", ""),
            "why_unknown": by.get("fossil_summary", {}).get("unknown_reason", "")}
    return label, _keep(meta)


def review_reasons(kind: dict, sector_label, sector_conf, fossil_label, status, note) -> str:
    """Why an organisation needs a look, or 'no'."""
    if status == "not_classified":
        return "searched, not classified yet"
    why = []
    if kind.get("label") == "unknown":
        why.append("kind unknown")
    elif kind.get("confidence") != "high":
        why.append(f"kind confidence {kind.get('confidence') or 'none'}")
    if sector_label == MISSING and kind.get("label", "").startswith("business"):
        why.append("sector not found")
    elif sector_label not in (NA, MISSING) and sector_conf not in ("high", "medium"):
        why.append(f"sector confidence {sector_conf}")
    if fossil_label.startswith("unknown"):
        why.append("fossil link unknown")
    if note:
        why.append(note.replace(" (see record_json, schema_check)", ""))
    return "; ".join(why) or "no"


def _items(ev: list[dict]) -> dict:
    """case -> the stored evidence items, each with what it backs."""
    out = defaultdict(list)
    for e in ev:
        if not e["source_url"]:            # inferences are already under 'inferred'
            continue
        out[e["evidence_id"].rsplit("-E", 1)[0]].append(_keep({
            "id": e["evidence_id"], "page": e["source_title"], "source_url": e["source_url"],
            "quote": e["quote"], "level": e["evidence_level"], "source_type": e["source_type"],
            "date": e["date"], "backs": e["claim"], "how": e["inference_type"],
            "human_review_required": e["human_review_required"], "note": e["reviewer_note"]}))
    return out


def org_rows(long: list[dict]) -> dict:
    """case -> one organisation row, with its labels and the JSON columns."""
    ev = evidence(long)
    items = _items(ev)
    ev_ids = defaultdict(lambda: defaultdict(list))
    for e in ev:
        for a in e["dimension"].split(", "):
            ev_ids[e["evidence_id"].rsplit("-E", 1)[0]][a].append(e["evidence_id"])
    out = {}
    for case, rows in _by_case(long).items():
        by = {r["attribute"]: r for r in rows}
        first = rows[0]
        k = by.get("kind", {})
        sec, sec_conf, sec_meta = sector(by)
        fos, fos_meta = fossil(by) if k else ("", {})
        status, note = validation(rows)
        o = D.org_columns(rows)
        out[case] = {
            "org_id": first["org_id"], "org_canonical_name": first["name_in_list"],
            "delegation": first["delegation"],
            "identity_status": identity_status(first["identity_status"]),
            "org_kind": k.get("label", ""), "org_kind_confidence": k.get("confidence", ""),
            "org_business_sector": sec, "org_sector_confidence": sec_conf, "org_fossil_link": fos,
            "needs_review": review_reasons(k, sec, sec_conf, fos, status, note),
            "identity_json": _dumps(_keep({
                "spellings_in_list": o.get("match_spellings_in_list", ""),
                "matched_entity": o.get("search_matched_entity", ""),
                "note": o.get("search_identity_note", ""),
                "admitted_ngo_list": o.get("match_admitted_list", ""),
                "admitted_constituency": o.get("match_admitted_constituency", ""),
                "searches_run": o.get("search_queries_run", ""),
                "best_evidence_level": level(str(o.get("search_best_evidence_level", ""))),
                "evidence": items.get(case, [])})),
            "kind_json": _dumps(_attr(k) | {
                "evidence_ids": ev_ids[case]["kind"],
                "basis": {a: _attr(by.get(a)) for a in KIND_BASIS if a in by}} if k else {}),
            "sector_json": _dumps(sec_meta),
            "fossil_json": _dumps(fos_meta | {"evidence_ids": sorted(
                {i for t in ("fossil_link_kind",) + TIERS for i in ev_ids[case][t]})}
                if k else {}),
            "record_json": _dumps(_keep({
                "case": case, "codebook": first["codebook"], "model": first["model"],
                "client": first["client"], "run_date": first["run_date"],
                "schema_check": first["schema_check"], "validation_status": status,
                "validation_note": note, "second_run": o.get("class_second_run", ""),
                "expert_checked": "no"}))}
    return out


def delegate_rows(wide: list[dict], orgs: dict) -> list[dict]:
    out = []
    for w in wide:
        org = orgs.get(w.get("match_case", ""), {})
        row = {c: w.get(f"list_{c}", "") for c in ORIGINAL}
        row["org_id"] = w.get("clean_org_id", "")
        row |= {c: org.get(c, "") for c in LABEL_COLS}
        row["needs_review"] = (org["needs_review"] if org else
                               "no organisation" if not row["org_id"] else "no result yet")
        out.append(row)
    return out


def build(only: set | None = None) -> tuple[list[dict], list[dict]]:
    long, _ = R.build(only or set())
    have = set(pd.read_parquet(D.DELEGATES)["nominated_by_clean"].unique())
    names = sorted({r["delegation"] for r in long if r["attribute"] == "kind"} & have)
    orgs = org_rows([r for r in long if r["delegation"] in names])
    delegates = []
    for name in names:
        delegates += delegate_rows(D.build(name, long), orgs)
    count = Counter(r["org_id"] for r in delegates)
    org_list = sorted(orgs.values(), key=lambda o: (o["delegation"], o["org_canonical_name"]))
    for o in org_list:
        o["delegates"] = count[o["org_id"]]
    return delegates, org_list


def write_json(path, delegates: list[dict], orgs: list[dict]) -> None:
    """The same content as the workbook, one entry per organisation: its labels, the JSON
    columns as nested objects, and its delegates as in the list. Delegates whose organisation
    has no stored result are listed apart."""
    people = defaultdict(list)
    for d in delegates:
        people[d["org_id"]].append(d)
    out = []
    for o in orgs:
        e = {c: (json.loads(o[c]) if o[c] else {}) if c.endswith("_json") else o[c]
             for c in ORG_COLS}
        e["delegates_in_list"] = [{c: d[c] for c in ORIGINAL}
                                  for d in people.pop(o["org_id"], [])]
        out.append(e)
    rest = [{c: d[c] for c in ORIGINAL} | {"org_id": d["org_id"], "why": d["needs_review"]}
            for v in people.values() for d in v]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({
        "status": "PROVISIONAL: automatic checks only, nothing checked by the expert yet",
        "counts": {"organisations": len(out), "delegates": len(delegates),
                   "delegates_without_result": len(rest)},
        "organisations": out, "delegates_without_result": rest},
        ensure_ascii=False, indent=2))


def main() -> None:
    only = set(sys.argv[1:])
    delegates, orgs = build(only)
    stem = "_".join(sorted(only)).lower().replace(" ", "-") if only else "all"
    path = D.PRIVATE / f"review_{stem}_PROVISIONAL.xlsx"
    write(path, delegates, orgs)
    write_json(path.with_suffix(".json"), delegates, orgs)
    print(path.name, len(delegates), "delegates,", len(orgs), "organisations")


if __name__ == "__main__":
    main()
