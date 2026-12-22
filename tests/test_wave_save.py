"""Saving agent records from transcripts, and the input helpers for a wave. Invented data only."""
import json

import pandas as pd

from analysis import wave_inputs as wi
from analysis.wave_save import check_evidence, final_text, parse, record_text, tokens


def _line(content, usage=None, mid="m1"):
    msg = {"role": "assistant", "content": content, "id": mid}
    if usage:
        msg["usage"] = usage
    return json.dumps({"message": msg})


def test_final_text_prefers_handback():
    lines = [_line([{"type": "text", "text": "draft"}]),
             _line([{"type": "tool_use", "name": "SubagentHandback", "input": {"message": "final"}}])]
    assert final_text(lines) == "final"


def test_final_text_last_text_reply():
    lines = [_line([{"type": "text", "text": "first"}]), _line([{"type": "text", "text": "last"}]),
             json.dumps({"message": {"role": "user", "content": "x"}})]
    assert final_text(lines) == "last"


def test_record_text_skips_short_handback():
    lines = [_line([{"type": "text", "text": '{"case": "X1", "status": "confident"}'}]),
             _line([{"type": "tool_use", "name": "SubagentHandback", "input": {"message": "X1 confident"}}])]
    assert final_text(lines) == "X1 confident"
    assert parse(record_text(lines)) == {"case": "X1", "status": "confident"}


def test_record_text_without_json_asks_for_the_record():
    import pytest
    lines = [_line([{"type": "text", "text": "X1 confident"}])]
    with pytest.raises(ValueError, match="ask the agent for its record"):
        record_text(lines)
    with pytest.raises(ValueError, match="no text reply"):
        final_text([json.dumps({"message": {"role": "user", "content": "x"}})])


def test_parse_strips_fence_and_prose():
    assert parse('Here:\n```json\n{"a": 1}\n```') == {"a": 1}


def test_tokens_counts_each_message_once():
    u = {"input_tokens": 10, "output_tokens": 5}
    lines = [_line([], u, "a"), _line([], u, "a"), _line([], {"input_tokens": 20}, "b")]
    assert tokens(lines) == {"context_at_end": 20, "processed_incl_cache_reads": 35}


def _rec(**kw):
    base = {"parent": {}, "fossil_checks": {}, "status_note": None, "pages_opened": [],
            "activity": {"text": None, "source_url": None},
            "fossil_search": {"queries": ["x oil", "x gas", "x coal", "x fossil"], "result": "no mention found"}}
    return base | kw


def test_reason_with_explanation_is_split():
    r = _rec(status="abstained", status_reason="Nothing found. Three searches returned no page.")
    flags = check_evidence(r)
    assert r["status_reason"] == "nothing found"
    assert r["status_note"] == "Three searches returned no page."
    assert flags == ["status_reason split: explanation moved to status_note"]


def test_split_keeps_existing_note():
    r = _rec(status="abstained", status_reason="could be several entities: two bodies",
             status_note="see searches")
    check_evidence(r)
    assert r["status_note"] == "two bodies see searches"


def test_exact_reason_unchanged():
    r = _rec(status="uncertain", status_reason="match in doubt")
    assert check_evidence(r) == [] and r["status_reason"] == "match in doubt"


def test_unknown_reason_flagged_not_changed():
    r = _rec(status="failed", status_reason="the site was slow")
    assert check_evidence(r) == ["status_reason not in the fixed list"]
    assert r["status_reason"] == "the site was slow"


def test_reason_on_confident_flagged():
    assert check_evidence(_rec(status="confident", status_reason="x")) == [
        "status_reason given for status 'confident'"]


def test_missing_fields_flagged_not_filled():
    r = {"status": "confident", "status_reason": None}
    flags = check_evidence(r)
    assert "missing field: parent" in flags and "missing field: pages_opened" in flags
    assert "parent" not in r


def test_ngo_match_by_acronym():
    index = {wi._norm("Example Forum"): {"official_name": "Example Forum (EXF)"},
             wi._norm("EXF"): {"official_name": "Example Forum (EXF)"}}
    assert wi.ngo_match(["nobody", " exf "], index)["matched_spelling"] == " exf "
    assert wi.ngo_match(["nobody"], index) is None


def test_new_org_ids_excludes_earlier_waves(monkeypatch):
    d = pd.DataFrame({"nominated_by_clean": ["A", "B", "B", "C"],
                      "org_id": ["o1", "o1", "o2", "o3"]})
    monkeypatch.setattr(wi.bp, "DONE", {"A"})
    monkeypatch.setattr(wi.bp, "by_delegation", lambda d: d)
    monkeypatch.setattr(wi.bp, "wave_of", lambda _: {"B": 1, "C": 2})
    assert wi.new_org_ids(d, 1) == ["o2"]
    assert wi.new_org_ids(d, 2) == ["o3"]


def test_fossil_search_needs_queries_and_a_fixed_result():
    r = _rec(status="confident", status_reason=None,
             fossil_search={"queries": [], "result": "none"})
    assert check_evidence(r) == ["fossil_search: no queries recorded",
                                 "fossil_search: result not in the fixed list"]


