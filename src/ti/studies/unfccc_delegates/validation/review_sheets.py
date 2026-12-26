"""Two review sheets from the delegate table and the organisation sheet (Ramsey, 2026-12-09).

    data/processed/review_fossil_linked.csv   delegates of businesses with a fossil link, counted or proposed
    data/processed/review_unknowns.csv        delegates whose kind is not identified, and business delegates
                                              whose fossil question is open

One row per delegate, with every column of data/processed/delegates.csv followed by every column of
data/processed/organisations.csv that is not already there (joined on org_id and the label set, the key of the
organisation sheet). No label is changed. The first columns say which group a row is in and how draft v24 counts
it. A delegate is on one sheet at most; business delegates read as "no link" are on neither.

    docs/delegates/chart_counts_all_tables.csv   every table of docs/delegates/tables, stacked, for one tab

The files name people and carry fossil labels that are not approved: study team only (decisions.md, 2026-12-08).

Run from the study folder:
    uv run python -I -m ti.studies.unfccc_delegates.validation.review_sheets
    uv run python -I -m ti.studies.unfccc_delegates.validation.review_sheets --eu   (the EU delegations only)
"""

import csv
from datetime import datetime
from pathlib import Path

import pandas as pd

from ti import layout
from ti.studies.unfccc_delegates import tables
from ti.studies.unfccc_delegates.report.organisations_sheet import LABELS
from ti.studies.unfccc_delegates.report.report_final import PROPOSE_CODES

DELEGATES = tables.DELEGATES
ORGS = tables.ORGANISATIONS
OUT = Path("data/processed")
TABLES = layout.REPORT_TABLES
KEY = ["org_id", *LABELS]
BUSINESS = "business_and_commercial"


def groups(d: pd.DataFrame) -> pd.DataFrame:
    """review_sheet, review_group and counted_in_v24 for every delegate ('' where on neither sheet)."""
    e = d.energy_category
    biz = d.kind == BUSINESS
    opened = biz & e.str.startswith("open")
    code = opened & d.sector_code.isin(PROPOSE_CODES)
    g = pd.DataFrame({"review_sheet": "", "review_group": "", "counted_in_v24": ""}, index=d.index)

    def put(mask, sheet, group, counted):
        assert (g.loc[mask, "review_sheet"] == "").all(), sheet
        g.loc[mask, "review_sheet"] = sheet
        g.loc[mask, "review_group"] = group[mask] if isinstance(group, pd.Series) else group
        g.loc[mask, "counted_in_v24"] = counted

    put(
        biz & (e == "fossil link, tier 1"),
        "fossil",
        "1 tier 1, documented by a source",
        "yes: in the 611",
    )
    put(
        biz & (e == "fossil link, tier 2"),
        "fossil",
        "2 tier 2, documented by a source",
        "yes: in the 611",
    )
    put(code, "fossil", "3 from the sector code alone, no page read", "yes: the 56 beside the 611")
    put(
        biz & (e == "fossil link, draft tier 3"),
        "fossil",
        "4 draft tier 3",
        "no: shown beside the count",
    )
    put(
        opened & ~code & e.str.contains("points to a fossil link"),
        "fossil",
        "5 look-up points to a fossil link, to confirm",
        "no: counted as open",
    )
    put(opened & (g.review_sheet == ""), "unknown", "business, fossil question " + e, "open")
    no_org = d.identified_by.str.startswith("no usable organisation")
    kind_open = d.kind.isin(["unknown", ""])
    put(
        kind_open & ~no_org,
        "unknown",
        "kind not identified, organisation named",
        "kind not identified",
    )
    put(
        kind_open & no_org,
        "unknown",
        "kind not identified, no usable organisation",
        "kind not identified",
    )
    return g


