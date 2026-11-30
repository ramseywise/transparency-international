import pandas as pd

from analysis.parties_business_gap import gap


def test_gap_keeps_high_business_and_searched_first_then_rise():
    t = pd.DataFrame({
        "delegation": ["A", "B", "C"], "delegates": [100, 100, 100],
        "list_business_and_commercial": [10, 20, 30],
        "search_business_and_commercial": [30, 20, 30],
        "identified_after": [60, 80, 100],
        "constituency_group": [2, 2, 1], "declaration_group": [2, 1, 1],
        "searched_delegates": [0, 100, 0]})
    g = gap(t)
    assert list(g["delegation"]) == ["B", "A"]          # C is not high business; B searched
    a = g.set_index("delegation").loc["A"]
    assert round(a["rise"], 3) == 0.4                   # 30/60 - 10/100
    assert a["found"] == 20 and g.iloc[0]["found"] == 0
    assert list(g["row"]) == ["Mostly declared", "Less declared"]
