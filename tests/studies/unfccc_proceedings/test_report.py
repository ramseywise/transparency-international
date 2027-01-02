"""The report step: counts of the earlier steps' tables, on made-up rows."""

import pandas as pd

from ti.studies.unfccc_proceedings import enb, report


def sentence(day, actors, heading="", topic="", oppose="", insist="", delay="", text="A said."):
    return {
        "file": "a.pdf",
        "day_reported": day,
        "page": 1,
        "item": "Cover decision" if heading else "",
        "text": text,
        "actors": actors,
        "oppose": oppose,
        "insist": insist,
        "delay": delay,
        "topic": topic,
        "text_in_heading": heading,
    }


SENT = pd.DataFrame(
    [
        sentence("2026-11-10", "group: EU; Canada", "16308", "renewables", insist="urged"),
        sentence("2026-11-10", "group: EU; Chad", "16308", oppose="opposed by"),
        sentence("2026-11-11", "group: EU"),
        sentence("2026-11-11", "Chad", "16184", oppose="rejected", insist="stressed"),
        sentence("", "group: EU; France", "16308"),  # the summary issue
    ]
)
SOURCES = pd.DataFrame([{"file": "a.pdf", "issue": "No. 1", "saved": "2026-12-09"}])


def test_names_are_written_for_a_reader():
    assert report.name("group: EU") == "EU (group)"
    assert report.name("group: LMDC (not an approved list)") == "LMDC (group, list not approved)"
    assert report.name("observer: youth NGOs") == "youth NGOs (observers)"
    assert report.name("Chad") == "Chad"


def test_the_summary_issue_is_left_out_of_daily_counts():
    assert len(report.daily(SENT)) == 4
    assert len(report.naming(report.daily(SENT), {"group: EU", "France"})) == 3


def test_acts_split_each_sentence_once_per_actor_named():
    table = report.acts_on_texts(SENT)
    assert table.loc["EU (group)"].to_dict() == {
        "Insisting words only": 1,
        "Resisting words only": 1,
        "Both": 0,
        "Neither": 0,
    }
    assert table.loc["Chad", "Both"] == 1 and table.loc["Chad", "Resisting words only"] == 1
    assert "France" not in table.index


def test_sentences_by_day_and_by_text_keep_empty_rows():
    rows = report.naming(report.daily(SENT), {"group: EU"})
    days = report.by_day(rows, ["2026-11-10", "2026-11-11", "2026-11-12"])
    assert days["value"].tolist() == [2, 1, 0]
    texts = report.by_text(rows).set_index("category")["value"]
    assert texts["Antalya Pact"] == 2 and texts["Other agenda items"] == 1
    assert texts["Mitigation work programme"] == 0
    assert len(texts) == len(enb.TEXTS) + 1


def test_named_with_leaves_out_the_group_itself():
    rows = report.naming(report.daily(SENT), {"group: EU"})
    assert report.named_with(rows, {"group: EU"}).set_index("category")["value"].to_dict() == {
        "Canada": 1,
        "Chad": 1,
    }


def test_quotes_keep_the_sentence_and_where_it_stands():
    q = report.quotes(report.daily(SENT).head(1), SOURCES).iloc[0]
    assert q["sentence"] == "A said." and q["issue"] == "No. 1" and q["page"] == 1
    assert q["named"] == "EU (group); Canada" and q["file_saved"] == "2026-12-09"


def test_wording_and_survival_counts():
    shifts = pd.DataFrame(
        {"candidate": ["weaker", "weaker", "stronger", ""], "timing": ["", "later", "", "earlier"]}
    )
    counts = report.shift_counts(shifts)
    assert counts["Possibly weaker wording"] == 2 and counts["Possibly later timing"] == 1
    table = pd.DataFrame(
        {
            "what": ["unit", "unit", "unit"],
            "group": ["energy", "other", "other"],
            "step": [1, 1, 2],
            "under_watch": [4, 1200, 300],
            "share_lasting_beyond": [0.5, 0.6, 0.4],
        }
    )
    last = report.lasting(table)
    assert last["category"].tolist() == [
        "Text units, energy wording (4)",
        "Text units, all other (1,200)",
    ]
    assert last["value"].tolist() == [0.5, 0.6]


