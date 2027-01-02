"""The multi-year EU fossil workbook: grouping of spellings, the status order, and the tables."""

import pandas as pd

from ti.studies.unfccc_delegates.report import eu_fossil_over_time as F

BANKS, TWELVE = {"jpmorgan chase", "bnp paribas", "unicredit"}, {"jpmorgan chase"}
LOOK = {
    "romgaz": {"tier": "tier 1", "url": "u", "quote": "q", "from": "t"},
    "some fund": {"tier": "tier 3", "url": "u", "quote": "q", "from": "t"},
}
L1, L2 = "fossil link, tier 1", "fossil link, tier 2"
OPEN = "open: look-up points to a fossil link, to confirm"


def rows(*r):
    cols = ["cop", "delegation", "org", "lab2", "kind", "bocc", "badge", "name_hash"]
    d = pd.DataFrame([dict(zip(cols, x, strict=True)) for x in r])
    return d.assign(how="test", oid="")


def status(a):
    return (
        a.drop_duplicates("entity")
        .set_index("entity")[["status", "status_basis"]]
        .T.to_dict("list")
    )


def test_ti_list_sums_to_the_published_totals():
    by = {
        t: sum(n for tier, n, _ in F.TI.values() if tier == t)
        for t in ("tier 1", "tier 2", "tier 3")
    }
    assert by == {"tier 1": 17, "tier 2": 26, "tier 3": 20}


def test_spellings_group_and_scandinavian_letters_survive():
    assert F.entity_of(F.norm("ENGIE S.A.")) == F.entity_of(F.norm("Tractebel Engie")) == "ENGIE"
    assert F.entity_of(F.norm("Siemens Energy AB")) == "Siemens Energy"
    assert F.entity_of(F.norm("Siemens AG")) == "Siemens (other units)"
    assert F.norm("A.P. Møller Capital") == F.norm("A.P. Moller Capital")


def test_status_order():
    a, dropped = F.classify(
        rows(
            (
                "COP31",
                "France",
                "ENGIE",
                L2,
                "business",
                "",
                "Party",
                "h1",
            ),  # our label beats TI's tier 1
            (
                "COP30",
                "Italy",
                "Enel SpA",
                None,
                "business",
                "tier 1",
                "Party",
                "h2",
            ),  # TI's list before the company list
            (
                "COP28",
                "Greece",
                "Gaslog",
                None,
                "business",
                "tier 1",
                "Party",
                "h3",
            ),  # company list
            (
                "COP28",
                "Italy",
                "UniCredit SpA",
                OPEN,
                "business",
                "",
                "Party",
                "h4",
            ),  # bank table, outside the twelve
            (
                "COP31",
                "France",
                "JP Morgan",
                "fossil link, draft tier 3",
                "business",
                "",
                "Party",
                "h5",
            ),
            (
                "COP28",
                "Romania",
                "Romgaz",
                OPEN,
                "business",
                "",
                "Party",
                "h6",
            ),  # look-up tier 1, quote on page
            (
                "COP28",
                "Spain",
                "Some Fund",
                OPEN,
                "business",
                "",
                "Party",
                "h7",
            ),  # finance, on no bank table
            (
                "COP29",
                "Sweden",
                "EQT",
                None,
                "business",
                "tier 1",
                "Party",
                "h8",
            ),  # shared name: held
            ("COP31", "Denmark", "PFA Pension", "proposed neither", "business", "", "Party", "h9"),
            (
                "COP30",
                "Denmark",
                "PFA Pension",
                "fossil link, draft tier 3",
                "business",
                "",
                "Party",
                "h9",
            ),
            (
                "COP28",
                "Italy",
                "A Ministry",
                None,
                "public_sector",
                "tier 1",
                "Party",
                "h10",
            ),  # list match, public body
        ),
        BANKS,
        TWELVE,
        LOOK,
    )
    s = status(a)
    assert s["ENGIE"] == [F.T2, F.OUR]
    assert s["Enel"] == [F.T2, F.REF_TI]
    assert s["Gaslog"] == [F.T1, F.REF_CO]
    assert s["UniCredit"] == [F.T3, F.REF_BANK]
    assert s["JPMorgan Chase"] == [F.T3, F.OUR]
    assert s["Romgaz"] == [F.READY, "look-up: tier 1"]
    assert "Some Fund" not in s  # finance off the bank table gets no tier and is not on the list
    assert [(r["entity"], r["reason"]) for r in a.attrs["left_out"]] == [("Some Fund", F.LEFT_FIN)]
    assert s["EQT"][0] == F.LIST_ONLY
    assert dropped == ["PFA"]  # the COP31 label wins over an earlier draft
    assert "A Ministry" not in s
    assert (
        a.loc[a.entity == "UniCredit", "codebook_status"].iloc[0] == F.OPEN_L
    )  # the original stays beside


