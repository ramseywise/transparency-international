"""Person search import (person_search): parsing a pasted CSV, the name check, the kind. No network."""
from __future__ import annotations

from analysis import person_search as PS

HEAD = ",".join(PS.COLS)


def row(**kw):
    r = {c: "" for c in PS.COLS}
    r.update(row_id="X-01", employer="Ministry of Environment", confidence="high",
             is_business="no", sector="Government", employer_quote="Ayse Kaya, Director, Ministry")
    r.update(kw)
    return r


def test_parse_undoes_chat_escapes():
    # an old 13-column answer (P, C01-C25): still read, missing columns left blank
    text = ("```csv\n" + ",".join(PS.COLS_V1) + "\\\n"
            '"X-01","Ministry","https\\://example\\.org/a","quote","basis", no,"Government",'
            '"unknown","","","2026-11-30","high","note, with comma"\\\n```')
    got = PS.parse(text)
    assert len(got) == 1
    r = got.iloc[0]
    assert r["employer_url"] == "https://example.org/a"
    assert r["is_business"] == "no"
    assert r["notes"] == "note, with comma"
    assert r["employer_type"] == "" and list(got.columns) == PS.COLS


def test_name_check():
    assert PS.name_found("Ayşe KAYA", "Ayse Kaya, Director")
    # percent-encoded and dotless i in a URL
    assert PS.name_found("Behiç Hatipoğlu", "x https://tr.example.com/in/behiç-hatipoğlu-5")
    # long name whose last word is not in the page: two other words suffice
    assert PS.name_found("Ana Maria Silva Costa Junior", "Ana Maria Silva Costa, adviser")
    # another person's answer (pilot P30): rejected
    assert not PS.name_found("Ali Demir", "Murat Altinyollar, Meteorology")
    # a first name alone is not enough
    assert not PS.name_found("Ali Demir", "Ali Yilmaz")


def test_assess_kind_and_rejections():
    a = PS.assess(row(), "Ayse Kaya", "Türkiye")
    assert a["check"] == "accepted" and a["ps_kind"] == "public_sector"
    assert PS.assess(row(confidence="low"), "Ayse Kaya", "Türkiye")["check"].startswith("rejected")
    assert PS.assess(row(employer="unknown"), "Ayse Kaya", "Türkiye")["check"] == "no employer found"
    assert PS.assess(row(), "Ali Demir", "Türkiye")["check"].startswith("rejected: surname")
    biz = PS.assess(row(employer="Acme Holdings", is_business="yes", sector="Energy"), "Ayse Kaya", "Türkiye")
    assert biz["ps_kind"] == PS.BUSINESS
    # no name rule and the model unsure: accepted, kind left open
    op = PS.assess(row(employer="Kaya Initiative", is_business="unknown", sector=""), "Ayse Kaya", "Türkiye")
    assert op["check"] == "accepted" and op["ps_kind"] == ""


def test_parse_answer_in_parts():
    """An answer given in parts ("continue"): repeated headers and fences are dropped."""
    a = ",".join(row(row_id="X-01").values())
    b = ",".join(row(row_id="X-02").values())
    text = f"```csv\n{HEAD}\n{a}\n```\n```csv\n{HEAD}\n{b}\n```"
    assert list(PS.parse(text)["row_id"]) == ["X-01", "X-02"]


def test_parse_drops_lines_that_are_not_rows():
    """Text pasted around the CSV (wrapper tags, a question) is not a row (C01, 2026-11-30)."""
    a = ",".join(row(row_id="C01-01").values())
    text = f'<pasted_content id="x">\n{HEAD}\n{a}\n</pasted_content id="x">\nis this all 500'
    assert list(PS.parse(text)["row_id"]) == ["C01-01"]


def test_agent_answer_reads_the_csv_from_a_transcript():
    """Claude batches (2026-11-30): the CSV is taken from the agent's newest reply with rows."""
    import json
    a = ",".join(f'"{v}"' for v in row(row_id="C05-01").values())
    msg = lambda t: json.dumps({"message": {"role": "assistant", "content": [{"type": "text", "text": t}]}})
    lines = [msg(f"```csv\n{HEAD}\n{a}\n```"), msg("C05 done")]
    got = PS.agent_answer(lines)
    assert list(PS.parse(got)["row_id"]) == ["C05-01"]
    import pytest
    with pytest.raises(ValueError):
        PS.agent_answer([msg("nothing here")])


def test_new_columns_and_employer_type_kind():
    """T batches (2026-12-01): employer_type gives the kind when no name rule applies; renewable
    and fossil answers are kept as read, with a comma in notes still one field."""
    r = row(row_id="T01-01", employer="Kaya Enerji Yatirimlari", employer_type="Private company",
            is_business="unknown", renewable_link="yes", notes="wind, solar")
    text = "```csv\n" + HEAD + "\n" + ",".join(f'"{v}"' for v in r.values()) + "\n```"
    got = PS.parse(text).iloc[0]
    assert got["renewable_link"] == "yes" and got["notes"] == "wind, solar"
    a = PS.assess(got, "Ayse Kaya", "Türkiye")
    assert a["ps_kind"] == PS.BUSINESS and "employer_type" in a["ps_kind_basis"]
    uni = PS.assess(row(employer="Kaya Lab", employer_type="University or research", sector=""),
                    "Ayse Kaya", "Türkiye")
    assert uni["ps_kind"] == "civil_society_and_other_non_state"
    # a name rule wins over the model's type
    m = PS.assess(row(employer_type="Private company"), "Ayse Kaya", "Türkiye")
    assert m["ps_kind"] == "public_sector"
    # an unlisted type leaves the kind to is_business
    o = PS.assess(row(employer="Kaya Initiative", employer_type="other", is_business="unknown",
                      sector=""), "Ayse Kaya", "Türkiye")
    assert o["ps_kind"] == ""


def test_prompt_lists_the_new_columns():
    text = PS.PROMPT.format(conf=PS.CONFERENCE, cols=",".join(PS.COLS))
    assert ",".join(PS.COLS) in text and "renewable_link" in text and "{" not in text
