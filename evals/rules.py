"""The name rules (`rules/name_rules.py`), scored on the UNFCCC register of admitted observers.

The register gives every admitted body a constituency (environmental, research, business and industry, ...). The
rules see only the name. Two measures:
  coverage    how many names the rules give a kind at all
  agreement   of the names in a civil-society constituency that got a kind, how many got civil society
Agreement, not accuracy: UNFCCC's groupings are not the codebook's kinds (a public university sits in "Research
and independent"). A fall in either figure after a rule change is the signal to look.
"""

from collections import Counter

import pandas as pd

from evals.lookup import CIVIL, NOT_CIVIL
from ti.studies.unfccc_delegates import tables
from ti.studies.unfccc_delegates.rules import name_rules


def score(admitted: pd.DataFrame) -> dict:
    kinds = [name_rules.kind(n)[0] for n in admitted.official_name]
    civil = [
        k for k, g in zip(kinds, admitted.constituency, strict=True) if g not in NOT_CIVIL and k
    ]
    business = [
        k
        for k, g in zip(kinds, admitted.constituency, strict=True)
        if g == "Business and Industry" and k
    ]
    return {
        "names": len(kinds),
        "given_a_kind": sum(bool(k) for k in kinds),
        "civil_constituency_given_a_kind": len(civil),
        "of_those_civil_society": Counter(civil)[CIVIL],
        "business_constituency_given_a_kind": len(business),
        "of_those_by_kind": dict(Counter(business).most_common()),
    }


def run() -> dict:
    if not tables.ADMITTED.exists():
        return {"skipped": "data/processed/admitted_ngos.csv is not here"}
    return score(tables.read(tables.ADMITTED))
