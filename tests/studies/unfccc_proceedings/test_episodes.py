"""Episodes: energy units per version step, the sentences reported between the dates, and the
delegations of the speakers, on made-up rows."""

import pandas as pd

from ti.studies.unfccc_proceedings import episodes


def unit(change, old="", new="", out="", into="", chain="16184", a="v1", b="v2"):
    return {
        "chain": chain,
        "from_symbol": a,
        "to_symbol": b,
        "change": change,
        "from_label": "3",
        "to_label": "3",
        "words_removed": out,
        "words_added": into,
        "from_text": old,
        "to_text": new,
    }


CHANGES = pd.DataFrame(
    [
        unit("removed", old="Renewable energy and transitioning away from fossil fuels"),
        unit("modified", "Notes renewable energy", "Also notes renewable energy", into="Also"),
        unit("modified", "Calls for solar", "Calls for wind", out="solar", into="wind"),
        unit("unchanged", "Recalls renewable energy", "Recalls renewable energy"),
        unit("removed", old="Requests the secretariat to report"),  # no energy term
        unit("added", new="Fossil fuel subsidies", chain="99999"),  # not one of the four texts
        unit(
            "modified",
            "Clean energy",
            "Clean energy.",
            out="energy",
            into="energy.",
            a="v2",
            b="v3",
        ),
    ]
)
STEPS = pd.DataFrame(
    [
        {
            "chain": 16184,
            "from_symbol": "v1",
            "to_symbol": "v2",
            "text": "mitigation work programme",
        }
        | {"from_date": "2026-11-11", "to_date": "2026-11-14"},
        {
            "chain": 16184,
            "from_symbol": "v2",
            "to_symbol": "v3",
            "text": "mitigation work programme",
        }
        | {"from_date": "2026-11-14", "to_date": "2026-11-18"},
    ]
)


def sentence(day, actors, heading="16184"):
    return {"day_reported": day, "actors": actors, "text_in_heading": heading, "text": "A said."}


SENT = pd.DataFrame(
    [
        sentence("2026-11-12", "group: Arab Group; Chad"),
        sentence("2026-11-14", "group: EU"),  # the day a version came out: in both steps
        sentence("2026-11-12", "Chad", heading="16185"),  # another text
        sentence("2026-11-12", ""),  # names no speaker
        sentence("", "group: EU"),  # the summary issue
        sentence("2026-11-20", "Chad"),  # after the last version held
        sentence("2026-11-13", "group: LMDC (not an approved list)"),
    ]
)
BADGES = pd.DataFrame(
    {
        "state": ["Chad"] * 4 + ["Oman"] * 10 + ["Qatar"] * 10 + ["Chad"],
        "badge": ["Party"] * 3 + ["Party overflow"] + ["Party"] * 20 + ["Observer"],
    }
)
ENERGY = pd.DataFrame(
    [
        {"delegation": "Oman", "tier_1, Party": 1, "tier_2, Party": 1}
        | {"tier_1, overflow": 0, "tier_2, overflow": 0},
        {"delegation": "Chad", "tier_1, Party": 0, "tier_2, Party": 0}
        | {"tier_1, overflow": 1, "tier_2, overflow": 0},
    ]
)
MEMBERS = {"Arab Group": ["Oman", "Qatar", "Atlantis"]}


def test_energy_units_are_those_of_the_four_texts_with_an_energy_term():
    units = episodes.energy_units(CHANGES, STEPS)
    assert len(units) == 5
    assert set(units["chain"]) == {"16184"}
    assert units.loc[0, "from_date"] == "2026-11-11"
    assert (units[list(episodes.UNIT_MARKS)] == "").all().all()


def test_a_rewording_elsewhere_in_the_unit_does_not_touch_the_energy_term():
    units = episodes.energy_units(CHANGES, STEPS)
    touched = dict(zip(units["to_text"], units[episodes.TOUCHED], strict=True))
    assert touched["Also notes renewable energy"] == "no"
    assert touched["Calls for wind"] == "yes"
    assert touched[""] == "yes"  # the removed unit


def test_sentences_fall_in_the_step_whose_dates_hold_them_and_boundary_days_in_both():
    said = episodes.step_sentences(SENT, STEPS)
    per_step = said.groupby("to_symbol")["actors"].apply(list).to_dict()
    assert per_step["v2"] == [
        "group: Arab Group; Chad",
        "group: EU",
        "group: LMDC (not an approved list)",
    ]
    assert per_step["v3"] == ["group: EU"]
    assert (said[list(episodes.SENTENCE_MARKS)] == "").all().all()


def test_a_group_is_the_sum_over_its_members_with_a_delegation():
    sizes = episodes.delegation_sizes(BADGES, ENERGY, MEMBERS)
    group = sizes.loc["group: Arab Group"]
    assert group["delegations"] == 2  # Atlantis has no delegation
    assert group["delegates, Party"] == 20
    assert group["fossil-linked, Party"] == 2
    chad = sizes.loc["Chad"]
    assert (chad["delegates, Party"], chad["delegates, Party overflow"]) == (3, 1)
    assert chad["fossil-linked, Party overflow"] == 1


def test_a_speaker_without_a_delegation_table_is_unknown_not_zero():
    said = episodes.step_sentences(SENT, STEPS)
    who = episodes.speakers(said, episodes.delegation_sizes(BADGES, ENERGY, MEMBERS))
    first = who[who["to_symbol"] == "v2"].set_index("speaker")
    assert first.loc["group: Arab Group", "fossil-linked %, both badges"] == 10.0
    assert first.loc["Chad", "fossil-linked %, both badges"] == 25.0
    assert pd.isna(first.loc["group: LMDC (not an approved list)", "fossil-linked %, both badges"])
    assert pd.isna(first.loc["group: EU", "delegations"])  # no list given here


def test_a_step_is_an_episode_only_when_a_change_touches_an_energy_term():
    units = episodes.energy_units(CHANGES, STEPS)
    said = episodes.step_sentences(SENT, STEPS)
    table = episodes.summary(units, STEPS, said).set_index("to_symbol")
    first, second = table.loc["v2"], table.loc["v3"]
    assert (first["energy units"], first["energy units, removed"]) == (4, 1)
    assert first["energy units, modified"] == 2
    assert first["energy units, kept as they were"] == 1
    assert first[episodes.TOUCHED] == 2
    assert bool(first["episode"]) is True
    assert first["speakers named"] == 4
    assert bool(second["episode"]) is False  # only a full stop changed
    assert second["daily report"] == "yes"


def test_a_step_with_no_sentence_is_unobserved():
    units = episodes.energy_units(CHANGES, STEPS)
    said = episodes.step_sentences(SENT.iloc[0:0], STEPS)
    table = episodes.summary(units, STEPS, said)
    assert set(table["daily report"]) == {"none: unobserved"}
