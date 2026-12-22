from analysis import name_rules as N
from analysis.parties_workbook import EXCLUDED, excluded, fossil_split, label


def test_kind_from_clear_names():
    assert N.kind("Ministère de la Transition écologique")[0] == "public_sector"
    assert N.kind("Embassy of Italy")[0] == "public_sector"
    assert N.kind("University of Latvia")[0] == "civil_society_and_other_non_state"
    assert N.kind("Andritz Hydro GmbH")[0] == "business_and_commercial"


def test_no_kind_when_unclear_or_blank():
    assert N.kind("-") == ("", "no organisation given")
    assert N.kind("Not Applicable") == ("", "no organisation given")
    assert N.kind("Acme")[0] == ""
    # kind depends on members or owners: left for evidence
    assert N.kind("European Investment Bank")[0] == "other"  # multilateral bank, K5 (0.21)
    assert N.kind("National Association of Friends of the Forest")[0] == ""
    # two kinds in one name: left alone
    assert N.kind("University Ministry Holdings Ltd")[0] == ""


def test_acronyms_case_sensitive():
    assert N.kind("MINETE") == ("public_sector", "N-PUB-ACR")
    assert N.kind("MoCC") == ("public_sector", "N-PUB-ACR")
    # a company acronym, or the same letters in lower case, is not a ministry
    assert N.kind("MODEC")[1] != "N-PUB-ACR"
    assert N.kind("minete")[1] != "N-PUB-ACR"


def test_place_and_sector_descriptions():
    assert N.kind("KENYA", "Kenya") == ("public_sector", "N-PLACE")
    assert N.kind("Government of Kenya", "Kenya")[1] == "N-PLACE"
    assert N.kind("Private sector") == ("business_and_commercial", "N-DESC-BUS")
    assert N.kind("Civil Society")[1] == "N-DESC-CSO"


def test_job_description_goes_to_person_search():
    for name in ("Expert on Energy and Climate", "Volunteer", "Advisor",
                 "Independent climate change expert", "Private Sector Liason",
                 "Head of Communication and Public Relations"):
        assert N.kind(name) == ("", "N-DESC-ROLE"), name
    # an employer is named: stays in the organisation search
    for name in ("Director CRDB Bank", "Advisor, Ministry of Environment", "Expert 365",
                 "Head of Plan Bureau", "Consultant to UNDP"):
        assert N.kind(name)[1] != "N-DESC-ROLE", name
    out = label({"Home organization": "Volunteer", "Nominated by": "Kenya"}, None, None)
    assert out["next_step"] == "person search: employer"
    assert out["label_source"].startswith("name rule N-DESC-ROLE")


def test_public_councils_not_blocked():
    assert N.kind("National Council for Climate Change")[0] == "public_sector"
    assert N.kind("City Council of Lisbon")[0] == "public_sector"
    # a council of members is still left for evidence
    assert N.kind("World Business Council for Sustainable Development")[0] == ""


def test_igo_is_other_and_eu_is_public():
    # codebook 0.20 and 0.21: intergovernmental bodies are K5, EU institutions stay K1
    assert N.kind("United Nations Environment Programme") == ("other", "N-IGO")
    assert N.kind("African Development Bank (AfDB)") == ("other", "N-IGO")
    assert N.kind("European Commission") == ("public_sector", "N-EU")
    assert N.kind("European Parliament")[0] == "public_sector"


def test_confidence_and_energy_safeguard():
    assert N.confidence("N-PUB-CORE", "Ministry of Foreign Affairs") == "medium"
    assert N.confidence("N-PUB-CORE", "Ministry of Energy") == "low"
    assert N.confidence("N-PUB", "Department of Environment") == "low"
    # a non-business kind is left out even with an energy word (Ramsey, 2026-12-01)
    assert excluded("public_sector", "Ministry of Petroleum", "") == "non-business kind"
    assert excluded("media", "Petrobras News Agency", "") == "non-business kind"
    assert excluded("public_sector", "Ministry of Foreign Affairs", "") == "non-business kind"
    # an energy word still keeps a row of unknown kind in, whatever the delegate's role
    assert excluded("", "Ministry of Petroleum", "Interpreter") == ""
    assert excluded("business_and_commercial", "Acme Oil", "") == ""


def test_role_exclusion():
    assert N.role_excluded("Interpreter")
    assert N.role_excluded("Journalist")
    assert not N.role_excluded("Advisor")
    assert excluded("", "Acme", "Interpreter").startswith("role")
    # a business is never left out because of the delegate's role
    assert excluded("business_and_commercial", "Acme Ltd", "Interpreter") == ""


