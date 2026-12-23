"""The COP28/COP29 EU look-up queue and its review list (ti.studies.unfccc_delegates.report.eu_earlier_lookup)."""

import pandas as pd

from ti.studies.unfccc_delegates.lookups import one_pass as OP
from ti.studies.unfccc_delegates.report import eu_earlier_lookup as EL
from ti.studies.unfccc_delegates.report import eu_over_time as E


def table(rows):
    return pd.DataFrame(
        rows, columns=["state", "organization", "identified_by", "kind", "energy_category"]
    )


def test_business_first_years_merged_and_skips_respected():
    biz = ["France", "Acme SA", "name rule", "business", E.NOT_SEARCHED]
    unk = ["France", "Mystery Body", "not searched", None, None]
    t28 = table([biz, biz, unk, ["Brazil", "Other SA", "name rule", "business", E.NOT_SEARCHED]])
    t29 = table(
        [
            biz,
            ["France", "Skip Me", "name rule", "business", E.NOT_SEARCHED],
            ["France", "x", "no usable organisation: blank", None, None],
        ]
    )
    q = EL.candidates({"COP28": t28, "COP29": t29}, ["France"], {OP.key("France", "Skip Me")})
    assert [r["organisation"] for r in q] == ["Acme SA", "Mystery Body"]
    assert q[0]["why"] == EL.BUSINESS and q[0]["delegates"] == 3 and q[0]["cops"] == "COP28,COP29"
    assert q[1]["why"] == EL.KIND


def test_review_lists_only_unconfirmed_fossil_leads(tmp_path):
    q = [
        {"key": k, "organisation": k, "delegation": "France", "delegates": 1, "cops": "COP28"}
        for k in ("a", "b", "c")
    ]
    for k, f in (("a", "tier_2"), ("b", "none"), ("c", "tier_1")):
        (tmp_path / f"{k}.json").write_text(
            f'{{"key": "{k}", "fossil": "{f}", "check": "quote on page"}}'
        )
    t = EL.review(q, tmp_path, confirmed={"c": {}})
    assert list(t.key) == ["a"]


def test_not_covered_drops_searched_names_and_repeats():
    p = [
        {"organisation": "Acme SA", "key": "a"},
        {"organisation": "ACME  SA", "key": "b"},
        {"organisation": "Known Body", "key": "c"},
        {"organisation": "New Body", "key": "d"},
    ]
    from ti.studies.unfccc_delegates.rules import name_rules as N

    out = EL.not_covered(p, {N.norm("Known Body")})
    assert [r["key"] for r in out] == ["a", "d"]