def test_early_stop_accepted_unless_energy_word():
    stop = dict(status="confident", status_reason=None,
                status_note="stopped after identification: non-business body",
                fossil_search={"queries": [], "result": "no mention found"})
    assert check_evidence(_rec(name_as_written="Ministry of Foreign Affairs",
                               matched_entity="Ministry of Foreign Affairs", **stop)) == []
    flags = check_evidence(_rec(name_as_written="Ministry of Environment and Energy",
                                matched_entity="Ministry of Environment and Energy", **stop))
    assert flags and "search again" in flags[0]


def test_early_stop_ignores_register_wording_in_matched_entity():
    stop = dict(status="confident", status_reason=None,
                status_note="stopped after identification: non-business body",
                fossil_search={"queries": [], "result": "no mention found"})
    for entity in ["Example vzw (enterprise number 0123.456.789)",
                   "Example Trade Union Confederation",
                   "Example public-utility foundation"]:
        assert check_evidence(_rec(name_as_written="Example", matched_entity=entity, **stop)) == []
    flags = check_evidence(_rec(name_as_written="Example",
                                matched_entity="Example Energy Agency (enterprise number 1)", **stop))
    assert flags and "search again" in flags[0]


def test_activity_code_needs_a_known_system_and_a_page():
    ok = {"text": "t", "source_url": "u", "register_id": "123456789",
          "code": {"system": "NAF", "value": "35.11Z", "source_url": "r"}}
    assert check_evidence(_rec(status="confident", status_reason=None, activity=ok)) == []
    bad = ok | {"code": {"system": "SIC", "value": "4911", "source_url": None}}
    assert check_evidence(_rec(status="confident", status_reason=None, activity=bad)) == [
        "activity.code: system not in the fixed list", "activity.code: no source page"]
    empty = ok | {"code": {"system": "NACE | NAF | ATECO | WZ", "value": None, "source_url": None}}
    assert check_evidence(_rec(status="confident", status_reason=None, activity=empty)) == []


def test_activity_code_from_an_italian_copy_site_is_flagged():
    act = {"text": "t", "source_url": "u", "register_id": "01234567890",
           "code": {"system": "ATECO", "value": "35.11.00", "version": "ATECO 2007",
                    "source_url": "https://www.ufficiocamerale.it/x/y"}}
    assert check_evidence(_rec(status="confident", status_reason=None, activity=act)) == [
        "activity.code: copied from a site that republishes register data"]


def test_search_budget_mention_is_flagged_but_a_slow_page_is_not():
    r = _rec(status="confident", status_reason=None,
             status_note="Two fossil queries not run: web search budget exhausted.")
    assert check_evidence(r) == ["search budget: the agent reports running out of searches"]
    ok = _rec(status="confident", status_reason=None,
              status_note="The safety check on one site was rate-limited once, then opened.")
    assert check_evidence(ok) == []
    budgetary = _rec(status="confident", status_reason=None,
                     status_note="Searches of the budgetary annex found no fossil mention.")
    assert check_evidence(budgetary) == []


def test_fossil_search_not_checked_when_abstained():
    r = _rec(status="abstained", status_reason="nothing found",
             fossil_search={"queries": [], "result": None})
    assert check_evidence(r) == []


def test_save_sets_org_id_to_case_and_flags_a_garbled_one(tmp_path, monkeypatch):
    from analysis import wave_save
    monkeypatch.setattr(wave_save, "BASE", tmp_path)
    (tmp_path / "wave9").mkdir()
    (tmp_path / "wave9" / "inputs.json").write_text("[]")
    rec = {"org_id": "W9-the001", "attributes": {}, "status": "confident"}
    t = tmp_path / "t.output"
    t.write_text(_line([{"type": "text", "text": json.dumps(rec)}]) + "\n")
    out, saved, _ = wave_save.save(9, "classified", "W9-001", t, "sonnet")
    assert saved["org_id"] == saved["case"] == "W9-001"
    assert any("W9-the001" in f for f in saved["save_checks"])


def test_wave5_national_codes_accepted_and_copy_sites_flagged():
    ok = {"text": "t", "source_url": "u", "register_id": "12345678",
          "code": {"system": "DB07", "value": "351100", "version": "DB07",
                   "source_url": "https://datacvr.virk.dk/x"}}
    assert check_evidence(_rec(status="confident", status_reason=None, activity=ok)) == []
    copy = ok | {"code": ok["code"] | {"source_url": "https://www.proff.dk/x"}}
    assert check_evidence(_rec(status="confident", status_reason=None, activity=copy)) == [
        "activity.code: copied from a site that republishes register data"]


def test_rerun_keeps_the_earlier_attempt(tmp_path, monkeypatch):
    """A rerun after a search-limit failure (wave 13, 2026-11-30) moves the old record aside."""
    from analysis import wave_save
    monkeypatch.setattr(wave_save, "BASE", tmp_path)
    (tmp_path / "wave9").mkdir()
    (tmp_path / "wave9" / "inputs.json").write_text("[]")
    t = tmp_path / "t.output"
    for status in ("failed", "confident"):
        rec = {"org_id": "W9-001", "attributes": {}, "status": status}
        t.write_text(_line([{"type": "text", "text": json.dumps(rec)}]) + "\n")
        out, saved, _ = wave_save.save(9, "classified", "W9-001", t, "sonnet")
    old = list((out.parent / "superseded").glob("W9-001.*.json"))
    assert len(old) == 1 and json.loads(old[0].read_text())["status"] == "failed"
    assert json.loads(out.read_text())["status"] == "confident" and "supersedes" in saved