def test_excluded_rows_say_not_searched_not_none_found():
    row = {"Home organization": "Ministry of Foreign Affairs", "Nominated by": "Italy",
           "Functional title": "Advisor"}
    out = label(row, None, None)
    assert out["org_fossil_tier"] == EXCLUDED == "not searched"
    assert out["org_fossil_tier"] != "none found"
    assert out["next_step"].startswith("excluded from search")
    assert label({"Home organization": "Acme", "Nominated by": "Italy"}, None, None)[
        "next_step"] == "organisation search: kind"


def test_fossil_split():
    assert fossil_split("fits a tier: definitive evidence (tier_2A, tier_2B_O)") == (
        "tier_2A + tier_2B_O", "definitive evidence")
    assert fossil_split("no link found: by proxy") == ("none found", "by proxy")
    assert fossil_split("unknown (fossil activity found, tier not settled)") == ("unknown", "")
    assert fossil_split("") == ("", "")


def test_more_forms_and_languages():
    pub, cso, bus = "public_sector", "civil_society_and_other_non_state", "business_and_commercial"
    assert N.kind("Kementerian Lingkungan Hidup")[0] == pub
    assert N.kind("Iklim Degisikligi Baskanligi")[0] == pub
    assert N.kind("Ondo State")[0] == pub
    assert N.kind("Kano State House of Assembly")[0] == pub
    assert N.kind("Generalitat de Valencia")[0] == pub
    assert N.kind("National Water Resources Agency")[0] == pub
    assert N.kind("Lake Basin Authority")[0] == pub
    assert N.kind("ONG Terre Verte")[0] == cso
    assert N.kind("Jeunes pour le Climat")[0] == cso
    assert N.kind("PT Contoh Abadi (Persero)")[0] == bus
    assert N.kind("Example Holdings JSC")[0] == bus
    assert N.kind("Student") == ("", "no organisation given")


def test_company_form_lifts_the_owner_block_except_public_banks():
    assert N.kind("Northern Savings Bank plc")[0] == "business_and_commercial"
    assert N.kind("Example Bankasi A.S.")[0] == "business_and_commercial"
    assert N.kind("Cassa Esempio S.p.A.")[0] == ""
    assert N.kind("Example Development Bank plc")[0] == ""
    assert N.kind("Example Bank")[0] == "business_and_commercial"  # third batch, 2026-11-30


def test_ministry_wins_over_a_youth_word_but_not_over_a_university():
    assert N.kind("Ministry of Youth and Sports") == ("public_sector", "N-PUB-CORE")
    assert N.kind("University of Example c/o Embassy of Example")[0] == ""


def test_german_ministry_acronyms_only_for_germany_and_austria():
    assert N.kind("BMXY", "Germany") == ("public_sector", "N-PUB-ACR")
    assert N.kind("BMW", "Germany")[1] != "N-PUB-ACR"
    assert N.kind("BMXY", "Chile")[1] != "N-PUB-ACR"


def test_an_energy_agency_gets_no_kind_from_the_name():
    assert N.kind("Example Energy Agency")[0] == ""


def test_rules_added_2026_11_29():
    pub, bus = "public_sector", "business_and_commercial"
    # misspelt or shortened public-sector words
    assert N.kind("Minstry of Water Resources") == (pub, "N-PUB-TYPO")
    assert N.kind("Goverment of Example Province") == (pub, "N-PUB-TYPO")
    assert N.kind("Govt of Example") == (pub, "N-PUB-TYPO")
    # Portuguese state and municipal bodies
    assert N.kind("Assembleia Legislativa do Estado de Exemplo") == (pub, "N-PUB-LUSO")
    assert N.kind("Tribunal de Contas do Exemplo")[0] == pub
    assert N.kind("Secretaria de Estado do Meio Ambiente")[0] == pub
    # intergovernmental acronyms
    assert N.kind("PNUD Exemple") == ("other", "N-IGO")
    assert N.kind("CEDEAO")[0] == "other"
    assert N.kind("IGAD Secretariat")[0] == "other"
    # company legal forms, anywhere, and "company" at the end: business even if state-owned
    assert N.kind("Example Services SARL") == (bus, "N-BUS")
    assert N.kind("Example SARL Consulting")[0] == bus
    assert N.kind("Example Pty Holdings")[0] == bus
    assert N.kind("National Example Company")[0] == bus
    assert N.kind("Example Bank SARL")[0] == bus  # the form lifts the owner block
    # unchanged on purpose
    assert N.kind("Example Development Bank plc")[0] == ""  # a public bank
    assert N.kind("Example Adaptation Consortium")[0] == ""  # not a company form
    assert N.kind("Example Company Workers Union")[1] != "N-BUS"  # "company" only at the end


