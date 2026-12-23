"""ti.studies.unfccc_delegates.lookups.outside_confirmed: an outside-model fossil link moves an open business row only when its quote is on the
saved page (rule 2), and never changes the strict label."""

import json

import pandas as pd

from ti.studies.unfccc_delegates.lookups import open_lookups as L
from ti.studies.unfccc_delegates.lookups import outside_confirmed as O
from ti.tools.web.pages import _key

URL = "https://example.org/a"
PAGE = "The company owns and operates LNG carriers across the world."


def _pages(tmp_path):
    (tmp_path / f"{_key(URL)}.json").write_text(json.dumps({"url": URL, "text": PAGE}))
    return tmp_path


def _frame():
    return pd.DataFrame(
        {
            "org_id": ["o1", "o1", "o1", "o2"],
            "kind": [L.BIZ, L.BIZ, "party", L.BIZ],
            "energy_category": ["unknown"] * 4,
            "energy_category_proposed": [
                "open: still unknown",
                "proposed neither: another sector",
                "open: still unknown",
                "open: still unknown",
            ],
        }
    )


def test_quote_on_page_moves_open_business_rows_only(tmp_path):
    acc = {"o1": {"url": URL, "quote": "owns and operates LNG carriers"}}
    d = O.apply(_frame(), acc, _pages(tmp_path), {"o1": "tier_1"})
    assert d.energy_category_proposed.tolist() == [
        L.TIER_LABEL["tier_1"],
        "proposed neither: another sector",
        "open: still unknown",
        "open: still unknown",
    ]
    assert (d.energy_category == "unknown").all()
    assert set(d.loc[d.org_id == "o1", "outside_check"]) == {"on page"}
    assert set(d.loc[d.org_id == "o2", "outside_check"]) == {""}


def test_no_quote_leaves_rows_open(tmp_path):
    d = O.apply(_frame(), {"o1": {"url": "", "quote": ""}}, _pages(tmp_path), {"o1": "tier_2"})
    assert d.energy_category_proposed.tolist() == _frame().energy_category_proposed.tolist()
    assert set(d.loc[d.org_id == "o1", "outside_check"]) == {"no quote"}
    assert set(d.loc[d.org_id == "o1", "outside_fossil"]) == {"tier_2"}


def test_quote_not_on_page_leaves_rows_open(tmp_path):
    acc = {"o1": {"url": URL, "quote": "refines crude oil"}}
    d = O.apply(_frame(), acc, _pages(tmp_path), {"o1": "tier_1"})
    assert d.energy_category_proposed.tolist() == _frame().energy_category_proposed.tolist()
    assert set(d.loc[d.org_id == "o1", "outside_check"]) == {"not on page"}


def test_page_never_saved_leaves_rows_open(tmp_path):
    acc = {"o1": {"url": "https://example.org/missing", "quote": "owns and operates LNG carriers"}}
    d = O.apply(_frame(), acc, tmp_path, {"o1": "tier_1"})
    assert d.energy_category_proposed.tolist() == _frame().energy_category_proposed.tolist()
    assert set(d.loc[d.org_id == "o1", "outside_check"]) == {"page not read"}


def test_checklist_leaves_out_held_one_word_and_person_names():
    d = pd.DataFrame(
        {
            "key": ["k1", "k1", "k2", "k3", "k4", "k5"],
            "kind": [L.BIZ] * 5 + ["party"],
            "energy_category_proposed": ["open: still unknown"] * 6,
            "Home organization": [
                "Acme Shipping Ltd",
                "Acme Shipping Ltd",
                "Held Energy Co",
                "Acme",
                "Jane Doe",
                "Ministry of Energy",
            ],
            "Nominated by": ["X"] * 6,
            "Name": ["A B", "C D", "E F", "G H", "Jane Doe", "I J"],
        }
    )
    g = O.checklist(d, {"k2"})
    assert g.key.tolist() == ["k1"] and g.delegates.tolist() == [2]
    assert list(g.columns) == ["key", "organisation", "delegation", "delegates"]


def test_outside_columns_written_for_every_row():
    d = O.apply(_frame(), {}, approved={})
    for c in O.COLS:
        assert c in d.columns
