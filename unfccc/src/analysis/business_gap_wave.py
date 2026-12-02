"""Wave 14: businesses never searched, any number of delegates (decision log 2026-12-01).

    PYTHONPATH=src uv run python -I -m analysis.business_gap_wave counts
    PYTHONPATH=src uv run python -I -m analysis.business_gap_wave inputs

Wave 12 took never-searched organisations with 2 or more delegates. This wave takes the rest of
the businesses: rows of the final dataset with no search record (`case` blank), kind
business_and_commercial by a name rule, and next step "organisation search: sector and fossil".
Rows already queued in wave 12 or wave 13 (same delegation and spelling) are left out, so no
organisation is searched twice. Descriptions with no firm named ("private sector") are not here:
their next step is a person search. Gathered in full (6 credits each).
Order: delegates (largest first), then delegation and name, fixed before any search (rule 9).
"""

from __future__ import annotations

import json
import sys

import pandas as pd

from analysis import name_rules as N
from analysis import non_eu_waves as NE
from analysis import unsearched_wave as U
from analysis.wave_inputs import BASE

WAVE = 14
EARLIER = (12, 13)


def queued_keys(waves=EARLIER, base=BASE) -> set[tuple[str, str]]:
    """(delegation, normalised spelling) for every case already in the given waves."""
    keys = set()
    for w in waves:
        path = base / f"wave{w}" / "inputs.json"
        if not path.exists():
            continue
        for r in json.loads(path.read_text()):
            for n in (r["name"], *r.get("other_spellings", [])):
                for d in r["nominated_by"]:
                    keys.add((d, N.norm(n)))
    return keys


def queue(final: pd.DataFrame, keys: set[tuple[str, str]]) -> pd.DataFrame:
    f = final.copy()
    for c in ("delegates", "party", "overflow"):
        f[c] = f[c].astype(int)
    take = f["case"].eq("") & f["next_step"].eq(NE.SECTOR) & f["org_kind"].eq(U.BUSINESS)
    seen = [(d, N.norm(o)) in keys for d, o in zip(f["delegation"], f["organisation"])]
    take &= ~pd.Series(seen, index=f.index, dtype=bool)
    return f[take].sort_values(["delegates", "delegation", "organisation"],
                               ascending=[False, True, True], kind="stable")


def main() -> None:
    final = pd.read_csv(U.FINAL, dtype=str, keep_default_na=False)
    q = queue(final, queued_keys())
    if sys.argv[1] == "counts":
        print(len(q), "organisations,", q["delegates"].sum(), "delegates")
        print(q["org_kind_rule"].value_counts().to_string())
        return
    rows = U.inputs(final, NE.parties_raw(), q=q, wave=WAVE)
    folder = BASE / f"wave{WAVE}"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "inputs.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1))
    NE.case_files(rows, folder / "inputs")
    print(folder, len(rows), "cases")


if __name__ == "__main__":
    main()