# rules added 2026-11-29 (PROVISIONAL, written after seeing the data: rule 9)
def test_federal_is_not_a_federation():
    assert N.kind("Federal Environment Agency")[0] == "public_sector"
    assert N.kind("Universidade Federal do Para")[0] == "civil_society_and_other_non_state"
    # a federation of members is still left for evidence
    assert N.kind("Federation of Climate Groups")[0] == ""


def test_ministry_beats_sector_word_but_not_a_legal_form():
    assert N.kind("Ministry of Mine, Oil and Gas")[0] == "public_sector"
    assert N.kind("Ministry of East African Community Affairs")[0] == "public_sector"
    assert N.kind("Ministry Oil Services Ltd")[0] == ""


def test_ministry_typos_and_languages():
    for name in ("Minsitry of Environment", "Ministarstvo zastite okolisa", "Minisry of Energy"):
        assert N.kind(name)[0] == "public_sector", name


def test_local_government_and_administration_words():
    assert N.kind("Lagos Local Government Area")[0] == "public_sector"
    assert N.kind("District Council of Kisumu")[0] == "public_sector"
    assert N.kind("Metropolitan City of Milan")[0] == "public_sector"
    assert N.kind("Mayor's Office of Accra")[1] == "N-PUB-LOCAL"
    assert N.kind("National Bureau of Statistics")[1] == "N-PUB-ADMIN"
    assert N.kind("Health Insurance Authority")[1] == "N-PUB-AUTH"
    assert N.kind("JICA")[1] == "N-PUB-AGENCY"
    assert N.kind("Central Bank of Kenya")[0] == "public_sector"
    assert N.kind("Bundesbank")[1] == "N-PUB-CBANK"


def test_more_company_forms_and_sector_words():
    for name in ("Gulf Ventures SAOG", "Alpha FZCO", "Beta Ltda", "Gamma d.o.o.", "Delta Pvt Ltd"):
        assert N.kind(name)[0] == "business_and_commercial", name
    assert N.kind("Example Airways")[1] == "N-BUS-SECTOR"
    # a company form wins over a county or city in the address part
    assert N.kind("Quyang Cultural Development Co., Ltd., Quyang County")[0] == "business_and_commercial"
    # a sector word never overrides a university or an authority
    assert N.kind("Capital University of Science and Technology")[0] == "civil_society_and_other_non_state"
    assert N.kind("Telecommunications Regulatory Authority")[0] != "business_and_commercial"


def test_business_associations_and_known_ngos_and_igos():
    assert N.kind("Cement Manufacturers Association")[1] == "N-BUS-ASSOC"
    assert N.kind("IIED Secretariat")[1] == "N-CSO-INGO"
    assert N.kind("Climate Analytics GmbH")[1] == "N-CSO-INGO"
    assert N.kind("Pacific Islands Forum Secretariat") == ("other", "N-IGO")
    assert N.kind("World Bank Group")[0] == "other"
    assert N.kind("Universidade Federal do Para")[0] == "civil_society_and_other_non_state"
    # a national committee of an IGO stays open
    assert N.kind("UNICEF Finland")[0] == ""


def test_new_business_rules_keep_energy_low_and_in_the_fossil_search():
    for name in ("Gulf Oil Industries LLC", "Coal Logistics Ltda"):
        k, rid = N.kind(name)
        assert k == "business_and_commercial"
        assert N.confidence(rid, name) == "low"
        assert N.energy_remit(name)
    # a ministry with an energy word is still never above low in the energy cases
    assert N.confidence("N-PUB-CORE", "Ministry of Energy") == "low"
    assert N.confidence("N-PUB-CORE", "Ministry of Foreign Affairs") == "medium"