def test_text_changes_fold_renumbered_into_moved():
    changes = pd.DataFrame(
        {
            "chain": ["16308", "16308", "16308", "99999"],
            "change": ["moved", "renumbered", "added", "added"],
        }
    )
    table = report.text_changes(changes)
    assert table.index.tolist() == ["Antalya Pact"]
    assert table.loc["Antalya Pact", "Moved or renumbered"] == 2
    assert table.loc["Antalya Pact", "Removed"] == 0


def test_speakers_without_a_delegation_table_stay_empty_not_zero():
    actors = pd.DataFrame(
        {
            "actor": ["group: EU", "group: LMDC (not an approved list)", "Chad"],
            "sentences": [9, 5, 2],
            "delegation: members": [28.0, None, None],
            "delegation: tier_1, Party": [1.0, None, 0.0],
            "delegation: tier_1, overflow": [2.0, None, 0.0],
            "delegation: tier_2, Party": [0.0, None, 0.0],
            "delegation: tier_2, overflow": [3.0, None, 1.0],
            "delegation: tier_1_and_2_documented": [6.0, None, 1.0],
        }
    )
    table = report.speaker_delegations(actors).set_index("speaker")
    assert table.loc["EU (group)", "delegations_summed"] == 28
    assert table.loc["Chad", "delegations_summed"] == 1
    assert table.loc["LMDC (group, list not approved)", "delegations_summed"] == 0
    assert pd.isna(table.loc["LMDC (group, list not approved)", "tier 1 and 2, documented"])


def test_eu_tables_sort_largest_first_and_drop_empty_delegations():
    eu = pd.DataFrame(
        {
            "delegation": ["A", "B"],
            "badges, Party": [1, 5],
            "badges, Party overflow": [1, 5],
            "tier_1, Party": [0, 0],
            "tier_1, overflow": [0, 2],
            "tier_2, Party": [0, 0],
            "tier_2, overflow": [0, 1],
        }
    )
    assert report.eu_badges(eu).index.tolist() == ["B", "A"]
    assert report.eu_fossil(eu).index.tolist() == ["B"]


def test_themes_come_from_the_item_heading_first_match_wins():
    assert report.theme("Adaptation Fund") == "Finance"
    assert report.theme("Funding arrangements for implementing Paris Agreement Article 6.2") == (
        "Article 6 (carbon markets)"
    )
    assert report.theme("National adaptation plans (NAPs)") == "Adaptation"
    assert report.theme("Gender and Climate Change") == report.OTHER_THEME
    assert report.theme("") == report.NO_ITEM


def test_small_themes_are_folded_into_other_items():
    rows = pd.DataFrame(
        [sentence("2026-11-10", "group: EU", insist="urged") | {"item": "Adaptation Fund"}] * 6
        + [sentence("2026-11-10", "group: EU", oppose="opposed") | {"item": "NAPs"}] * 5
        + [sentence("2026-11-10", "group: EU") | {"item": "Agriculture"}]
        + [sentence("2026-11-10", "group: EU", "16308")]  # on one of the texts: left out
    )
    table = report.by_theme(rows)
    assert list(table.index) == ["Finance", report.OTHER_THEME]
    assert table.loc["Finance", "Insisting words only"] == 6
    assert table.loc[report.OTHER_THEME].sum() == 6
    assert table.loc[report.OTHER_THEME, "Resisting words only"] == 5
    items = report.other_items(rows)
    assert items["sentences"].sum() == 12
    assert set(items["theme"]) == {"Finance", "Adaptation", report.OTHER_THEME}


def test_energy_acts_count_only_energy_sentences_that_name_a_speaker():
    table = report.acts_on_energy(SENT)
    assert list(table.index) == ["EU (group)", "Canada"]
    assert table.loc["EU (group)", "Insisting words only"] == 1
    assert table.sum().sum() == 2


def test_coding_sheet_is_empty_and_unreported_steps_are_counted():
    sheet = report.to_code(pd.DataFrame([{"sentence": "A said."}]))
    assert list(sheet.columns) == ["sentence", *report.CODING_COLUMNS]
    assert (sheet[report.CODING_COLUMNS] == "").all().all()
    steps = pd.DataFrame({"sentences_reported": [3, 0, 0]})
    assert len(report.unreported_steps(steps)) == 2
    assert "2 have no daily report" in report._ladder(steps, 14)