def test_tables_count_delegates_people_and_delegations():
    allr = rows(
        ("COP30", "Sweden", "Siemens Energy AB", L2, "business", "", "Party", "p1"),
        ("COP30", "Sweden", "Siemens Energy AB", L2, "business", "", "Party overflow", "p2"),
        ("COP31", "Denmark", "Siemens Energy", L2, "business", "", "Party", "p1"),
        ("COP31", "Denmark", "A Ministry", None, "public_sector", "", "Party", "p3"),
    )
    a, _ = F.classify(allr, BANKS, TWELVE, LOOK)
    sm = F.over_time(a).iloc[0]
    assert (sm["COP30 delegates"], sm["COP30 overflow"], sm["COP31 delegates"]) == (2, 1, 1)
    assert sm.pattern == "continuing (at COP31 and earlier)"
    assert sm.same_delegation_each_year == "no, changes"
    assert (sm.different_people_in_total, sm.people_at_2_or_more_cops) == (2, 1)
    assert sm.same_people == "mostly the same people"
    t31 = F.cop_tabs(a)["COP31"].iloc[0]
    assert (t31.at_previous_cop, t31.same_delegation_as_previous_cop) == ("yes", "no")
    ms = F.member_states(a, allr)
    dk = ms[(ms.delegation == "Denmark") & (ms.cop == "COP31")].iloc[0]
    assert (dk["all delegates"], dk[F.T2], dk["fossil-potential delegates"]) == (2, 1, 1)
    tc = F.ti_check(a).set_index("organisation").loc["Siemens Energy"]
    assert (tc.TI_delegates, tc.our_COP30_delegates, tc.difference) == (4, 2, -2)
    assert "Name" not in a.columns  # no person's name travels with the rows


def test_a_recorded_decision_comes_first():
    allr = rows(
        ("COP31", "Romania", "Romgaz", OPEN, "business", "", "Party", "h1"),
        ("COP31", "Ireland", "A Grid", OPEN, "business", "", "Party", "h2"),
        ("COP30", "Ireland", "A Grid", None, "business", "tier 1", "Party", "h2"),
        ("COP31", "Sweden", "A Heat Firm", OPEN, "business", "", "Party", "h3"),
    )
    decided = {
        "romgaz": {"decision": "tier 1", "url": "", "quote": ""},
        "a grid": {
            "decision": "left out",
            "reason": "no fossil activity found",
            "url": "u2",
            "quote": "q2",
        },
        "a heat firm": {"decision": "open", "reason": "source could not be opened"},
    }
    a, _ = F.classify(allr, BANKS, TWELVE, LOOK, decided)
    s = status(a)
    assert s["Romgaz"] == ["tier 1", F.CONFIRMED]
    assert (
        a.loc[a.entity == "Romgaz", "lookup_url"].iloc[0] == "u"
    )  # the source of the earlier look-up is kept
    assert s["A Heat Firm"] == [F.OPEN_L, "source could not be opened"]
    assert "A Grid" not in s  # left out even though its name is on a reference list
    lo = F.left_out(a)
    assert lo[
        ["organisation", "reason", "delegates_all_cops", "attended", "source"]
    ].values.tolist() == [["A Grid", "no fossil activity found", 2, "COP30 COP31", "u2"]]


def test_chart_tags_show_change_and_member_states():
    r = {
        "COP28 delegates": 4, "COP29 delegates": 0, "COP30 delegates": 2, "COP31 delegates": 5,
        "COP28 delegation": "Sweden (3) | Denmark (1)", "COP29 delegation": float("nan"),
        "COP30 delegation": "Sweden (2)", "COP31 delegation": "European Union (5)",
    }  # fmt: skip
    assert F.change_at_last_cop(r) == "▲ +3"
    assert F.change_at_last_cop({**r, "COP31 delegates": 0}) == "not at COP31"
    assert F.state_codes(r) == "SE DK EU"


def test_reviewed_overlay_changes_only_listed_rows_and_keeps_the_rest():
    import pandas as pd

    from ti.studies.unfccc_delegates.report import eu_group_reviewed as E

    raw = pd.DataFrame(
        {
            "state": ["Luxembourg", "Luxembourg", "Italy", "Italy", "Brazil"],
            "organization": ["Small Fund", "Utility", "Contractor", "Other", "Small Fund"],
            "energy_category": [
                "fossil link, draft tier 3",
                "open: label to confirm",
                "open: still unknown",
                "renewables named only",
                "fossil link, draft tier 3",
            ],
            "kind": [
                "business_and_commercial",
                "unknown",
                "business_and_commercial",
                "business_and_commercial",
                "business_and_commercial",
            ],
        }
    )
    labels = pd.DataFrame(
        {
            "delegation": ["Luxembourg", "Luxembourg", "Italy"],
            "organisation_as_listed": ["Small Fund", "Utility", "Other"],
            "fossil_label": [E.FIN, "open: label to confirm", ""],
            "kind": ["", "business", "not a kind"],
        }
    )
    tiers = {("Luxembourg", "Utility"): E.TIER[E.F.T2]}
    left = {("Italy", "Contractor"): E.left_label("contractor or supplier, not own operations")}
    d, changes = E.overlay(raw, labels, tiers, left)
    assert list(d.energy_category) == [
        E.FIN,
        "fossil link, tier 2",
        E.SERVICES,
        "renewables named only",
        "fossil link, draft tier 3",
    ]
    assert list(d.kind) == ["business_and_commercial"] * 5
    assert int(changes.delegates.sum()) == 3
    assert changes.attrs["kind_changed"] == 1
    assert list(raw.energy_category)[0] == "fossil link, draft tier 3"
    assert E.left_label("financial body, not on the bank table") == E.FIN
    assert E.left_label("no fossil activity found") == E.NONE_FOUND
