"""Wave 13: bodies named only in the Department column of delegates with no Home organization,
outside Türkiye (decision log 2026-11-30).

    PYTHONPATH=src uv run python -I -m analysis.dept_org_wave counts
    PYTHONPATH=src uv run python -I -m analysis.dept_org_wave inputs

Two queues from `person_search.queues`:

- "organisation search" (R-DEPT-ORG): the Department names a body whose kind no rule settles.
  Gathered as in wave 12: identity first, the full fossil search when it is a business;
- "fossil and sector search": a business named in the Department (a role rule gave the kind).
  Full fossil search. "Private sector" and other descriptions name no firm and stay out.

One case per (delegation, body). A body already in wave 12 for the same delegation is left out
and its result is taken from there. Order: delegates (largest first), then delegation and name,
fixed before any search (rule 9). Names of people are not in the inputs (rule 8).
"""

from __future__ import annotations

import json
import sys

import pandas as pd

from analysis import list_context as lc
from analysis import name_rules as N
from analysis import non_eu_waves as NE
from analysis.wave_inputs import BASE

WAVE = 13
ORG, BIZ = "organisation search", "fossil and sector search"


def _wave12_keys() -> set[tuple[str, str]]:
    keys = set()
    for r in json.loads((BASE / "wave12" / "inputs.json").read_text()):
        for n in (r["name"], *r.get("other_spellings", [])):
            for d in r["nominated_by"]:
                keys.add((d, N.norm(n)))
    return keys


def queue() -> tuple[pd.DataFrame, pd.DataFrame]:
    """(rows to search, rows already in wave 12): one row per delegate, with `body`."""
    from analysis import final_dataset as F
    from analysis import person_search as PS
    full, *_ = F.build()
    rows = F.sheet_rows()
    d = PS.queues(full)
    d = d[~d["turkiye"] & d["queue"].isin([ORG, BIZ])].copy()
    d["body"] = rows.loc[d.index, "Department"].astype(str).str.strip()
    # a sector description ("Private sector") names no firm
    d = d[~d["role_rule"].fillna("").str.startswith("R-DEPT-DESC")]
    for c in lc.COLUMNS + ("sheet",):
        d[c] = rows.loc[d.index, c]
    d["key"] = d["body"].map(N.norm)
    seen = _wave12_keys()
    in12 = [(a, b) in seen for a, b in zip(d["delegation"], d["key"])]
    return d[[not x for x in in12]], d[in12]


def inputs(d: pd.DataFrame) -> list[dict]:
    groups = []
    for (deleg, key), part in d.groupby(["delegation", "key"]):
        groups.append((len(part), deleg, key, part))
    groups.sort(key=lambda g: (-g[0], g[1], g[2]))
    out = []
    for i, (n, deleg, _, part) in enumerate(groups, start=1):
        names = part["body"].value_counts()
        name = names.index[0]
        kind = "business_and_commercial" if (part["queue"] == BIZ).any() else ""
        recs = [{c: ("" if pd.isna(r[c]) else str(r[c])) for c in ("sheet", *lc.COLUMNS)}
                for _, r in part.iterrows()]
        out.append({
            "case": f"W{WAVE}-{i:04d}", "org_id": "", "batch": 1,
            "name": name, "other_spellings": sorted(set(names.index) - {name}),
            "nominated_by": [deleg], "wave_delegations": [deleg], "country_context": deleg,
            "delegates": n, "party": n, "overflow": 0, "known_kind": kind,
            "next_step": part["queue"].iloc[0],
            "gather": "full" if kind else "identity first",
            "list_context": lc.counts(recs),
        })
    return out


def main() -> None:
    todo, in12 = queue()
    rows = inputs(todo)
    print(f"{len(todo)} delegates, {len(rows)} cases; {len(in12)} delegates already in wave 12 "
          f"({in12.groupby(['delegation', 'key']).ngroups} bodies)")
    print(todo.groupby("queue").size().to_dict())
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
