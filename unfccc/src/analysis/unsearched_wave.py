"""Wave 12: organisations never searched that have 2 or more delegates (decision log 2026-11-30).

    PYTHONPATH=src uv run python -I -m analysis.unsearched_wave counts
    PYTHONPATH=src uv run python -I -m analysis.unsearched_wave inputs

Waves 6-11 were built from the Parties sheet alone, so an organisation whose delegates are
mostly on the Party overflow sheet ranked as 1 delegate (or was not listed at all) and was never
searched. This wave is built from the final dataset (`outputs/final/organisations_PROVISIONAL.csv`),
which counts both sheets. It takes every row with no search record (`case` blank) and 2 or more
delegates that is:

- in the KIND queue ("organisation search: kind"): gathered with the identity search only
  (1 credit); a body found to be a business is gathered again in full;
- in the SECTOR queue with kind business_and_commercial: gathered in full (6 credits).

Typed non-business bodies queued only for an energy or commercial word stay out, as in waves 6-11
(Ramsey, 2026-11-29); their fossil column stays "not searched", which is not a finding.
Order: delegates (largest first), then delegation and name, fixed before any search (rule 9).
"""

from __future__ import annotations

import json
import math
import sys

import pandas as pd

from analysis import list_context as lc
from analysis import name_rules as N
from analysis import non_eu_waves as NE
from analysis.wave_inputs import BASE, STUDY

WAVE = 12
SHEETS = ("Parties", "Party overflow")
FINAL = STUDY / "outputs" / "final" / "organisations_PROVISIONAL.csv"
BUSINESS = NE.BUSINESS


def queue(final: pd.DataFrame) -> pd.DataFrame:
    f = final.copy()
    for c in ("delegates", "party", "overflow"):
        f[c] = f[c].astype(int)
    take = f["case"].eq("") & (f["delegates"] >= 2) & (
        f["next_step"].eq(NE.KIND) | (f["next_step"].eq(NE.SECTOR) & f["org_kind"].eq(BUSINESS)))
    return f[take].sort_values(["delegates", "delegation", "organisation"],
                               ascending=[False, True, True], kind="stable")


def _text(v) -> str:
    return v if isinstance(v, str) else ""


def inputs(final: pd.DataFrame, raw: pd.DataFrame, q: pd.DataFrame | None = None,
           wave: int = WAVE) -> list[dict]:
    """inputs.json rows in the shape of `non_eu_waves.inputs`, with both sheets' rows.

    `q` and `wave` let a later wave (business_gap_wave) reuse this with its own queue."""
    rows = raw[raw["sheet"].isin(SHEETS)]
    key = rows["Home organization"].map(N.norm)
    by = {}
    for k, part in rows.groupby([rows["Nominated by"], key]):
        by[k] = part
    out = []
    for i, o in enumerate((queue(final) if q is None else q).to_dict("records"), start=1):
        d = o["delegation"]
        part = by.get((d, N.norm(o["organisation"])), rows.iloc[0:0])
        recs = [{c: _text(r.get(c)) for c in ("sheet", *lc.COLUMNS)} for r in part.to_dict("records")]
        out.append({
            "case": f"W{wave}-{i:04d}",
            "org_id": "",
            "batch": math.ceil(i / NE.BATCH),
            "name": o["organisation"],
            "other_spellings": sorted(set(part["Home organization"]) - {o["organisation"]}),
            "nominated_by": [d],
            "wave_delegations": [d],
            "country_context": d,
            "delegates": o["delegates"], "party": o["party"], "overflow": o["overflow"],
            "known_kind": o["org_kind"],
            "next_step": o["next_step"],
            "gather": "full" if o["org_kind"] == BUSINESS else "identity only",
            "list_context": lc.counts(recs),
        })
    return out


def main() -> None:
    final = pd.read_csv(FINAL, dtype=str, keep_default_na=False)
    q = queue(final)
    if sys.argv[1] == "counts":
        g = q.groupby(q["org_kind"].eq(BUSINESS).map({True: "business, full", False: "kind, identity only"}))
        print(g["delegates"].agg(["size", "sum"]).rename(columns={"size": "orgs", "sum": "delegates"}))
        return
    raw = NE.parties_raw()
    rows = inputs(final, raw)
    folder = BASE / f"wave{WAVE}"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "inputs.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1))
    NE.case_files(rows, folder / "inputs")
    print(folder, len(rows), "cases")


if __name__ == "__main__":
    main()
