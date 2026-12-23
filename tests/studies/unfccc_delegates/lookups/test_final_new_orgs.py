import pandas as pd

from ti.studies.unfccc_delegates.lookups import final_new_orgs as F
from ti.studies.unfccc_delegates.lookups import one_pass as OP


def delegates():
    return pd.DataFrame(
        {
            "Home organization": [
                "Ministry of Environment",
                "Acme Oil Ltd",
                "Acme Oil Ltd",
                "Zzyx Qwv",
                "Old Co",
                "",
            ],
            "counted_once": ["True", "True", "False", "True", "True", "True"],
            "match_method": [
                F.NEW[0],
                F.NEW[0],
                F.NEW[0],
                F.NEW[1],
                "same delegation, same organisation as written",
                F.NEW[0],
            ],
            "no_org_reason": ["", "", "", "", "", "blank"],
        }
    )


def table():
    d = delegates()
    return F.rule_table(F.new_rows(d, pd.Series(["Atlantis"] * len(d))))


def test_only_new_rows_with_a_usable_organisation_are_kept():
    t = table()
    assert sorted(t.organisation) == ["Acme Oil Ltd", "Ministry of Environment", "Zzyx Qwv"]
    assert t.key.is_unique and OP.key("Atlantis", "Acme Oil Ltd") in set(t.key)


def test_each_person_is_counted_once():
    t = table().set_index("organisation")
    assert t.loc["Acme Oil Ltd", "delegates_counted_once"] == 1


def test_a_ministry_is_labelled_by_rule_and_not_queued():
    t = table().set_index("organisation")
    assert t.loc["Ministry of Environment", "kind_by_name_rule"] == "public_sector"
    assert t.loc["Ministry of Environment", "search"] == ""
    assert t.loc["Ministry of Environment", "name_rule_confidence"] != ""


def test_business_and_no_kind_are_queued_without_people_or_held_keys():
    t = table()
    q = F.queue(t, held=set())
    assert {r["organisation"] for r in q} == {"Acme Oil Ltd", "Zzyx Qwv"}
    assert all(set(r) == {"key", "delegation", "organisation"} for r in q)
    held = {OP.key("Atlantis", "Zzyx Qwv")}
    assert [r["organisation"] for r in F.queue(t, held)] == ["Acme Oil Ltd"]


def test_batches_of_200():
    rows = [{"key": str(i)} for i in range(450)]
    assert [len(b) for b in F.batches(rows)] == [200, 200, 50]


def test_helper_replies_are_saved_only_for_queued_keys(tmp_path):
    import json

    import pytest

    rows = {"k1": {"key": "k1", "delegation": "Kenya", "organisation": "Acme Ltd"}}
    reply = {
        "case": "k1",
        "organisation": "Someone Else",
        "identified": "no",
        "kind": "unknown",
        "sector": "unknown",
        "fossil": "unknown",
        "renewable": "unknown",
        "url": "",
        "quote": "",
        "note": "",
    }
    saved = F.save_replies([json.dumps(reply), ""], "m", None, rows, set(), tmp_path, None)
    assert (
        len(saved) == 1
        and saved[0]["organisation"] == "Acme Ltd"
        and (tmp_path / "k1.json").exists()
    )
    with pytest.raises(SystemExit):
        F.save_replies([json.dumps(reply)], "m", None, rows, {"k1"}, tmp_path, None)
    with pytest.raises(SystemExit):
        F.save_replies(
            [json.dumps({**reply, "case": "zz"})], "m", None, rows, set(), tmp_path, None
        )
