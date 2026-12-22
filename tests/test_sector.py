from analysis import sector as S
from analysis import wave_progress as W


def test_group_of_code_reads_nace_naf_and_bare_digits():
    assert S.group_of_code("06.10Z") == "B06"               # version unknown: not split
    assert S.group_of_code("06.10", "2.1") == "B06.1"
    assert S.group_of_code("7010") == "holding"
    assert S.group_of_code("64.20Z") == "holding"
    assert S.group_of_code("35.22") == "D35.2"
    assert S.group_of_code("49.50") == "H49.5"
    assert S.group_of_code("46") == "45-47"
    assert S.group_of_code("") == "unknown"


def test_electricity_split_only_under_nace_2_1():
    assert S.group_of_code("35.11Z") == "D35.1"             # older version: source not known
    assert S.group_of_code("35.11Y", "2.1") == "D35.1F"
    assert S.group_of_code("35.12", "2.1") == "D35.1R"
    assert S.group_of_code("35.14", "2.1") == "D35.1N"
    reg = {"activite_principale": "35.11Z", "activite_principale_naf25": "35.12Y",
           "source_url": "r", "confidence": "high"}
    assert S.sector("company", {}, reg)["group"] == "D35.1R"   # NAF 2025 is read first
    coded = {"activity": {"code": {"system": "ATECO", "version": "ATECO 2025", "value": "35.11",
                                   "source_url": "c"}}}
    assert S.sector("company", coded, None)["group"] == "D35.1F"
    assert S.nace_version("ATECO 2007") == ""


def test_renewable_words_and_general_power_words():
    assert S.from_text([("operates wind farms in the Baltic", "u")])["group"] == "D35.1R"
    out = S.from_text([("power generation including solar parks", "u")])
    assert out["group"] == "D35.1"                          # the rest of its power: source unknown
    assert S.from_text([("supplier of hydropower turbines and generators", "u")]) is None


def test_name_variants_cover_acronyms_brackets_and_legal_forms():
    v = S.variants("Électricité de France (EDF) SA")
    assert {"ELECTRICITE DE FRANCE", "EDF"} <= v
    assert "EF" in v                                        # initials of the main words
    hit, why = S.pick(["EDF"], "", [{"siren": "552081317", "nom_complet": "ELECTRICITE DE FRANCE",
                                     "nom_raison_sociale": "ELECTRICITE DE FRANCE", "sigle": "EDF",
                                     "etat_administratif": "A"}])
    assert hit["siren"] == "552081317" and "EDF" in why
    hit, _ = S.pick(["TotalEnergies SE"], "", [_hit("1", "TOTALENERGIES")])
    assert hit["siren"] == "1"                              # legal form ignored


def _hit(siren, name, state="A"):
    return {"siren": siren, "nom_complet": name, "nom_raison_sociale": name,
            "etat_administratif": state}


def test_pick_by_siren_then_only_one_exact_active_name():
    res = [_hit("111111111", "ACME"), _hit("222222222", "ACME")]
    assert S.pick("ACME", "222222222", res)[0]["siren"] == "222222222"
    assert S.pick("ACME", "999999999", res)[0] is None
    hit, why = S.pick("Acme", "", res)
    assert hit is None and "several" in why            # two entities: never guess
    hit, _ = S.pick("Acme", "", [_hit("1", "ACME"), _hit("2", "ACME", state="C")])
    assert hit["siren"] == "1"                          # the closed one does not count
    assert S.pick("Acme", "", [{"siren": "3", "nom_complet": "ACME", "nom_raison_sociale": None,
                                "etat_administratif": "A"}])[0]["siren"] == "3"


def test_from_text_several_groups_is_unknown_not_a_pick():
    out = S.from_text([("refinery and oil pipeline operator", "u")])
    assert out["group"] == "unknown" and "several" in out["reason"]
    assert S.from_text([("a bakery", "u")]) is None


def test_sector_order_register_then_type_then_words():
    ev = {"activity": {"text": "operates a gas pipeline", "source_url": "u"}}
    reg = {"activite_principale": "19.20Z", "source_url": "r", "confidence": "high"}
    assert S.sector("financial_institution", ev, reg)["group"] == "C19"
    assert S.sector("financial_institution", ev, None)["basis"] == "business type (C4)"
    s = S.sector("company", ev, None)
    assert s["group"] == "H49.5" and s["confidence"] == "low"
    assert S.sector("company", {}, None)["reason"] == "no evidence record"
    coded = {"activity": {"text": "x", "code": {"system": "ATECO", "value": "35.21",
                                                 "source_url": "c"}}}
    s = S.sector("company", coded, None)            # a code the evidence step copied (wave 2 on)
    assert (s["group"], s["basis"], s["source_url"]) == ("D35.2", "register code", "c")


