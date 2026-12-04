"""Saved, delegate-weighted queue for rechecking searched-but-unknown organisations.

The table is deliberately a queue, not a classification: every row still needs
source-backed identity/kind/sector/energy evidence.
"""
from __future__ import annotations

from pathlib import Path

from analysis import final_dataset as F


OUT = F.OUT / "searched_unknown_priority_PROVISIONAL.csv"


def main() -> None:
    full, *_ = F.build()
    full = full.copy()
    full["identified_by"] = F.identified_by(full)
    d = full[(full["counted_once"]) & (full["identified_by"] == "3 searched, still unknown")]
    cols = ["delegation", "Home organization", "badge", "sheet_row", "case", "next_step"]
    q = (d[cols].groupby(["delegation", "Home organization"], dropna=False)
         .agg(delegates=("sheet_row", "size"), badges=("badge", lambda x: " | ".join(sorted(set(x)))),
              sample_sheet_row=("sheet_row", "min"),
              cases=("case", lambda x: " | ".join(sorted(set(x) - {""}))),
              next_step=("next_step", lambda x: " | ".join(sorted(set(x) - {""}))))
         .reset_index().sort_values(["delegates", "delegation", "Home organization"],
                                    ascending=[False, True, True]))
    q.insert(0, "priority", range(1, len(q) + 1))
    q.to_csv(OUT, index=False)
    print(f"{len(q)} organisations / {len(d)} delegates -> {OUT}")


if __name__ == "__main__":
    main()
