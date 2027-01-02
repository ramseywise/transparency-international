"""Part two: wording shifts, survival, the EU table and the full eye-check sheet, on made-up rows."""

import pandas as pd

from ti.studies.unfccc_proceedings import diff, eu, survival, wording


def change(kind, old, new, pair=(1, 2), seg=(1, 1), chain="77"):
    return {
        "chain": chain,
        "from_id": pair[0],
        "to_id": pair[1],
        "from_version": 1.0,
        "to_version": 2.0,
        "from_symbol": "DT.X.1",
        "to_symbol": "DT.X.2",
        "change": kind,
        "similarity": 0.9,
        "from_seg": seg[0],
        "to_seg": seg[1],
        "from_label": str(seg[0] or ""),
        "to_label": str(seg[1] or ""),
        "from_brackets": 0,
        "to_brackets": 0,
        "words_removed": "",
        "words_added": "",
        "from_text": old,
        "to_text": new,
    }


def test_a_lower_word_of_the_same_list_is_weaker_and_a_higher_one_stronger():
    assert wording.ladder_shift(
        "welcomed the commitment outlined", "welcomed the call outlined", wording.NOUNS
    ) == ("weaker", "commitment -> call")
    assert (
        wording.ladder_shift("Parties should report", "Parties shall report", wording.MODALS)[0]
        == "stronger"
    )
    assert wording.ladder_shift("Invites Parties", "Requests Parties", wording.DIRECTIVES)[0] == (
        "stronger"
    )


def test_a_word_that_only_goes_out_or_comes_in_is_shown_but_not_judged():
    assert wording.ladder_shift("Parties shall report", "Parties report", wording.MODALS) == (
        "",
        "shall -> (none)",
    )
    assert wording.ladder_shift("the same words", "the same words", wording.MODALS) == ("", "")


def test_calls_upon_is_a_verb_and_not_the_noun_call():
    assert wording.count("Calls upon Parties to heed the call", "call") == 1
    assert wording.count("Calls upon Parties", "calls") == 0
    assert wording.count("Calls upon Parties", "calls upon") == 1


def test_a_qualifier_coming_in_is_weaker_and_going_out_stronger():
    assert wording.qualifier_shift("to report", "to report, as appropriate")[0] == "weaker"
    assert wording.qualifier_shift("on a voluntary basis", "on a regular basis")[0] == "stronger"
    assert wording.qualifier_shift("[as appropriate]", "as appropriate") == ("", "")


def test_a_later_year_or_session_is_later_and_kept_dates_are_ignored():
    assert wording.timing_shift("by 2029 (SB 70)", "by 2030 (SB 72)") == (
        "later",
        "year 2029 -> 2030; SB 70 -> 72",
    )
    assert wording.timing_shift("by June 2030", "by June 2029")[0] == "earlier"
    assert wording.timing_shift("in 2027 and 2028", "in 2027 and 2028, as agreed") == ("", "")
    assert wording.timing_shift("at CMA 8", "at COP 33") == ("", "")  # two bodies: not compared


def test_topic_needs_whole_words():
    assert wording.topic("tripling renewable energy capacity") == "renewables"
    assert wording.topic("transitioning away from fossil fuels; renewables") == "renewables; fossil"
    assert wording.topic("the toil of rewinding coalitions") == ""


def test_shifts_keeps_candidates_and_energy_units_and_drops_the_rest():
    rows = [
        change("modified", "welcomed the commitment", "welcomed the call", seg=(1, 1)),
        change("modified", "noted the report", "noted the new report", seg=(2, 2)),
        change("removed", "Calls for tripling renewable energy", "", seg=(3, 0)),
        change("removed", "Thanks the host", "", seg=(4, 0)),
        change("unchanged", "coal stays", "coal stays", seg=(5, 3)),
    ]
    out = wording.shifts(pd.DataFrame(rows))
    assert list(out["change"]) == ["modified", "removed"]
    assert list(out["candidate"]) == ["weaker", ""]
    assert list(out["topic"]) == ["", "renewables"]
    assert set(out["word_lists"]) == {wording.LISTS_STATUS}


