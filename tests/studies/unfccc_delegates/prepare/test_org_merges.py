"""Spellings decided to be one organisation take one id (decisions.md, 2026-12-09)."""

import pandas as pd

from ti.studies.unfccc_delegates.prepare import org_merges as M

MERGES = {"o1": {"ids": ("o2",), "keys": ("k3",), "name": "One Company"}}


def frame():
    return pd.DataFrame(
        {
            "org_id": ["o1", "o2", "", "", "o9"],
            "key": ["k1", "k2", "k3", "k4", "k3"],
            "matched_entity": ["A", "B", "", "", "Other"],
            "energy_category_proposed": list("vwxyz"),
        }
    )


def test_other_ids_and_keyed_rows_with_no_id_take_the_kept_id_and_name():
    out = M.apply(frame(), MERGES)
    assert list(out.org_id) == ["o1", "o1", "o1", "", "o9"]
    assert list(out.matched_entity) == ["One Company"] * 3 + ["", "Other"]


def test_labels_are_untouched_and_a_second_run_changes_nothing():
    d = frame()
    out = M.apply(d, MERGES)
    assert list(out.energy_category_proposed) == list(d.energy_category_proposed)
    assert M.apply(out, MERGES).equals(out)
    assert list(d.org_id) == ["o1", "o2", "", "", "o9"]


def test_the_listed_merges_keep_an_id_that_is_not_also_merged_away():
    for keep, m in M.MERGES.items():
        assert keep not in m["ids"] and m["name"]
