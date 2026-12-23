"""Spellings on the final list that the study team decided are one organisation. PROVISIONAL.

Rule: docs/delegates/decisions.md, 2026-12-09, "Three look-ups of one oil company approved, and its three
spellings merged" (Ramsey's instruction, not the lead researcher's approval). Each entry gives the id that is
kept, the other ids that take it, the look-up keys of rows with no id that take it, and the name shown for the
organisation. Ids and keys only besides that name. Labels and evidence columns are not touched.

Applied by ti.studies.unfccc_delegates.lookups.open_call, after final_enrich.py (which rewrites the table) and before delegates_share.py.
Applying it twice changes nothing.
"""

from __future__ import annotations

import pandas as pd

MERGES = {
    "org_1a45f50932d5": {
        "ids": ("org_590df26b10f7",),
        "keys": ("0178ba662e9a",),
        "name": "Emirates National Oil Company (ENOC)",
    },
}


def apply(d: pd.DataFrame, merges: dict = MERGES) -> pd.DataFrame:
    """d needs org_id, key and matched_entity. Rows of a merged spelling take the kept id and the one name."""
    d = d.copy()
    for keep, m in merges.items():
        rows = d.org_id.isin([keep, *m["ids"]]) | ((d.org_id == "") & d.key.isin(m["keys"]))
        d.loc[rows, "org_id"] = keep
        d.loc[rows, "matched_entity"] = m["name"]
    return d
