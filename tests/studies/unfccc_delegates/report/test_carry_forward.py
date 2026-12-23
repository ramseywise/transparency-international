"""The reference list carried into later years (decision of 2026-12-22): only quoted labels are carried,
exact matches suggest, near matches only go to review under the fixed guards, and a suggestion is usable
only when every quote is back on its page under the same codebook version."""

import json

import pandas as pd

from ti import layout
from ti.studies.unfccc_delegates.report import carry_forward as C


def row(org, nominator="Norway", org_id="org_a", **kw):
    base = {
        "Home organization": org,
        "Nominated by": nominator,
        "org_id": org_id,
        "matched_entity": org,
        "kind": "",
        "kind_method": "",
        "kind_source_url": "",
        "kind_quote": "",
        "fossil_result": "",
        "fossil_tier": "",
        "fossil_link": "",
        "fossil_source_url": "",
        "fossil_quote": "",
        "tier_source_url": "",
        "tier_quote": "",
    }
    return {**base, **kw}


KIND = dict(
    kind="business_and_commercial",
    kind_method="organisation search",
    kind_source_url="https://a.example/about",
    kind_quote="Acme drills wells",
)
FOSSIL = dict(
    fossil_result="tier: tier_1",
    fossil_tier="tier 1",
    fossil_link="own_operations",
    fossil_source_url="https://a.example/report",
    fossil_quote="oil is our main business",
    tier_source_url="tier_1: https://a.example/report",
    tier_quote="tier_1: oil revenue 80%",
)


def ref_of(*rows):
    return C.build(pd.DataFrame(rows), "0.26", "2026-12-22")


def test_the_folder_is_named_in_layout():
    assert C.OUT == layout.CARRY_FORWARD and C.OUT.relative_to(layout.DATA)


def test_the_guards_are_the_ones_logged_on_2026_12_22():
    assert (C.MAX_DIST, C.MIN_MATCH_CHAR, C.MAX_MATCH_N, C.SAMPLE_N, C.SEED) == (
        2,
        5,
        10,
        200,
        20261222,
    )


def test_a_country_scoped_name_keeps_its_party_and_a_company_does_not():
    assert C.org_key("Ministry of Energy", "Norway").endswith("|Norway")
    assert C.org_key("Ministry of Energy", "Chile") != C.org_key("Ministry of Energy", "Norway")
    assert C.org_key("Acme Petroleum Ltd", "Norway") == C.org_key("ACME Petroleum", "Chile")
    assert C.org_key("", "Norway") == "" and C.org_key("Ministry of Energy", "") == ""


def test_only_quoted_labels_are_carried():
    assert (
        C.carried(row("Acme", kind="business_and_commercial", kind_method="name rule"))["kind"]
        == ""
    )
    assert C.carried(row("Acme", **{**KIND, "kind_quote": ""}))["kind"] == ""
    c = C.carried(row("Acme", **KIND, **FOSSIL))
    assert c["kind"] == "business_and_commercial" and c["fossil"] == "tier: tier_1"
    assert {q["part"] for q in c["quotes"]} == {"kind", "fossil", "tier_1"}


def test_unknown_and_outside_model_fossil_results_are_not_carried():
    for result in ("unknown", "outside model: tier_1 (unverified)"):
        assert C.carried(row("Acme", **{**FOSSIL, "fossil_result": result}))["fossil"] == ""


def test_a_fossil_result_without_any_quote_is_not_carried():
    bare = {**FOSSIL, "fossil_quote": "", "tier_quote": ""}
    assert C.carried(row("Acme", **bare))["fossil"] == ""


def test_tier_items_pair_urls_with_quotes():
    items = C.tier_items("tier_1: u1 | tier_2A: u2", "tier_2A: q2")
    assert items == [{"part": "tier_2A", "url": "u2", "quote": "q2"}]


def test_build_keeps_every_spelling_and_no_person_data():
    ref = ref_of(
        row("Acme Petroleum Ltd", **KIND, **FOSSIL),
        row("ACME Petroleum S.A.", "Chile", **KIND, **FOSSIL),
        row("Somebody else", org_id="org_b"),
    )
    assert len(ref) == 1 and ref.delegates[0] == 2 and ref.delegations[0] == 2
    assert not {"Name", "contact_person"} & set(ref.columns)
    assert ref.codebook_at_build[0] == "0.26"


