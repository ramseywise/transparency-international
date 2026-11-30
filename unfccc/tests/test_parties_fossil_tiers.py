from analysis.parties_fossil_tiers import result


def test_result_groups_tiers_and_keeps_unknown_kinds_apart():
    assert result("tier_2A + tier_2B_O") == "tier 2"
    assert result("tier_1") == "tier 1"
    assert result("none found") == "none found"
    assert result("unknown", "evidence_insufficient") == "unknown"
    assert result("unknown", "not_assessed") == "not assessed"
    assert result("") == result("not searched") == "not searched"
