"""The reader's copy of a table: same rows, header frozen, filters on, no formula from a document."""

import pandas as pd
import pytest
from openpyxl import load_workbook

from ti.tools import readercopy


def test_the_copy_has_a_frozen_header_filters_and_the_same_cells(tmp_path):
    df = pd.DataFrame(
        {"id": [1, 2], "text": ["Parties shall report.", None], "share": [0.5, float("nan")]}
    )
    out = readercopy.write(df, tmp_path / "t.xlsx")
    assert out == {"rows": 2, "cells_cut": 0}
    ws = load_workbook(tmp_path / "t.xlsx").active
    assert ws.freeze_panes == "A2" and ws.auto_filter.ref == "A1:C3"
    assert [c.value for c in ws[1]] == ["id", "text", "share"]
    assert [c.value for c in ws[2]] == [1, "Parties shall report.", 0.5]
    assert [c.value for c in ws[3]] == [2, None, None]


def test_text_that_starts_like_a_formula_stays_text(tmp_path):
    planted = '=HYPERLINK("http://example.org","click")'
    readercopy.write(pd.DataFrame({"text": [planted, "+1", "@x"]}), tmp_path / "t.xlsx")
    ws = load_workbook(tmp_path / "t.xlsx").active
    assert [(c.value, c.data_type) for c in ws["A"][1:]] == [
        (planted, "s"),
        ("+1", "s"),
        ("@x", "s"),
    ]


def test_a_text_longer_than_a_cell_is_cut_and_counted(tmp_path):
    out = readercopy.write(pd.DataFrame({"text": ["a" * 40_000]}), tmp_path / "t.xlsx")
    assert out["cells_cut"] == 1
    value = load_workbook(tmp_path / "t.xlsx").active["A2"].value
    assert len(value) == readercopy.CELL_LIMIT and value.endswith(readercopy.CUT)


def test_a_frame_longer_than_a_sheet_is_refused(tmp_path, monkeypatch):
    monkeypatch.setattr(readercopy, "ROW_LIMIT", 3)
    with pytest.raises(readercopy.TooLong):
        readercopy.write(pd.DataFrame({"a": [1, 2, 3]}), tmp_path / "t.xlsx")
    assert not (tmp_path / "t.xlsx").exists()
