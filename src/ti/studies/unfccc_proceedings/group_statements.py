"""Group statements: how often each negotiating group speaks as a group, beside its members
speaking in their own name.

Input: the hand-coded Bulletin rows (``enb-coded.csv``, coded by people; ``coding.accept`` refuses
a table that does not say who assigned each label) and the party-groups table (``groups.py``). No
model is involved and nothing here reads the Bulletin itself.

Two actors are reported for every approved group and every meeting:

the group                          rows whose actor is the group, and rows a Party made on its
                                   behalf (``on_behalf_of``). A statement on behalf of a group is
                                   the group's and is not spread to its members (proposal, s. 4).
members of <group> individually    rows a member made in its own name (``on_behalf_of`` empty),
                                   pooled. A Party in several groups counts under each of them, so
                                   these rows must not be added up across groups.

Every meeting × group × actor has a row, with 0 where nothing was coded. ``share_of_meeting`` is
over all coded acts of that meeting (not over the pooled copies), and is empty for a meeting with
none. A second table says which Party delivered the group's statements.

The count is a proxy for visible group activity in a summary, never a measure of influence inside a
group (technical requirements, 3.4). Parties and groups only; no individual is recorded.

Not built here: which Party chairs each group. That comes from the session documents, not from the
coded rows. And the cut to opening and closing plenaries is by ``session_types``; ``run`` counts
every session type until the codebook fixes the values of that column.
"""

from __future__ import annotations

from collections.abc import Collection
from pathlib import Path

import pandas as pd

from . import coding, groups

CODED = "data/processed/proceedings/enb-coded.csv"
OUT = "data/processed/proceedings/group-statements.csv"
DELIVERED = "data/processed/proceedings/group-statements-delivered-by.csv"
GROUP, MEMBERS = "the group", "members individually"


def approved(table: pd.DataFrame) -> pd.DataFrame:
    """The rows of the party-groups table whose group and list are approved for counting."""
    if "approved" not in table.columns:
        return table.iloc[0:0]
    return table[table["approved"].fillna(groups.NOT_APPROVED) != groups.NOT_APPROVED]


def _prepared(coded: pd.DataFrame, session_types: Collection[str] | None) -> pd.DataFrame:
    coding.accept(coded, "enb-coded")
    if session_types is not None:
        if "session_type" not in coded.columns:
            raise coding.NotAccepted("enb-coded: there is no session_type column to cut by")
        coded = coded[coded["session_type"].isin(list(session_types))]
    return coded.assign(on_behalf_of=coded["on_behalf_of"].fillna(""))


def count(
    coded: pd.DataFrame,
    table: pd.DataFrame,
    meetings: list[str] | None = None,
    session_types: Collection[str] | None = None,
) -> pd.DataFrame:
    """One row per meeting, approved group and actor (the group; its members individually)."""
    coded = _prepared(coded, session_types)
    table = approved(table)
    names = sorted(set(table["group"]))
    spoke_for = coded["on_behalf_of"].where(coded["on_behalf_of"] != "", coded["actor"])
    as_group = (
        coded.assign(group=spoke_for)[spoke_for.isin(names)].groupby(["meeting", "group"]).size()
    )
    pooled = coding.with_members_individually(coded, table)
    pooled = pooled[pooled["constructed"]]
    alone = pooled.groupby(["meeting", "actor"]).size()

    meetings = sorted(set(meetings or []) | set(coded["meeting"]))
    total = coded.groupby("meeting").size().reindex(meetings, fill_value=0)
    rows = []
    for meeting in meetings:
        for group in names:
            individually = coding.INDIVIDUALLY.format(group=group)
            for kind, actor, acts in (
                (GROUP, group, as_group.get((meeting, group), 0)),
                (MEMBERS, individually, alone.get((meeting, individually), 0)),
            ):
                share = acts / total[meeting] if total[meeting] else None
                rows.append((meeting, group, actor, kind, int(acts), share))
    return pd.DataFrame(
        rows, columns=["meeting", "group", "actor", "kind", "acts", "share_of_meeting"]
    )


def delivered_by(
    coded: pd.DataFrame, table: pd.DataFrame, session_types: Collection[str] | None = None
) -> pd.DataFrame:
    """Which Party delivered each approved group's statements, per meeting. A row whose actor is
    the group itself names no Party and is left out."""
    coded = _prepared(coded, session_types)
    names = set(approved(table)["group"])
    made = coded[coded["on_behalf_of"].isin(names) & (coded["actor"] != coded["on_behalf_of"])]
    out = made.groupby(["meeting", "on_behalf_of", "actor"]).size().rename("statements")
    return out.reset_index().rename(columns={"on_behalf_of": "group", "actor": "delivered_by"})


def not_counted(coded: pd.DataFrame, table: pd.DataFrame) -> dict:
    """What the count leaves out, to report: groups spoken for that are not approved, and Parties
    speaking in their own name that are in no approved list (a spelling that differs from the
    list's would land here)."""
    table = approved(table)
    names, members = set(table["group"]), set(table["member"])
    behalf = coded["on_behalf_of"].fillna("")
    own = coded.loc[behalf == "", "actor"]
    return {
        "spoken_for_but_not_an_approved_group": sorted(set(behalf) - names - {""}),
        "own_name_actors_in_no_approved_list": sorted(set(own) - names - members),
    }


def run(study: Path) -> dict:
    source, lists = study / CODED, study / groups.OUT
    if not lists.exists():
        raise FileNotFoundError(f"the party-groups table is not here: {groups.OUT}; run 'groups'")
    if not source.exists():
        raise FileNotFoundError(
            f"the coded Bulletin rows are not here: {CODED}. People code them; nothing is counted "
            "until they exist."
        )
    coded = pd.read_csv(source, dtype=str, keep_default_na=False)
    table = pd.read_csv(lists, dtype=str, keep_default_na=False)
    counts, delivered = count(coded, table), delivered_by(coded, table)
    (study / OUT).parent.mkdir(parents=True, exist_ok=True)
    counts.to_csv(study / OUT, index=False)
    delivered.to_csv(study / DELIVERED, index=False)
    return {
        "groups": int(counts["group"].nunique()),
        "meetings": int(counts["meeting"].nunique()),
        "rows": len(counts),
        "session_types": "all (the codebook has not fixed the values for plenaries)",
        "chair": "not built: it comes from the session documents",
        **not_counted(coded, table),
        "written": [OUT, DELIVERED],
    }
