from analysis import review_delegates as D
from analysis import review_table as R


def _long(attribute, **kw):
    return {c: "" for c in R.COLS} | {"case": "L1", "org_id": "o1", "attribute": attribute,
                                      "name_in_list": "Acme", "spellings_in_list": "Acme | ACME SA",
                                      "codebook": "0.13"} | kw


def test_org_columns_flatten_one_case_and_keep_inferred_beside_label():
    rows = [_long("identity (web search)", quote="2 searches: a; b"),
            _long("evidence item", evidence_level="5"), _long("evidence item", evidence_level="2"),
            _long("kind", label="business_and_commercial", rule="K2", confidence="low",
                  runs_agree="yes"),
            _long("utility", label="unknown", inferred_label="no", inferred_basis="proxy",
                  runs_agree="no")]
    o = D.org_columns(rows)
    assert o["search_queries_run"] == "2" and o["search_evidence_items"] == 2
    assert o["search_best_evidence_level"] == 2 and o["search_evidence_levels"] == "2:1; 5:1"
    assert o["class_utility_label"] == "unknown" and o["class_utility_inferred_label"] == "no"
    assert o["class_second_run"] == "1 of 2 attributes agree"
    assert o["match_admitted_list"] == "no match" and o["class_classified"] == "yes"


def test_unclassified_and_unmatched_delegates_say_why():
    assert D.kind_or_reason({"class_kind_label": "other"}) == "other"
    assert D.kind_or_reason({"match_case": "L1"}) == "(searched, not classified)"
    assert D.kind_or_reason({"match_case_joined_by": "no organisation"}) == "(no organisation)"


def test_case_index_falls_back_to_spelling():
    by_id, by_name = D.case_index([_long("kind")])
    assert by_id == {"o1": "L1"}
    assert by_name["acme sa"] == "L1"
