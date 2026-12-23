import pandas as pd

from ti.studies.unfccc_delegates.rules import not_a_body as NB

BIZ = "business_and_commercial"


def frame(**kw):
    r = {
        "delegation": "Chad",
        "Home organization": "Zed Trading SARL",
        "counted_once": True,
        "label_source": "organisation search",
        "next_step": NB.KIND_STEP,
        "case": "W1",
        "kind_counted": "",
        "kind_counted_from": "",
        "org_kind": "unknown",
        "org_fossil_result": "none found",
        "org_fossil_tiers": "",
        "org_business_sector": "",
        "role_rule": "",
    } | kw
    return pd.DataFrame([r])


def test_only_the_decided_scope_is_inferred():
    for kw in (
        {"label_source": "code route"},
        {"org_fossil_result": "tier"},
        {"case": ""},
        {"kind_counted": "media"},
        {"Home organization": "Chad"},
    ):
        assert NB.infer(frame(**kw)).iloc[0].kind_inferred == "", kw


def test_department_case_only_replaces_an_unsettled_non_body():
    e = {
        "a": {"classified": True, "kind": {"label": "unknown"}},
        "b": {"classified": True, "kind": {"label": "media"}},
    }
    assert NB.department_case("Geneva", "a", "b", e) == "b"
    assert NB.department_case("Geneva", "b", "a", e) == "b"
    assert NB.department_case("Real Co", "a", "b", e) == "a"
    assert NB.department_case("Geneva", None, "b", e) is None
