"""One row per delegate, with names, and the evidence for every imputed column. PROVISIONAL.

Builds on analysis.final_dataset: same kind/sector/fossil/renewable labels, same review_json
(rule 5 and 11 unchanged). Adds, beside them:

  - the raw columns as published: Nominated by, Name, Functional title, Department, Relation
    (not in delegates_PROVISIONAL.csv, which omits names by design);
  - home_org_canonical / home_org_json: the resolved organisation name after spelling/language/
    abbreviation matching (data/processed/organisations.parquet), and the evidence for that match
    - other spellings merged into it, whether the match needed a second, looser pass, and the
    country the name was read in. Empty when the home organisation as written needed no
    resolution (a single spelling, matched outright);
  - the detail columns behind kind_final/sector_final/fossil_final/renewable_final (the rule or
    search that set each, its confidence, the fossil tiers and basis), flattened from the wider
    working table (analysis.final_dataset.delegate_table) rather than left inside review_json;
  - search_status, searches_run, classified, codebook_version, model, run_date, reasoning,
    evidence_quotes: the organisation search behind the classification itself - not the name
    match - one row per quote joined with " | ", so the evidence for *why* a kind or fossil
    result was given is a column, not a value inside a JSON blob;
  - status: "done" once a delegate's kind is settled by rule or by search
    (analysis.final_dataset.identified_by buckets 1-2); otherwise "needs work: <reason>", using
    the same bucket text so the reason for "needs work" is visible without a lookup. This is the
    one column meant to answer, after a wave finishes, what is done and what is still open;
  - review_json unchanged, for the full nested detail (by-tier breakdown, proposed-not-approved
    labels, researcher queue) that does not fit a flat column.

Written for a decision to include names in outputs/final (2026-12-02, Ramsey, this chat) that
reverses the no-names default in analysis.final_dataset's own writes - see docs/decisions.md.
Extended the same day for one delegate file with raw, imputed and classification-evidence
columns together, so progress after a wave finishes does not require reading review_json.

Run: PYTHONPATH=src uv run python -I -m analysis.delegates_full
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from analysis import final_dataset as FINAL

ROOT = FINAL.ROOT
OUT = FINAL.OUT
DELEGATES_FULL = ROOT / "data" / "processed" / "delegates.parquet"
ORGANISATIONS_FULL = ROOT / "data" / "processed" / "organisations.parquet"
PERSON_SEARCH_RESULTS = ROOT / "data" / "processed" / "person_search" / "results.csv"

RAW_COLS = ("Nominated by", "Name", "Functional title", "Department", "Relation")

PERSON_SEARCH_COLS = ("employer", "employer_url", "employer_quote", "same_person_basis",
                      "confidence", "notes", "answered_by")

# the detail behind kind_final/sector_final/fossil_final/renewable_final, already computed onto
# `full` by analysis.final_dataset.delegate_table - carried through here rather than left inside
# review_json, so the rule or search behind each label is its own column (rule 5).
DETAIL_COLS = ("org_kind_rule", "org_kind_confidence", "org_business_sector",
               "org_fossil_result", "org_fossil_tiers", "org_fossil_basis",
               "org_fossil_inferred", "org_fossil_inferred_rule", "org_none_basis",
               "org_unknown_settle", "org_renewable_signal", "org_fossil_proposed",
               "org_fossil_proposed_rule", "org_fossil_proposed_basis", "researcher_queue",
               "next_step")

# the organisation search behind the classification itself, from analysis.final_dataset.searches()
# (not the name match in home_org_evidence) - one row per evidence quote, joined " | ".
CLASSIFICATION_EVIDENCE_COLS = ("search_status", "searches_run", "classified",
                                "codebook_version", "model", "run_date", "reasoning",
                                "evidence_quotes")

# analysis.final_dataset.identified_by buckets that mean the delegate's kind is settled, either by
# rule or by a web search that found and classified the organisation; everything else is still open.
DONE_BUCKETS = ("1 ", "2 ")


def _drop_empty(x: dict) -> dict:
    return {k: v for k, v in x.items() if v not in (None, "", [], {}) and v == v}


def completion_status(identified_by: str) -> str:
    """"done" once kind is settled by rule or by web search (buckets 1-2); otherwise "needs
    work: <reason>", using the same bucket text, so what is still open is visible without
    reading review_json."""
    identified_by = identified_by or ""
    if identified_by.startswith(DONE_BUCKETS):
        return "done"
    return f"needs work: {identified_by}" if identified_by else "needs work: unknown"


def _evidence_quote(e: dict) -> str:
    bits = [e.get("quote") or "", e.get("source_url") or "", e.get("date") or ""]
    return " - ".join(b for b in bits if b)


def classification_evidence(case: str, entries: dict) -> dict:
    """Evidence for the organisation search behind kind/fossil - not the name match
    (home_org_evidence): status, how many searches were run, whether it classified, the model
    and codebook version that produced it, the reasoning given, and the evidence quotes it
    rested on, one per item joined with " | " (rule 2, rule 11)."""
    e = entries.get(case) if case else None
    if not e:
        return {}
    quotes = [_evidence_quote(x) for x in (e.get("evidence") or [])]
    quotes = [q for q in quotes if q]
    return _drop_empty({
        "search_status": e.get("search_status"),
        "searches_run": e.get("searches_run"),
        "classified": e.get("classified"),
        "codebook_version": e.get("codebook_version"),
        "model": e.get("model"),
        "run_date": e.get("run_date"),
        "reasoning": e.get("reasoning"),
        "evidence_quotes": " | ".join(quotes),
    })


def home_org_evidence(org_id: str, orgs_by_id: dict) -> dict:
    """Evidence for the canonical home organisation: other spellings merged into it, and
    whether the match needed the second, looser pass (analysis.final_dataset rule 5: beside
    the resolved name, never over it)."""
    o = orgs_by_id.get(org_id)
    if not o:
        return {}
    sp = o.get("raw_spellings")
    spellings = list(sp) if sp is not None else []
    other = [s for s in spellings if s and s != o.get("canonical_name")]
    return _drop_empty({
        "org_id": org_id,
        "other_spellings_merged": other,
        "merged_in_second_pass": bool(o.get("merged_in_pass2")),
        "country_context": o.get("country_context"),
    })


def person_search_evidence(badge: str, sheet_row: int, ps_by_key: dict) -> dict:
    """Evidence for an organisation imputed by looking the person up directly, used only when
    no home organisation was given (analysis.final_dataset.with_roles' last resort)."""
    r = ps_by_key.get((badge, int(sheet_row)))
    if not r:
        return {}
    return _drop_empty({k: r.get(k) for k in PERSON_SEARCH_COLS})


def home_org_table(full: pd.DataFrame, orgs: pd.DataFrame, entries: dict) -> pd.DataFrame:
    """delegates_with_names_PROVISIONAL.csv: one row per sheet row, with names, raw columns,
    the resolved home organisation and the evidence for it, the detail and evidence behind
    kind/sector/fossil/renewable, a status column, and review_json from analysis.final_dataset
    (unchanged)."""
    review = FINAL.review_table(full, entries)
    detail_cols = [c for c in DETAIL_COLS if c in full]
    froms = ["sector_final_from", "sector_inferred_from"]
    detail = full.reindex(columns=["badge", "sheet_row", "case", *detail_cols, *froms])

    raw = pd.read_parquet(DELEGATES_FULL, columns=[
        "badge_type", "sheet_row", *RAW_COLS, "org_id", "org_canonical_name", "org_merge_pass"])
    raw = raw.rename(columns={"badge_type": "badge"})

    orgs_full = pd.read_parquet(ORGANISATIONS_FULL)
    orgs_by_id = {r["org_id"]: r for r in orgs_full.to_dict("records")}

    ps = pd.read_csv(PERSON_SEARCH_RESULTS)
    ps_by_key = {(str(b), int(s)): r for b, s, r in
                 zip(ps["badge"], ps["sheet_row"], ps.to_dict("records"))}

    d = review.merge(raw, on=["badge", "sheet_row"], how="left", validate="one_to_one")
    d = d.merge(detail, on=["badge", "sheet_row"], how="left", validate="one_to_one")

    home_json, class_json, status = [], [], []
    for r in d.to_dict("records"):
        org_id = r.get("org_id")
        has_org = isinstance(org_id, str) and org_id != ""
        ev = home_org_evidence(org_id, orgs_by_id) if has_org else {}
        if not has_org:
            ps_ev = person_search_evidence(r["badge"], r["sheet_row"], ps_by_key)
            if ps_ev:
                ev = ev | {"person_search": ps_ev}
        home_json.append(json.dumps(ev, ensure_ascii=False, default=str) if ev else "")

        ce = classification_evidence(r.get("case"), entries)
        class_json.append(json.dumps(ce, ensure_ascii=False, default=str) if ce else "")

        status.append(completion_status(r.get("identified_by")))

    d["home_org_canonical"] = d["org_canonical_name"]
    d["home_org_json"] = home_json
    d["classification_evidence_json"] = class_json
    d["status"] = status

    cols = ["badge", "sheet_row", "delegation", *RAW_COLS, "Home organization",
            "home_org_canonical", "home_org_json", "counted_once", "status",
            "kind_final", "sector_final", "fossil_final", "renewable_final",
            *detail_cols, "sector_inferred", *froms,
            "classification_evidence_json", "review_json"]
    return d[cols]


def main() -> None:
    full, orgs, _dels, entries = FINAL.build()
    full = FINAL.delegate_table(full, orgs)
    OUT.mkdir(parents=True, exist_ok=True)
    out = home_org_table(full, orgs, entries)
    out.to_csv(OUT / "delegates_with_names_PROVISIONAL.csv", index=False)
    print(len(out), "rows written to",
          OUT / "delegates_with_names_PROVISIONAL.csv")
    print("home_org_json non-empty on", (out["home_org_json"] != "").sum(), "rows")
    print("classification_evidence_json non-empty on",
          (out["classification_evidence_json"] != "").sum(), "rows")
    print("status:", out["status"].value_counts().to_dict())


if __name__ == "__main__":
    main()
