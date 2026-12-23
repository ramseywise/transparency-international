"""Rules of ti.studies.unfccc_delegates.assemble.final_enrich, on small made-up tables."""

import pandas as pd

from ti.studies.unfccc_delegates.assemble import final_enrich as FE
from ti.studies.unfccc_delegates.lookups import one_pass as OP


def entities():
    return FE.Entities(
        pd.DataFrame(
            [
                ("E1", "Freedonia", "Freedonia Water Board"),
                ("E2", "Freedonia", "Northern Shipping Ltd"),
                ("E3", "Sylvania", "Sylvania Forest Trust"),
                ("E4", "Freedonia", "Harbour Light Cooperative"),
                ("E5", "Freedonia", "Harbour Light Co-operative Society"),
            ],
            columns=["org_id", "delegation", "spelling"],
        )
    )


def test_same_text_in_the_same_delegation_is_rule_a():
    assert entities().match("Freedonia", "freedonia water board ")[:2] == (
        "E1",
        "a same delegation, same organisation as written",
    )


def test_word_order_and_legal_ending_still_find_the_entity():
    oid, method, conf = entities().match("Freedonia", "Shipping Northern Limited")
    assert oid == "E2" and method[0] in "bc" and conf in ("high", "medium")


def test_another_delegation_is_used_only_as_a_low_confidence_last_resort():
    oid, method, conf = entities().match("Freedonia", "Sylvania Forest Trust")
    assert (oid, method[0], conf) == ("E3", "f", "low")


def test_a_near_spelling_is_rule_g_and_an_unrelated_name_finds_nothing():
    oid, method, conf = entities().match("Freedonia", "Fredonia Water Board")
    assert (oid, method[0], conf) == ("E1", "g", "low")
    assert entities().match("Freedonia", "Quartz Bakery Collective") == ("", "", "")


def test_a_text_that_points_to_two_entities_finds_none():
    e = FE.Entities(
        pd.DataFrame(
            [("E1", "Freedonia", "Water Board"), ("E2", "Freedonia", "water board")],
            columns=["org_id", "delegation", "spelling"],
        )
    )
    assert e.match("Freedonia", "Water Board") == ("", "", "")


def test_entity_label_is_given_only_when_all_its_rows_agree():
    prov = pd.DataFrame(
        {
            "org_id": ["E1", "E1", "E2", "E2"],
            "kind": ["public_sector", "public_sector", "public_sector", "business_and_commercial"],
            "energy": ["", "", "", "open"],
            "org_canonical_name": ["A", "A", "B", "B"],
        }
    )
    lab = FE.entity_labels(prov)
    assert lab.kind["E1"] == "public_sector" and lab.kind["E2"] == ""


def expansion():
    return FE.ExpansionList(
        pd.DataFrame(
            {
                "issuer_name": ["Zorblat Energy Plc", "Quixham Water Authority PJSC"],
                "name_no_bracket": ["Zorblat Energy Plc", "Quixham Water Authority PJSC"],
                "short_name": ["Zorblat", "Quixham"],
            }
        )
    )


def test_expansion_list_exact_name_ignores_the_legal_ending():
    assert expansion().candidates("ZORBLAT ENERGY") == [("Zorblat Energy Plc", "exact name")]


def test_expansion_list_loose_candidate_is_marked_only_by_hand():
    xl = expansion()
    assert xl.candidates("Zorblat Trading West Africa") == [
        ("Zorblat Energy Plc", "contains short name")
    ]
    assert xl.candidates("Ministry of Energy") == []  # an everyday word is not a candidate
    orgs = pd.Series(["Zorblat Trading West Africa", "Zorblat Energy", ""])
    cols = FE.expansion_columns(orgs, xl, {})
    assert list(cols.expansion_list_mark) == ["not yet read", "same company (exact name)", ""]
    marked = FE.expansion_columns(
        orgs, xl, {("zorblat trading west africa", "Zorblat Energy Plc"): "group member"}
    )
    assert marked.expansion_list_mark[0] == "group member"


def test_every_saved_mark_uses_the_agreed_words():
    assert set(FE.EXPANSION_MARKS.values()) <= {
        "same company",
        "group member",
        "different",
        "unsure",
    }


RULE = {
    "kind_by_name_rule": "public_sector",
    "name_rule": "ministry",
    "name_rule_confidence": "high",
}


def test_quote_checked_lookup_wins_over_the_name_rule():
    rec = {
        "check": OP.ON_PAGE,
        "identified": "yes",
        "kind": FE.BIZ,
        "url": "https://example.org",
        "quote": "q",
        "fossil": "tier 1",
        "renewable": "no",
    }
    o = FE.new_kind(RULE, rec)
    assert o["kind"] == FE.BIZ and o["identified_by"] == "2 identified by web search"
    assert (o["business_sector"], o["energy_category"]) == ("unknown", "open")
    assert o["new_lookup_fossil"] == "tier 1"  # kept beside, never turned into an energy label


def test_lookup_without_a_checked_quote_falls_back_to_the_rule_or_unknown():
    rec = {"check": "", "identified": "no", "kind": "unknown"}
    assert FE.new_kind(RULE, rec)["kind_method"] == "name rule (new on the final list)"
    o = FE.new_kind(None, rec)
    assert (o["kind"], o["identified_by"], o["energy_category"]) == (
        "unknown",
        "3 searched, still unknown",
        "",
    )
    assert FE.new_kind(None, None)["kind"] == ""


def test_dropped_and_added_counts():
    prov = pd.DataFrame(
        {"person_key": ["a", "b", "c", None], "badge": ["Party", "Party", "Overflow", "Party"]}
    )
    fin = pd.DataFrame({"person_key": ["a", "d"], "badge": ["Party", "Party"]})
    t = FE.dropped_added(prov, fin, "badge").set_index("badge")
    assert t.loc["Party", ["provisional", "dropped", "final", "added", "net"]].tolist() == [
        2,
        1,
        2,
        1,
        0,
    ]
    assert t.loc["Overflow", ["provisional", "dropped", "final", "added"]].tolist() == [1, 1, 0, 0]
    assert t.loc["Party", "dropped_pct_of_provisional"] == 50.0


def test_a_changed_spelling_is_counted_as_respelled_not_as_turnover():
    prov = pd.DataFrame(
        {
            "person_key": ["1", "2", "3"],
            "delegation": ["X", "X", "Y"],
            "Name": ["Ayşe Çelik", "Bram Stone", "Cy Young"],
        }
    )
    fin = pd.DataFrame(
        {
            "person_key": ["4", "5"],
            "delegation": ["X", "X"],
            "Name": ["Celik Ayse Nur", "Dora Quill"],
        }
    )
    t = FE.respelled(prov, fin).set_index("delegation")
    assert t.loc["X"].tolist() == [2, 2, 1] and t.loc["Y"].tolist() == [1, 0, 0]
