"""Findings of an outside model (OpenAI chat export): matched to our organisations, applied only
where the cited page was re-opened and supports that side of the finding."""
import pandas as pd

from analysis import external_findings as X


def found(**kw):
    base = {"delegation": "Italy", "external_name": "Gas Co S.p.A.", "fossil": "tier_1",
            "renewable": "", "activity": "", "urls": ["https://gas.example/about"], "quote": "q",
            "files": ["f.csv"], "proposed_tier": ""}
    return pd.DataFrame([base | kw])


ORGS = pd.DataFrame({"delegation": ["Italy", "Italy", "France", "Oman"],
                     "organisation": ["GAS CO", "Wind Farm Group", "Gas Co", "Oman"],
                     "case": ["W1-1", "", "W2-1", ""]})


def ok(name="Gas Co S.p.A.", url="https://gas.example/about", **kw):
    return {f"{name}||{url}": {"verdict": "supports", "fossil_supported": "yes",
                               "renewable_supported": "no", "quote": "we produce gas"} | kw}


def test_key_drops_legal_forms_brackets_and_accents():
    assert X.key("Gás Co S.p.A. (Italy)") == "gas"
    assert X.key("Wind Farm Group Ltd") == "wind farm group"


def test_proposed_tier_first_match_and_research_proposes_nothing():
    assert X.proposed_tier("Upstream exploration") == "tier_1"
    assert X.proposed_tier("gas distribution network") == "tier_2A"
    assert X.proposed_tier("petroleum research institute, refining") == ""
    assert X.proposed_tier("solar developer") == ""


def test_match_same_delegation_only_and_one_word_of_ours_is_not_enough():
    m = X.match(found(), ORGS)
    assert m[["organisation", "case"]].values.tolist() == [["GAS CO", "W1-1"]]
    m = X.match(found(delegation="Oman", external_name="Jindal Steel Oman"), ORGS)
    assert m["organisation"].tolist() == [""]
    m = X.match(found(external_name="Wind Farm Group International"), ORGS)
    assert m["organisation"].tolist() == ["Wind Farm Group"]


def test_match_short_delegation_name_falls_back_to_the_long_one():
    orgs = pd.DataFrame({"delegation": ["United Kingdom of Great Britain and Northern Ireland"],
                         "organisation": ["Gas Co"], "case": [""]})
    m = X.match(found(delegation="United Kingdom"), orgs)
    assert m["our_delegation"].tolist() == [orgs["delegation"][0]]


def test_table_applies_a_finding_whose_page_was_opened_and_supports_it():
    t = X.table(ORGS, found(), ok())
    r = t.iloc[0]
    assert r["fossil_applied"] == "fossil link: tier_1" and r["not_applied_because"] == ""
    assert r["url"] == "https://gas.example/about" and r["url_check_quote"] == "we produce gas"


def test_table_without_an_address_is_a_lead_only():
    r = X.table(ORGS, found(urls=[]), {}).iloc[0]
    assert r["fossil_applied"] == "" and r["not_applied_because"] == "no web address: lead only"
    assert r["url_check"] == "no address"


def test_table_does_not_apply_a_refuted_or_unopened_page():
    r = X.table(ORGS, found(), ok(verdict="does not support", fossil_supported="no")).iloc[0]
    assert r["fossil_applied"] == "" and r["not_applied_because"] == \
        "page does not support the finding"
    r = X.table(ORGS, found(), ok(verdict="could not open", fossil_supported="")).iloc[0]
    assert r["fossil_applied"] == "" and "could not be opened" in r["not_applied_because"]
    r = X.table(ORGS, found(), {}).iloc[0]
    assert r["fossil_applied"] == "" and "not re-opened" in r["not_applied_because"]


def test_table_applies_each_side_on_its_own():
    f = found(renewable="yes")
    r = X.table(ORGS, f, ok()).iloc[0]
    assert r["fossil_applied"] and r["renewable_applied"] == ""
    assert r["not_applied_because"] == "renewable side not supported"
    r = X.table(ORGS, f, ok(fossil_supported="no", renewable_supported="yes")).iloc[0]
    assert r["fossil_applied"] == "" and r["renewable_applied"] == "renewables named"


def test_table_supported_finding_outside_our_table_is_not_applied():
    r = X.table(ORGS, found(external_name="Nobody Known"), ok(name="Nobody Known")).iloc[0]
    assert r["fossil_applied"] == "" and r["not_applied_because"] == "not in our organisation table"


def test_table_open_tier_takes_the_proposed_tier():
    f = found(fossil=X.OPEN, proposed_tier="tier_2A")
    assert X.table(ORGS, f, ok()).iloc[0]["fossil_applied"] == "fossil link: tier_2A"
    f = found(fossil=X.OPEN)
    assert X.table(ORGS, f, ok()).iloc[0]["fossil_applied"] == "fossil link: tier not assigned"


def test_columns_fill_only_the_matched_row_with_the_checked_quote_and_source():
    o = X.columns(ORGS, X.table(ORGS, found(), ok()))
    assert o["org_fossil_external"].tolist() == ["fossil link: tier_1", "", "", ""]
    assert o["org_external_url"][0] == "https://gas.example/about"
    assert o["org_external_quote"][0] == "we produce gas" and o["org_external_source"][0] == X.SOURCE
    assert (X.columns(ORGS, X.table(ORGS, found(urls=[]), {}))[list(X.COLS)] == "").all().all()


def test_table_parent_finding_is_not_applied_to_a_longer_named_body():
    orgs = pd.DataFrame({"delegation": ["Italy"] * 3, "case": [""] * 3,
                         "organisation": ["Gas Co Ltd", "Gas Co Green MMC", "Gas Co Türkiye"]})
    t = X.table(orgs, found(), ok()).set_index("organisation")
    assert t["fossil_applied"].tolist() == ["fossil link: tier_1", "", ""]
    assert "lead only" in t.loc["Gas Co Türkiye", "not_applied_because"]
