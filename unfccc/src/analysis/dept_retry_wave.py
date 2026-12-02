"""Wave 17: Department-column retry for Saudi Arabia and the Democratic Republic of the Congo
(decision log 2026-12-01, Ramsey: "go ahead with both").

    PYTHONPATH=src uv run python -I -m analysis.dept_retry_wave counts
    PYTHONPATH=src uv run python -I -m analysis.dept_retry_wave inputs

Both delegations' "Home organization" column mostly holds a place (Riyadh, Kinshasa, Kinshasa/
Gombe, ...), not an organisation name. Waves 6, 8, 10 and 12 searched that text as if it were the
organisation and came back unknown (`identified_by` == "3 searched, still unknown"): the
delegate already has a case, its kind is unknown. Unlike wave 13 (`dept_org_wave`), these rows
are not "no organisation given" - Home organization is non-blank, so they never reached that
wave's queue. The Department column holds the real body (a ministry, a bank, a company) and has
not been searched.

One case per (delegation, body), grouped on the Department text alone. A body already in wave 12
or wave 13 for the same delegation is left out; its result is taken from there. Order fixed
before any search (rule 9): delegates (largest first), then delegation and name. Names of people
are not in the inputs (rule 8).
"""

from __future__ import annotations

import json
import sys

import pandas as pd

from analysis import list_context as lc
from analysis import name_rules as N
from analysis import non_eu_waves as NE
from analysis.wave_inputs import BASE

WAVE = 17
DELEGATIONS = ["Saudi Arabia", "Democratic Republic of the Congo"]


def _earlier_keys() -> set[tuple[str, str]]:
    keys = set()
    for wave in (12, 13):
        for r in json.loads((BASE / f"wave{wave}" / "inputs.json").read_text()):
            for n in (r["name"], *r.get("other_spellings", [])):
                for d in r["nominated_by"]:
                    keys.add((d, N.norm(n)))
    return keys


def queue() -> pd.DataFrame:
    """One row per delegate, with `body` taken from the Department column."""
    from analysis import final_dataset as F
    full, *_ = F.build()
    rows = F.sheet_rows()
    full = full.merge(rows[["badge", "sheet_row", "Department"]], on=["badge", "sheet_row"],
                       how="left")
    bucket = F.identified_by(full) == "3 searched, still unknown"
    d = full[bucket & full["counted_once"] & full["delegation"].isin(DELEGATIONS)].copy()
    d["body"] = d["Department"].fillna("").astype(str).str.strip()
    d = d[~d["body"].isin(["", "-", "NA", "N/A"])]
    for c in lc.COLUMNS + ("sheet",):
        d[c] = rows.loc[d.index, c]
    d["key"] = d["body"].map(N.norm)
    seen = _earlier_keys()
    d = d[[(a, b) not in seen for a, b in zip(d["delegation"], d["key"])]]
    return d


def inputs(d: pd.DataFrame) -> list[dict]:
    groups = []
    for (deleg, key), part in d.groupby(["delegation", "key"]):
        groups.append((len(part), deleg, key, part))
    groups.sort(key=lambda g: (-g[0], g[1], g[2]))
    out = []
    for i, (n, deleg, _, part) in enumerate(groups, start=1):
        names = part["body"].value_counts()
        name = names.index[0]
        recs = [{c: ("" if pd.isna(r[c]) else str(r[c])) for c in ("sheet", *lc.COLUMNS)}
                for _, r in part.iterrows()]
        out.append({
            "case": f"W{WAVE}-{i:04d}", "org_id": "", "batch": 1,
            "name": name, "other_spellings": sorted(set(names.index) - {name}),
            "nominated_by": [deleg], "wave_delegations": [deleg], "country_context": deleg,
            "delegates": n, "party": n, "overflow": 0, "known_kind": "",
            "next_step": "organisation search",
            "gather": "identity first",
            "list_context": lc.counts(recs),
        })
    return out


def main() -> None:
    d = queue()
    rows = inputs(d)
    print(f"{len(d)} delegates, {len(rows)} cases")
    print(d.groupby("delegation").size().to_dict())
    if sys.argv[1] == "inputs":
        folder = BASE / f"wave{WAVE}"
        if folder.exists():
            raise SystemExit(f"{folder} exists: not overwritten")
        folder.mkdir(parents=True)
        (folder / "inputs.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1))
        NE.case_files(rows, folder / "inputs")
        print(folder, len(rows), "cases")


if __name__ == "__main__":
    main()
