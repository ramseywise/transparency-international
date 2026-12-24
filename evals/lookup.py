"""The organisation look-up (`ti run lookup`), scored from its stored records. Nothing is sent anywhere.

Three measures, weakest claim first:
  evidence   how many records carry a quote that code found on the cited page
  lists      agreement with two outside lists the look-up never saw: the UNFCCC register of admitted observers
             (kind) and the Banking on Climate Chaos expansion companies (fossil). Agreement, not accuracy: a
             name can match the wrong body, and the lists use their own groupings.
  expert     accuracy against an expert's answers, with a 95% interval, once evals/cases/lookup_expert.csv
             exists (columns: key, kind, fossil). Until then this part says so.
"""

import json
import re
from collections import Counter
from pathlib import Path

import pandas as pd

from ti import layout
from ti.studies.unfccc_delegates import tables
from ti.studies.unfccc_delegates.prepare.orgs import normalise_org_name
from ti.studies.unfccc_delegates.validation.stats import wilson_interval

RECORDS = layout.DATA / "one-pass/records"
BOCC = layout.DATA / "reference/bocc_expansion_companies_2026.csv"
EXPERT = Path(__file__).parent / "cases/lookup_expert.csv"
CIVIL, BUSINESS = "civil_society_and_other_non_state", "business_and_commercial"
# UNFCCC constituencies whose members the codebook would not call civil society, or that say nothing about kind.
NOT_CIVIL = {"Business and Industry", "Local government and Municipal authorities", "NONE"}
FOSSIL = ("tier_1", "tier_2", "tier_3")


def load(folder: Path = RECORDS) -> list[dict]:
    return [json.loads(p.read_text()) for p in sorted(folder.glob("*.json"))]


def evidence(records: list[dict]) -> dict:
    """Counts by what the quote check found. "" is a record with no page or quote to check."""
    c = Counter(r.get("check") or "no quote given" for r in records)
    return {"records": len(records), **dict(c.most_common())}


def admitted_names(admitted: pd.DataFrame) -> dict:
    """Normalised official name (with and without a trailing bracket) -> constituency."""
    out = {}
    for name, group in zip(admitted.official_name, admitted.constituency, strict=True):
        for form in (name, re.sub(r"\s*\([^)]*\)\s*$", "", name)):
            out[normalise_org_name(form)] = group
    return out


def kind_against_register(records: list[dict], names: dict) -> dict:
    """Look-ups whose name is on the UNFCCC register in a civil-society constituency: what kind they were given."""
    hit = [
        r
        for r in records
        if names.get(normalise_org_name(r["organisation"]), "NONE") not in NOT_CIVIL
    ]
    kinds = Counter(r.get("kind") or "unknown" for r in hit)
    return {
        "matched": len(hit),
        "civil_society": kinds[CIVIL],
        "unknown": kinds["unknown"],
        "another_kind": len(hit) - kinds[CIVIL] - kinds["unknown"],
    }


def fossil_against_list(records: list[dict], companies: set) -> dict:
    """Look-ups whose name is a listed fossil expansion company: how many came back with a fossil tier."""
    hit = [r for r in records if normalise_org_name(r["organisation"]) in companies]
    f = Counter(r.get("fossil") or "unknown" for r in hit)
    return {
        "matched": len(hit),
        "fossil_tier": sum(f[t] for t in FOSSIL),
        "unknown": f["unknown"],
        "none_found": f["none_found"],
    }


def against_expert(records: list[dict], expert: pd.DataFrame) -> dict:
    """Share of the expert's answers the look-up matches, per field, with a 95% Wilson interval."""
    by_key = {r["key"]: r for r in records}
    out = {}
    for field in ("kind", "fossil"):
        pairs = [
            (by_key[k].get(field), v)
            for k, v in zip(expert.key, expert[field], strict=True)
            if k in by_key and isinstance(v, str) and v
        ]
        right = sum(a == b for a, b in pairs)
        low, high = wilson_interval(right, len(pairs)) if pairs else (None, None)
        out[field] = {"checked": len(pairs), "agree": right, "low": low, "high": high}
    return out


def run() -> dict:
    if not RECORDS.is_dir():  # an empty result would read as "no records were checked"
        return {"skipped": "data/processed/one-pass/records is not here"}
    records = load()
    result = {"evidence": evidence(records)}
    if tables.ADMITTED.exists():
        result["kind_vs_unfccc_register"] = kind_against_register(
            records, admitted_names(tables.read(tables.ADMITTED))
        )
    if BOCC.exists():
        b = tables.read(BOCC)
        names = {
            normalise_org_name(x)
            for c in ("issuer_name", "short_name", "name_no_bracket")
            for x in b[c].dropna()
        }
        result["fossil_vs_expansion_list"] = fossil_against_list(records, names)
    result["expert"] = (
        against_expert(records, tables.read(EXPERT))
        if EXPERT.exists()
        else "no expert answers yet: the validation sample has not come back"
    )
    return result
