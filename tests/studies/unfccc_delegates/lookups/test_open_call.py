"""The call of 2026-12-09 on open business organisations with a look-up result to approve."""

import pandas as pd

from ti.studies.unfccc_delegates.lookups import one_pass as P
from ti.studies.unfccc_delegates.lookups import open_call as C
from ti.studies.unfccc_delegates.lookups import open_lookups as L

OPEN = "open: still unknown"


def frame(rows):
    cols = [
        "key",
        "org_id",
        "kind",
        "energy_category",
        "energy_category_proposed",
        "business_sector",
        "fossil_result",
        "new_lookup_fossil",
        "new_lookup_renewable",
        "new_lookup_check",
    ]
    base = dict.fromkeys(cols, "") | {
        "kind": L.BIZ,
        "energy_category": OPEN,
        "energy_category_proposed": OPEN,
    }
    return pd.DataFrame([base | r for r in rows])


def rec(fossil, check=P.ON_PAGE, **more):
    return {
        "identified": "yes",
        "kind": L.BIZ,
        "fossil": fossil,
        "check": check,
        "sector": "software",
    } | more


def test_second_look_up_none_found_reads_proposed_neither_for_every_row_of_the_organisation():
    d = frame([{"key": "a", "org_id": "o1"}, {"key": "a2", "org_id": "o1"}])
    out = C.apply(d, {"a": rec("unknown")}, {"a": rec("none_found")}, set())
    assert list(out.energy_category_proposed) == [L.NEITHER, L.NEITHER]
    assert list(out.energy_category) == [OPEN, OPEN]


def test_a_tier_stays_open_to_confirm_and_is_never_a_tier_label():
    d = frame([{"key": "a", "org_id": "o1"}])
    out = C.apply(d, {"a": rec("unknown")}, {"a": rec("tier_1")}, set())
    assert list(out.energy_category_proposed) == [L.TIER_OPEN]


def test_first_look_up_counts_only_if_it_is_one_of_2026_12_09():
    d = frame([{"key": "a", "org_id": "o1"}, {"key": "b", "org_id": "o2"}])
    out = C.apply(
        d, {"a": rec("none_found", owed=True), "b": rec("none_found", sector="")}, {}, set()
    )
    assert list(out.energy_category_proposed) == [L.NEITHER, OPEN]


def test_quote_not_on_page_held_key_and_energy_sector_change_nothing():
    d = frame(
        [
            {"key": "a", "org_id": "o1"},
            {"key": "h", "org_id": "o2"},
            {"key": "e", "org_id": "o3", "business_sector": "electricity"},
        ]
    )
    second = {
        "a": rec("none_found", check="quote not on page"),
        "h": rec("none_found"),
        "e": rec("none_found"),
    }
    out = C.apply(d, {}, second, {"h"})
    assert list(out.energy_category_proposed) == [OPEN, OPEN, OPEN]
    assert out.new_lookup_fossil[0] == ""


def test_rows_already_decided_are_not_touched():
    d = frame([{"key": "a", "org_id": "o1", "energy_category_proposed": "fossil link, tier 1"}])
    out = C.apply(d, {}, {"a": rec("none_found")}, set())
    assert list(out.energy_category_proposed) == ["fossil link, tier 1"]


def test_an_approved_key_takes_its_tier_after_the_re_read_and_only_with_its_quote_on_the_page():
    key, tier = next(iter(L.APPROVED.items()))
    d = frame([{"key": key, "org_id": "o1"}, {"key": "b", "org_id": "o2"}])
    out = C.apply(
        d, {key: rec("unknown"), "b": rec("unknown")}, {key: rec(tier), "b": rec(tier)}, set()
    )
    assert list(out.energy_category_proposed) == [L.TIER_LABEL[tier], L.TIER_OPEN]
    assert list(out.energy_category) == [OPEN, OPEN]
    out = C.apply(d, {key: rec("unknown")}, {key: rec(tier, check=P.NOT_ON_PAGE)}, set())
    assert out.energy_category_proposed[0] == OPEN
