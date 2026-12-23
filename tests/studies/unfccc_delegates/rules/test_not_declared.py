from ti.studies.unfccc_delegates.rules import not_declared as D

COUNTRIES = frozenset({"kenya", "chad"})


def rule(entry, people=()):
    got = D.reason(entry, COUNTRIES, people)
    return got and (got[0], got[1][0])


def test_no_letters_and_placeholders():
    for e in ("//", "4-", "TBC", "n.a", "-"):
        assert rule(e) == ("placeholder", "1"), e


def test_cleaning_rules_still_apply():
    assert rule("Kenya") == ("country_name", "2")
    assert rule("private sector") == ("generic", "2")


def test_general_words_units_and_roles():
    assert rule("Geneva") == ("generic", "3")
    assert rule("farmer") == ("generic", "4")
    assert rule("Sociate civile") == ("generic", "4")
    assert rule("Public Relations Department") == ("generic", "5")
    assert rule("Protocol Officer")[0] == "person_or_title"
    assert rule("IRENA Iraq youth representative") == ("person_or_title", "6")


def test_places():
    assert rule("Baghdad") == ("place_name", "7")
    assert rule("Baghdad Trading Company") is None


def test_own_name_with_or_without_a_company_form():
    people = ("Zed Quux Example",)
    assert rule("Zed Example LLC", people) == ("person_or_title", "8")
    assert rule("FOP Zed Example", people) == ("person_or_title", "8")
    assert rule("Example Holdings", people) is None  # one word of the name is not enough
    assert rule("Zed Example Foundation", people) is None  # a word outside the name


def test_real_bodies_and_abbreviations_are_left_alone():
    for e in (
        "MIB",
        "APC",
        "Leydi Energies",
        "Korea Emissions Market Association",
        "Fertilizer Export Company",
        "National Committee on Energy Efficiency",
    ):
        assert rule(e) is None, e


def test_a_title_that_names_a_body_is_marked_for_review():
    got = D.reason("Head of Projects (ACME Power)", COUNTRIES)
    assert got[0] == "person_or_title" and D.body_in_title("Head of Projects (ACME Power)", got)
    got = D.reason("Protocol Officer", COUNTRIES)
    assert not D.body_in_title("Protocol Officer", got)