def test_exact_match_is_a_suggestion_and_near_match_only_review():
    ref = ref_of(row("Acme Petroleum", **KIND, **FOSSIL))
    new = pd.DataFrame(
        {
            "Home organization": ["ACME Petroleum Ltd", "Acme Petroleun", "Unrelated Body"],
            "Nominated by": ["Chile", "Chile", "Chile"],
        }
    )
    sugg, review, stats = C.match(new, ref)
    assert len(sugg) == 1 and sugg.method[0] == "exact key" and sugg.fossil[0] == "tier: tier_1"
    assert list(review.method) == ["near match, review only"] and review.distance[0] == 1
    assert (stats["exact"], stats["near"], stats["no_match"]) == (1, 1, 1)


def test_a_short_reference_key_never_makes_a_near_match():
    ref = ref_of(row("Abcd Group", **KIND))
    ref.loc[0, "keys"] = "abcd|*"  # a four-character reference key
    _, review, stats = C.match(
        pd.DataFrame({"Home organization": ["Abce"], "Nominated by": ["Chile"]}), ref
    )
    assert review.empty and stats["no_match"] == 1


def test_a_name_with_more_than_ten_near_matches_is_dropped():
    rows = [row(f"Energy Co {chr(97 + i)}x", org_id=f"org_{i}", **KIND) for i in range(11)]
    ref = ref_of(*rows)
    _, review, stats = C.match(
        pd.DataFrame({"Home organization": ["Energy Co zz"], "Nominated by": ["Chile"]}), ref
    )
    assert review.empty and stats["near_dropped_too_many"] == 1


def test_reference_rows_that_disagree_go_to_review():
    ref = ref_of(
        row("Acme Petroleum", **KIND, **FOSSIL),
        row(
            "Acme Petroleum",
            org_id="org_a",
            **KIND,
            **{**FOSSIL, "fossil_result": "none found", "fossil_tier": ""},
        ),
    )
    sugg, review, stats = C.match(
        pd.DataFrame({"Home organization": ["Acme Petroleum"], "Nominated by": ["Peru"]}), ref
    )
    assert sugg.empty and stats["conflict"] == 1 and review.distance[0] == 0


def test_a_ministry_of_one_country_never_matches_another_countrys():
    ref = ref_of(
        row(
            "Ministry of Energy",
            "Norway",
            kind="public_sector",
            kind_method="organisation search",
            kind_source_url="u",
            kind_quote="q",
        )
    )
    sugg, review, _ = C.match(
        pd.DataFrame({"Home organization": ["Ministry of Energy"], "Nominated by": ["Chile"]}), ref
    )
    assert sugg.empty and review.empty


def test_usable_only_when_every_quote_is_on_its_page_under_the_same_codebook():
    assert C.verdict([C.ON_PAGE, C.ON_PAGE], "0.26", "0.26") == C.USABLE
    assert C.verdict([C.ON_PAGE, C.NOT_ON_PAGE], "0.26", "0.26") == C.BACK_TO_LOOKUP
    assert C.verdict([C.NOT_OPENED], "0.26", "0.26") == C.BACK_TO_LOOKUP
    assert C.verdict([], "0.26", "0.26") == C.BACK_TO_LOOKUP
    assert C.verdict([C.ON_PAGE], "0.26", "0.27") == C.CODEBOOK_CHANGED


def test_check_quotes_opens_each_page_once_and_live(monkeypatch):
    from ti.tools.web import pages

    calls = []

    def fake(url, client, cache=None):
        calls.append((url, cache))
        return {"ok": True, "text": "Oil is our main business."}

    monkeypatch.setattr(pages, "fetch", fake)
    out = C.check_quotes(
        [{"url": "u", "quote": "oil is our main business"}, {"url": "u", "quote": "gone"}], None
    )
    assert out == [C.ON_PAGE, C.NOT_ON_PAGE] and calls == [("u", None)]


def test_observers_queue_holds_no_person_data():
    ref = ref_of(row("Acme Petroleum", **KIND))
    obs = pd.DataFrame(
        {
            "official_name": ["Acme Petroleum", "New Body Association", "Green NGO"],
            "website": ["", "https://n.example", ""],
            "contact_person": ["x", "y", "z"],
            "city": ["", "", ""],
            "country": ["NO", "CL", "DE"],
            "constituency": ["Business and Industry", "Business and Industry", "Environmental"],
        }
    )
    found, queue = C.observers(obs, ref)
    assert len(found) == 1 and [q["organisation"] for q in queue] == ["New Body Association"]
    assert "contact_person" not in json.dumps(queue) and "y" not in {
        v for q in queue for v in q.values()
    }
