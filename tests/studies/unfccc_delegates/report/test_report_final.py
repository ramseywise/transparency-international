import pandas as pd

from ti.studies.unfccc_delegates.report import report_final as R


def test_kind_set_by_rule_counts_even_without_a_usable_organisation():
    d = pd.DataFrame(
        {
            "kind": ["public_sector", "public_sector", "unknown", "unknown"],
            "unusable": [False, True, False, True],
        }
    )
    d["unk_named"] = (d.kind == "unknown") & ~d.unusable
    d["never_looked_up"] = d.unk_named
    rows = {row: count for row, _, count, _ in R.uncertainty_delegate_rows(d)}
    assert rows["kind of body identified or set by rule"] == 2
    assert rows["  of which: kind of body set by a rule all the same"] == 1
    assert rows["missing in the source: no usable organisation on the list"] == 2


def test_sector_block_sorts_codes_into_five_blocks():
    assert R.sector_block("B06") == R.BLOCK_F
    assert R.sector_block("H49.5") == R.BLOCK_F
    assert R.sector_block("D35.12") == R.BLOCK_E
    assert R.sector_block("10-33") == R.BLOCK_I
    assert R.sector_block("49-53") == R.BLOCK_I
    assert R.sector_block("64-66") == R.BLOCK_FIN
    assert R.sector_block("holding") == R.BLOCK_FIN
    assert R.sector_block("M70.2") == R.BLOCK_O
    assert R.sector_block("") == R.NOT_EST
    assert R.sector_block(float("nan")) == R.NOT_EST


def test_sector_proposed_only_for_open_business_delegates_in_the_four_codes():
    business = pd.Series([True, True, True, False, True])
    energy = pd.Series([R.OPEN_L, R.F1, R.OPEN_L, R.OPEN_L, R.OPEN_L])
    code = pd.Series(["B06", "B06", "B09", "C19", "H49.5"])
    assert list(R.sector_proposed(business, energy, code)) == [True, False, False, False, True]


def _badge_frame():
    d = pd.DataFrame(
        {
            "delegation": ["A", "A", "A", "B", "B", "C"],
            "badge2": ["Party", "overflow", "overflow", "Party", "overflow", "Party"],
            "business": [True, True, True, True, False, False],
            "energy": [R.F1, R.F2, R.OPEN_L, R.NEI_L, R.OPEN_L, R.OPEN_L],
        }
    )
    d["strict"] = d.business & d.energy.isin([R.F1, R.F2])
    d["proposed"] = False
    return d


def test_energy_by_badge_rows_add_up_to_both_badges():
    t = R.energy_by_badge(_badge_frame()).set_index("badge")
    both, parts = t.loc["Both badges"], t.drop(index="Both badges")
    for col in (
        "delegates",
        "business",
        "tier_1",
        "tier_2",
        "tier_1_and_2",
        "no_fossil_link",
        "open",
    ):
        assert parts[col].sum() == both[col], col
    assert both["business"] == 4 and both["tier_1_and_2"] == 2 and both["no_fossil_link"] == 1


def test_strict_by_delegation_badge_keeps_every_delegation():
    t = R.strict_by_delegation_badge(_badge_frame())
    t = t.set_index("delegation") if "delegation" in t.columns else t
    assert len(t) == 3
    assert t.loc["A", "tier 1 and 2, Party"] == 1 and t.loc["A", "tier 1 and 2, overflow"] == 1
    assert t.loc["B", "business, Party"] == 1 and t.loc["B", "tier 1 and 2, Party"] == 0
    assert t.loc["C", "business, Party"] == 0


def test_fossil_tie_class_any_tier_1_or_2_delegate_makes_a_tie():
    t = pd.DataFrame(
        {
            "business": [10, 100, 10, 0, 6],
            "strict_links": [3, 2, 0, 0, 0],
            "renewables_only": [0, 0, 1, 0, 4],
            "neither_full_search": [0, 50, 2, 0, 0],
            "proposed_neither": [0, 40, 1, 0, 1],
            "fossil_open": [7, 8, 6, 0, 1],
        }
    )
    assert list(R.fossil_tie_class(t)) == [R.TIE_HI, R.TIE_LO, R.OPEN_L, R.NO_BIZ, R.REN_L]


def test_sector_code_delegates_count_with_tier_1_and_2_and_keep_their_own_column():
    d = _badge_frame()
    d.loc[2, "energy"] = R.FSC  # delegation A, overflow, was open
    d["strict"] = d.business & d.energy.isin([R.F1, R.F2, R.FSC])
    t = R.energy_by_badge(d).set_index("badge")
    both = t.loc["Both badges"]
    assert both["tier_1_and_2"] == 3 and both["from_sector_code"] == 1
    assert both["tier_1_and_2_without_sector_code"] == 2 and both["open"] == 0
    assert (
        t.loc["Party overflow badge", "from_sector_code"] == 1
        and t.loc["Party badge", "from_sector_code"] == 0
    )
    assert R.G5[R.FSC] == "tier 1 or 2" and R.FSC in R.E


