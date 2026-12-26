"""The cut of the review sheets to one group of delegations."""

import pandas as pd

from ti.studies.unfccc_delegates.validation import review_sheets as R


def test_the_group_cut_keeps_every_row_of_the_group_and_fills_in_nothing():
    sheet = pd.DataFrame(
        {
            "review_group": ["1 tier 1", "4 draft tier 3", "1 tier 1"],
            "state": ["Latvia", "Latvia", "Chile"],
            "org_id": ["a", "b", "c"],
        }
    )
    cut = R.for_group({"fossil": sheet, "unknown": sheet.iloc[:0]}, ["Latvia"])
    assert list(cut["fossil"]["org_id"]) == ["a", "b"]  # not chosen by label
    assert list(cut["fossil"].columns[:4]) == list(R.REVIEW_COLUMNS)
    assert (cut["fossil"][list(R.REVIEW_COLUMNS)] == "").all().all()
    assert list(cut["fossil"]["review_group"]) == ["1 tier 1", "4 draft tier 3"]  # labels untouched
    assert cut["unknown"].empty
    assert "review_notes" not in sheet.columns  # the full sheet is left as it was
