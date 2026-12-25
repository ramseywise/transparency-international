import pandas as pd
from evals.run import EVALS, report

from evals import library, lookup, rules


def rec(key, organisation, kind="unknown", fossil="unknown", check=""):
    return {
        "key": key,
        "organisation": organisation,
        "kind": kind,
        "fossil": fossil,
        "check": check,
    }


ADMITTED = pd.DataFrame(
    {
        "official_name": ["Green Trust (GT)", "Steel Makers Association", "Forest Peoples Union"],
        "constituency": ["Environmental", "Business and Industry", "Indigenous peoples"],
    }
)


def test_evidence_counts_every_record_once_and_names_the_empty_check():
    e = lookup.evidence(
        [rec("a", "A", check="quote on page"), rec("b", "B"), rec("c", "C", check="quote on page")]
    )
    assert e == {"records": 3, "quote on page": 2, "no quote given": 1}


def test_register_match_ignores_the_bracket_and_leaves_business_bodies_out():
    names = lookup.admitted_names(ADMITTED)
    r = lookup.kind_against_register(
        [
            rec("a", "Green Trust", kind=lookup.CIVIL),
            rec("b", "Forest Peoples Union", kind="public_sector"),
            rec("c", "Steel Makers Association", kind=lookup.BUSINESS),
            rec("d", "Somebody Else", kind=lookup.CIVIL),
        ],
        names,
    )
    assert r == {"matched": 2, "civil_society": 1, "unknown": 0, "another_kind": 1}


def test_listed_fossil_company_counts_by_result():
    companies = {lookup.normalise_org_name("Acme Oil")}
    r = lookup.fossil_against_list(
        [rec("a", "ACME OIL", fossil="tier_1"), rec("b", "Acme Oil"), rec("c", "Other")], companies
    )
    assert r == {"matched": 2, "fossil_tier": 1, "unknown": 1, "none_found": 0}


def test_expert_answers_score_each_field_and_skip_blank_answers():
    records = [
        rec("a", "A", kind=lookup.CIVIL, fossil="tier_1"),
        rec("b", "B", kind=lookup.BUSINESS),
    ]
    expert = pd.DataFrame(
        {
            "key": ["a", "b", "zz"],
            "kind": [lookup.CIVIL, lookup.CIVIL, lookup.CIVIL],
            "fossil": ["tier_1", None, "tier_1"],
        }
    )
    r = lookup.against_expert(records, expert)
    assert (r["kind"]["checked"], r["kind"]["agree"]) == (2, 1)
    assert (r["fossil"]["checked"], r["fossil"]["agree"]) == (1, 1)
    assert 0 <= r["kind"]["low"] < 0.5 < r["kind"]["high"] <= 1


def test_rules_score_counts_coverage_and_agreement_apart():
    r = rules.score(ADMITTED)
    assert r["names"] == 3 and r["given_a_kind"] <= 3
    assert r["of_those_civil_society"] <= r["civil_constituency_given_a_kind"] <= 2


def test_library_score_is_per_library():
    s = library.score(
        [({"q": "x"}, 1), ({"q": "y"}, 4), ({"q": "z"}, None), ({"q": "w", "library": "eia"}, 7)]
    )
    assert s == {
        "eia": {"questions": 1, "first": 0, "first_five": 0},
        "unfccc": {"questions": 3, "first": 1, "first_five": 2},
    }


def test_report_names_each_eval_and_no_extra():
    text = report({"library": {"unfccc": {"questions": 1}}}, "2026-12-23")
    assert (
        "## library" in text
        and "## lookup" not in text
        and set(EVALS) == {"lookup", "rules", "library"}
    )


def test_wilson_interval_is_the_95_percent_score_interval():
    lo, hi = library.wilson(16, 23)
    assert (round(lo, 3), round(hi, 3)) == (0.491, 0.844)
    assert library.wilson(0, 0) == (0.0, 1.0)
    lo, hi = library.wilson(5, 5)
    assert hi == 1.0 and 0.5 < lo < 0.6


