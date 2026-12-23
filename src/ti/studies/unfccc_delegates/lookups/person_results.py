"""The saved results of the person search (a past route, closed 2026-12): read only.

The search itself is no longer run. Its accepted results are still in
`data/processed/person_search/results.csv`, and the delegate table and the search lists read them.
"""

from __future__ import annotations

import pandas as pd

from ti import layout

RESULTS = layout.DATA / "person_search" / "results.csv"


def _read() -> pd.DataFrame | None:
    return pd.read_csv(RESULTS, dtype=str).fillna("") if RESULTS.exists() else None


def results() -> dict:
    """(badge, sheet_row) -> accepted result with a kind."""
    r = _read()
    if r is None:
        return {}
    r = r[(r["check"] == "accepted") & (r["ps_kind"] != "")]
    return {
        (b, int(s)): d
        for b, s, d in zip(r["badge"], r["sheet_row"], r.to_dict("records"), strict=False)
    }


def searched() -> set:
    """(badge, sheet_row) of every row a person search answered without an accepted kind: no
    employer found, or rejected by a check. A row cut short by the search limit is not counted:
    it was not fully searched (Ramsey, 2026-12-01: searched rows count as "searched, still
    unknown", not "needs person search")."""
    r = _read()
    if r is None:
        return set()
    r = r[
        ~r["notes"].str.contains("search limit")
        & ~((r["check"] == "accepted") & (r["ps_kind"] != ""))
    ]
    return {(b, int(s)) for b, s in zip(r["badge"], r["sheet_row"], strict=False)}
