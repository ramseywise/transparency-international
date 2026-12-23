import pandas as pd

from ti.studies.unfccc_delegates.lookups import one_pass as OP
from ti.studies.unfccc_delegates.rules import outside_kinds as OK

STEP = "organisation search: kind"


def frames():
    rows = pd.DataFrame(
        {
            "delegation": ["A"] * 6,
            "Home organization": ["Gas Co", "riyadh", "Nobody", "Ministry", "Guard", "Oil Co"],
            "Department": ["", "MoEn", "", "", "", ""],
        }
    )
    full = pd.DataFrame(
        {
            "kind_counted": ["", "", "", "public_sector", "", "unknown"],
            "kind_counted_from": "",
            "org_fossil_result": ["", "", "", "", "", "tier"],
            "case": "",
            "role_rule": "",
            "next_step": [STEP, STEP, STEP, "", "excluded from search: security", STEP],
        }
    )
    return full, rows


def test_own_look_up_comes_before_the_outside_model():
    full, rows = frames()
    ext = {("A", "gas co"): ("media", "https://e.org", "q", OK.OUTSIDE)}
    own = {("A", "gas co"): ("business_and_commercial", "https://x.org", "q", OK.LOOKED_UP)}
    assert OK.apply(full, rows, {}, own, ext)["kind_outside"][0] == "business_and_commercial"
    none = {("A", "gas co"): OK._entry("", "", "", OK.LOOKED_UP)}
    assert OK.apply(full, rows, {}, none, ext)["kind_outside_source"][0] == OK.OUTSIDE


def test_a_kind_needs_a_page_and_a_quote():
    assert OK._entry("intergovernmental", "u", "q", OK.LOOKED_UP)[0] == "other"
    assert OK._entry("media", "u", "", OK.LOOKED_UP) == ("", "", "", OK.NOT_FOUND)


def test_never_searched_queue_and_find():
    o = pd.DataFrame(
        {
            "delegation": ["Aland", "Aland", "Bland", "Bland"],
            "organisation": ["TVM", "Big Body", "Aland", "Searched"],
            "delegates": ["1", "4", "2", "3"],
            "kind_final": ["unknown"] * 4,
            "case": ["", "", "", "W1-1"],
            "next_step": [STEP] * 4,
        }
    )
    q, out = OP.never_searched(o)
    assert q["organisation"].tolist() == ["Big Body", "TVM"]
    assert out["organisation"].tolist() == ["Aland"]
    assert OP.find(o, OP.key("Aland", "tvm"))["organisation"] == "TVM"


def test_a_ruling_is_read_with_no_page(tmp_path):
    p = tmp_path / "readings.json"
    p.write_text('{"ruled": {"X|union of towns": {"kind": "public_sector"}}}')
    assert OK.ruled(p) == {("X", "union of towns"): ("public_sector", "", "", OK.RULING)}
