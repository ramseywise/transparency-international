"""Tests for ti.studies.unfccc_delegates.rules.role_widened: commercial or not from title and department (codebook 0.25, provisional)."""

import pandas as pd

from ti.studies.unfccc_delegates.rules import role_widened as W


def row(title="-", dept="-", named=False, rel=""):
    return W.infer_row(title, dept, "", rel, named)


def test_role_rules_result_is_kept_first():
    r = row(dept="Ministère de l'économie et des finances")
    assert r["wide_kind"] == "public_sector"
    assert r["wide_commercial"] == "not commercial"
    assert r["wide_rule"] == "R-DEPT/N-PUB-CORE"
    assert r["needs_human_review"] == "no"


def test_support_roles_are_not_commercial_and_set_no_kind():
    for t in [
        "Interpreter",
        "Chauffeur",
        "Security Officer",
        "Chief of Protocol",
        "Film crew",
        "Photographer",
    ]:
        r = row(title=t)
        assert (r["wide_rule"], r["wide_commercial"], r["wide_kind"]) == (
            "W-SUPPORT",
            "not commercial",
            "",
        ), t


def test_treaty_and_topic_words_are_not_support_roles():
    for t in [
        "Kyoto Protocol analyst",
        "Food security officer of the region",
        "Energy security lead",
    ]:
        assert row(title=t, named=True)["wide_rule"] != "W-SUPPORT", t


def test_student_volunteer_youth():
    for t in ["PhD Student", "Volunteer", "Youth Delegate", "Étudiante", "Intern"]:
        assert row(title=t)["wide_rule"] == "W-STUDENT", t
    assert row(title="International coordinator", named=True)["wide_rule"] != "W-STUDENT"


def test_company_role_is_commercial_but_sets_no_sector():
    r = row(title="Co-Founder", named=True)
    assert r["wide_commercial"] == "commercial"
    assert r["wide_kind"] == "business_and_commercial"
    assert r["wide_group"] == "company role, organisation not known"
    assert not any(c for c in r if "sector" in c or "fossil" in c)


def test_order_ngo_before_company_role():
    assert row(title="Founder", dept="Foundation for rivers")["wide_commercial"] == "not commercial"


def test_expert_only_where_no_body_is_named():
    r = row(title="Independent consultant")
    assert r["wide_rule"] == "W-EXPERT"
    assert r["wide_commercial"] == "not commercial"
    assert r["wide_kind"] == ""
    assert r["wide_group"] == W.EXPERT_GROUP
    named = row(title="Independent consultant", named=True)
    assert named["wide_commercial"] == "not known"
    assert named["needs_human_review"] == "yes"


def test_relation_decides_nothing():
    for rel in [
        "Guest",
        "Paid relationship/contract with the nominating entity",
        "Choose not to disclose",
    ]:
        r = row(rel=rel)
        assert r["wide_commercial"] == "not known", rel
        assert r["needs_human_review"] == "yes"


def test_blank_title_and_department_stay_open():
    r = row()
    assert r["wide_commercial"] == "not known"
    assert r["wide_rule"] == "" and r["wide_confidence"] == ""


def test_every_hit_is_low_confidence_with_a_basis():
    for t in ["Journalist", "Driver", "CEO", "Expert", "Deputy Minister"]:
        r = row(title=t)
        assert r["wide_confidence"] == "low", t
        assert r["wide_basis"], t


def test_infer_keeps_index_and_uses_identified_by():
    df = pd.DataFrame(
        {
            "title": ["Consultant", "Consultant"],
            "department": ["-", "-"],
            "state": ["", ""],
            "relation": ["", ""],
            "identified_by": ["no usable organisation in the list", "4 not identified"],
        },
        index=[7, 9],
    )
    out = W.infer(df)
    assert list(out.index) == [7, 9]
    assert list(out["wide_commercial"]) == ["not commercial", "not known"]
