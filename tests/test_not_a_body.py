import pandas as pd

from analysis import final_dataset as F
from analysis import not_a_body as NB

BIZ = "business_and_commercial"


def frame(**kw):
    r = {"delegation": "Chad", "Home organization": "Zed Trading SARL", "counted_once": True,
         "label_source": "organisation search", "next_step": NB.KIND_STEP, "case": "W1",
         "kind_counted": "", "kind_counted_from": "", "org_kind": "unknown",
         "org_fossil_result": "none found", "org_fossil_tiers": "", "org_business_sector": "",
         "role_rule": ""} | kw
    return pd.DataFrame([r])


def test_kind_from_name_sits_beside_the_unknown_and_sets_no_fossil_result():
    t = NB.infer(frame())
    r = F.with_status(t).iloc[0]
    assert (r.org_kind, r.kind_inferred, r.kind_final) == ("unknown", BIZ, BIZ)
    assert r.kind_counted_from == NB.NAME_RULE and r.kind_inferred_rule
    assert r.fossil_final == "unknown" and r.sector_final == "unknown"
    assert F.identified_by(t).iloc[0] == "1 identified by rule"


def test_organisation_row_gets_the_same_kind_as_its_delegates():
    t = NB.infer(frame()).drop(columns=["kind_counted", "kind_counted_from"])
    assert F.with_status(t).iloc[0].kind_final == BIZ


def test_only_the_decided_scope_is_inferred():
    for kw in ({"label_source": "code route"}, {"org_fossil_result": "tier"}, {"case": ""},
               {"kind_counted": "media"}, {"Home organization": "Chad"}):
        assert NB.infer(frame(**kw)).iloc[0].kind_inferred == "", kw


def routed(home, dept, case="W1"):
    f = frame(**{"Home organization": home, "case": case, "kind_inferred": ""})
    rows = f[["delegation", "Home organization"]].assign(Department=dept)
    by = {("Chad", F.N.norm(home)): "W1"}
    return NB.route(f, rows, by, F.loose_index(by), F.loose)


def test_not_a_body_goes_to_the_department_or_the_person_search():
    a, b = routed("Geneva", "Carboun Institute"), routed("Airplane crew", "Airplane crew")
    assert a.iloc[0].next_step == NB.DEPT_STEP and b.iloc[0].next_step == NB.PERSON_STEP
    assert F.identified_by(a).iloc[0] == "4 needs organisation search"
    assert F.identified_by(b).iloc[0] == "5 needs person search"


def test_real_names_and_department_cases_are_left_alone():
    assert routed("Geneva Trading House", "x").iloc[0].next_step == NB.KIND_STEP
    assert routed("Geneva", "Carboun Institute", case="W2").iloc[0].next_step == NB.KIND_STEP


def test_department_case_only_replaces_an_unsettled_non_body():
    e = {"a": {"classified": True, "kind": {"label": "unknown"}},
         "b": {"classified": True, "kind": {"label": "media"}}}
    assert NB.department_case("Geneva", "a", "b", e) == "b"
    assert NB.department_case("Geneva", "b", "a", e) == "b"
    assert NB.department_case("Real Co", "a", "b", e) == "a"
    assert NB.department_case("Geneva", None, "b", e) is None
