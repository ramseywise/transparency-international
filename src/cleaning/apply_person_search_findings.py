"""Copy already accepted, URL-backed person-search findings into the delegate CSV.

The person-search result remains the source of record.  This projection makes its
organisation, kind, sector and any positive energy findings available alongside
the other research fields in ``delegates_with_references.csv``.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

CSV = Path("data/processed/delegates_with_references.csv")
RESULTS = Path("data/processed/person_search/results.csv")
FIELDS = ("research_kind", "research_sector", "research_fossil_link",
          "research_renewable_link", "research_confidence", "research_evidence_ref",
          "research_notes")


def _value(row: object, column: str) -> str:
    """Read a pandas Series or an ``itertuples`` record without propagating NaN."""
    value = row.get(column, "") if hasattr(row, "get") else getattr(row, column, "")
    return "" if pd.isna(value) else str(value).strip()


def main() -> None:
    delegates = pd.read_csv(CSV, dtype=str, keep_default_na=False, low_memory=False)
    results = pd.read_csv(RESULTS, dtype=str, keep_default_na=False)
    for field in FIELDS:
        if field not in delegates:
            delegates[field] = ""
    delegates["badge"] = delegates["sheet"].map(
        {"Parties": "Party", "Party overflow": "Party overflow"})
    delegates["sheet_row"] = delegates.groupby("sheet").cumcount() + 1
    accepted = results[(results["check"] == "accepted") & results["ps_kind"].ne("")
                       & results["employer_url"].ne("")].copy()
    accepted["sheet_row"] = accepted["sheet_row"].astype(int)
    by_row = {(r.badge, r.sheet_row): r for r in accepted.itertuples(index=False)}
    changed = 0
    for i, row in delegates.iterrows():
        found = by_row.get((row["badge"], row["sheet_row"]))
        if found is None or row["research_evidence_ref"]:
            continue
        fossil_url = _value(found, "fossil_url")
        renewable_url = _value(found, "renewable_url")
        links = [found.employer_url, *[u for u in (fossil_url, renewable_url)
                                       if u and u != found.employer_url]]
        delegates.loc[i, list(FIELDS)] = [
            found.ps_kind,
            _value(found, "sector") or "unknown",
            _value(found, "fossil_link") or "unknown",
            _value(found, "renewable_link") or "unknown",
            "low (accepted person search; source not independently re-opened)",
            " | ".join(links),
            f"Employer identified as {found.employer}; person-to-employer match passed the "
            "stored surname/two-name-word check. Imported from person_search/results.csv.",
        ]
        changed += 1
    delegates.drop(columns=["badge", "sheet_row"]).to_csv(CSV, index=False)
    print(f"Projected {changed} accepted person-search findings into {CSV}")


if __name__ == "__main__":
    main()
