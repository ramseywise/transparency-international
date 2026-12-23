"""Tests for ti.studies.unfccc_delegates.rules.role_rules: kinds and organisations inferred from the list's own text."""

import pandas as pd

from ti.studies.unfccc_delegates.rules import role_rules as R


def row(title="-", dept="-", deleg="", rel=""):
    return R.infer_row(title, dept, deleg, rel)


def test_department_ministry_gives_organisation_and_kind():
    r = row(dept="Ministère de l'économie et des finances")
    assert r["role_org"] == "Ministère de l'économie et des finances"
    assert r["role_kind"] == "public_sector"
    assert r["role_kind_confidence"] == "low"
    assert r["role_rule"] == "R-DEPT/N-PUB-CORE"
    assert "Department" in r["role_basis"]


def test_department_ngo_prefix_is_civil_society():
    r = row(dept="ONG Oxfam")
    assert r["role_kind"] == "civil_society_and_other_non_state"
    assert r["role_org"] == "ONG Oxfam"


def test_department_sector_description_gives_kind_but_no_organisation():
    r = row(dept="ONG")
    assert r["role_org"] == ""
    assert r["role_kind"] == "civil_society_and_other_non_state"
    assert r["role_rule"].startswith("R-DEPT-DESC")


def test_department_placeholder_or_role_word_gives_nothing():
    for d in ["-", "NA", "Non Applicable", "expert", "Student", "Independent Volunteer", ""]:
        assert row(dept=d)["role_kind"] == "", d


def test_department_acronym_without_a_type_word_stays_blank():
    r = row(dept="CONAJEC")
    # no kind; the body goes to the organisation search (R-DEPT-ORG, 2026-11-30)
    assert r["role_kind"] == "" and r["role_rule"] == "R-DEPT-ORG" and r["role_org"] == "CONAJEC"


def test_department_wins_over_title():
    r = row(title="Ambassador", dept="ONG Tin Hinan")
    assert r["role_rule"].startswith("R-DEPT")
    assert r["role_kind"] == "civil_society_and_other_non_state"


def test_title_state_office_is_public_sector():
    for t in [
        "Minister",
        "Ambassador, Director General",
        "Ambassadeur du Burkina Faso",
        "Member of Parliament for Ankara",
        "Député National",
        "Sénateur",
        "Special Advisor to the Deputy Minister",
        "Gouverneur de la Province",
    ]:
        r = row(title=t)
        assert r["role_kind"] == "public_sector", t
        assert r["role_rule"] == "R-TITLE-PUB", t
        assert r["role_org"] == "" and r["role_kind_confidence"] == "low"


def test_title_diplomatic_rank_is_public_sector():
    for t in ["Third Secretary", "Second Secreteary", "Career Diplomat", "Attaché", "Attachée"]:
        assert row(title=t)["role_rule"] == "R-TITLE-DIPL", t


def test_title_corporate_only_words_are_business():
    for t in ["Member of the Supervisory Board", "Branch Manager", "Chief Financial Officer"]:
        assert row(title=t)["role_kind"] == "business_and_commercial", t


def test_ceo_of_a_named_firm_is_business_only_with_a_company_form():
    r = row(title="CEO of Acme Holdings Ltd")
    assert r["role_kind"] == "business_and_commercial"
    assert r["role_rule"].startswith("R-TITLE-BUS-FIRM")
    assert row(title="CEO")["role_kind"] == ""
    assert row(title="Founder and CEO of the Jordanian Society")["role_kind"] == ""
    assert row(title="Founder of Green Futures Foundation")["role_kind"] == ""


def test_professor_and_journalist():
    assert row(title="Professeure")["role_kind"] == "civil_society_and_other_non_state"
    assert row(title="Prof. Dr.")["role_rule"] == "R-TITLE-ACAD"
    assert row(title="Journaliste")["role_kind"] == "media"
    assert row(title="Professor of Law at the Ministry")["role_rule"] != "R-TITLE-ACAD"


def test_ambiguous_titles_stay_blank():
    for t in [
        "Expert",
        "Director General",
        "Head of Department",
        "Consultant",
        "Interpreter",
        "Driver",
        "Jeune négociatrice",
        "Coordonnateur",
        "Student",
        "-",
        "",
    ]:
        assert row(title=t)["role_kind"] == "", t


