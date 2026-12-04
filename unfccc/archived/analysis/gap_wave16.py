"""Wave 16: everything else never searched, with no case anywhere (decision log 2026-12-01).

    PYTHONPATH=src uv run python -I -m analysis.gap_wave16 counts
    PYTHONPATH=src uv run python -I -m analysis.gap_wave16 inputs

Waves 6-15 took the organisations with 2+ delegates (wave 12), bodies named only in Department
(wave 13), businesses with a name (wave 14, wave 15). This wave takes what is left of the final
dataset's organisation table: `case` blank, `next_step` still "organisation search: ..." (kind,
sector and fossil, or fossil), and no case in any earlier wave on the loose key the final
dataset joins on (`analysis.final_dataset.loose`, not the tighter `name_rules.norm` that waves
12-14 used, because this wave has to check against all 15 earlier waves at once and a missed
loose match would search the same body twice). Any kind, any delegate count - this is the rest
of the organisation-search backlog, not a typed subset. Rows with no organisation name, already
excluded from search by a role or kind rule, already evidenced and waiting on classification, or
sent to a person search instead are left out (their `next_step` is not "organisation search").
Order fixed before any search (rule 9): delegates (largest first), then delegation and name.
"""

from __future__ import annotations

import json
import sys

import pandas as pd

from analysis import gap_wave15 as G15
from analysis import non_eu_waves as NE
from analysis import unsearched_wave as U
from analysis.final_dataset import loose
from analysis.wave_inputs import BASE

WAVE = 16


def queue(final: pd.DataFrame, keys: set[tuple[str, str]]) -> pd.DataFrame:
    f = final.copy()
    for c in ("delegates", "party", "overflow"):
        f[c] = f[c].astype(int)
    take = (f["case"].eq("") & f["organisation"].str.strip().ne("")
            & f["next_step"].str.startswith("organisation search"))
    seen = [(d, loose(o)) in keys for d, o in zip(f["delegation"], f["organisation"])]
    take &= ~pd.Series(seen, index=f.index, dtype=bool)
    return f[take].sort_values(["delegates", "delegation", "organisation"],
                               ascending=[False, True, True], kind="stable")


def main() -> None:
    final = pd.read_csv(U.FINAL, dtype=str, keep_default_na=False)
    q = queue(final, G15.case_keys())
    if sys.argv[1] == "counts":
        print(len(q), "organisations,", q["delegates"].sum(), "delegates")
        print(q["org_kind"].value_counts().to_string())
        return
    rows = U.inputs(final, NE.parties_raw(), q=q, wave=WAVE)
    folder = BASE / f"wave{WAVE}"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "inputs.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1))
    NE.case_files(rows, folder / "inputs")
    print(folder, len(rows), "cases")


if __name__ == "__main__":
    main()