def test_columns_blank_when_not_business():
    assert set(S.columns(False, "company", {}, None).values()) == {""}
    assert S.columns(True, "law_firm", {}, None)["sector_group"] == "69.1"


def _b(delegation, group, delegates, basis="", own="private"):
    return {"kind": "business_and_commercial", "delegation": delegation, "delegates": delegates,
            "sector_group": group, "sector_basis": basis, "state_ownership": own,
            "codebook": "0.16"}


def test_sector_cells_unknown_last_and_counts_kept_apart():
    data = [_b("FR", "unknown", 5), _b("FR", "64-66", 2, "business type (C4)"),
            _b("IT", "D35.1", 3, "word match", "majority_state"),
            {"kind": "public_sector", "delegation": "IT", "delegates": 50, "sector_group": "",
             "sector_basis": "", "state_ownership": "", "codebook": "0.16"}]
    groups, cols, cells = W.sector_cells(data)
    assert groups == ["D35.1", "64-66", "unknown"]          # fossil-relevant order, unknown last
    assert cols == ["FR", "IT"]                         # public sector does not count
    assert cells[("D35.1", "IT")] == {"delegates": 3, "orgs": 1, "soe": 1, "basis": {"W"},
                                      "fossil": {"unknown"}}


def test_cell_colour_never_clears_a_mixed_cell():
    assert W.cell_result({"none:proxy", "tier:established"}) == "tier"
    assert W.cell_result({"none:proxy", "none:established"}) == "none"
    assert W.cell_result({"none:proxy", "unknown"}) == "unknown"
    assert W.cell_result({"not_run"}) == "unknown"
    assert [W.count_step(n) for n in (1, 2, 4, 5, 11)] == [0, 1, 1, 2, 2]


def test_fuel_groups_split_only_under_nace_2_1():
    assert S.group_of_code("05.10") == "B05"
    assert S.group_of_code("06.20", "2.1") == "B06.2"
    assert S.group_of_code("19.20", "2.1") == "C19.2"
    assert S.group_of_code("19.20Z") == "C19"
    assert S.group_of_code("46.81", "2.1") == "G46.81"
    assert S.group_of_code("46.71Z") == "45-47"


def _ev(text):
    return {"activity": {"text": text, "source_url": "u"}}


def _fuels(text, btype="company", group="unknown", tier=""):
    return [f["fuel"] for f in S.fuels(btype, _ev(text), group, tier)]


def test_fuels_from_operation_words():
    assert _fuels("set up to oversee the expansion of the Paks nuclear power plant") == ["nuclear"]
    assert _fuels("operating 4.61GW of gas-fired power generation") == ["gas"]
    assert _fuels("runs the national LNG Task Force") == []
    assert _fuels("has no specific written policy on coal-fired plants") == []
    assert _fuels("finances coal-fired plants", btype="financial_institution") == []
    assert _fuels("a leader in palm oil production") == []


def test_fuels_from_code_and_classifier():
    assert _fuels("", group="D35.1R") == ["renewables"]
    assert _fuels("", tier="both") == ["coal", "oil or gas"]
    out = S.fuels("company", _ev("a gas-fired plant"), "unknown")[0]
    assert (out["basis"], out["source_url"]) == ("word match", "u")


def test_columns_carry_fuels():
    c = S.columns(True, "company", _ev("operates a nuclear power plant"), None)
    assert c["fuels_named"] == "nuclear" and c["fuels_source"] == "u"
    assert "word match" in c["fuels_basis"]


def test_fuel_from_a_word_found_sector_is_a_word_match():
    c = S.columns(True, "company", _ev("operates wind farms in the Baltic"), None)
    assert c["sector_group"] == "D35.1R" and c["fuels_named"] == "renewables"
    assert c["fuels_basis"].startswith("renewables: word match")


def test_groups_by_division_not_section_letter():
    # NACE 2.1 moved the letters from J on (p. 33): finance is L there, K in Rev. 2
    assert S.group_of_code("64.19") == "64-66"
    assert S.group_of_code("62.10") == "61-63" and S.group_of_code("58.29") == "58-60"
    assert S.group_of_code("70.22") == "70.2" and S.group_of_code("94.11") == "94.1"
    assert S.group_of_code("08.92") == "07-08"
    assert S.group_of_code("99.00") == "unknown"
    assert all(not S.LABEL[k][0].isalpha() for k, _ in S.GROUPS if k not in ("holding", "unknown"))