def test_third_batch_2026_11_30():
    # commercial banks are business and always searched (tier 3); central, public,
    # development and national banks, and a bank's foundation, are not this rule
    assert N.kind("Example Bank") == ("business_and_commercial", "N-BUS-BANK")
    assert N.energy_remit("Example Bank") and not N.energy_remit("Reserve Bank of Example")
    for name in ("De Nederlandsche Bank", "Banco Portugues de Fomento", "Banque de France",
                 "National Bank of Example", "Example Development Bank"):
        assert N.kind(name)[1] != "N-BUS-BANK", name
    assert N.kind("Instituto Unibanco") == ("", N.RESEARCH)
    # research bodies: not business, kind left open (K1 or K3), out of the fossil search
    assert N.kind("Example Environment Institute") == ("", N.RESEARCH)
    assert N.kind("Institute of Example Studies") == ("", N.RESEARCH)
    assert N.kind("Example Research Institute Co., Ltd.")[0] != "civil_society_and_other_non_state"
    assert N.kind("Instituto Nacional de Ecologia")[0] != "civil_society_and_other_non_state"
    out = label({"Home organization": "Example Environment Institute", "Nominated by": "Italy"},
                None, None)
    # counted as K3 at low confidence (Ramsey, 2026-11-30); the name rule itself leaves it open
    assert out["org_kind"] == "civil_society_and_other_non_state"
    assert out["org_kind_confidence"] == "low" and out["org_fossil_tier"] == EXCLUDED
    # an energy word no longer keeps a non-business body in the search (Ramsey, 2026-12-01)
    assert label({"Home organization": "Example Energy Research Institute", "Nominated by": "Italy"},
                 None, None)["org_fossil_tier"] == EXCLUDED
    # media, in several languages; a ministry's press office is the ministry
    assert N.kind("Example Daily News")[0] == "media"
    assert N.kind("Example Media LLP")[0] == "media"
    assert N.kind("Imprensa Exemplo")[0] == "media"
    assert N.kind("Department of Media and Information")[0] == "public_sector"
    assert N.kind("Press and Information Office")[0] != "media"
    # who a body serves is weak: it never beats another rule
    assert N.kind("Example Women Network")[0] != "public_sector"
    assert N.kind("Mulheres Indigenas do Exemplo")[0] == "civil_society_and_other_non_state"
    assert N.kind("UN Women") == ("other", "N-IGO")
    assert N.kind("United Nations Children's Fund") == ("other", "N-IGO")
    assert N.kind("National Commission of Indigenous Women")[0] == "public_sector"
    # intergovernmental names and acronyms in several languages; no false acronyms
    for name in ("Naciones Unidas", "Nations Unies", "OPEP", "GCF", "AIIB", "BOAD", "ICIMOD"):
        assert N.kind(name)[0] == "other", name
    assert N.kind("Imo State")[0] != "other"
    assert N.kind("Pacte mondial de l'ONU - Reseau France")[0] == ""
    # tax and customs services are public (W12-0187)
    assert N.kind("Example Revenue Service") == ("public_sector", "N-PUB-ADMIN")
    assert N.kind("Internal Revenue Service")[0] == "public_sector"
    assert N.kind("Example Customs Service")[0] == "public_sector"
    assert N.kind("Example Tax Advisory Services Ltd")[0] != "public_sector"


def test_colombian_regional_autonomous_corporation_is_public():
    """W12-0105: a Corporacion Autonoma Regional is a public environmental authority."""
    assert N.kind("Corporación Autónoma Regional de Cundinamarca") == (
        "public_sector", "N-PUB-LOCAL")
    assert N.kind("Corporacion Autonoma Regional del Valle del Cauca (CVC)")[0] == "public_sector"


def test_wave12_batch_rules_2026_11_30():
    """Brazil's state industry federations, Ukrainian sole traders, UNICEF country offices,
    bodies of the State Council (rule 9 logged in decisions.md, 2026-11-30)."""
    assert N.kind("Federação das Indústrias do Estado do Pará (FIEPA)", "Brazil") == (
        "business_and_commercial", "N-BUS-ASSOC")
    assert N.kind("FOP Example Name", "Ukraine") == ("business_and_commercial", "N-BUS-FORM2")
    assert N.kind("Example FOP Network")[0] != "business_and_commercial"
    # a UNICEF office where there is no National Committee; a committee stays open
    assert N.kind("UNICEF Iraq", "Iraq") == ("other", "N-IGO-UNICEF")
    assert N.kind("UNICEF Greece Country Office", "Greece")[0] == "other"
    assert N.kind("UNICEF Ukraine", "Ukraine")[0] == "other"  # "uk" is not Ukraine
    assert N.kind("UNICEF Finland", "Finland")[0] == ""
    assert N.kind("UNICEF UK", "United Kingdom of Great Britain and Northern Ireland")[0] == ""
    assert N.kind("Italian National Committee for UNICEF", "Italy")[0] == ""
    assert N.kind("UNICEF Example")[0] == ""  # no delegation, no inference
    # State Council: China's cabinet, and a Nigerian state's climate council
    assert N.kind("The State-owned Assets Supervision and Administration Commission of the "
                  "State Council", "China")[0] == "public_sector"
    assert N.kind("Oyo State Council on Climate Change", "Nigeria")[0] == "public_sector"
    assert N.kind("State Council of Churches")[0] != "public_sector"


