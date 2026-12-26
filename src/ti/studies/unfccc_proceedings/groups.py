"""The party-groups table: which Parties each negotiating group is taken to hold, and on what basis.

There is no official register of group membership, and counts differ between sources (literature
review). So the table carries, on every row, where the list was read and when, and the number of
members that list had when it was read. Nothing here comes from memory: the rows are the sourced
membership lists built in part one (``blocs-<date>.csv`` in the literature tables), reshaped.

Output: ``data/processed/reference/party-groups.csv``, one row per group and member:

group            the group's name as in the sourced list
member           the member's name exactly as the source gives it
iso3             its ISO 3166 alpha-3 code, or '' when the name does not resolve (the row is kept)
source_url       the page the list was read from; empty for a member added by a logged decision
source_id        the source's id in the library, or the decision ('decision 2026-12-04 (4)')
date_read        the day it was read (for a decision, its date); membership changes, so a list
                 holds for that day only
expected_count   how many members the list had when it was read (``EXPECTED``)
list_status      'sourced list', or 'list not verified' with the reason in ``basis``
approved         who approved the group and its list for counting, and when (``APPROVED``), or 'no'
basis            what the list is, in the words of the table it comes from

``check`` fails when a list no longer has its expected count: a member was added or lost without
anyone deciding it.

ISO codes come from the ``pycountry`` package (the ISO 3166 list). A name is looked up as written,
then with a bracketed qualifier moved in front ("Iran (Islamic Republic of)" as "Islamic Republic of
Iran"), then in the list's inverted form ("Republic of Korea" as "Korea, Republic of"). There is no
table of aliases written by hand and no fuzzy match; what is left is reported.
"""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

BLOCS_DATE = "2026-12-09"
BLOCS = f"data/literature/unfccc-literature/processed/tables/blocs-{BLOCS_DATE}.csv"
OUT = "data/processed/reference/party-groups.csv"

# Members per list as read (counted from the blocs table of 2026-12-09 by code, not from memory).
EXPECTED = {
    "AILAC": 7,
    "ALBA": 10,
    "AOSIS": 39,
    "African Group": 54,
    "Arab Group": 22,
    "BASIC": 4,
    "CfRN": 56,
    "EIG": 6,
    "EU": 28,
    "G-77 and China": 132,
    "Group SUR": 5,
    "LDC": 42,
    "LLDC": 32,
    "Mountain Group": 3,
    "Umbrella Group": 11,
}
# A list whose basis says the members were not read from a list of the group itself.
NOT_A_LIST_OF_THE_GROUP = ("taken as", "contact listed", "not stated")
SOURCED, NOT_VERIFIED = "sourced list", "list not verified"
# Which groups count, and on which list (proposal, decision 6). Approved in chat on 2026-12-26 by
# the maintainer for the lists of ``BLOCS_DATE``; the lead researcher's own confirmation is not on
# record (decision log, 2026-12-26). It covers these lists only: a new list is not approved, and
# a list marked "list not verified" stays so marked.
APPROVED = {"by": "Ramsey", "date": "2026-12-26", "lists_of": BLOCS_DATE}
NOT_APPROVED = "no"

COLUMNS = [
    "group",
    "member",
    "iso3",
    "source_url",
    "source_id",
    "date_read",
    "expected_count",
    "list_status",
    "approved",
    "basis",
]


def iso3(name: str) -> str:
    """The ISO 3166 alpha-3 code of a country name, or '' when the name does not resolve."""
    import pycountry

    name = re.sub(r"\s+", " ", name).strip()
    tries = [name]
    m = re.fullmatch(r"(.+?) \((.+)\)", name)
    if m:
        tries += [f"{m.group(2)} {m.group(1)}", m.group(1)]
    m = re.fullmatch(r"(.+ of)( the)? (.+)", name)
    if m:
        tries += [f"{m.group(3)}, {m.group(1)}", f"{m.group(3)}, The {m.group(1)} the"]
    for t in tries:
        try:
            return pycountry.countries.lookup(t).alpha_3
        except LookupError:
            continue
    return ""


def approval(lists_of: str) -> str:
    """The ``approved`` entry for lists of that date: the approval on record, or 'no'."""
    if lists_of != APPROVED["lists_of"]:
        return NOT_APPROVED
    return f"yes ({APPROVED['by']}, {APPROVED['date']}; lists of {lists_of})"


def build(blocs: pd.DataFrame, lists_of: str = BLOCS_DATE) -> pd.DataFrame:
    """The party-groups table from the sourced membership lists read on ``lists_of``."""
    codes = {n: iso3(n) for n in sorted(set(blocs["delegation"]))}
    basis = blocs["basis"].fillna("")
    source_id = blocs["source_id"].fillna("")
    decided = source_id.str.extract(r"^decision (\d{4}-\d{2}-\d{2})", expand=False)
    return pd.DataFrame(
        {
            "group": blocs["bloc"],
            "member": blocs["delegation"],
            "iso3": blocs["delegation"].map(codes),
            "source_url": blocs["url"].fillna(""),
            "source_id": source_id,
            "date_read": blocs["retrieved"].fillna(decided).fillna(""),
            "expected_count": blocs["bloc"].map(EXPECTED).astype("Int64"),
            "list_status": [
                NOT_VERIFIED if any(w in b for w in NOT_A_LIST_OF_THE_GROUP) else SOURCED
                for b in basis
            ],
            "approved": approval(lists_of),
            "basis": basis,
        },
        columns=COLUMNS,
    ).sort_values(["group", "member"], kind="stable", ignore_index=True)


def check(table: pd.DataFrame) -> list[str]:
    """What is wrong with the table, in plain words; empty when nothing is."""
    problems = []
    for group, g in table.groupby("group", sort=True):
        expected = g["expected_count"].iloc[0]
        if pd.isna(expected):
            problems.append(f"{group}: no expected count on record")
        elif len(g) != int(expected):
            problems.append(f"{group}: {len(g)} members, {int(expected)} expected")
        if g["member"].duplicated().any():
            problems.append(f"{group}: a member is listed twice")
        by_decision = g["source_id"].str.startswith("decision ")
        if ((g["source_url"] == "") & ~by_decision).any() or (g["date_read"] == "").any():
            problems.append(f"{group}: a row has no source or no date")
    return problems


def unresolved(table: pd.DataFrame) -> list[str]:
    """Member names with no ISO code. They stay in the table; this is the list to report."""
    return sorted(set(table.loc[table["iso3"] == "", "member"]))


def run(study: Path) -> dict:
    source = study / BLOCS
    if not source.exists():
        raise FileNotFoundError(f"the sourced membership lists are not here: {BLOCS}")
    table = build(pd.read_csv(source))
    problems = check(table)
    if problems:
        raise ValueError("party-groups not written: " + "; ".join(problems))
    out = study / OUT
    out.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(out, index=False)
    status = table.drop_duplicates("group").set_index("group")["list_status"]
    return {
        "groups": int(table["group"].nunique()),
        "rows": len(table),
        "lists_not_verified": sorted(status[status == NOT_VERIFIED].index),
        "names_without_iso3": unresolved(table),
        "approved": approval(BLOCS_DATE) + "; the lead researcher's confirmation is not on record",
        "written": OUT,
    }