def test_library_summary_has_intervals_and_slices_with_n():
    q = [
        ({"q": "a", "source": "s1", "lang": "en"}, 1),
        ({"q": "b", "source": "s2", "lang": "de"}, 6),
    ]
    s = library.slices(q, {"s1": "pdf", "s2": "web page"})
    assert (
        s["source_kind"]["pdf"]["n"] == 1 and s["question_language"]["de"]["first_five"]["k"] == 0
    )
    assert "source_language" not in s  # nothing records it


def test_lookup_eval_says_so_when_the_records_are_not_here(tmp_path, monkeypatch):
    monkeypatch.setattr(lookup, "RECORDS", tmp_path / "no-such-folder")
    assert "skipped" in lookup.run()


def test_trials_give_the_spread_between_runs_of_the_same_cases():
    def run(kind_b, model):
        return [
            {
                **rec("a", "A", kind=lookup.CIVIL, fossil="tier_1", check="quote on page"),
                "model": model,
            },
            {**rec("b", "B", kind=kind_b), "model": model},
        ]

    runs = {
        "t1": run(lookup.CIVIL, "m-1"),
        "t2": run(lookup.BUSINESS, "m-1"),
        "t3": run(lookup.CIVIL, "m-2"),
    }
    runs["t3"].append(rec("only-here", "C"))  # not in every trial: left out
    expert = pd.DataFrame(
        {"key": ["a", "b"], "kind": [lookup.CIVIL] * 2, "fossil": ["tier_1", None]}
    )
    r = lookup.trials(runs, expert)
    assert (r["trials"], r["cases_in_every_trial"]) == (3, 2)
    assert r["same_answer"] == {"kind": 1, "fossil": 2, "both": 1, "quote_check": 2}
    assert r["models"]["t3"] == ["m-2", "none"] and r["models"]["t1"] == ["m-1"]
    k = r["accuracy"]["kind"]
    assert k["per_trial"] == {"t1": "2/2", "t2": "1/2", "t3": "2/2"}
    assert (k["lowest"], k["highest"], k["mean"]) == (0.5, 1.0, 0.8333) and k["sd"] > 0
    assert "accuracy" not in lookup.trials(runs)  # without an expert only stability is given


def test_one_trial_has_no_spread_and_says_so(tmp_path):
    assert "skipped" in lookup.trials({"t1": [rec("a", "A")]})
    assert "skipped" in lookup.trials({"t1": [rec("a", "A")], "t2": [rec("b", "B")]})
    assert lookup.load_trials(tmp_path / "none") == {}
    for name, sub in (("t1", ""), ("t2", "records")):
        d = tmp_path / name / sub
        d.mkdir(parents=True)
        (d / "a.json").write_text('{"key": "a", "organisation": "A"}')
    assert sorted(lookup.load_trials(tmp_path)) == ["t1", "t2"]


def test_expert_score_is_given_in_slices_with_small_groups_together():
    records = [
        {**rec(f"k{i}", "O", kind=lookup.CIVIL), "delegation": "X" if i < 5 else "Y", "model": "m"}
        for i in range(6)
    ]
    expert = pd.DataFrame(
        {
            "key": [f"k{i}" for i in range(6)] + ["absent"],
            "kind": [lookup.CIVIL] * 5 + [lookup.BUSINESS] * 2,
            "fossil": [None] * 7,
        }
    )
    s = lookup.expert_slices(records, expert)
    assert set(s) == {"by_kind", "by_delegation", "by_model"}
    assert (
        s["by_delegation"]["X"]["kind"]["checked"] == 5
        and s["by_delegation"]["other"]["kind"]["agree"] == 0
    )
    assert (
        s["by_kind"][lookup.CIVIL]["kind"]["agree"] == 5
        and s["by_model"]["m"]["kind"]["checked"] == 6
    )
