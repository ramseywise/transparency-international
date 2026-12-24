"""The call on the open business lines that waited for a person. PROVISIONAL.

Rule: docs/decisions.md, 2026-12-09, "Call on the open business lines that waited for a person" (Ramsey's
instruction, not the lead researcher's approval). No new reading: ti.studies.unfccc_delegates.lookups.open_lookups.reread, the rule of
2026-12-08, is applied to the organisations whose deciding look-up is a second look-up or a first look-up of
2026-12-09 (routes "result to approve" of ti.studies.unfccc_delegates.lookups.open_business_remaining):

  none found, quote on the page   "proposed neither: look-up found no fossil activity"
  a tier, quote on the page       "open: look-up points to a fossil link, to confirm" (not counted, not named)
  anything else                   unchanged

Two later steps of 2026-12-09 ("Three look-ups of one oil company approved, and its three spellings merged"):
keys in open_lookups.APPROVED take their tier here too, since a row can become a candidate in this step; and
ti.studies.unfccc_delegates.prepare.org_merges gives the spellings decided to be one organisation one id.

"Looked up twice, still open" and "look-up owed" get no further look-up and are not touched. The strict label
(energy_category) is never changed; only energy_category_proposed and the new_lookup_* columns of the open rows.

Run from the study folder, after final_enrich.py and before delegates_share.py:
    uv run python -I -m ti.studies.unfccc_delegates.lookups.open_call
Prints counts only.
"""

from __future__ import annotations

import pandas as pd

from ti.studies.unfccc_delegates.lookups import one_pass as P
from ti.studies.unfccc_delegates.lookups import open_business_remaining as R
from ti.studies.unfccc_delegates.lookups import open_lookups as L
from ti.studies.unfccc_delegates.prepare import org_merges as M

SETTLED = (R.TWICE_SETTLED, R.FIRST_SETTLED)


def records() -> tuple[dict, dict]:
    """(first, second) look-up records by key, read as ti.studies.unfccc_delegates.lookups.open_business_remaining
    reads them, less what a person has still to review (held_for_review.json)."""
    held = P.holds(P.RECORDS)  # one hold file for every record folder of the study
    second = {}
    for folder in R.SECOND:
        second.update(R.load(P.DIR / folder))
    first = R.load(P.RECORDS)
    for k, r in R.load(P.DIR / R.OWED).items():
        if k in first:
            second[k] = r
        else:
            first[k] = {**r, "owed": True}
    return P.held_for_review(first, held), P.held_for_review(second, held)


def apply(d: pd.DataFrame, first: dict, second: dict, held: set[str]) -> pd.DataFrame:
    """d needs a key column. Open business rows of an organisation with a result to approve are re-read."""
    d = d.copy()
    op = (d.kind == L.BIZ) & d.energy_category_proposed.str.startswith("open")
    unit = d.org_id.where(d.org_id != "", "no id: " + d.key)
    for _, g in d[op].groupby(unit[op]):
        keys = list(dict.fromkeys(g.key))
        f = next((first[k] for k in keys if k in first), None)
        s = next((second[k] for k in keys if k in second), None)
        route, _ = R.route(f, s, any(k in held for k in keys))
        if route not in SETTLED:
            continue
        r = s if route == R.TWICE_SETTLED else f
        d.loc[g.index, "new_lookup_fossil"] = r.get("fossil", "")
        d.loc[g.index, "new_lookup_renewable"] = r.get("renewable", "")
        d.loc[g.index, "new_lookup_check"] = r.get("check", "")
        d.loc[g.index, "energy_category_proposed"] = [
            L.reread(*t)
            for t in zip(
                g.energy_category_proposed,
                g.business_sector,
                g.fossil_result,
                d.new_lookup_fossil[g.index],
                d.new_lookup_check[g.index],
                strict=False,
            )
        ]
    b = d.kind == L.BIZ
    d.loc[b, "energy_category_proposed"] = [
        L.approved(*t)
        for t in zip(
            d.energy_category_proposed[b],
            d.key[b],
            d.new_lookup_fossil[b],
            d.new_lookup_check[b],
            strict=False,
        )
    ]
    return d


def main() -> None:
    d = L.load()
    before = d.energy_category_proposed.copy()
    d = M.apply(apply(d, *records(), P.held_keys()))
    moved = d[before != d.energy_category_proposed]
    print(
        len(moved),
        "delegates re-read,",
        moved.org_id.where(moved.org_id != "", moved.key).nunique(),
        "organisations",
    )
    print(pd.crosstab(before[moved.index], moved.energy_category_proposed).to_string())
    d.drop(columns="key").to_csv(L.DELEGATES, index=False, encoding="utf-8-sig")


if __name__ == "__main__":
    main()
