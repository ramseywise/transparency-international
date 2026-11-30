from analysis.hybrid_pilot import same_body


def test_same_body_despite_description_and_spelling():
    assert same_body("energie beheer nederland b.v. (ebn)",
                     "energie beheer nederland b.v. (ebn b.v.), utrecht")
    assert same_body("ministry of energy of the republic of bulgaria (министерство на енергетиката)",
                     "ministry of energy of the republic of bulgaria (official site me.government.bg)")
    assert same_body("global offshore wind alliance (gowa), founded by the government of denmark",
                     "global offshore wind alliance (gowa)")


def test_different_bodies_differ():
    assert same_body("swedish board of agriculture", "danish energy agency") is False


def test_missing_name_is_none():
    assert same_body(None, "sida") is None
    assert same_body("ab", "sida") is None
