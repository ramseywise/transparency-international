"""Gap filling from held evidence: spellings, held kinds, sectors."""
import pandas as pd

from analysis import final_charts as C
from analysis import gap_fill as GF
from analysis import search_lists as SL

BUS = GF.BUS
ENTRIES = {"a": {"classified": True, "n": 2}, "b": {"classified": True, "n": 1}}


def spell(names, cases, kinds, fixed=None, delegations=None):
    return GF.spelling_cases(delegations or ["X"] * len(names), names, cases, kinds,
                             fixed or [False] * len(names), ENTRIES, lambda e: e["n"])


def test_spellings_share_the_record_inside_one_delegation_only():
    names = ["Acme Holdings", "ACME Holdings (AH)", "Acme Holdings"]
    got = spell(names, ["a", "", ""], [BUS, "", ""], delegations=["X", "X", "Y"])
    assert got == ["a", "a", ""]


def test_conflicting_kinds_and_matched_ids_are_not_moved():
    names = ["Acme Holdings", "ACME Holdings", "Acme  Holdings"]
    assert spell(names, ["a", "b", ""], [BUS, "public_sector", ""]) == ["a", "b", ""]
    assert spell(names[:2], ["a", ""], [BUS, ""], fixed=[False, True]) == ["a", ""]


def table(names, kinds, steps):
    full = pd.DataFrame({"kind_counted": kinds, "kind_counted_from": "", "next_step": steps,
                         "org_fossil_result": "", "case": ""})
    rows = pd.DataFrame({"delegation": "X", "Home organization": names, "Department": ""})
    return full, rows


def test_held_kind_is_counted_beside_and_a_ruling_to_hold_stays():
    full, rows = table(["Acme Holdings", "ACME Holdings"], [BUS, ""], ["", "organisation search: kind"])
    got = GF.held_kinds(full, rows, {}, rd={})
    assert got.at[1, "kind_counted"] == BUS and got.at[1, "kind_held_method"].startswith(GF.PREFIX)
    full, rows = table(["Acme Holdings", "ACME Holdings"], [BUS, ""], ["", ""])
    got = GF.held_kinds(full, rows, {}, rd={"held": ["X|acme holdings"]})
    assert got.at[0, "kind_held"] == "" and got.at[1, "kind_held"] == ""


def test_name_sector_only_for_clear_words():
    assert GF.name_sector("Acme Insurance") == "64-66"
    assert GF.name_sector("Acme Consulting") == "70.2"
    assert GF.name_sector("Central Bank of X") == ""
    assert GF.name_sector("Acme Trading") == ""


def businesses():
    return pd.DataFrame({"organisation": ["Acme Insurance"], "kind_final": [BUS],
                         "sector_final": ["unknown"], "sector_inferred": [pd.NA]})


def test_name_sector_sits_beside_and_leaves_sector_final():
    got = GF.sectors(businesses())
    assert got.at[0, "sector_final"] == "unknown"
    assert (got.at[0, "sector_inferred"], got.at[0, "sector_inferred_from"]) == ("64-66", GF.SECTOR_NAME)


def test_a_sector_from_a_name_never_moves_a_fossil_category():
    t = GF.sectors(businesses()).assign(
        fossil_final="unknown", renewable_final="unknown", org_fossil_proposed=pd.NA,
        org_fossil_result="unknown", counted_once=True, delegation="X",
        org_fossil_tiers="", org_unknown_settle="")
    plain = t.assign(sector_inferred=pd.NA, sector_inferred_from="")
    got, base = C.business_frame(t), C.business_frame(plain)
    assert list(got["energy"]) == list(base["energy"])
    assert list(got["sg"]) == ["finance"] and not got["sg_from_tier"].any()


def test_counted_kinds_stay_in_the_search_lists():
    assert SL._counted_here('{"kind": {"method": "held evidence: 1 name rule"}}') == "Home organization"
    assert SL._counted_here('{"kind": {"method": "held evidence: spelling variant in the delegation"}}') == ""
    assert SL._counted_here("") == ""
