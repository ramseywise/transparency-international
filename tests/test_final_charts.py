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


# ---------- the open part of the bar split by sector; outside findings (2026-12-03) ----------

def test_open_cat_splits_by_sector_and_only_for_open_energy_keys():
    assert FC.open_cat("tier 1", "fossil") == "" and FC.open_cat("renewable word", "services") == ""
    assert FC.open_cat("undetermined", "electricity") == "open: energy sector"
    assert FC.open_cat("not searched", "finance") == "open: energy sector"
    assert FC.open_cat("none found", "services") == "open: other sector"
    assert FC.open_cat("undetermined", "holding") == "open: sector not known"
    assert FC.open_cat("not searched", "unknown") == "open: not searched"


def test_outside_cat_promotes_tier_1_and_2a_only_and_keeps_our_own_tier():
    x = FDS.X_FOSSIL
    assert FC.outside_cat("evidence not enough", x + "tier_1 (unverified)") == "tier 1"
    assert FC.outside_cat("none found", x + "tier_2A (unverified)") == "tier 2"
    assert FC.outside_cat("none found", x + "tier_2B (unverified)") == "evidence not enough"
    assert FC.outside_cat("not searched", x + "tier not assigned (unverified)") == \
        "evidence not enough"
    assert FC.outside_cat("tier 2", x + "tier_1 (unverified)") == "tier 2"
    assert FC.outside_cat("none found", "none found") == "none found"
    assert FC.outside_cat("not searched", float("nan")) == "not searched"


def _delegates(**cols):
    n = len(next(iter(cols.values())))
    base = {"counted_once": [True] * n, "kind_final": [FC.BUSINESS_KIND] * n,
            "org_fossil_result": [""] * n, "org_fossil_tiers": [""] * n,
            "org_unknown_settle": [""] * n, "fossil_final": ["unknown"] * n,
            "sector_final": ["unknown"] * n, "org_fossil_proposed": [""] * n,
            "renewable_final": ["unknown"] * n}
    return pd.DataFrame(base | cols)


def test_business_frame_outside_tier_is_shown_but_not_counted_as_met():
    d = _delegates(org_fossil_result=["tier", "none found", "unknown"],
                   org_fossil_tiers=["tier_1", "", ""],
                   fossil_final=["tier: tier_1", FDS.X_FOSSIL + "tier_1 (unverified)",
                                 FDS.X_FOSSIL + "tier_2B (unverified)"])
    b = FC.business_frame(d)
    assert b["energy"].tolist() == ["tier 1", "tier 1", "undetermined"]
    assert b["tier_met"].tolist() == [True, False, False]
    assert b["tier_outside"].tolist() == [False, True, False]
    r = FC.energy_counts(b)
    assert r["tier 1"] == 2 and r["tier 1 met"] == 1 and r["tier outside"] == 1


def test_business_frame_outside_renewable_counts_as_named_and_person_search_does_not():
    b = FC.business_frame(_delegates(renewable_final=[FDS.X_RENEWABLE, FDS.PS_RENEWABLE]))
    assert b["energy"].tolist() == ["renewables named", "not searched"]


def test_energy_counts_open_keys_add_up_to_the_open_energy_keys():
    d = _delegates(org_fossil_result=["none found", "unknown", "unknown", "", "tier"],
                   org_fossil_tiers=["", "", "", "", "tier_2A"],
                   sector_final=["69-75", "D35.3", "unknown", "unknown", "D35.3"])
    r = FC.energy_counts(FC.business_frame(d))
    assert [r[k] for k, *_ in FC.OPEN] == [1, 1, 1, 1]
    assert sum(r[k] for k, *_ in FC.OPEN) == sum(r[k] for k in FC.OPEN_FROM) == 4
    assert r["tier 2"] == 1 and r["tier outside"] == 0