def test_relation_free_text_naming_a_body_is_read_but_standard_answers_are_not():
    assert row(rel="Government Institution")["role_rule"].startswith("R-REL/")
    assert row(rel="Guest of the nominating entity")["role_kind"] == ""
    assert row(rel="Paid relationship/contract with the nominating entity")["role_kind"] == ""
    assert row(rel="Choose not to disclose")["role_kind"] == ""


def test_energy_signal_is_a_flag_not_a_kind_or_tier():
    r = row(title="Scientific Coordinator for Gas Analysis")
    assert r["role_energy_signal"] == "fossil" and r["role_kind"] == ""
    assert row(dept="Expert on Energy and Climate")["role_energy_signal"] == "energy"
    assert (
        row(title="Oil and Gas Engineer", dept="Ministère du Pétrole")["role_energy_signal"]
        == "fossil"
    )
    assert row(title="Third Secretary")["role_energy_signal"] == ""
    assert R.energy_signal("Agence Nationale de l'Energie Atomique") == "energy"
    # signal also set when a kind was inferred, never changes the kind
    r = row(dept="Agence Nationale de l'Energie Atomique du Burkina Faso")
    assert r["role_kind"] == "public_sector" and r["role_energy_signal"] == "energy"
    assert not any("tier" in c for c in R.ROLE_COLS)


def test_kinds_are_codebook_kinds_only():
    allowed = {
        "public_sector",
        "business_and_commercial",
        "civil_society_and_other_non_state",
        "media",
        "other",
        "",
    }
    for t in ["Minister", "Third Secretary", "Journaliste", "Branch Manager", "Prof. Dr."]:
        assert row(title=t)["role_kind"] in allowed
    assert row(dept="Pnud")["role_kind"] == "other"


def test_infer_leaves_original_columns_and_index_untouched():
    df = pd.DataFrame(
        {
            "Home organization": ["", "Expert"],
            "Functional title": ["Minister", "-"],
            "Department": ["-", "Ministère de la Santé"],
            "delegation": ["X", "X"],
        },
        index=[10, 20],
    )
    out = R.infer(df)
    assert list(out.index) == [10, 20]
    assert out["Home organization"].tolist() == ["", "Expert"]
    assert set(R.ROLE_COLS) <= set(out.columns)
    assert out.loc[10, "role_kind"] == "public_sector"
    assert out.loc[20, "role_org"] == "Ministère de la Santé"
    assert "role_kind" not in df.columns


def test_summary_counts():
    df = pd.DataFrame(
        {
            "Functional title": ["Minister", "-", "-"],
            "Department": ["-", "Ministère de la Santé", "-"],
            "Relation": ["", "", ""],
        }
    )
    s = R.summary(R.infer(df))
    assert s["delegates"] == 3 and s["org_from_department"] == 1
    assert s["kind_from_title"] == 1 and s["kind_any"] == 2


def test_open_questions_are_listed():
    assert len(R.OPEN_QUESTIONS) >= 5


def test_department_rules_added_2026_11_30():
    """Departments seen in the person-search queue: a type word decides, an acronym never does."""

    def k(d):
        return (R.infer_row("", d)["role_kind"], R.infer_row("", d)["role_rule"])

    assert k("Province du Maï-Ndombe") == (R.PUB, "R-DEPT-FR-PUB")
    assert k("Fonds Forestier Nationale") == (R.PUB, "R-DEPT-FR-PUB")
    assert k("Croix Rouge Burkinabè") == (R.CSO, "R-DEPT-FR-CSO")
    assert k("association des femmes professeures") == (R.CSO, "R-DEPT-FR-CSO")
    assert k("African Developpement Assistance Consult (ADAC)") == (R.BUS, "R-DEPT-BUS")
    # an acronym or a name with no type word: organisation search, no kind
    assert k("MEDD-NEC") == ("", "R-DEPT-ORG")
    assert k("WASCAL") == ("", "R-DEPT-ORG")
    # a job, a status or a topic: stays with the person search
    for d in (
        "Expert",
        "Independent Volunteer",
        "Lim consultant",
        "External Advisor for SEMARNAT",
        ".",
        "Not available",
        "Protocol Service",
    ):
        assert k(d) == ("", ""), d
    # a title rule still wins over an unresolved body name
    assert R.infer_row("Ambassador", "CONAJEC")["role_rule"] == "R-TITLE-PUB"
    assert R.infer_row("someone@mfa.gov.tr", "")["role_rule"] == "R-TITLE-GOVMAIL"