def _q(*quotes):
    return {"evidence": [{"quote": q, "source_url": "u"} for q in quotes]}


def test_codes_quoted_in_the_form_a_register_prints():
    assert S.sector("company", _q("SIC 64999: Financial intermediation"), None)["group"] == "64-66"
    s = S.sector("company", _q("Creation date : 2002", "73.110 Activités des agences de publicité"),
                 None)
    assert (s["group"], s["basis"], s["confidence"], s["code"]) == ("69-75", "code in quote",
                                                                    "medium", "73.110")
    assert S.sector("company", _q("Computer programming activities (62.01.Z)"), None)["group"] \
        == "61-63"
    assert S.sector("company", _q("operating 4.61 GW since 2019, 12.50 per share"), None)["group"] \
        == "unknown"                                    # a bare number is not a code
    # the quoted code comes before the business type
    assert S.sector("consultancy", _q("SIC 64999"), None)["group"] == "64-66"


def test_a_whole_nace_class_title_in_a_quote():
    if not S.class_titles():
        return                                          # library text not present
    assert S.sector("company", _q("Extraction of Peat"), None)["group"] == "07-08"
    assert S.sector("company", _q("Sea and Coastal Freight Water Transport"), None)["group"] \
        == "49-53"
    assert S.sector("company", _q("We extract peat and sea freight"), None)["group"] == "unknown"


def test_other_words_are_self_descriptions_and_mixed_stays_unknown():
    assert S.from_text([("is a German multinational software company", "u")])["group"] == "61-63"
    assert S.from_text([("one of the world's leading integrated steel and mining companies", "u")]
                       )["group"] == "10-33"
    assert S.from_text([("It is a venture capital fund focused on agtech", "u")])["group"] \
        == "64-66"
    assert S.from_text([("a venture capital and advisory firm focused on Africa", "u")]) is None
    assert S.from_text([("a regional leader in power engineering", "u")]) is None
    assert S.from_text([("targeting smaller renewable energy investments", "u")]) is None
    out = S.from_text([("a software company", "u"), ("operates a gas pipeline", "u")])
    assert out["group"] == "H49.5"                      # fossil tier first (2026-11-30)
    out = S.from_text([("a software company", "u"), ("an airline", "u")])
    assert out["group"] == "unknown"                    # two groups in one tier: never a pick


def test_us_sic_is_not_read_as_nace():
    us = {"activity": {"code": {"system": "SIC", "version": None, "value": "6021",
                                "source_url": "sec"}}}
    s = S.sector("financial_institution", us, None)
    assert (s["group"], s["basis"]) == ("64-66", "business type (C4)")   # not 60.21 publishing
    assert S.sector("company", us, None)["group"] == "unknown"
    assert S.sector("company", _q("SIC 6021 National Commercial Banks"), None)["group"] == "unknown"
    naics = {"activity": {"code": {"system": "NAICS", "value": "211120", "source_url": "x"}}}
    assert S.sector("company", naics, None)["group"] == "unknown"


def test_widened_words_place_self_descriptions():
    g = lambda t: (S.from_text([(t, "u")]) or {}).get("group")
    assert g("Malaysian state-owned oil and gas company") == "B06"
    assert g("SMH is a national oil company") == "B06"
    assert g("Chinese state-owned electric utility corporation") == "D35.1"
    assert g("is the largest diamond mining company") == "07-08"
    assert g("is a coal mining company") == "B05"                 # coal kept out of 07-08
    assert g("Indonesia's largest aluminium producer") == "10-33"
    assert g("national flag-carrier airline of Turkey") == "49-53"
    assert g("is a chamber of commerce and industry") == "94.1"
    assert g("its focus is oil trading") == "G46.81"


def test_widened_words_skip_topics():
    g = lambda t: (S.from_text([(t, "u")]) or {}).get("group")
    assert g("reforço da produção de energia elétrica verde") is None
    assert g("instrument engineering for water utilities") is None
    assert g("testing and certification for civil engineering works") is None
    assert g("funded by the World Bank") is None
    assert g("quality assurance services") is None


def test_tiers_fossil_words_before_others_and_holding_last():
    out = S.from_text([("a holding company that runs power plants", "u")])
    assert out["group"] == "D35.1"
    assert S.from_text([("a construction group operating gas pipelines", "u")])["group"] == "H49.5"
    assert S.from_text([("the holding company of a retail chain", "u")])["group"] == "45-47"
    assert S.from_text([("an investment holding", "u")])["group"] == "holding"
    # several groups within one tier stay unknown
    assert S.from_text([("integrated oil and gas company with a refinery", "u")])["group"] == "unknown"
