import json

import pandas as pd

from ti.studies.unfccc_delegates.lookups import search_lists as S
from ti.studies.unfccc_delegates.rules import unknown_kinds as U

QUOTE, URL = "We are an agency of the state.", "https://example.org/a"
REVIEW = json.dumps({"evidence": [{"quote": QUOTE, "source_url": URL}]})
RD = {
    "kinds": {
        "X|zorvex": {"kind": U.PUB, "quote": QUOTE, "url": URL, "weak": False},
        "X|blimpo": {"kind": U.PUB, "quote": "not in the record", "url": URL, "weak": False},
    },
    "open": ["X|held thing solutions"],
}


def orgs(*names, dl="X", review=REVIEW):
    return pd.DataFrame({"organisation_to_search": names, "delegation": dl, "review_json": review})


FINAL = pd.DataFrame(
    {
        "Home organization": ["Quandrilla", "Twokinds", "Twokinds", "ABCD"],
        "kind_final": [U.CIV, U.CIV, U.BUS, U.BUS],
        "fossil_final": ["", "", "tier: tier_1", ""],
        "renewable_final": ["", "", "unknown", ""],
    }
)


def kinds(*names, **kw):
    return U.classify(orgs(*names, **kw), FINAL, RD)


def test_each_step_and_its_label():
    r = kinds("Ministry of Finance", "Zorvex", "Gromp Solutions", "Quandrilla")
    assert list(r["kind"]) == [U.PUB, U.PUB, U.BUS, U.CIV]
    assert list(r["kind_method"]) == [U.M_RULE, U.M_QUOTE, U.M_PATTERN, U.M_SAME]
    assert r["quote"].tolist() == ["", QUOTE, "", ""]


def test_stays_unknown():
    # quote not in the record, held on purpose, two kinds elsewhere, short acronym
    assert set(kinds("Blimpo", "Held Thing Solutions", "Twokinds", "ABCD")["kind"]) == {""}


def test_same_ignores_a_bracketed_acronym():
    assert U.same("Example Trust (ET)") == U.same('"Example Trust"') != U.same("Example")


def test_links_are_never_set_from_a_name_or_another_delegation():
    o = orgs("Twokinds", "Petrol Solutions", "Smith Law Solutions")
    o["kind"] = U.BUS
    r = U.links(o, FINAL, RD)
    assert list(r["fossil"].str[:7]) == ["unknown", "unknown", "not ass"]
    assert "tier_1" in r["link_candidate_to_check"][0]


def test_one_row_per_organisation_and_department_rows_lose_the_other_search():
    d = pd.DataFrame({"review_json": [REVIEW] * 3})
    o = (
        orgs("Zorvex", "ZORVEX", "Nimble")
        .drop(columns="review_json")
        .assign(
            organisation_taken_from=["Home organization"] * 2 + ["Department"],
            **{
                c: "text"
                for c in (
                    "why_unknown",
                    "earlier_status",
                    "earlier_match",
                    "earlier_note",
                    "earlier_pages",
                )
            },
        )
    )
    o = S.with_kinds(
        o,
        d.assign(
            **{"Home organization": "", "kind_final": "", "fossil_final": "", "renewable_final": ""}
        ),
        RD,
    )
    t = S.organisations(o, RD).set_index("organisation")
    assert t["delegates"].to_dict() == {"Zorvex": 2, "Nimble": 1}
    assert t.loc["Nimble", "earlier_match"] == "" and t.loc["Zorvex", "kind"] == U.PUB


def test_a_ruling_beats_the_held_list():
    o = pd.DataFrame(
        [{"organisation_to_search": "Union of Towns", "delegation": "X", "review_json": ""}]
    )
    final = pd.DataFrame(columns=["Home organization", "kind_final"])
    rd = {
        "open": ["X|union of towns"],
        "ruled": {"X|union of towns": {"kind": U.PUB, "rule": "B18"}},
    }
    r = U.classify(o, final, rd).iloc[0]
    assert (r.kind, r.kind_method, r.kind_rule) == (U.PUB, U.M_RULING, "B18")
