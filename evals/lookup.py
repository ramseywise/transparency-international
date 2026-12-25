"""The organisation look-up (`ti run lookup`), scored from its stored records. Nothing is sent anywhere.

Three measures, weakest claim first:
  evidence   how many records carry a quote that code found on the cited page
  lists      agreement with two outside lists the look-up never saw: the UNFCCC register of admitted observers
             (kind) and the Banking on Climate Chaos expansion companies (fossil). Agreement, not accuracy: a
             name can match the wrong body, and the lists use their own groupings.
  expert     accuracy against an expert's answers, with a 95% interval, once evals/cases/lookup_expert.csv
             exists (columns: key, kind, fossil). Until then this part says so. With answers it is also
             given in slices: by kind of body, by delegation and by the model that made the record, each
             with its n, so a weak group is not hidden in the average.
  trials     run-to-run spread. One score says nothing about how far a second run would land from it.
             Each folder under data/processed/one-pass/trials/ is one run of the same cases (its records in
             the folder or in records/ below it). Scored without any expert: on how many cases every trial
             gave the same answer. With expert answers: accuracy per trial, and its mean, lowest, highest
             and standard deviation. Each trial names its model, so two model versions run on the same
             cases are compared here too. Until two trials exist this part says so; making one is a paid
             run (`one_pass run`), which the eval never starts.
"""

import json
import re
import statistics
from collections import Counter
from pathlib import Path

import pandas as pd

from ti import layout
from ti.studies.unfccc_delegates import tables
from ti.studies.unfccc_delegates.prepare.orgs import normalise_org_name
from ti.studies.unfccc_delegates.validation.stats import wilson_interval

RECORDS = layout.DATA / "one-pass/records"
TRIALS = layout.DATA / "one-pass/trials"
FIELDS = ("kind", "fossil")
SMALL = 5  # a slice with fewer answers than this is counted into "other"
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


def expert_slices(records: list[dict], expert: pd.DataFrame) -> dict:
    """`against_expert` once per group of records: by kind of body (the expert's), by delegation, and by
    the model that made the record. A group with fewer than SMALL answers goes into "other"."""
    by_key = {r["key"]: r for r in records}
    rows = expert[expert.key.isin(by_key)]
    groups = {
        "by_kind": [v if isinstance(v, str) and v else "no answer" for v in rows.kind],
        "by_delegation": [by_key[k].get("delegation") or "none" for k in rows.key],
        "by_model": [by_key[k].get("model") or "none" for k in rows.key],
    }
    out = {}
    for name, labels in groups.items():
        size = Counter(labels)
        labels = [g if size[g] >= SMALL else "other" for g in labels]
        out[name] = {
            g: against_expert(records, rows[[x == g for x in labels]]) for g in sorted(set(labels))
        }
    return out


def load_trials(folder: Path | None = None) -> dict[str, list[dict]]:
    """Trial name -> its records. A trial is one folder of records, or a folder with records/ in it."""
    folder = TRIALS if folder is None else folder
    if not folder.is_dir():
        return {}
    out = {}
    for d in sorted(p for p in folder.iterdir() if p.is_dir()):
        records = load(d / "records" if (d / "records").is_dir() else d)
        if records:
            out[d.name] = records
    return out


def _spread(values: list[float]) -> dict:
    return {
        "mean": round(statistics.fmean(values), 4),
        "lowest": min(values),
        "highest": max(values),
        "sd": round(statistics.stdev(values), 4) if len(values) > 1 else None,
    }


def trials(runs: dict[str, list[dict]], expert: pd.DataFrame | None = None) -> dict:
    """Run-to-run spread over the cases every trial answered. `same_answer` needs no expert: the share of
    cases on which all trials agree, per field and on both. `accuracy` is each trial against the expert,
    and the spread of those scores."""
    if len(runs) < 2:
        return {
            "skipped": f"{len(runs)} trial(s) found; spread needs at least two runs of the same cases"
        }
    by = {name: {r["key"]: r for r in records} for name, records in runs.items()}
    shared = sorted(set.intersection(*(set(b) for b in by.values())))
    if not shared:
        return {"skipped": "the trials share no case"}

    def agree(fields) -> int:
        return sum(
            len({tuple(b[k].get(f) or "unknown" for f in fields) for b in by.values()}) == 1
            for k in shared
        )

    out = {
        "trials": len(runs),
        "cases_in_every_trial": len(shared),
        "models": {n: sorted({r.get("model") or "none" for r in rs}) for n, rs in runs.items()},
        "same_answer": {
            **{f: agree((f,)) for f in FIELDS},
            "both": agree(FIELDS),
            "quote_check": agree(("check",)),
        },
    }
    if expert is not None:
        rows = expert[expert.key.isin(shared)]
        scores = {n: against_expert(rs, rows) for n, rs in runs.items()}
        out["accuracy"] = {}
        for f in FIELDS:
            shares = [s[f]["agree"] / s[f]["checked"] for s in scores.values() if s[f]["checked"]]
            out["accuracy"][f] = {
                "per_trial": {n: f"{s[f]['agree']}/{s[f]['checked']}" for n, s in scores.items()},
                **(_spread(shares) if shares else {}),
            }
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
    expert = tables.read(EXPERT) if EXPERT.exists() else None
    result["expert"] = (
        {**against_expert(records, expert), "slices": expert_slices(records, expert)}
        if expert is not None
        else "no expert answers yet: the validation sample has not come back"
    )
    result["trials"] = trials(load_trials(), expert)
    return result