def build() -> dict[str, pd.DataFrame]:
    d = pd.read_csv(DELEGATES, dtype=str, keep_default_na=False)
    o = pd.read_csv(ORGS, dtype=str, keep_default_na=False)
    assert not o.duplicated(KEY).any()
    extra = [c for c in o.columns if c not in d.columns]
    # delegates.csv holds the texts "NaN" and "null" where a sector is empty; the organisation sheet was built
    # with pandas' default reading, which turns them into "". Match on a copy of the key read the same way, and
    # leave the delegate columns as they are in the file.
    jk = [f"_{c}" for c in KEY]
    d[jk] = pd.read_csv(DELEGATES, dtype=str, usecols=KEY)[KEY].fillna("")
    right = o[KEY + extra].rename(columns=dict(zip(KEY, jk, strict=False)))
    m = d.merge(right, on=jk, how="left", validate="m:1", indicator=True)
    assert ((m._merge == "both") | (m.org_id == "")).all(), (
        "a delegate's organisation is missing from the sheet"
    )
    d = d.drop(columns=jk)
    m = pd.concat([groups(d), m.drop(columns=["_merge", *jk]).fillna("")], axis=1)
    # Codebook 0.25, provisional: commercial or not from title and department, beside `kind`, only for
    # delegates whose kind is not identified (decisions.md 2026-12-09). Blank on every other row.
    from ti.studies.unfccc_delegates.rules import role_widened as W

    open_kind = m.review_group.str.startswith("kind not identified")
    wide = W.infer(m[open_kind]).reindex(m.index).fillna("")
    at = m.columns.get_loc("counted_in_v24") + 1
    m = pd.concat([m.iloc[:, :at], wide, m.iloc[:, at:]], axis=1)
    order = ["review_group", "state", "organisation", "organization", "badge"]
    return {
        s: m[m.review_sheet == s].drop(columns="review_sheet").sort_values(order, kind="stable")
        for s in ("fossil", "unknown")
    }


def chart_counts() -> Path:
    """Every table in outputs/report/tables stacked in one file, for one spreadsheet tab.

    Each block is a line "TABLE, <name>, built <date>", the table's header, its rows, and an empty line. The
    values are copied as text, not recomputed.
    """
    files = sorted(TABLES.glob("*.csv"))
    out = TABLES.parent / "chart_counts_all_tables.csv"
    with out.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["INDEX", "table", "rows", "built"])
        blocks = []
        for file in files:
            with file.open(newline="") as g:
                rows = list(csv.reader(g))
            built = datetime.fromtimestamp(file.stat().st_mtime).strftime("%Y-%m-%d %H:%M")
            blocks.append((file.stem, built, rows))
            w.writerow(["", file.stem, len(rows) - 1, built])
        for name, built, rows in blocks:
            w.writerow([])
            w.writerow(["TABLE", name, f"built {built}"])
            w.writerows(rows)
    print(f"\n{out}: {len(files)} tables, {sum(len(r) - 1 for _, _, r in blocks)} rows")
    return out


def main() -> None:
    chart_counts()
    sheets = build()
    for name, file in (("fossil", "review_fossil_linked.csv"), ("unknown", "review_unknowns.csv")):
        t = sheets[name]
        t.to_csv(OUT / file, index=False)
        print(
            f"\n{file}: {len(t)} delegates, {t.org_id[t.org_id != ''].nunique()} organisations, {t.shape[1]} columns"
        )
        print(
            t.groupby(["review_group", "counted_in_v24"])
            .agg(
                delegates=("badge", "size"),
                organisations=("org_id", lambda s: s[s != ""].nunique()),
            )
            .to_string()
        )


REVIEW_COLUMNS = ("review (ok, or the corrected label)", "review_notes", "reviewer", "review_date")


def for_group(
    sheets: dict[str, pd.DataFrame], delegations: list[str] | set[str]
) -> dict[str, pd.DataFrame]:
    """The two sheets cut down to the delegates of some delegations, with empty columns in front
    for the reviewer. No label is changed and no row is chosen by its label: every row of those
    delegations stays. Code never fills the reviewer's columns."""
    out = {}
    for name, t in sheets.items():
        cut = t[t["state"].isin(set(delegations))].copy()
        for c in reversed(REVIEW_COLUMNS):
            cut.insert(0, c, "")
        out[name] = cut
    return out


def eu_main() -> None:
    """The sheets for the hand review of the EU delegations (Ramsey, 2026-12-26): the report's 28 EU
    delegations, one reviewer. Written to data/processed/review-eu/, as .csv and .xlsx."""
    from ti.studies.unfccc_delegates.report.report_final import BLOCS_FILE
    from ti.tools import readercopy

    b = pd.read_csv(BLOCS_FILE)
    eu = sorted(b.delegation[b.bloc == "EU"])
    folder = OUT / "review-eu"
    folder.mkdir(exist_ok=True)
    cut = for_group(build(), eu)
    for name, file in (("fossil", "eu-fossil-review"), ("unknown", "eu-unknown-review")):
        t = cut[name]
        t.to_csv(folder / f"{file}.csv", index=False)
        readercopy.write(t, folder / f"{file}.xlsx", sheet=file)
        print(
            f"{file}: {len(t)} delegates, {t.org_id[t.org_id != ''].nunique()} organisations, "
            f"{t.state.nunique()} of {len(eu)} EU delegations"
        )


if __name__ == "__main__":
    import sys

    eu_main() if "--eu" in sys.argv[1:] else main()