def test_route_tells_rule_from_web_search_and_the_three_kinds_of_unknown():
    assert R.route("public_sector", "1 by rule from the list entry") == R.R_RULE
    assert R.route("business_and_commercial", "2 web search") == R.R_WEB
    assert R.route("business_and_commercial", "fossil search") == R.R_FOSSIL
    assert R.route("unknown", "3 searched, not identified") == R.R_TRIED
    assert R.route("unknown", "by rule") == R.R_RULE_NONE
    assert R.route("unknown", float("nan")) == R.R_NONE


def _group_frame():
    """Four delegates: the first sits in the first two groups, the second in the first, the third in the last,
    the fourth in none."""
    member = {k: [False] * 4 for k in R.GORDER}
    member[R.GORDER[0]] = [True, True, False, False]
    member[R.GORDER[1]] = [True, False, False, False]
    member[R.GORDER[-1]] = [False, False, True, False]
    return pd.DataFrame({"bloc: " + k: v for k, v in member.items()})


def test_group_masks_overlap_and_the_rest_row_holds_delegates_in_no_group():
    m = dict(R.group_masks(_group_frame()))
    assert len(R.GORDER) == 15 and "Umbrella Group" in R.GORDER and "African Group" in R.GORDER
    assert [int(m[k].sum()) for k in R.GORDER] == [2, 1] + [0] * 12 + [1]
    assert list(m[R.NO_BLOC]) == [False, False, False, True]
    assert m[R.ALL_ROW].all()


def test_paid_fossil_by_delegation_counts_only_paid_business_delegates_and_keeps_tiers_apart():
    d = pd.DataFrame(
        {
            "delegation": ["A", "A", "A", "A", "B", "B"],
            "badge2": ["Party", "overflow", "Party", "Party", "Party", "overflow"],
            "business": [True, True, True, False, True, True],
            "relation": [R.REL[0], R.REL[1], R.REL[2], R.REL[0], R.REL[0], R.REL[2]],
            "energy": [R.F1, R.F2, R.F1, R.F1, R.OPEN_L, R.F2],
        }
    )
    d["strict"] = d.business & d.energy.isin([R.F1, R.F2])
    d["proposed"] = False
    t = R.paid_fossil_by_delegation(d).set_index("delegation")
    assert list(t.index) == ["A", "B"]
    assert t.loc["A", "paid business"] == 2 and t.loc["A", "paid tier 1 and 2"] == 2
    assert t.loc["A", "tier_1, Party"] == 1 and t.loc["A", "tier_2, overflow"] == 1
    assert t.loc["A", "tier 1 and 2"] == 3  # the guest counts in the total, not among the paid
    assert t.loc["B", "paid business"] == 1 and t.loc["B", "paid tier 1 and 2"] == 0


def test_group_profile_not_known_parts_do_not_overlap_and_groups_can_share_a_delegate():
    d = _group_frame()
    d["delegation"] = ["A", "B", "C", "D"]
    d["business"] = [True, True, False, True]
    d["energy"] = [R.F1, R.OPEN_L, R.OPEN_L, R.OPEN_L]
    d["unusable"] = [
        False,
        False,
        True,
        True,
    ]  # the fourth: business, open, and no usable organisation
    d["unk_named"] = [False, False, False, False]
    d["relation"] = R.REL[0]
    d["badge2"] = "Party"
    d["strict"] = d.business & d.energy.isin([R.F1, R.F2])
    g = pd.DataFrame(
        {"strict_links": [1, 0, 0, 0], "pattern": ["High business"] * 4}, index=list("ABCD")
    )
    t = R.group_profile(d, g).set_index("group")
    first, rest, everyone = t.loc[R.GORDER[0]], t.loc[R.NO_BLOC], t.loc[R.ALL_ROW]
    assert (
        first.delegations,
        first.delegates,
        first.tier_1,
        first.business_open,
        first.not_known,
    ) == (2, 2, 1, 1, 1)
    assert t.loc[R.GORDER[1], "tier_1"] == 1  # the same delegate counts in both of their groups
    assert (rest.no_usable_organisation, rest.business_open, rest.not_known) == (1, 0, 1)
    assert (
        everyone.not_known == 3
        and everyone.tier_1_and_2 == 1
        and everyone.not_known_per_known_fossil == 3.0
    )
    assert pd.isna(rest.not_known_per_known_fossil)


