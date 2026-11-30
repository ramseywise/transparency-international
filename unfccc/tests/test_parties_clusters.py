import numpy as np
import pandas as pd

from analysis.parties_clusters import cluster, describe, silhouette, tables


def test_silhouette_high_for_separated_groups():
    x = np.array([[0, 0], [0, 0.01], [1, 1], [1, 0.99]])
    assert silhouette(x, np.array([1, 1, 2, 2])) > 0.9


def test_cluster_assigns_small_rows_after_and_numbers_by_size():
    a = [[1.0, 0.0]] * 6 + [[0.0, 1.0]] * 4 + [[0.5, 0.5]] * 3
    shares = pd.DataFrame(a + [[0.95, 0.05]], index=[f"d{i}" for i in range(14)])
    core = pd.Series([True] * 13 + [False], index=shares.index)
    g, after, k, _ = cluster(shares, core)
    assert after["d13"] == 1 and after.sum() == 1
    assert g["d13"] == g["d0"] == 1  # the biggest group, and the nearest centre
    assert g.nunique() == k


def test_describe_keeps_parts_of_five_percent_or_more():
    c = pd.Series({"public_sector": 0.62, "not_identified": 0.35, "other": 0.03})
    assert describe(c) == "public 62% · not stated 35%"


def test_delegation_with_nobody_identified_gets_group_zero():
    rows = []
    for i in range(12):
        for kind in ["public_sector"] * (10 + i % 3) + ["business_and_commercial"] * (i % 4 * 3):
            rows.append({"delegation": f"D{i}", "from_list": kind, "after_search": kind,
                         "step": "identified from list only"})
    rows += [{"delegation": "Z", "from_list": "not_identified", "after_search": "not_identified",
              "step": "not yet searched"}] * 11
    t, prof = tables(pd.DataFrame(rows))
    z = t.set_index("delegation").loc["Z"]
    assert z["constituency_group"] == 0 and z["identified_after"] == 0
    assert 0 not in set(prof.loc[prof["grouping"] == "constituency", "group"])


def test_cell_names_largest_first_with_search_mark_and_rest_counted():
    from analysis.parties_clusters_chart import SHOW, cell_names
    m = pd.DataFrame({"label": [f"C{i}" for i in range(SHOW + 2)],
                      "delegates": range(SHOW + 2),
                      "searched_delegates": [0] * (SHOW + 1) + [5]})
    text = cell_names(m).replace("\n", " ")
    assert text.startswith(f"C{SHOW + 1}*, C{SHOW}, ")
    assert text.endswith("+ 2 more") and "C0" not in text


def test_shares_in_percent_and_zero_when_nobody_identified():
    from analysis.parties_clusters_chart import shares
    t = pd.DataFrame({"search_a": [1, 0], "search_b": [3, 0], "n": [4, 0]})
    s = shares(t, "search", ("a", "b"), "n")
    assert list(s.iloc[0]) == [25.0, 75.0] and list(s.iloc[1]) == [0.0, 0.0]
