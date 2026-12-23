"""Open business organisations: the look-up queue and the reading of results (docs/decisions.md, 2026-12-08)."""

import pandas as pd

from ti.studies.unfccc_delegates.lookups import one_pass as OP
from ti.studies.unfccc_delegates.lookups import open_lookups as O

OPEN = "open: still unknown"


def test_reread_leaves_settled_rows_alone():
    assert (
        O.reread("fossil link, tier 1", "fossil", "", "none_found", OP.ON_PAGE)
        == "fossil link, tier 1"
    )
    assert (
        O.reread("proposed neither: finance", "finance", "", "tier_3", OP.ON_PAGE)
        == "proposed neither: finance"
    )


def test_reread_none_found_needs_the_quote_on_the_page():
    assert O.reread(OPEN, "industry", "", "none_found", OP.ON_PAGE) == O.NEITHER
    assert O.reread(OPEN, "industry", "", "none_found", OP.NOT_ON_PAGE) == OPEN
    assert O.reread(OPEN, "industry", "", "none_found", "no quote given") == OPEN


def test_reread_never_moves_an_energy_sector_to_neither():
    for sector in O.ENERGY_SECTORS:
        assert O.reread(OPEN, sector, "", "none_found", OP.ON_PAGE) == OPEN
        assert O.reread(OPEN, sector, O.ONE_PASS_NONE, "", "") == OPEN


def test_reread_earlier_one_pass_none_found_counts():
    assert O.reread("open: label to confirm", "services", O.ONE_PASS_NONE, "", "") == O.NEITHER


def test_reread_tier_stays_open_and_names_nobody():
    for tier in ("tier_1", "tier_2", "tier_3"):
        assert O.reread(OPEN, "unknown", "", tier, OP.ON_PAGE) == O.TIER_OPEN
        assert O.reread(OPEN, "unknown", "", tier, OP.NOT_ON_PAGE) == OPEN
    assert O.TIER_OPEN.startswith("open")


def test_reread_unknown_changes_nothing():
    assert O.reread(OPEN, "unknown", "", "unknown", OP.ON_PAGE) == OPEN
    assert O.reread(OPEN, "unknown", "", "", "") == OPEN


def table(rows):
    cols = [
        "Name",
        "Nominated by",
        "Home organization",
        "kind",
        "org_id",
        "energy_category_proposed",
        "business_sector",
        "fossil_result",
        "new_lookup_fossil",
        "new_lookup_renewable",
        "new_lookup_check",
        "key",
    ]
    return pd.DataFrame(rows, columns=cols)


def row(key, org, proposed=OPEN, kind=O.BIZ, name="A Person", org_id="", looked=""):
    return [name, "Land", org, kind, org_id, proposed, "unknown", "", looked, "", "", key]


def test_queue_keeps_open_business_with_enough_delegates():
    d = table(
        [
            row("k1", "Alpha Works"),
            row("k1", "Alpha Works"),
            row("k2", "Beta Works"),
            row("k3", "Gamma Works", proposed="proposed neither: finance"),
            row("k3", "Gamma Works", proposed="proposed neither: finance"),
            row("k4", "Delta Works", kind="public_sector"),
            row("k4", "Delta Works", kind="public_sector"),
        ]
    )
    q = O.queue(d, set(), set())
    assert [(r["key"], r["delegates"]) for r in q] == [("k1", 2)]
    assert {r["key"] for r in O.queue(d, set(), set(), min_delegates=1)} == {"k1", "k2"}


def test_queue_skips_saved_held_looked_up_single_word_and_person_names():
    d = table(
        [
            row("k1", "Alpha Works"),
            row("k1", "Alpha Works"),
            row("k2", "Beta Works"),
            row("k2", "Beta Works"),
            row("k3", "Gamma Works", looked="unknown"),
            row("k3", "Gamma Works", looked="unknown"),
            row("k4", "Solo"),
            row("k4", "Solo"),
            row("k5", "Jo Bloggs", name="Jo Bloggs"),
            row("k5", "Jo Bloggs"),
            row("k6", "Zeta Works", org_id="e1"),
            row("k6", "Zeta Works", org_id="e1"),
            row("k7", "Zeta Works Ltd", org_id="e1"),
            row("k7", "Zeta Works Ltd", org_id="e1"),
        ]
    )
    assert O.queue(d, saved={"k1", "k6"}, held={"k2"}) == []


def test_merge_keeps_earlier_queue_and_adds_only_new_keys():
    old = [{"key": "a", "delegates": 3}]
    assert O.merge(old, [{"key": "a", "delegates": 1}, {"key": "b", "delegates": 1}]) == [
        {"key": "a", "delegates": 3},
        {"key": "b", "delegates": 1},
    ]
    assert O.merge([], []) == []


def test_apply_fills_only_queued_keys_and_rereads():
    d = table(
        [
            row("k1", "Alpha Works"),
            row("k2", "Beta Works"),
            row("k3", "Gamma Works"),
            row("k4", "Delta Works", kind="public_sector"),
        ]
    )
    records = {
        "k1": dict(fossil="none_found", renewable="unknown", check=OP.ON_PAGE),
        "k2": dict(fossil="tier_1", renewable="no", check=OP.ON_PAGE),
        "k3": dict(fossil="none_found", renewable="no", check=OP.ON_PAGE),
        "k4": dict(fossil="none_found", renewable="no", check=OP.ON_PAGE),
    }
    out = O.apply(d, records, queued={"k1", "k2", "k4"}).set_index("key")
    assert out.energy_category_proposed.to_dict() == {
        "k1": O.NEITHER,
        "k2": O.TIER_OPEN,
        "k3": OPEN,
        "k4": OPEN,
    }
    assert out.new_lookup_fossil.to_dict() == {
        "k1": "none_found",
        "k2": "tier_1",
        "k3": "",
        "k4": "none_found",
    }
    assert d.energy_category_proposed.eq(OPEN).all()


def test_apply_records_a_missing_quote():
    d = table([row("k1", "Alpha Works")])
    out = O.apply(d, {"k1": dict(fossil="unknown", renewable="unknown", check="")}, {"k1"})
    assert out.new_lookup_check[0] == "no quote given" and out.energy_category_proposed[0] == OPEN


def test_approved_key_takes_its_tier_only_from_a_checked_candidate():
    key, tier = next(iter(O.APPROVED.items()))
    assert O.approved(O.TIER_OPEN, key, tier, OP.ON_PAGE) == O.TIER_LABEL[tier]
    assert O.approved(O.TIER_OPEN, key, tier, OP.NOT_ON_PAGE) == O.TIER_OPEN
    assert O.approved(O.TIER_OPEN, "not-approved", tier, OP.ON_PAGE) == O.TIER_OPEN
    assert O.approved(OPEN, key, tier, OP.ON_PAGE) == OPEN
    other = "tier_2" if tier != "tier_2" else "tier_1"
    assert O.approved(O.TIER_OPEN, key, other, OP.ON_PAGE) == O.TIER_OPEN


def test_ten_keys_are_approved():
    assert len(O.APPROVED) == 10 and set(O.APPROVED.values()) <= set(O.TIER_LABEL)
