"""Person search for business delegates who gave no organisation (2026-12-01).

    PYTHONPATH=src uv run python -I -m analysis.person_search_business prompts

A title or department rule (R-TITLE-BUS-CORP, R-DEPT-BUS, ...) already says these delegates
work in business, so person_search.group() leaves them out: it takes only rows with no kind.
Their fossil link cannot be searched without a firm's name, so the employer is searched here,
with the same prompt, ids file and import as person_search. The kind from the rule stays; the
employer found is a lead for an organisation search, never evidence about the person (rule 8).
Chosen after seeing the counts (rule 9; logged in docs/decisions.md). Batches go after the
highest number used, Türkiye (T) and the rest (C) apart.
"""

from __future__ import annotations

import re
import sys

import pandas as pd

from analysis import person_search as PS

OTHER_ROUTES = ("person search", "department search", "person lookup")


def selected(full: pd.DataFrame) -> pd.Series:
    """Counted once, no organisation, business by a title or department rule only."""
    from analysis import final_dataset as F
    rule = full["role_rule"].fillna("").astype(str)
    return (full["counted_once"] & F.no_org(full) & (full["role_kind"] == PS.BUSINESS)
            & ~rule.str.startswith(OTHER_ROUTES))


def next_number(batches, pre: str) -> int:
    return max((int(b[1:]) for b in batches if re.fullmatch(pre + r"\d+", str(b))), default=0) + 1


def make_prompts() -> None:
    from analysis import final_dataset as F
    rows = F.sheet_rows()
    full, *_ = F.build()
    m = selected(full).to_numpy()
    s = rows[m].copy()
    s["badge"], s["sheet_row"] = full.loc[m, "badge"].to_numpy(), full.loc[m, "sheet_row"].to_numpy()
    ids = pd.read_csv(PS.IDS)
    done = set(zip(ids["badge"], ids["sheet_row"].astype(int)))
    s = s[[(b, int(r)) not in done for b, r in zip(s["badge"], s["sheet_row"])]]
    s = s.sort_values(["delegation", "badge", "sheet_row"])
    tr = s["delegation"].str.casefold().str.contains("t[uü]rkiye|turkey")
    new = []
    for pre, part in (("T", s[tr]), ("C", s[~tr])):
        n = next_number(ids["batch"], pre)
        for i, start in enumerate(range(0, len(part), PS.BATCH)):
            new += PS._write(f"{pre}{n + i:02d}", part.iloc[start:start + PS.BATCH])
    pd.concat([ids, pd.DataFrame(new)]).to_csv(PS.IDS, index=False)
    print(int(m.sum()), "selected;", len(new), "rows in",
          sorted({r["batch"] for r in new}) or "no new batches")


if __name__ == "__main__":
    if sys.argv[1:] != ["prompts"]:
        sys.exit(__doc__)
    make_prompts()