def test_energy_by_delegation_badge_leaves_out_the_sector_code_delegates():
    d = _badge_frame()
    d.loc[2, "energy"] = R.FSC
    t = R.energy_by_delegation_badge(d).set_index("delegation")
    assert len(t) == 3
    assert t.loc["A", "tier_1, Party"] == 1 and t.loc["A", "tier_2, overflow"] == 1
    assert t.loc["A", "tier_1_and_2_documented"] == 2
    assert t.loc[["B", "C"], "tier_1_and_2_documented"].sum() == 0


def test_relation_by_fossil_badge_party_and_overflow_add_up_to_both():
    d = _badge_frame()
    d["relation"] = [R.REL[0], R.REL[2], R.REL[2], R.REL[0], R.REL[2], R.REL[2]]
    t = R.relation_by_fossil_badge(d).set_index(["relation", "badge"])
    for rel in (R.REL[0], R.REL[2], R.ALLB):
        for col in ("business", "tier_1_and_2"):
            assert (
                t.loc[(rel, "Party"), col] + t.loc[(rel, "overflow"), col]
                == t.loc[(rel, "both"), col]
            )
    assert (
        t.loc[(R.REL[0], "both"), "business"] == 2
        and t.loc[(R.REL[0], "both"), "tier_1_and_2"] == 1
    )
    assert t.loc[(R.ALLB, "both"), "business"] == 4


def test_cluster_summary_pools_delegates_and_does_not_average_delegations():
    g = pd.DataFrame(
        {
            "c": ["x", "x", "y"],
            "delegates": [100, 10, 5],
            "business": [20, 0, 1],
            "no_usable_organisation": [10, 1, 0],
            "declared_delegates": [50, 10, 5],
            "public office": [50, 9, 4],
            "civil society": [20, 0, 0],
            "identified": [90, 9, 5],
            "business_overflow": [15, 0, 1],
            "strict_links": [5, 0, 0],
            "renewables_only": [2, 0, 0],
            "fossil_open": [8, 0, 1],
        }
    )
    for i, rel in enumerate(R.REL):
        g["business, " + rel] = [4 if i == 0 else 0, 0, 0]
    t = R.cluster_summary(g, "c").set_index("c")
    assert t.loc["x", "delegations"] == 2 and t.loc["x", "delegates"] == 110
    assert t.loc["x", "tier_1_and_2_pct_of_business"] == R.pct(5, 20)
    assert t.loc["x", "declared_pct"] == R.pct(60, 110)
    assert t.loc["y", "overflow_pct_of_business"] == R.pct(1, 1)


def test_delegation_profile_ranks_by_tier_1_and_2_and_adds_up_the_not_known_parts():
    d = pd.DataFrame(
        {
            "delegation": ["A", "A", "A", "B", "B"],
            "business": [True, True, False, True, True],
            "energy": [R.F1, R.OPEN_L, R.OPEN_L, R.F2, R.F1],
            "proposed": False,
            "unusable": [False, False, True, False, False],
            "unk_named": [False, False, False, False, False],
        }
    )
    g = pd.DataFrame(
        {
            "strict_links": [1, 2],
            "business": [2, 2],
            "delegates": [3, 2],
            "renewables_only": [0, 0],
            "no_usable_organisation": [1, 0],
            "groups": ["x", "y"],
        },
        index=["A", "B"],
    )
    for k in R.GORDER:
        g["bloc: " + k] = False
    t = R.delegation_profile(d, g, k=2).set_index("delegation")
    assert list(t.index) == ["B", "A"]
    assert (t.loc["B", "tier_1"], t.loc["B", "tier_2"], t.loc["B", "not_known"]) == (1, 1, 0)
    assert (
        t.loc["A", "business_open"],
        t.loc["A", "no_usable_organisation"],
        t.loc["A", "not_known"],
    ) == (1, 1, 2)
    assert t.loc["A", "not_known_pct"] == 66.7


def test_a_rebuild_replaces_only_the_charts_it_draws(tmp_path):
    """Charts 13-15 are drawn by ti.studies.unfccc_delegates.report.over_time: a rebuild of the report must not delete them."""
    from ti.studies.unfccc_delegates.report import report_final as R

    for name in (
        "chart1_a.png",
        "chart12_b.png",
        "chart13_flow_over_time.png",
        "chart15_c.png",
        "notes.png",
    ):
        (tmp_path / name).write_text("x")
    assert [p.name for p in R.own_charts(tmp_path)] == ["chart12_b.png", "chart1_a.png"]


def test_a_delegation_with_no_identified_delegate_has_no_pattern():
    shares = pd.Series([0.2, 0.0, 0.0, 0.0])
    civil = pd.Series([0.0, 0.3, 0.0, 0.0])
    identified = pd.Series([10, 10, 10, 0])
    assert list(R.pattern_of(shares, civil, identified)) == [
        "High business",
        "High civil society",
        "High public office",
        R.NO_PATTERN,
    ]
    assert R.NO_PATTERN not in R.PATTERNS