def test_fourth_batch_2026_11_30():
    """Single-delegate review: chambers, banks, & Associates, Companhia, legislatures,
    abbreviations and spelling slips (rule 9 logged in decisions.md, 2026-11-30)."""
    assert N.kind("Bank of Albania", "Albania") == ("public_sector", "N-PUB-CBANK")
    assert N.kind("Banque de France", "France") == ("public_sector", "N-PUB-CBANK")
    assert N.kind("Türkiye Vakıflar Bankası T.A.O.", "Türkiye") == (
        "business_and_commercial", "N-BUS-BANK")
    assert N.kind("Kyrgyz Chamber of Commerce and Industry", "Kyrgyzstan") == (
        "business_and_commercial", "N-BUS-ASSOC")
    assert N.kind("UNFAO")[0] == "other"
    assert N.kind("Smith & Associates")[0] == "business_and_commercial"
    assert N.kind("Baker & Partners")[0] == "business_and_commercial"
    assert N.kind("Companhia Example de Energia")[0] == "business_and_commercial"
    assert N.kind("Attorney General's Office")[0] == "public_sector"
    assert N.kind("Senado Federal", "Brazil")[0] == "public_sector"
    assert N.kind("Camara dos Deputados", "Brazil")[0] == "public_sector"
    # abbreviations and spelling slips: same kind, rule marked ~typo where corrected
    assert N.kind("Min. of Environment")[0] == "public_sector"
    assert N.kind("Natl. Assn. of Manufacturers")[0] == "business_and_commercial"
    k, rid = N.kind("Minnistry of Water")
    assert k == "public_sector" and rid.endswith("~typo")
    k, rid = N.kind("Univrsity of Nairobi")
    assert k == "civil_society_and_other_non_state" and rid.endswith("~typo")
    # left open on purpose
    assert N.kind("Example Foundation Ltd")[0] == ""
    assert N.kind("Chamber of Agriculture")[0] == ""
    assert N.kind("CHINA CITIC BANK", "China")[0] == ""
    # correctly spelt near-words are never "corrected"
    assert N.kind("FPS Foreign Affairs, Foreign Trade and Development Cooperation")[0] != (
        "business_and_commercial")
    assert N.kind("New Energy and Industrial Technology Development Organization")[1] != (
        "N-BUS~typo")
    assert N.kind("Congreso de la Juventud")[0] != "public_sector"


def test_fifth_batch_rules():
    cso, pub, bus = "civil_society_and_other_non_state", "public_sector", "business_and_commercial"
    assert N.kind("Canadian Union of Public Employees") == (cso, "N-CSO-UNION")
    assert N.kind("Australian Council Of Trade Unions")[0] == cso
    assert N.kind("Movimento de Pequenos Agricultores")[0] == cso
    assert N.kind("Canadian Medical Association") == (cso, "N-CSO-PEOPLE")
    assert N.kind("Natural Resources Defense Council")[0] == cso
    assert N.kind("Oromia Tourism Bureau") == (pub, "N-PUB-BUREAU")
    assert N.kind("Tanzania Bureau of Standards")[0] == pub
    assert N.kind("Koshi Province")[0] == pub
    assert N.kind("SAP SE")[0] == bus
    assert N.kind("Example & Co.")[0] == bus
    assert N.kind("Example Energy SE & Co. KG")[0] == bus
    # employers' bodies, youth councils, political movements, Russian NGOs: not settled this way
    assert N.kind("Mouvement des Entreprises de France")[0] != cso
    assert N.kind("Syndicat des Energies Renouvelables")[0] != cso
    assert N.kind("National Youth Council")[0] == ""
    assert N.kind("National Resistance Movement")[0] == ""
    assert N.kind("Public Organization of the Example Autonomous Region")[0] != pub
