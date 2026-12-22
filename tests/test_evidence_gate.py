"""The evidence gate, the wave 2 save checks and the quote matcher. Invented data only."""
from analysis.evidence_gate import gate
from analysis.wave_save import check_classified, check_evidence
from web.pages import quote_on_page

PAGE = {"ok": True, "text": "Acme SA is a maker of glass. It was founded in 1901. " * 20}


def _rec(**kw):
    rec = {"status": "confident", "status_reason": None, "evidence": [
        {"source_url": "https://a.example/about", "quote": "Acme SA is a maker of glass"},
        {"source_url": "https://a.example/about", "quote": "Acme SA works in three areas"},
        {"source_url": "https://b.example/", "quote": "anything"}],
        "activity": {"text": "a maker of glass", "source_url": "https://a.example/about"}}
    rec.update(kw)
    return rec


def test_gate_sets_aside_quote_not_on_page_unchanged():
    out = gate(_rec(), {"https://a.example/about": PAGE, "https://b.example/": {"ok": False}})
    assert [i["quote"] for i in out["evidence"]] == ["Acme SA is a maker of glass", "anything"]
    assert out["evidence"][1]["check"] == "could not check"
    assert out["set_aside"][0]["quote"] == "Acme SA works in three areas"
    assert out["gate"] == {"checked": out["gate"]["checked"], "kept": 2, "set_aside": 1,
                           "could_not_check": 1, "activity_text": "found on page"}
    assert out["status"] == "confident"


def test_gate_sets_aside_paraphrased_activity():
    rec = _rec(activity={"text": "Acme makes glass", "source_url": "https://a.example/about"})
    out = gate(rec, {"https://a.example/about": PAGE, "https://b.example/": PAGE})
    assert out["activity"]["text"] is None
    assert out["activity"]["text_set_aside"] == "Acme makes glass"


def test_gate_sets_aside_copy_site_items_without_fetching():
    rec = _rec(evidence=[
        {"source_url": "https://a.example/about", "quote": "Acme SA is a maker of glass"},
        {"source_url": "https://www.companyreports.it/x", "quote": "Acme SA is a maker of glass"}],
        activity={"text": "a maker of glass", "source_url": "https://ufficiocamerale.it/y"})
    out = gate(rec, {"https://a.example/about": PAGE})
    assert [i["source_url"] for i in out["evidence"]] == ["https://a.example/about"]
    assert out["set_aside"][0]["set_aside_reason"].startswith("page from a site that copies")
    assert out["activity"]["text"] is None and out["activity"]["text_set_aside"] == "a maker of glass"
    assert out["gate"]["kept"] == 1 and out["gate"]["set_aside"] == 1
    assert out["gate"]["activity_text"] == "set aside: copy site"


def test_copy_sites_on_already_gated_record_and_lookalike_hosts():
    from analysis.evidence_gate import is_copy_site, set_aside_copies, urls_of
    assert is_copy_site("https://www.kompass.com/a") and not is_copy_site("https://notkompass.com/")
    rec = gate(_rec(), {"https://a.example/about": PAGE, "https://b.example/": {"ok": False}})
    rec["evidence"].append({"source_url": "https://reportaziende.it/z", "quote": "q"})
    out = set_aside_copies(rec)
    assert out["gate"]["kept"] == 2 and out["gate"]["set_aside"] == 2
    assert out["gate"]["could_not_check"] == 1
    assert set_aside_copies(out) == out
    assert "https://reportaziende.it/z" not in urls_of(rec)


def test_quote_matcher_ignores_encyclopaedia_pronunciation():
    page = "Compagnie de Saint-Gobain S.A. ( French pronunciation: [ sɛ̃ ɡɔbɛ̃ ] ) is a French company"
    assert quote_on_page("Compagnie de Saint-Gobain S.A. is a French company", page)
    assert not quote_on_page("Compagnie de Saint-Gobain is a German company", page)


def _ev(**kw):
    rec = {f: None for f in ("parent", "fossil_checks", "status_note", "pages_opened")}
    rec.update(status="confident", status_reason=None,
               fossil_search={"queries": ["a oil", "a gas", "a coal", "a fossil"], "result": "no mention found"},
               activity={"text": "x", "code": {"system": "NAF", "version": "NAF 2025", "value": "23.11",
                                               "source_url": "https://annuaire-entreprises.data.gouv.fr/x"}})
    rec.update(kw)
    return rec


def test_clean_record_has_no_flags():
    assert check_evidence(_ev()) == []


def test_few_queries_aggregator_long_version_and_person_flagged():
    rec = _ev(fossil_search={"queries": ["a oil"], "result": "no mention found"},
              activity={"code": {"system": "UK SIC", "version": "SIC 2007 as shown on the register page",
                                 "value": "1", "source_url": "https://www.societe.com/x"}},
              status_note="Confirmed with Mme Dupont at the office")
    flags = check_evidence(rec)
    assert "fossil_search: fewer than 4 queries" in flags
    assert "activity.code: copied from a site that republishes register data" in flags
    assert "activity.code: version is not a short label" in flags
    assert "possible person's name in status_note" in flags
    assert not any("system not in" in f for f in flags)


def test_unknown_under_case_rule_becomes_u1():
    rec = {"attributes": {"hard_case": {"label": "unknown", "rule": "B17", "unknown_reason": "nothing found"},
                          "kind": {"label": "unknown", "rule": "K3"},
                          "tier_1": {"label": "met", "rule": "B2"}}}
    flags = check_classified(rec)
    a = rec["attributes"]
    assert a["hard_case"]["rule"] == "U1" and a["hard_case"]["rule_given"] == "B17"
    assert a["kind"]["rule"] == "K3" and a["tier_1"]["rule"] == "B2"
    assert flags == ["hard_case: unknown under B17; rule set to U1"]


def test_wave4_code_systems_and_copy_sites():
    from analysis.evidence_gate import is_copy_site
    from analysis.sector import nace_based
    for system in ("EMTAK", "TOL", "KAD", "CAE"):
        rec = _ev(activity={"text": "x", "code": {"system": system, "version": f"{system} 2008",
                                                  "value": "70.22", "source_url": "https://reg.example/x"}})
        assert check_evidence(rec) == []
        assert nace_based({"system": system})
    for url in ("https://www.inforegister.ee/1", "https://teatmik.ee/x", "https://www.finder.fi/y",
                "https://www.asiakastieto.fi/z", "https://www.solocheck.ie/a", "https://www.racius.com/b",
                "https://www.einforma.pt/c", "https://www.vrisko.gr/d", "https://www.xo.gr/e"):
        assert is_copy_site(url)
    assert not is_copy_site("https://ariregister.rik.ee/x")
    assert not is_copy_site("https://publicity.businessportal.gr/x")


def test_non_eu_code_systems_are_kept_but_never_read_as_nace():
    from analysis.evidence_gate import is_copy_site
    from analysis.sector import nace_based
    for system in ("ISIC", "OKVED", "CNAE-BR", "NAICS"):
        rec = _ev(activity={"text": "x", "code": {"system": system, "version": "v",
                                                  "value": "0610", "source_url": "https://reg.example/x"}})
        assert check_evidence(rec) == []
        assert not nace_based({"system": system})
    assert nace_based({"system": "CNAE"})
    for url in ("https://www.rusprofile.ru/id/1", "https://opencorporates.com/companies/x",
                "https://cnpj.biz/123"):
        assert is_copy_site(url)
