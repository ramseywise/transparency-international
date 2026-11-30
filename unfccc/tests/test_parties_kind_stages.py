import pandas as pd

from analysis.parties_kind_stages import by_country, step, tidy


def test_tidy_merges_media_and_blanks():
    assert tidy("media") == "other"
    assert tidy("unknown") == tidy("") == "not_identified"
    assert tidy("public_sector") == "public_sector"


def test_step_keeps_unsearched_apart_from_unknown():
    assert step("not_identified", "not_identified", False) == "not yet searched"
    assert step("not_identified", "not_identified", True) == "searched, still unknown"
    assert step("not_identified", "business_and_commercial", True) == "gap filled by search"
    assert step("public_sector", "public_sector", True) == "identified from list, confirmed"
    assert step("public_sector", "not_identified", True) == "identified from list, changed"
    assert step("public_sector", "public_sector", False) == "identified from list only"


def test_by_country_counts_business_added():
    d = pd.DataFrame({"delegation": ["X", "X", "X"], "badge": ["Party"] * 3,
                      "from_list": ["not_identified", "business_and_commercial", "public_sector"],
                      "after_search": ["business_and_commercial"] * 2 + ["public_sector"]})
    d["step"] = [step(a, b, True) for a, b in zip(d["from_list"], d["after_search"])]
    r = by_country(d).iloc[0]
    assert r["delegates"] == 3
    assert r["list_business_and_commercial"] == 1
    assert r["search_business_and_commercial"] == 2
    assert r["business_added_by_search"] == 1
    assert r["gap filled by search"] == 1
