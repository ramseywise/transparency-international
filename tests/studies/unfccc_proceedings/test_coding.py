"""Hand-coded tables: who assigned each label, the Bulletin counts, and the party-groups table."""

import pandas as pd
import pytest

from ti import layout
from ti.studies.unfccc_proceedings import coding, group_statements, groups


def coded(**columns):
    base = {
        "meeting": ["COP31", "COP31", "COP31", "SB64"],
        "source_paragraph": ["p1", "p1", "p2", "p9"],
        "actor": ["AOSIS", "Fiji", "Norway", "Fiji"],
        "on_behalf_of": ["", "", "", "AOSIS"],
        "tie_with": ["", "", "", ""],
        "assigned_by": ["person:C1", "person:C2", "rule:named-in-heading", "person:C1"],
    }
    return pd.DataFrame({**base, **columns})


@pytest.mark.parametrize(
    "value",
    ["", None, "RW", "person:RW", "person:c1", "person:C0", "model:claude", "rule:", "C1", "llm"],
)
def test_a_label_that_does_not_say_who_assigned_it_is_refused(value):
    table = coded(assigned_by=["person:C1", value, "rule:x", "person:C1"])
    for name in coding.TABLES:
        with pytest.raises(coding.NotAccepted) as e:
            coding.accept(table, name)
        assert "rows 2" in str(e.value)
        assert value is None or value == "" or value not in str(e.value).split("(rows")[1]


def test_a_table_without_the_column_is_refused_and_a_good_one_accepted():
    with pytest.raises(coding.NotAccepted, match="no assigned_by column"):
        coding.accept(coded().drop(columns="assigned_by"), "positions")
    with pytest.raises(coding.NotAccepted):
        coding.enb_grid(coded().drop(columns="assigned_by"))
    assert len(coding.accept(coded(), "enb-coded")) == 4
    with pytest.raises(coding.NotAccepted, match="not a hand-coded table"):
        coding.accept(coded(), "other")


def test_the_grid_has_a_zero_for_every_meeting_and_actor_and_shares_per_meeting():
    grid = coding.enb_grid(coded(), meetings=["SB65"], actors=["Chile"])
    assert len(grid) == 3 * 4  # 3 meetings × 4 actors, coded or not
    cell = grid.set_index(["meeting", "actor"])
    assert cell.loc[("COP31", "Fiji"), "acts"] == 1 and cell.loc[("SB64", "Norway"), "acts"] == 0
    assert cell.loc[("COP31", "Fiji"), "share_of_meeting"] == pytest.approx(1 / 3)
    assert cell.loc[("SB64", "Fiji"), "share_of_meeting"] == 1.0
    assert cell.loc["SB65", "share_of_meeting"].isna().all()  # no coded act: no share, not 0
    assert grid.groupby("meeting")["share_of_meeting"].sum().round(9).tolist() == [1.0, 1.0, 0.0]


def test_a_symmetric_tie_is_counted_once():
    table = coded(
        actor=["AOSIS", "LDC", "AOSIS", "LDC"],
        tie_with=["LDC", "AOSIS", "LDC", "LDC"],
        meeting=["COP31"] * 4,
        source_paragraph=["p1", "p1", "p2", "p3"],
    )
    got = coding.ties(table)
    # p1 coded from both sides is one tie, p2 a second; LDC with itself is none
    assert got.to_dict("records") == [{"meeting": "COP31", "a": "AOSIS", "b": "LDC", "ties": 2}]


def test_members_speaking_in_their_own_name_are_pooled_beside_the_group():
    membership = pd.DataFrame({"group": ["AOSIS", "G-77 and China"], "member": ["Fiji", "Fiji"]})
    out = coding.with_members_individually(coded(), membership)
    made = out[out["constructed"]]
    # Fiji's own-name row counts under both of its groups; its row on behalf of AOSIS does not
    assert sorted(made["actor"]) == [
        "members of AOSIS individually",
        "members of G-77 and China individually",
    ]
    assert set(made["source_paragraph"]) == {"p1"}
    assert len(out[~out["constructed"]]) == 4
    grid = coding.enb_grid(out).set_index(["meeting", "actor"])
    assert grid.loc[("COP31", "AOSIS"), "acts"] == 1
    assert grid.loc[("COP31", "members of AOSIS individually"), "acts"] == 1


