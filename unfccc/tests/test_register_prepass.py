"""The free register check before paid search (register_prepass). No network."""
from __future__ import annotations

from analysis import register_prepass as R


def page(title, classes, country="", url="https://www.wikidata.org/wiki/Q1"):
    lines = [f"Wikidata item Q1: {title}", "instance of: " + "; ".join(classes)]
    if country:
        lines.append(f"country: {country}")
    return {"kind": "registry:wikidata", "title": title, "url": url, "text": "\n".join(lines)}


CASE = {"case": "W12-1", "name": "Ministry of Environment", "other_spellings": [],
        "country_context": "Norway", "known_kind": ""}


def test_kind_lists():
    assert R.kind_of(["ministry"]) == ("public_sector", "")
    assert R.kind_of(["public university"]) == ("civil_society_and_other_non_state", "")
    assert R.kind_of(["newspaper"]) == ("media", "")
    assert R.kind_of(["intergovernmental organization"]) == ("other", "intergovernmental body")
    assert R.kind_of(["business", "enterprise"]) == (R.BUSINESS, "")
    assert R.kind_of(["trade association"]) == (R.BUSINESS, "")
    # a bare association, or mixed classes, settles nothing
    assert R.kind_of(["association"])[0] == ""
    assert R.kind_of(["company", "foundation"]) == ("", "mixed classes")
    assert R.kind_of([]) == ("", "no class")
    # a central bank is public, never a commercial bank
    assert R.kind_of(["central bank"]) == ("public_sector", "")
    assert R.kind_of(["commissioned service-type quasi-governmental institution"]) == (
        "public_sector", "")
    assert R.kind_of(["inter-governmental organization"]) == ("other", "intergovernmental body")
    assert R.kind_of(["interstate commission"]) == ("other", "intergovernmental body")
    assert R.kind_of(["intergovernmental financial organization"]) == (
        "other", "intergovernmental body")
    # a state-owned "public enterprise" stays a business (codebook: SOEs are business)
    assert R.kind_of(["semi market-type public enterprise"])[0] == R.BUSINESS
    assert R.kind_of(["administrative agency in Norway", "research council"]) == (
        "public_sector", "")
    assert R.kind_of(["incorporated administrative agency"]) == ("public_sector", "")
    assert R.kind_of(["international non-governmental organization"]) == (
        "civil_society_and_other_non_state", "")


def test_match_needs_same_name_and_country():
    hit = R.assess(CASE, [page("Ministry of Environment", ["ministry"], "Norway")])
    assert hit["kind"] == "public_sector" and hit["quote"] == "instance of: ministry"
    assert R.assess(CASE, [page("Ministry of Environment", ["ministry"], "Denmark")])["kind"] == ""
    assert R.assess(CASE, [page("Ministry of Culture", ["ministry"], "Norway")])["kind"] == ""
    # no country: only an intergovernmental body is accepted
    assert R.assess(CASE, [page("Ministry of Environment", ["ministry"])])["kind"] == ""
    igo = dict(CASE, name="Nordic Council")
    assert R.assess(igo, [page("Nordic Council", ["intergovernmental organization"])])["kind"] == "other"
    # long official country names still match
    uk = dict(CASE, country_context="United Kingdom of Great Britain and Northern Ireland")
    assert R.assess(uk, [page("Ministry of Environment", ["ministry"], "United Kingdom")])["kind"]


def test_gleif_pages_are_not_used_for_kind():
    g = {"kind": "registry:gleif", "title": "Ministry of Environment", "url": "x",
         "text": "instance of: ministry\ncountry: Norway"}
    assert R.assess(CASE, [g])["kind"] == ""


def test_next_step():
    assert R.next_step(CASE, {"kind": "public_sector"}).startswith("no search")
    assert R.next_step(CASE, {"kind": R.BUSINESS}) == "full search"
    assert R.next_step(CASE, {"kind": R.BUSINESS, "commercial_bank": True}).startswith(
        "no search: commercial bank")
    assert R.next_step(dict(CASE, name="Banco Santander"), {"kind": ""}).startswith(
        "no search: commercial bank")
    assert R.next_step(dict(CASE, name="Nordgas", known_kind=R.BUSINESS), {}) == "full search"
    assert R.next_step(dict(CASE, name="Nordgas"), {}) == "identity search"


def test_media_from_industry_line_only_for_news():
    """W12-0110: generic class + industry 'publishing of newspapers' is media (K4)."""
    assert R.kind_of(["organization"], ["publishing of newspapers"]) == ("media", "")
    assert R.kind_of(["holding company"], ["broadcasting"]) == ("media", "")
    # book or academic publishing is not news media; industry never sets another kind
    assert R.kind_of(["organization"], ["book publishing"])[0] == ""
    assert R.kind_of(["organization"], ["animal protection"])[0] == ""


def test_next_step_uses_current_name_rules():
    """A name rule added after the queue was built still moves the case (2026-11-30)."""
    assert R.next_step(dict(CASE, name="UNICEF Iraq", country_context="Iraq"), {}).startswith(
        "no search: non-business body")
    assert R.next_step(dict(CASE, name="Federação das Indústrias do Estado do Pará",
                            country_context="Brazil"), {}) == "full search"
    # public, but with an energy or commercial word: not dropped from the search
    sasac = "The State-owned Assets Supervision and Administration Commission of the State Council"
    assert R.next_step(dict(CASE, name=sasac, country_context="China"), {}) == "identity search"
