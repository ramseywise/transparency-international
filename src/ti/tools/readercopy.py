"""A reader's copy of a table: the same frame as an .xlsx, header frozen and filters on.

The table of record stays the file code reads (.csv or .parquet). The spreadsheet is written from
the same frame in the same step, for people who open tables in Excel. It is a copy for reading:
nothing reads it back, no checksum is taken of it (a workbook carries the time it was made, so two
runs differ in bytes), and it is never the source of a reported number.

Two things differ from the frame, both forced by the format:

- text from documents and web pages is written as text, never as a formula, whatever it starts with;
- a cell holds at most 32,767 characters; a longer text is cut and ends with ``CUT``. The count of
  cut cells is returned so the step can report it.
"""

from __future__ import annotations

import math
from pathlib import Path

import pandas as pd

CELL_LIMIT = 32_767
ROW_LIMIT = 1_048_576
CUT = " [cut: the full text is in the table of record]"


class TooLong(ValueError):
    """The frame has more rows than a worksheet holds. Nothing is written."""


def _value(v):
    if v is None or v is pd.NA or v is pd.NaT:
        return None, False
    if isinstance(v, float) and math.isnan(v):
        return None, False
    if hasattr(v, "item") and not isinstance(v, str):
        v = v.item()  # numpy scalar to plain Python
    if isinstance(v, bool | int | float):
        return v, False
    text = "".join(c for c in str(v) if c in "\t\n" or ord(c) >= 32)
    if len(text) > CELL_LIMIT:
        return text[: CELL_LIMIT - len(CUT)] + CUT, True
    return text, False


def write(df: pd.DataFrame, path: Path, sheet: str = "table") -> dict:
    """Write ``df`` to ``path`` (.xlsx). Returns {'rows', 'cells_cut'}."""
    from openpyxl import Workbook
    from openpyxl.styles import Font
    from openpyxl.utils import get_column_letter

    if len(df) + 1 > ROW_LIMIT:
        raise TooLong(f"{len(df)} rows do not fit one worksheet ({ROW_LIMIT - 1} at most)")
    wb = Workbook()
    ws = wb.active
    ws.title = sheet[:31]
    cut = 0
    for c, name in enumerate(df.columns, start=1):
        cell = ws.cell(row=1, column=c, value=str(name))
        cell.data_type = "s"
        cell.font = Font(bold=True)
    for r, row in enumerate(df.itertuples(index=False, name=None), start=2):
        for c, v in enumerate(row, start=1):
            value, was_cut = _value(v)
            cut += was_cut
            if value is None:
                continue
            cell = ws.cell(row=r, column=c, value=value)
            if isinstance(value, str):
                cell.data_type = "s"  # '=...' from a document stays text
    ws.freeze_panes = "A2"
    if len(df.columns):
        ws.auto_filter.ref = f"A1:{get_column_letter(len(df.columns))}{len(df) + 1}"
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)
    return {"rows": len(df), "cells_cut": cut}