BLOCS = pd.DataFrame(
    {
        "delegation": [
            "Brazil",
            "India",
            "Iran (Islamic Republic of)",
            "Republic of Korea",
            "Atlantis",
        ],
        "bloc": ["BASIC", "BASIC", "LLDC", "EIG", "EIG"],
        "source_id": ["s"] * 5,
        "retrieved": ["2026-12-04"] * 5,
        "url": ["https://example.org/list"] * 5,
        "basis": [
            "member list on the page",
            "member list on the page",
            "UNFCCC page names no members; taken as the UN list",
            "member list on the page",
            "member list on the page",
        ],
    }
)


def test_the_groups_table_keeps_a_name_it_cannot_resolve_and_marks_an_unverified_list(monkeypatch):
    monkeypatch.setattr(groups, "EXPECTED", {"BASIC": 2, "LLDC": 1, "EIG": 2})
    table = groups.build(BLOCS)
    assert list(table.columns) == groups.COLUMNS and len(table) == 5
    by_member = table.set_index("member")
    assert by_member.loc["Brazil", "iso3"] == "BRA"
    assert by_member.loc["Iran (Islamic Republic of)", "iso3"] == "IRN"
    assert by_member.loc["Republic of Korea", "iso3"] == "KOR"
    assert by_member.loc["Atlantis", "iso3"] == "" and groups.unresolved(table) == ["Atlantis"]
    assert by_member.loc["Iran (Islamic Republic of)", "list_status"] == "list not verified"
    assert by_member.loc["Brazil", "list_status"] == "sourced list"
    assert set(table["date_read"]) == {"2026-12-04"}
    assert groups.check(table) == []


def test_the_approval_names_who_and_when_and_covers_only_the_lists_it_was_given_for():
    got = set(groups.build(BLOCS)["approved"])
    assert got == {"yes (Ramsey, 2026-12-26; lists of 2026-12-09)"}
    # a list read on another day was never reviewed, so it is not approved
    later = groups.build(BLOCS, lists_of="2027-01-15")
    assert set(later["approved"]) == {"no"} and len(group_statements.approved(later)) == 0


def test_a_list_whose_count_differs_from_the_expected_count_fails(monkeypatch):
    monkeypatch.setattr(groups, "EXPECTED", {"BASIC": 2, "LLDC": 1, "EIG": 2})
    table = groups.build(BLOCS[BLOCS["delegation"] != "India"])
    assert groups.check(table) == ["BASIC: 1 members, 2 expected"]
    no_source = BLOCS.assign(url=[None, *BLOCS["url"][1:]])
    assert groups.check(groups.build(no_source)) == ["BASIC: a row has no source or no date"]
    decided = no_source.assign(
        source_id=["decision 2026-12-04 (4)", "s", "s", "s", "s"],
        retrieved=[None, *BLOCS["retrieved"][1:]],
    )
    table = groups.build(decided)
    assert groups.check(table) == []
    assert table.set_index("member").loc["Brazil", "date_read"] == "2026-12-04"
    monkeypatch.setattr(groups, "EXPECTED", {"BASIC": 2, "LLDC": 1})
    assert "EIG: no expected count on record" in groups.check(groups.build(BLOCS))


def test_the_lists_held_here_have_their_expected_counts():
    source = layout.STUDY / groups.BLOCS
    if not source.exists():
        pytest.skip("the membership lists are private data and are not in this checkout")
    table = groups.build(pd.read_csv(source))
    assert groups.check(table) == []
    assert set(table["group"]) == set(groups.EXPECTED)
    assert not table["member"].isna().any() and len(table) == sum(groups.EXPECTED.values())


MEMBERSHIP = pd.DataFrame(
    {
        "group": ["AOSIS", "G-77 and China", "LMDC"],
        "member": ["Fiji", "Fiji", "India"],
        "approved": ["yes (x, 2026-12-26; lists of 2026-12-09)"] * 2 + ["no"],
    }
)


