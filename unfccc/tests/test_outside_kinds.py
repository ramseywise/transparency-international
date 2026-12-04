import pandas as pd

from analysis import final_dataset as F
from analysis import one_pass as OP
from analysis import outside_kinds as OK

STEP = "organisation search: kind"


def frames():
    rows = pd.DataFrame({
        "delegation": ["A"] * 6,
        "Home organization": ["Gas Co", "riyadh", "Nobody", "Ministry", "Guard", "Oil Co"],
        "Department": ["", "MoEn", "", "", "", ""]})
    full = pd.DataFrame({
        "kind_counted": ["", "", "", "public_sector", "", "unknown"], "kind_counted_from": "",
        "org_fossil_result": ["", "", "", "", "", "tier"], "case": "", "role_rule": "",
        "next_step": [STEP, STEP, STEP, "", "excluded from search: security", STEP]})
    return full, rows


def test_fills_only_open_rows_and_marks_the_looked_up():
    full, rows = frames()
    biz = (F.BUSINESS, "https://x.org", "q", OK.LOOKED_UP)
    op = {("A", n): biz for n in ("gas co", "ministry", "guard", "oil co")}
    op[("A", "nobody")] = OK._entry("", "", "", OK.LOOKED_UP)
    w17 = {("A", "moen"): ("public_sector", "https://m.org", "q", OK.LOOKED_UP)}
    t = OK.apply(full, rows, w17, op, {})
    assert t["kind_counted"].tolist() == [F.BUSINESS, "public_sector", "", "public_sector", "",
                                          "unknown"]
    assert t["next_step"].tolist()[:3] == [OK.FOUND_STEP, "", OK.NOT_FOUND_STEP]
    assert F.identified_by(t).tolist()[:3] == ["2 identified by web search"] * 2 + [
        "3 searched, still unknown"]
    assert t["kind_outside"].tolist()[3:] == ["", "", ""]


def test_own_look_up_comes_before_the_outside_model():
    full, rows = frames()
    ext = {("A", "gas co"): ("media", "https://e.org", "q", OK.OUTSIDE)}
    own = {("A", "gas co"): (F.BUSINESS, "https://x.org", "q", OK.LOOKED_UP)}
    assert OK.apply(full, rows, {}, own, ext)["kind_outside"][0] == F.BUSINESS
    none = {("A", "gas co"): OK._entry("", "", "", OK.LOOKED_UP)}
    assert OK.apply(full, rows, {}, none, ext)["kind_outside_source"][0] == OK.OUTSIDE


def test_a_kind_needs_a_page_and_a_quote():
    assert OK._entry("intergovernmental", "u", "q", OK.LOOKED_UP)[0] == "other"
    assert OK._entry("media", "u", "", OK.LOOKED_UP) == ("", "", "", OK.NOT_FOUND)


def test_never_searched_queue_and_find():
    o = pd.DataFrame({
        "delegation": ["Aland", "Aland", "Bland", "Bland"],
        "organisation": ["TVM", "Big Body", "Aland", "Searched"], "delegates": ["1", "4", "2", "3"],
        "kind_final": ["unknown"] * 4, "case": ["", "", "", "W1-1"], "next_step": [STEP] * 4})
    q, out = OP.never_searched(o)
    assert q["organisation"].tolist() == ["Big Body", "TVM"]
    assert out["organisation"].tolist() == ["Aland"]
    assert OP.find(o, OP.key("Aland", "tvm"))["organisation"] == "TVM"


def test_a_ruling_is_read_with_no_page(tmp_path):
    p = tmp_path / "readings.json"
    p.write_text('{"ruled": {"X|union of towns": {"kind": "public_sector"}}}')
    assert OK.ruled(p) == {("X", "union of towns"): ("public_sector", "", "", OK.RULING)}
