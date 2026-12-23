"""Organisation-level sheet built from the delegate table and the evidence file.

One row per organisation and set of labels: where the delegates of one org_id carry different labels (for example
the same body listed by two delegations and looked up separately) each set gets its own row, so delegate counts
add up to the delegate table. Delegates with no usable organisation (no org_id) are left out and counted in the
printed summary. `spellings` lists every way the delegations wrote the organisation (added 2026-12-23, so that later lists can
be matched on any of them). No label is changed here; every column is copied from data/processed/delegates.csv or
data/processed/evidence.json.

Run from the study folder:
    uv run python -I -m ti.studies.unfccc_delegates.report.organisations_sheet
"""

import json

import pandas as pd

from ti.studies.unfccc_delegates import tables

DELEGATES = tables.DELEGATES
EVIDENCE = tables.EVIDENCE
OUT = tables.ORGANISATIONS
LABELS = [
    "kind",
    "identified_by",
    "business_sector",
    "sector_code",
    "sector_name",
    "energy_category",
    "evidence_id",
]
PARTS = ["kind", "sector", "fossil", "tier"]


def first(xs: pd.Series) -> str:
    """Most common non-empty value."""
    xs = xs[xs != ""]
    return xs.value_counts().index[0] if len(xs) else ""


def spellings(xs: pd.Series) -> str:
    """Every spelling of the organisation as the delegations wrote it, most used first, joined by " | ".
    Kept so that a later list can be matched on any of them, not only on the one name shown."""
    return " | ".join(
        xs[xs != ""]
        .value_counts(sort=False)
        .sort_index()
        .sort_values(ascending=False, kind="stable")
        .index
    )


def sheet(d: pd.DataFrame, evidence: dict) -> pd.DataFrame:
    d = d.fillna("")
    d = d[d.org_id != ""]
    g = d.groupby(["org_id", *LABELS], sort=False)
    o = g.agg(
        organisation=("matched_entity", first),
        as_written=("organization", first),
        spellings=("organization", spellings),
        delegates=("badge", "size"),
        party=("badge", lambda b: int((b == "Party").sum())),
        overflow=("badge", lambda b: int((b == "Party overflow").sum())),
        delegations=("state", "nunique"),
        states=("state", lambda s: "; ".join(sorted(set(s)))),
    ).reset_index()
    o["organisation"] = o.organisation.where(o.organisation != "", o.as_written)
    o["rows_for_this_org_id"] = o.groupby("org_id").org_id.transform("size")
    for part in PARTS:
        items = [(evidence.get(e, {}).get(part) or [{}]) for e in o.evidence_id]
        if part == "tier":
            o["evidence_tier"] = [i[0].get("tier", "") for i in items]
        o[f"{part}_url"] = [i[0].get("url", "") for i in items]
        if part != "sector":
            o[f"{part}_quote"] = [i[0].get("quote", "") for i in items]
    o["sources_on_file"] = [
        sum(len(evidence.get(e, {}).get(p) or []) for p in PARTS) for e in o.evidence_id
    ]
    cols = [
        "org_id",
        "organisation",
        "spellings",
        "delegates",
        "party",
        "overflow",
        "delegations",
        "states",
        *LABELS,
        "kind_url",
        "kind_quote",
        "sector_url",
        "fossil_url",
        "fossil_quote",
        "evidence_tier",
        "tier_url",
        "tier_quote",
        "sources_on_file",
        "rows_for_this_org_id",
    ]
    return (
        o[cols]
        .sort_values(["delegates", "organisation"], ascending=[False, True])
        .reset_index(drop=True)
    )


def main() -> None:
    d = pd.read_csv(DELEGATES, dtype=str, low_memory=False)
    o = sheet(d, json.loads(EVIDENCE.read_text(encoding="utf-8")))
    o.to_csv(OUT, index=False, encoding="utf-8-sig")
    print(
        f"{len(o)} rows, {o.org_id.nunique()} organisations, {o.delegates.sum()} delegates;",
        f"{int(d.org_id.isna().sum())} delegates with no usable organisation left out;",
        f"{int((o.evidence_id != '').sum())} rows with an evidence id,",
        f"{int((o.sources_on_file > 0).sum())} with a source on file",
    )


if __name__ == "__main__":
    main()
