"""The review round's figures and the adjudication record, on invented sheets (issue 6)."""

import pandas as pd
import pytest

from ti.studies.unfccc_delegates.validation import review_round as rr


def sheet() -> pd.DataFrame:
    rows = [
        # case, level, kind, classified, expert, source
        (1, "high", "company", "business", "business", "https://a.example"),
        (2, "high", "company", "business", "business", "https://b.example"),
        (3, "high", "ngo", "civil society", "business", ""),
        (4, "high", "ngo", "civil society", "", "https://c.example"),  # not answered
        (5, "some", "company", "business", "unknown", ""),
        (6, "some", "company", "business", "civil society", "https://d.example"),
        (7, "some", "ngo", "unknown", "unknown", ""),
    ]
    df = pd.DataFrame(rows, columns=["case", "level", "kind", "label", "label_expert", "source"])
    df["stratum"] = df["level"]
    return df


POPULATION = {"high": 40, "some": 30}


def test_each_level_reports_checked_overturned_and_should_be_unknown():
    out = rr.by_level(sheet(), "level", "label", "label_expert", population=POPULATION)
    got = out.set_index("level")
    assert got.loc[
        "high", ["n_checked", "overturned", "should_be_unknown", "not_answered"]
    ].tolist() == [
        3,
        1,
        0,
        1,
    ]
    assert got.loc["some", ["n_checked", "overturned", "should_be_unknown"]].tolist() == [3, 2, 1]
    assert got.loc["ALL", ["n_checked", "overturned", "should_be_unknown"]].tolist() == [6, 3, 1]
    assert got.loc["high", "accuracy"] == pytest.approx(2 / 3)
    for level in ("high", "some", "ALL"):  # an interval for every level, not only the pooled figure
        assert got.loc[level, "ci_low"] < got.loc[level, "accuracy"] < got.loc[level, "ci_high"]


def test_an_unanswered_row_is_not_a_judgement():
    blank = sheet().assign(label_expert="")
    with pytest.raises(ValueError, match="nothing to measure"):
        rr.by_level(blank, "level", "label", "label_expert", population=POPULATION)


def test_error_patterns_are_counts_by_kind():
    out = rr.error_patterns(sheet(), "kind", "label", "label_expert").set_index("kind")
    assert out.loc["company"].tolist() == [4, 2]
    assert out.loc["ngo"].tolist() == [2, 1]
    assert "rate" not in out.columns


def test_disagreement_needs_two_reviewers_on_the_same_cases():
    one = sheet().assign(reviewer="R1")
    assert "skipped" in rr.disagreement(one, "reviewer", "case", "label_expert")
    two = one.copy().assign(reviewer="R2")
    two.loc[two["case"] == 1, "label_expert"] = "civil society"
    both = pd.concat([one, two])
    got = rr.disagreement(both, "reviewer", "case", "label_expert")
    assert got["n"] == 6 and got["disagreed"] == 1
    assert got["observed"] == pytest.approx(5 / 6)


def test_the_summary_keeps_the_five_figures_apart():
    s = rr.summary(
        sheet(), "level", "label", "label_expert", population=POPULATION, source_col="source"
    )
    assert set(s) == {
        "classification_error",
        "unknown_organisations",
        "sampling_uncertainty",
        "source_coverage",
        "reviewer_disagreement",
    }
    assert s["classification_error"]["overturned"] == 3
    assert s["unknown_organisations"] == {"classified_unknown": 1, "should_be_unknown": 1}
    assert s["source_coverage"] == {"n_checked": 6, "with_a_source": 3}
    assert s["reviewer_disagreement"] == {"skipped": "one reviewer"}
    assert "accuracy" not in s  # no single folded figure at the top


def line(**more) -> dict:
    base = {
        "org_id": "org-1",
        "field": "entity_type",
        "original_label": "business",
        "reviewer_decision": "civil society",
        "reason": "registered as a foundation",
        "evidence": "https://a.example/about",
        "codebook_version": "0.26",
        "reviewer": "R1",
        "date": "2026-12-26",
        "kind": "review override",
    }
    return {**base, **more}


def test_an_adjudication_is_added_and_never_replaces_an_earlier_one(tmp_path):
    path = tmp_path / "adjudications.jsonl"
    rr.adjudicate(path, line())
    first = path.read_text(encoding="utf-8")
    rr.adjudicate(path, line(reviewer_decision="unknown", kind="new evidence", reviewer="R2"))
    assert path.read_text(encoding="utf-8").startswith(first)
    got = rr.adjudications(path)
    assert got["original_label"].tolist() == ["business", "business"]
    assert got["reviewer_decision"].tolist() == ["civil society", "unknown"]


@pytest.mark.parametrize(
    "change, says",
    [
        ({"reason": ""}, "no reason"),
        ({"evidence": " "}, "no evidence"),
        ({"codebook_version": ""}, "no codebook_version"),
        ({"original_label": ""}, "no original_label"),
        ({"kind": "correction"}, "kind must be"),
        ({"reviewer": "Jane Doe"}, "not a name"),
        ({"date": "26/12/2026"}, "date"),
    ],
)
def test_an_incomplete_adjudication_is_not_written(tmp_path, change, says):
    path = tmp_path / "adjudications.jsonl"
    with pytest.raises(rr.NotRecorded, match=says):
        rr.adjudicate(path, line(**change))
    assert not path.exists()


def test_the_module_writes_to_no_classification():
    """The original label is never overwritten: the only file this module opens for writing is the
    adjudication file it is handed."""
    import inspect

    source = inspect.getsource(rr)
    assert source.count(".open(") == 1 and "to_csv" not in source and "write_text" not in source