def test_group_statements_reports_the_group_and_its_members_individually():
    rows = coded(
        actor=["AOSIS", "Fiji", "India", "Fiji"],
        on_behalf_of=["", "", "LMDC", "AOSIS"],
    )
    got = group_statements.count(rows, MEMBERSHIP, meetings=["SB65"])
    # 3 meetings × 2 approved groups × 2 actors; the group that is not approved is not counted
    assert len(got) == 3 * 2 * 2 and set(got["group"]) == {"AOSIS", "G-77 and China"}
    cell = got.set_index(["meeting", "actor"])
    assert cell.loc[("COP31", "AOSIS"), "acts"] == 1  # the group named as the actor
    assert cell.loc[("SB64", "AOSIS"), "acts"] == 1  # Fiji on its behalf: the group's, not Fiji's
    assert cell.loc[("SB64", "members of AOSIS individually"), "acts"] == 0
    assert cell.loc[("COP31", "members of AOSIS individually"), "acts"] == 1
    assert cell.loc[("COP31", "members of G-77 and China individually"), "acts"] == 1
    assert cell.loc[("COP31", "G-77 and China"), "acts"] == 0
    assert cell.loc[("COP31", "AOSIS"), "share_of_meeting"] == pytest.approx(1 / 3)
    assert (
        cell.loc["SB65", "share_of_meeting"].isna().all() and (cell.loc["SB65", "acts"] == 0).all()
    )
    assert set(got["kind"]) == {"the group", "members individually"}

    delivered = group_statements.delivered_by(rows, MEMBERSHIP)
    assert delivered.to_dict("records") == [
        {"meeting": "SB64", "group": "AOSIS", "delivered_by": "Fiji", "statements": 1}
    ]
    assert group_statements.not_counted(rows, MEMBERSHIP) == {
        "spoken_for_but_not_an_approved_group": ["LMDC"],
        "own_name_actors_in_no_approved_list": [],
    }


def test_group_statements_cuts_by_session_type_and_refuses_an_unsigned_table():
    rows = coded(session_type=["opening plenary", "contact group", "contact group", "closing"])
    got = group_statements.count(rows, MEMBERSHIP, session_types=["opening plenary"])
    assert got["acts"].sum() == 1 and set(got["meeting"]) == {"COP31"}
    with pytest.raises(coding.NotAccepted, match="session_type"):
        group_statements.count(coded(), MEMBERSHIP, session_types=["opening plenary"])
    with pytest.raises(coding.NotAccepted):
        group_statements.count(coded(assigned_by=["model:x"] * 4), MEMBERSHIP)


def test_group_statements_writes_both_tables_and_says_what_is_missing(tmp_path):
    with pytest.raises(FileNotFoundError, match="party-groups"):
        group_statements.run(tmp_path)
    lists = tmp_path / groups.OUT
    lists.parent.mkdir(parents=True)
    MEMBERSHIP.to_csv(lists, index=False)
    with pytest.raises(FileNotFoundError, match="People code them"):
        group_statements.run(tmp_path)
    source = tmp_path / group_statements.CODED
    source.parent.mkdir(parents=True)
    coded(actor=["AOSIS", "Fiji", "Norway", "Fiji"]).to_csv(source, index=False)
    out = group_statements.run(tmp_path)
    assert out["groups"] == 2 and out["meetings"] == 2 and out["rows"] == 8
    assert out["own_name_actors_in_no_approved_list"] == ["Norway"]
    written = pd.read_csv(tmp_path / group_statements.OUT)
    assert written["acts"].sum() == 4  # AOSIS twice, Fiji alone under each of its two groups
    assert len(pd.read_csv(tmp_path / group_statements.DELIVERED)) == 1


def test_the_command_line_works_in_the_workspace_where_the_data_is(monkeypatch, capsys):
    from ti.studies.unfccc_proceedings import __main__ as cli

    seen = {}
    monkeypatch.setattr(groups, "run", lambda study: seen.setdefault("study", study) and {})
    assert cli.main(["groups"]) == 0
    assert seen["study"] == layout.STUDY
    monkeypatch.setattr(group_statements, "run", lambda study: {"step": "group-statements"})
    assert cli.main(["group-statements"]) == 0
    assert "group-statements" in capsys.readouterr().out
