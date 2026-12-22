import pandas as pd

from analysis import person_search_business as B


def test_next_number_skips_other_series_and_gaps():
    assert B.next_number(["T01", "T32", "C27", "P", "T05"], "T") == 33
    assert B.next_number(["C02", "C27"], "C") == 28
    assert B.next_number([], "T") == 1


def test_selected_takes_rule_business_only(monkeypatch):
    from analysis import final_dataset as F
    monkeypatch.setattr(F, "no_org", lambda f: pd.Series(True, index=f.index))
    full = pd.DataFrame({
        "counted_once": [True, True, True, True, False],
        "role_kind": [B.PS.BUSINESS, B.PS.BUSINESS, "public_sector", "", B.PS.BUSINESS],
        "role_rule": ["R-TITLE-BUS-CORP", "person search: employer X", "R-DEPT-GOV", "",
                      "R-DEPT-BUS"],
    })
    assert B.selected(full).tolist() == [True, False, False, False, False]
