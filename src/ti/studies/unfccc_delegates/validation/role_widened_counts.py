"""Counts of the widened role rule (rules.role_widened) by review group, from the unknowns review sheet.

This is a step of its own because it reads the review sheet (validation.review_sheets), which itself applies the
rule; the rule module stays free of the sheet. It used to be `main` in rules.role_widened.

    uv run python -I -m ti.studies.unfccc_delegates.validation.role_widened_counts
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from ti.studies.unfccc_delegates.validation import review_sheets as S

COUNTS = Path("outputs/review/role_widened_counts.csv")


def counts(sheet: pd.DataFrame) -> pd.DataFrame:
    """Delegates by review group, result, group and rule family. `sheet` is the unknowns sheet with COLS."""
    s = sheet[sheet["review_group"].str.startswith("kind not identified")].copy()
    s["rule_family"] = s["wide_rule"].str.replace(r"/.*$", "", regex=True)
    out = (
        s.groupby(
            ["review_group", "wide_commercial", "wide_group", "rule_family", "needs_human_review"]
        )
        .size()
        .rename("delegates")
        .reset_index()
    )
    return out.sort_values(
        ["review_group", "wide_commercial", "delegates"], ascending=[True, True, False]
    )


def main() -> None:
    sheet = S.build()["unknown"]
    c = counts(sheet)
    COUNTS.parent.mkdir(parents=True, exist_ok=True)
    c.to_csv(COUNTS, index=False)
    print(c.to_string(index=False))
    print("\n", c.groupby(["wide_commercial", "needs_human_review"]).delegates.sum().to_string())
    print(COUNTS)


if __name__ == "__main__":
    main()
