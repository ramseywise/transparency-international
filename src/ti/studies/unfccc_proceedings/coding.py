"""The tables people code by hand, and the counts made from them.

In this study no model reads the negotiation record: people assign every label, and code checks
and counts. This module holds the two things code does with a hand-coded table.

1. **Who assigned each label.** Every row of ``enb-coded.csv`` and of the positions table carries
   ``assigned_by``. It is either a person, by coder code (``person:C1``), or a rule in the code
   (``rule:<name>``). Nothing else is accepted: no model, no blank, and no initials, because the
   repository is public. Which person a code stands for is kept in the untracked area.

2. **Counting the Bulletin rows** (``enb_grid``). The Earth Negotiations Bulletin is a summary, so a
   share measures how visible an actor is in the summary, not how long it spoke. The counting rules
   are a draft until the lead researcher approves them in the codebook (technical requirements,
   3.1):

   - only the issues marked as coded are counted (the codebook says which are dropped);
   - every meeting × actor pair has a row, with 0 where the actor has no coded act, so "absent"
     and "not coded" cannot be confused;
   - shares are per meeting, because the Bulletin's length differs from meeting to meeting;
   - a symmetric tie (A agrees with B) is one tie, whichever side the row was coded from.

   ``with_members_individually`` adds, beside each group, one constructed actor that pools the acts
   its members made in their own name, so speaking as a bloc can be set beside members going alone.
"""

from __future__ import annotations

import re

import pandas as pd

ASSIGNED_BY = re.compile(r"person:C[1-9]\d{0,2}|rule:[a-z][a-z0-9_-]{0,63}")
TABLES = ("enb-coded", "positions")
INDIVIDUALLY = "members of {group} individually"


class NotAccepted(ValueError):
    """A hand-coded table breaks the study's rule on who assigns labels. Nothing is counted."""


def assigned_by_problems(table: pd.DataFrame) -> list[str]:
    """What is wrong with the ``assigned_by`` column, in plain words; empty when nothing is."""
    if "assigned_by" not in table.columns:
        return ["there is no assigned_by column"]
    values = table["assigned_by"]
    bad = [i for i, v in enumerate(values) if not (isinstance(v, str) and ASSIGNED_BY.fullmatch(v))]
    if not bad:
        return []
    # the row numbers, not the values: a rejected value may be someone's initials
    shown = ", ".join(str(i + 1) for i in bad[:10]) + (" ..." if len(bad) > 10 else "")
    return [
        f"{len(bad)} row(s) with an assigned_by that is neither person:C<number> nor rule:<name> "
        f"(rows {shown})"
    ]


def accept(table: pd.DataFrame, name: str) -> pd.DataFrame:
    """The table, if every label in it says who assigned it; otherwise ``NotAccepted``."""
    if name not in TABLES:
        raise NotAccepted(f"{name} is not a hand-coded table of this study {TABLES}")
    problems = assigned_by_problems(table)
    if problems:
        raise NotAccepted(f"{name}: " + "; ".join(problems))
    return table


def with_members_individually(coded: pd.DataFrame, groups: pd.DataFrame) -> pd.DataFrame:
    """The coded rows, plus one copy of each row a member made in its own name for every group it
    belongs to, with the actor ``members of <group> individually``. A row is "in its own name"
    when ``on_behalf_of`` is empty. ``groups`` is the party-groups table (group, member)."""
    own = coded[coded["on_behalf_of"].fillna("") == ""]
    pooled = own.merge(groups[["group", "member"]], left_on="actor", right_on="member")
    pooled = pooled.assign(actor=pooled["group"].map(lambda g: INDIVIDUALLY.format(group=g)))
    return pd.concat(
        [coded.assign(constructed=False), pooled[coded.columns].assign(constructed=True)],
        ignore_index=True,
    )


def enb_grid(
    coded: pd.DataFrame, meetings: list[str] | None = None, actors: list[str] | None = None
) -> pd.DataFrame:
    """One row per meeting and actor: ``acts`` (0 where there is none) and ``share_of_meeting``
    (acts over all coded acts of that meeting; empty for a meeting with none). Give ``meetings`` and
    ``actors`` to include those with no coded row at all."""
    accept(coded, "enb-coded")
    meetings = sorted(set(meetings or []) | set(coded["meeting"]))
    actors = sorted(set(actors or []) | set(coded["actor"]))
    counts = coded.groupby(["meeting", "actor"]).size()
    grid = pd.MultiIndex.from_product([meetings, actors], names=["meeting", "actor"])
    out = counts.reindex(grid, fill_value=0).rename("acts").reset_index()
    total = out.groupby("meeting")["acts"].transform("sum")
    out["share_of_meeting"] = (out["acts"] / total).where(total > 0)
    return out


def ties(coded: pd.DataFrame) -> pd.DataFrame:
    """Symmetric ties per meeting, each counted once. A row with ``tie_with`` filled says its actor
    sided with that other actor in that source paragraph; A with B and B with A are the same tie,
    and the same pair coded twice from one paragraph is still one."""
    accept(coded, "enb-coded")
    t = coded[coded["tie_with"].fillna("") != ""]
    pairs = pd.DataFrame(
        {
            "meeting": t["meeting"],
            "source_paragraph": t["source_paragraph"],
            "a": [min(x, y) for x, y in zip(t["actor"], t["tie_with"], strict=True)],
            "b": [max(x, y) for x, y in zip(t["actor"], t["tie_with"], strict=True)],
        }
    ).drop_duplicates()
    pairs = pairs[pairs["a"] != pairs["b"]]
    return pairs.groupby(["meeting", "a", "b"]).size().rename("ties").reset_index()