def test_units_are_followed_until_removed_or_the_last_version():
    rows = [
        # version 1 -> 2: unit 1 stays, unit 2 goes, a unit on solar power comes in
        change("unchanged", "stays", "stays", pair=(1, 2), seg=(1, 1)),
        change("removed", "goes at once", "", pair=(1, 2), seg=(2, 0)),
        change("added", "", "solar power", pair=(1, 2), seg=(0, 2)),
        # version 2 -> 3: unit 1 goes, the solar unit is reworded and stays, one more comes in
        change("removed", "stays", "", pair=(2, 3), seg=(1, 0)),
        change("modified", "solar power", "solar and wind power", pair=(2, 3), seg=(2, 1)),
        change("added", "", "new in the last version", pair=(2, 3), seg=(0, 2)),
    ]
    sp = pd.DataFrame(survival.unit_spells(pd.DataFrame(rows)))
    got = {r["text"]: (r["steps"], r["ended"], r["group"]) for r in sp.to_dict("records")}
    assert got == {
        "goes at once": (1, True, "other"),
        "stays": (2, True, "other"),
        "solar power": (
            1,
            False,
            "energy",
        ),  # censored; the unit new in the last version is left out
    }


def test_the_table_is_kaplan_meier():
    sp = pd.DataFrame(
        {
            "what": "unit",
            "group": "other",
            "steps": [1, 1, 1, 2, 2, 2],
            "ended": [True, True, False, True, False, False],
        }
    )
    t = survival.table(sp)
    assert list(t["under_watch"]) == [6, 3]
    assert list(t["ended"]) == [2, 1]
    assert list(t["share_lasting_beyond"]) == [0.667, 0.444]  # 4/6, then 4/6 * 2/3


def test_a_bracket_spell_ends_with_its_fate_or_is_censored():
    base = {"chain": "77", "kind": "bracket", "label": "1 / [1]", "held_since_id": 1}
    fates = pd.DataFrame(
        [
            {**base, "from_id": 1, "to_id": 2, "text": "by 2030", "fate": "still bracketed"},
            {**base, "from_id": 2, "to_id": 3, "text": "by 2030", "fate": "lifted"},
            {**base, "from_id": 1, "to_id": 2, "text": "coal", "fate": "still bracketed"},
        ]
    )
    got = {
        r["text"]: (r["steps"], r["ended"], r["end"], r["group"])
        for r in survival.open_spells(fates)
    }
    assert got == {"by 2030": (2, True, "lifted", "other"), "coal": (1, False, "", "energy")}


def test_the_eu_table_keeps_not_coded_apart_from_zero():
    delegates = pd.DataFrame(
        {"state": ["Denmark", "Denmark", "Malta"], "badge": ["Party", "Party overflow", "Party"]}
    )
    energy = pd.DataFrame({"delegation": ["Denmark"], "tier_1, overflow": [1]})
    docs = pd.DataFrame(
        {
            "document_type": ["Submission", "Submission", "Submission"],
            "submitting_entity_type": ["Party", "Party", "Admitted NGO"],
            "submitting_country": ["Denmark; European Union", "Malta", "Malta"],
            "onBehalfOf": ["European Union and its Member States", None, None],
        }
    )
    t = eu.table(["Denmark", "European Union", "Malta"], delegates, energy, docs, None).set_index(
        "delegation"
    )
    assert t.at["Denmark", "badges, Party overflow"] == 1
    assert t.at["Malta", "tier_1, overflow"] == 0
    assert list(t["submissions_own_name"]) == [0, 0, 1]
    assert list(t["submissions_for_eu"]) == [1, 1, 0]
    assert set(t["statements_coded"]) == {eu.NOT_CODED}


def test_the_full_eye_check_sheet_holds_every_unit_of_the_drawn_pairs():
    rows = [
        change("moved", "a b c", "a b c d", pair=(1, 2), seg=(1, 2)),
        change("unchanged", "x", "x", pair=(1, 2), seg=(2, 1)),
        change("removed", "gone", "", pair=(1, 2), seg=(3, 0)),
        change("modified", "only modified here", "only modified", pair=(5, 6), seg=(1, 1)),
    ]
    sheet = diff.eye_check_all(pd.DataFrame(rows))
    assert list(sheet["change"]) == [
        "moved",
        "unchanged",
        "removed",
    ]  # the pair with no move is not drawn
    assert (sheet.iloc[:, -3:] == "").all().all()
