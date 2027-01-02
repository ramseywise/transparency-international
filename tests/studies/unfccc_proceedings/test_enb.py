"""The Bulletin step on made-up lines and sentences: no saved issue is read here."""

import pandas as pd

from ti.studies.unfccc_proceedings import enb

PARTIES = ["Egypt", "Finland", "Gambia", "Bolivia (Plurinational State of)", "Trinidad and Tobago"]
TABLE = enb.aliases(PARTIES)
FINDER = enb._finder(TABLE)


def line(x, *spans, page=1):
    return {"page": page, "x": x, "spans": [(t, s, z) for t, s, z in spans]}


def test_a_name_counts_only_in_capitals():
    named, _ = enb.actors(
        "Co-Facilitator Ann Lee (Finland) invited views; EGYPT objected.", TABLE, FINDER
    )
    assert named == ["Egypt"]


def test_short_forms_groups_and_long_names_resolve_once():
    text = (
        "The ALLIANCE OF SMALL ISLAND STATES (AOSIS), BOLIVIA, THE GAMBIA and TRINIDAD AND TOBAGO"
    )
    named, loose = enb.actors(text, TABLE, FINDER)
    assert named == [
        "group: AOSIS",
        "Bolivia (Plurinational State of)",
        "Gambia",
        "Trinidad and Tobago",
    ]
    assert loose == []


def test_a_group_outside_the_approved_table_is_marked():
    named, _ = enb.actors("The LMDCs and the EU differed.", TABLE, FINDER)
    assert named == [f"group: {enb.LMDC}", "group: EU"]


def test_abbreviations_are_unresolved_not_actors():
    named, loose = enb.actors("EGYPT said the MWP should follow the GST.", TABLE, FINDER)
    assert named == ["Egypt"]
    assert loose == ["MWP", "GST"]


def test_acts_count_word_forms_and_not_look_alikes():
    found = enb.acts("They opposed deferring the proposal and stressed the objective.")
    assert found == {"delay": "deferring", "oppose": "opposed", "insist": "stressed"}
    assert enb.acts("A proposal on stress testing.") == {"delay": "", "oppose": "", "insist": ""}


def test_which_text_reads_names_and_capital_short_forms():
    assert enb.which_text("Mitigation | Mitigation Work Programme (MWP)") == "16184"
    assert enb.which_text("the cover decision and the MWP") == "16184; 16308"
    assert enb.which_text("Presidency Consultations | Decision-making") == ""


def test_masthead_reads_both_dates_of_a_daily_issue():
    lines = [
        line(26, ("Vol. 12 No. 904", "other", 9)),
        line(449, ("Thursday, 12 November 2026", "other", 9)),
        line(78, ("Wednesday, 11 November 2026", "bold", 12)),
    ]
    assert enb.masthead(lines) == {
        "issue": "Vol. 12 No. 904",
        "issue_date": "2026-11-12",
        "day_reported": "2026-11-11",
    }


def test_paragraphs_carry_headings_skip_page_heads_and_join_broken_words():
    lines = [
        line(24, ("Mitigation", "section", 11)),
        line(35, ("Work Programme: ", "bold", 10), ("Parties met on capacity-", "body", 10)),
        line(24, ("building.", "body", 10)),
        line(210, ("Earth Negotiations Bulletin", "section", 16), page=2),
        line(24, ("It went on. ", "body", 10), page=2),
        line(35, ("EGYPT agreed.", "body", 10), page=2),
        line(24, ("Colophon text", "other", 8), page=2),
    ]
    paras = enb.paragraphs(lines)
    assert [p["text"] for p in paras] == [
        "Parties met on capacity-building. It went on.",
        "EGYPT agreed.",
    ]
    assert {p["section"] for p in paras} == {"Mitigation"}
    assert [p["item"] for p in paras] == ["Work Programme", "Work Programme"]


def test_an_outcome_heading_stays_with_the_item_above():
    lines = [
        line(35, ("Response measures: ", "bold", 10), ("Parties", "body", 10)),
        line(24, ("met.", "body", 10)),
        line(35, ("Final Outcome: ", "bold", 10), ("The COP agrees.", "body", 10)),
    ]
    paras = enb.paragraphs(lines)
    assert paras[1]["item"] == "Response measures"
    assert paras[1]["text"] == "Final Outcome: The COP agrees."


def _sentences():
    issue = {
        "file": "a.pdf",
        "issue": "No. 1",
        "issue_date": "2026-11-12",
        "day_reported": "2026-11-11",
        "paragraphs": [
            {
                "page": 1,
                "para": 1,
                "section": "Mitigation",
                "item": "Mitigation Work Programme (MWP)",
                "text": "EGYPT opposed a reference to fossil fuels. The EU stressed renewable energy.",
            }
        ],
    }
    summary = {
        "file": "z.pdf",
        "issue": "No. 9",
        "issue_date": "2026-11-24",
        "day_reported": "",
        "paragraphs": [
            {"page": 1, "para": 1, "section": "", "item": "", "text": "EGYPT spoke. EGYPT agreed."}
        ],
    }
    return enb.passages([issue, summary], TABLE)[0]


def test_passages_flag_each_sentence():
    sent = _sentences()
    first = sent.iloc[0]
    assert (first["actors"], first["oppose"], first["topic"]) == ("Egypt", "opposed", "fossil")
    assert first["text_in_heading"] == "16184"
    assert sent.iloc[1]["actors"] == "group: EU"
    assert sent.iloc[1]["topic"] == "renewables"


def test_actor_table_counts_daily_issues_and_keeps_the_summary_apart():
    energy = pd.DataFrame({"delegation": ["Egypt", "Finland"], "tier_1, Party": [2, 3]})
    who = enb.actor_table(_sentences(), ["Finland"], energy, {"EU": ["Finland"]}).set_index("actor")
    assert who.at["Egypt", "sentences"] == 1
    assert who.at["Egypt", "summary_issue_sentences"] == 2
    assert who.at["Egypt", "energy_oppose"] == 1
    assert who.at["Egypt", "delegation: tier_1, Party"] == 2
    assert bool(who.at["group: EU", "eu"])
    assert who.at["group: EU", "delegation: members"] == 1
    assert who.at["group: EU", "delegation: tier_1, Party"] == 3


def test_text_steps_count_only_days_between_the_two_versions():
    changes = pd.DataFrame(
        {
            "chain": ["16184", "16184"],
            "from_id": [1, 2],
            "to_id": [2, 3],
            "from_symbol": ["a", "b"],
            "to_symbol": ["b", "c"],
        }
    )
    docs = pd.DataFrame(
        {"id": [1, 2, 3], "publicationDate": ["2026-11-10T09:00", "2026-11-12T09:00", "2026-11-14"]}
    )
    steps = enb.text_steps(_sentences(), changes, docs)
    assert list(steps["sentences_reported"]) == [2, 0]
    assert list(steps["sentences_on_the_text_all_days"]) == [2, 2]
    assert steps.iloc[0]["actors_named"] == "Egypt (1); group: EU (1)"


def test_the_sheet_keeps_named_sentences_on_a_topic_or_text():
    sheet = enb.flags(_sentences())
    assert len(sheet) == 2
    assert all(mark in sheet.columns for mark in enb.MARKS)
