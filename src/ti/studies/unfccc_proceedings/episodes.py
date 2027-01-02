"""Episodes: one version step of one text in which energy wording changed (a unit with a
renewables or fossil term was removed or added, or reworded in words holding such a term), with
what was reported in the room between the two dates and who sat in the delegations of those
reported.

An episode sets three things side by side and claims nothing about cause:

1. the text units with a renewables or fossil term, and what became of each in the step;
2. the Bulletin's sentences under the text's heading, reported from the older version's date to
   the newer's, that name a speaker, word for word;
3. for each speaker named, the delegates with a documented tier 1 or tier 2 link in its
   delegation (part one), on Party badges and on overflow badges apart.

Whether a speaker was for or against the energy wording is not decided here. The sheets carry an
empty column for a person's mark. A step whose dates have no daily report is kept, and said to
be unobserved.
"""

from __future__ import annotations

import pandas as pd

from . import enb, wording

CHANGED = ("removed", "added", "modified")
UNIT_MARKS = ("about an energy measure? (yes / no)", "note")
SENTENCE_MARKS = ("on the energy wording: for / against / neither / unclear", "note")
LINK_COLUMNS = {
    "Party": ("tier_1, Party", "tier_2, Party"),
    "Party overflow": ("tier_1, overflow", "tier_2, overflow"),
}
STEP = ["chain", "from_symbol", "to_symbol"]
TOUCHED = "energy term among the words that changed"


def energy_units(changes: pd.DataFrame, steps: pd.DataFrame) -> pd.DataFrame:
    """Every unit of the four texts with a renewables or fossil term on either side of a step,
    with the step's dates and empty columns for a person."""
    rows = changes[changes["chain"].astype(str).isin(enb.TEXTS)].copy()
    rows["chain"] = rows["chain"].astype(str)
    both = rows["from_text"].fillna("") + " " + rows["to_text"].fillna("")
    rows["topic"] = both.map(wording.topic)
    rows = rows[rows["topic"] != ""]
    dates = steps.assign(chain=steps["chain"].astype(str))[[*STEP, "text", "from_date", "to_date"]]
    out = rows.merge(dates, on=STEP, how="left")
    keep = [*STEP, "text", "from_date", "to_date", "change", "topic", "from_label", "to_label"]
    out = out[[*keep, "words_removed", "words_added", "from_text", "to_text"]].fillna("")
    words = out["words_removed"] + " " + out["words_added"]
    touched = (out["change"] != "modified") | (words.map(wording.topic) != "")
    out.insert(len(keep), TOUCHED, touched.map({True: "yes", False: "no"}))
    for mark in UNIT_MARKS:
        out[mark] = ""
    return out.sort_values(["chain", "from_date", "to_date"], kind="stable", ignore_index=True)


def step_sentences(sent: pd.DataFrame, steps: pd.DataFrame) -> pd.DataFrame:
    """The daily issues' sentences that name a speaker, under a heading naming the step's text,
    reported from the older version's date to the newer's (both days counted, so a sentence of
    a day on which a version came out belongs to the step before and the step after)."""
    daily = sent[(sent["day_reported"] != "") & (sent["actors"] != "")]
    parts = []
    for step in steps.to_dict("records"):
        chain = str(step["chain"])
        named = daily["text_in_heading"].map(lambda v, c=chain: c in enb._split(v))
        on_text = daily[named.astype(bool)]
        window = on_text[
            (on_text["day_reported"] >= str(step["from_date"]))
            & (on_text["day_reported"] <= str(step["to_date"]))
        ]
        parts.append(
            window.assign(chain=chain, from_symbol=step["from_symbol"], to_symbol=step["to_symbol"])
        )
    out = pd.concat(parts, ignore_index=True) if parts else daily.iloc[0:0].assign(chain="")
    for mark in SENTENCE_MARKS:
        out[mark] = ""
    return out


