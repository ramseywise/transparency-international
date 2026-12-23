import pandas as pd

from ti.studies.unfccc_delegates.report import report_final as RF
from ti.studies.unfccc_delegates.report.evidence_levels import (
    CONFIRMED,
    OPEN,
    SCREENED,
    basis,
    carry,
    levels,
)


def business():
    energy = (
        [RF.F1] * 5 + [RF.F2] * 3 + [RF.FSC] * 2 + [RF.NONE_L] + [RF.NEI_L] * 6 + [RF.OPEN_L] * 3
    )
    code = [""] * 8 + [RF.PIPELINES, "B06"] + [""] * 10
    return pd.DataFrame({"energy": energy, "sector_code": code})


def test_three_levels_add_up_and_sector_code_is_not_documented():
    t = levels(business())
    tot = t[t.energy == "all"].set_index("level").delegates
    assert (tot[CONFIRMED], tot[SCREENED], tot[OPEN]) == (9, 8, 3) and tot.sum() == 20


def test_basis_rows_and_exclusions():
    t = basis(business(), expansion=2).set_index("what").delegates
    assert t["all tier 1 and 2"] == 10 and t["without the sector-code delegates"] == 8
    assert t["without pipelines"] == 9 and t["without the expansion-list matches"] == 8
    assert t["without sector-code delegates and expansion-list matches"] == 6


def test_carry_over_counts_every_delegate_once():
    w = pd.DataFrame(
        {
            "match_method": ["same", "same", ""],
            "match_confidence": ["high", "high", ""],
            "kind": [RF.BIZ_KIND, "public_sector", RF.BIZ_KIND],
            "energy_category_proposed": [RF.F1, "", "open: still unknown"],
        }
    )
    t = carry(w)
    assert t.delegates.sum() == 3 and t.business.sum() == 2 and t.tier_1_2.sum() == 1
    assert "not recorded" in set(t.match_method)
