"""Kinds from the UNFCCC admitted-NGO list (reference_kinds). No network, no real names."""
from __future__ import annotations

import pandas as pd

from analysis import reference_kinds as RK

NGOS = pd.DataFrame([
    {"official_name": "Green Futures", "contact_person": "Ms Ann Example", "country": "Kenya",
     "constituency": "Environmental"},
    {"official_name": "Industry Forum", "contact_person": "Bob Sample; Cy Other", "country": "Japan",
     "constituency": "Business and Industry"},
    {"official_name": "City Network", "contact_person": "Dee Person", "country": "Brazil",
     "constituency": "Local government and Municipal authorities"},
])


def row(case, name, known="", country="Kenya"):
    return {"case": case, "name": name, "other_spellings": [], "country_context": country,
            "known_kind": known}


def test_constituency_mapping():
    out = RK.org_kinds([row("1", "Green Futures"), row("2", "Industry Forum", country="Japan"),
                        row("3", "City Network", country="Brazil")], NGOS)
    civil, bus, local = (out[k] for k in sorted(out, key=lambda k: out[k]["case"]))
    assert civil["kind"] == "civil_society_and_other_non_state" and civil["confidence"] == "low"
    assert civil["next_step"].startswith("no search")
    assert bus["kind"] == "" and bus["next_step"] == "full search"
    assert local["kind"] == "" and local["next_step"] == ""  # identity search stays


def test_conflict_with_a_name_rule_sets_nothing():
    out = RK.org_kinds([row("1", "Green Futures", known="business_and_commercial")], NGOS)
    e = next(iter(out.values()))
    assert e["kind"] == "" and e["next_step"] == "" and "conflict" in e


def test_person_match_needs_one_ngo_in_the_same_country():
    sheet = pd.DataFrame([
        {"badge": "b1", "sheet_row": 1, "Name": "Example, Ann", "delegation": "Kenya",
         "Home organization": "-"},
        {"badge": "b2", "sheet_row": 2, "Name": "Ann Example", "delegation": "Norway",
         "Home organization": "-"},
        {"badge": "b3", "sheet_row": 3, "Name": "Cy Other", "delegation": "Japan",
         "Home organization": "Some Ministry"},
    ])
    out = RK.person_kinds(sheet, NGOS)
    assert list(out) == ["b1||1"]  # wrong country and has-an-organisation rows are skipped
    assert "Example" not in str(out)  # the name is not stored
