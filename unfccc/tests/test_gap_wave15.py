import json

import pandas as pd

from analysis import gap_wave15 as W


def test_employer_drops_url_and_what_follows():
    assert W.employer("person search: employer Acme Ltd, https://x.org/p (model: private)") == "Acme Ltd"
    assert W.employer("person search: employer Acme Ltd") == "Acme Ltd"
    assert W.employer("R-DEPT-BUS") == ""


def _row(deleg, rule, badge="Party", method=W.PS_METHOD):
    return {"delegation": deleg, "badge": badge, "counted_once": "True",
            "kind_final": "business_and_commercial", "fossil_final": "unknown",
            "review_json": json.dumps({"kind": {"method": method, "rule": rule}})}


def test_employers_skips_cases_and_groups_spellings():
    d = pd.DataFrame([
        _row("X", "person search: employer Acme Ltd, https://a"),
        _row("X", "person search: employer ACME, https://b", badge="Party overflow"),
        _row("X", "person search: employer Known Co, https://c"),
        _row("X", "N-DESC-BUS", method="name rule"),
    ])
    e = W.employers(d, {("X", W.loose("Known Co"))})
    assert e[["organisation", "delegates", "party", "overflow"]].to_dict("records") == [
        {"organisation": "Acme Ltd", "delegates": 2, "party": 1, "overflow": 1}]
