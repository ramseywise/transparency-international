import pandas as pd

from analysis import final_charts as FC
from analysis import final_dataset as FDS


def test_sector_from_tier_fills_only_unknown_and_prefers_tier_1():
    sector = pd.Series(["unknown", "unknown", "unknown", "B06", "unknown"])
    res = pd.Series(["tier", "tier", "tier", "tier", "none found"])
    tiers = pd.Series(["tier_2A; tier_1", "tier_2A", "tier_3", "tier_1", "tier_1"])
    out = FDS.sector_from_tier(sector, res, tiers)
    assert out.tolist()[:3] == ["fossil", "electricity", "finance"]
    assert out.isna().tolist()[3:] == [True, True]


def test_sector_from_tier_also_fills_holding():
    out = FDS.sector_from_tier(pd.Series(["holding"]), pd.Series(["tier"]),
                               pd.Series(["tier_2A + tier_2B_O"]))
    assert out.tolist() == ["electricity"]


def test_fossil_cat_uses_the_headline_tier_not_2b_s_alone():
    assert FC.fossil_cat("tier", "tier_2A + tier_2B_O", "") == "tier 2"
    assert FC.fossil_cat("tier", "tier_2B_S", "") == "evidence not enough"
    assert FC.fossil_cat("tier", "tier_1 + tier_2B_S", "") == "tier 1"


def test_energy_cat_precedence():
    assert FC.energy_cat("tier 1", "word", signal="tier 2") == "tier 1"
    assert FC.energy_cat("none found", None, signal="tier 1", finance=True) == "none found"
    assert FC.energy_cat("evidence not enough", "word", signal="tier 2") == "tier 2"
    assert FC.energy_cat("evidence not enough", "word", finance=True) == "tier 3"
    assert FC.energy_cat("evidence not enough", None) == "undetermined"
    assert FC.energy_cat("", None) == "not searched"
    assert FC.energy_cat("not searched", None) == "not searched"
    assert FC.energy_cat("not assessed", None) == "not assessed"
    assert FC.energy_cat("not assessed", None, finance=True) == "tier 3"


def test_code_signal():
    assert FC.code_signal("B06", "") == "tier 1"
    assert FC.code_signal("D35.2", "") == "tier 2"
    assert FC.code_signal("other", "tier: tier_2A (candidate)") == "tier 2"
    assert FC.code_signal("D35.3", None) is None
    assert FC.code_signal("unknown", "tier: tier_2B_S (candidate)") is None


def test_sector_counts_sum_and_split_unknown():
    g = pd.DataFrame({"sg": ["fossil", "electricity", "unknown", "finance"],
                      "sg_from_tier": [False, True, False, False]})
    r = FC.sector_counts(g)
    assert sum(v for k, v in r.items() if k != "sector from tier") == 4
    assert r["sector unknown"] == 1 and r["sector electricity"] == 1
    assert r["sector from tier"] == 1


def test_kind_rows_split_searched_uses_identified_by_buckets():
    full = pd.DataFrame({"counted_once": [True, True, True, True, False],
                         "kind_counted": ["unknown", "unknown", "", "public_sector", "unknown"],
                         "identified_by": ["3 searched, still unknown",
                                           "4 needs organisation search",
                                           "1 identified by rule", "1 identified by rule",
                                           "3 searched, still unknown"],
                         "badge": ["Party", "Party", "Overflow", "Party", "Party"],
                         "delegation": ["X"] * 5})
    k = lambda rows: {r["kind"]: r["delegates"] for r in rows}
    assert k(FC.kind_rows(full)) == {"not_identified": 3, "public_sector": 1}
    assert k(FC.kind_rows(full, split_searched=True)) == {
        "not_identified": 1, "not_run": 2, "public_sector": 1}