def delegation_sizes(
    badges: pd.DataFrame, energy: pd.DataFrame, members: dict[str, list[str]]
) -> pd.DataFrame:
    """Per Party, and per approved group as the sum over its members: delegates on Party and on
    overflow badges, and those among them with a documented tier 1 or 2 link. ``badges`` has one
    row per delegate with ``state`` and ``badge``. A Party in two groups is in both sums, so
    group rows must not be added together."""
    held = badges[badges["badge"].isin(LINK_COLUMNS)]
    size = held.groupby(["state", "badge"]).size().unstack(fill_value=0)
    size = size.reindex(columns=list(LINK_COLUMNS), fill_value=0)
    links = energy.set_index("delegation")
    rows = {}
    names = {state: [state] for state in size.index}
    names |= {f"group: {group}": list(states) for group, states in members.items()}
    for actor, states in names.items():
        here = [s for s in states if s in size.index]
        if not here:
            continue
        row = {"delegations": len(here)}
        for badge, columns in LINK_COLUMNS.items():
            linked = [s for s in here if s in links.index]
            row[f"delegates, {badge}"] = int(size.loc[here, badge].sum())
            row[f"fossil-linked, {badge}"] = int(links.loc[linked, list(columns)].sum().sum())
        rows[actor] = row
    return pd.DataFrame.from_dict(rows, orient="index")


def _pct(part: float, whole: float) -> float | None:
    return round(100 * part / whole, 1) if whole else None


def speakers(sentences: pd.DataFrame, sizes: pd.DataFrame) -> pd.DataFrame:
    """Per step and speaker named: sentences, and the delegation figures beside them. A speaker
    with no delegation table (an observer, a group whose list is not approved) keeps empty
    cells: unknown, not zero."""
    tally: dict[tuple, int] = {}
    for rec in sentences.to_dict("records"):
        for actor in enb._split(rec["actors"]):
            key = (rec["chain"], rec["from_symbol"], rec["to_symbol"], actor)
            tally[key] = tally.get(key, 0) + 1
    rows = []
    for (chain, old, new, actor), n in tally.items():
        row = {"chain": chain, "from_symbol": old, "to_symbol": new, "speaker": actor}
        row["sentences"] = n
        if actor in sizes.index:
            size = sizes.loc[actor]
            row["delegations"] = int(size["delegations"])
            for badge in LINK_COLUMNS:
                all_, linked = size[f"delegates, {badge}"], size[f"fossil-linked, {badge}"]
                row[f"delegates, {badge}"] = int(all_)
                row[f"fossil-linked, {badge}"] = int(linked)
                row[f"fossil-linked %, {badge}"] = _pct(linked, all_)
            total = sum(size[f"delegates, {b}"] for b in LINK_COLUMNS)
            linked = sum(size[f"fossil-linked, {b}"] for b in LINK_COLUMNS)
            row["fossil-linked %, both badges"] = _pct(linked, total)
        rows.append(row)
    out = pd.DataFrame(rows)
    if out.empty:
        return out
    return out.sort_values([*STEP, "sentences"], ascending=[True, True, True, False], kind="stable")


def summary(units: pd.DataFrame, steps: pd.DataFrame, sentences: pd.DataFrame) -> pd.DataFrame:
    """One row per version step of the four texts: energy units by what became of them, what was
    reported, and whether the step counts as an episode (a change touched an energy term)."""
    rows = []
    for step in steps.to_dict("records"):
        key = (str(step["chain"]), step["from_symbol"], step["to_symbol"])
        mine = units[(units["chain"] == key[0]) & (units["to_symbol"] == key[2])]
        mine = mine[mine["from_symbol"] == key[1]]
        said = sentences[(sentences["chain"] == key[0]) & (sentences["to_symbol"] == key[2])]
        said = said[said["from_symbol"] == key[1]]
        counts = mine["change"].value_counts()
        changed = int(sum(counts.get(c, 0) for c in CHANGED))
        touched = int(((mine[TOUCHED] == "yes") & mine["change"].isin(CHANGED)).sum())
        named = {a for v in said["actors"] for a in enb._split(v)}
        rows.append(
            {
                "chain": key[0],
                "from_symbol": key[1],
                "to_symbol": key[2],
                "text": step["text"],
                "from_date": step["from_date"],
                "to_date": step["to_date"],
                "energy units": len(mine),
                **{f"energy units, {c}": int(counts.get(c, 0)) for c in CHANGED},
                "energy units, kept as they were": len(mine) - changed,
                TOUCHED: touched,
                "episode": touched > 0,
                "sentences naming a speaker": len(said),
                "speakers named": len(named),
                "daily report": "yes" if len(said) else "none: unobserved",
            }
        )
    return pd.DataFrame(rows)
