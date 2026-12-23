import json

import pandas as pd
import pytest

from ti.studies.unfccc_delegates.lookups import one_pass as OP


def orgs():
    return pd.DataFrame({
        "delegation": ["A", "A", "B", "B", "B"],
        "organisation": ["Gas Co", "Small Co", "Ministry", "Wind Co", "Known Co"],
        "delegates": ["5", "1", "9", "3", "7"],
        "kind_final": ["business_and_commercial", "business_and_commercial", "public_sector", "business_and_commercial", "business_and_commercial"],
        "fossil_final": ["unknown", "unknown", "", "unknown", "tier: tier_1"]})


def test_queue_is_business_unknown_largest_first_above_the_cut():
    q = OP.queue(orgs())
    assert q["organisation"].tolist() == ["Gas Co", "Wind Co"]      # no ministry, none settled
    assert OP.queue(orgs(), 1)["organisation"].tolist() == ["Gas Co", "Wind Co", "Small Co"]
    assert q["key"].is_unique and q["key"][0] == OP.key("A", "gas  co")


def test_queue_leaves_out_banks_and_consultancies_that_a_search_cannot_settle():
    o = orgs().assign(sector_final=["64-66", "", "", "D35.1", ""])
    assert OP.queue(o)["organisation"].tolist() == ["Wind Co"]


def test_clean_gives_no_claim_without_a_quote_or_an_identity():
    full = {"identified": "yes", "fossil": "tier_1", "renewable": "yes", "url": "https://x.org",
            "quote": "produces oil", "kind": "business_and_commercial", "sector": "oil"}
    assert OP.clean(full)["fossil"] == "tier_1"
    assert OP.clean(full | {"quote": ""})["fossil"] == "unknown"
    assert OP.clean(full | {"identified": "no"})["renewable"] == "unknown"
    assert OP.clean(full | {"fossil": "tier_9"})["fossil"] == "unknown"


def test_save_checks_the_quote_on_the_page(tmp_path, monkeypatch):
    from ti.tools.web import pages
    monkeypatch.setattr(pages, "fetch", lambda url, client, cache=None: {
        "ok": url != "https://down.org", "text": "We produce oil and gas in three countries."})
    row = {"key": "k1", "delegation": "A", "organisation": "Gas Co"}
    reply = {"identified": "yes", "fossil": "tier_1", "renewable": "no", "url": "https://x.org",
             "quote": "produce oil and gas", "kind": "business_and_commercial", "sector": "oil and gas"}
    out = OP.save(row, reply, "sonnet", "0.22", None, tmp_path, None, "2026-12-03")
    assert out["check"] == OP.ON_PAGE and out["model"] == "sonnet"
    assert json.loads((tmp_path / "k1.json").read_text())["codebook_version"] == "0.22"
    assert OP.save(row, reply | {"quote": "sells solar panels"}, "sonnet", "0.22", None,
                   tmp_path, None, "2026-12-03")["check"] == OP.NOT_ON_PAGE
    assert OP.save(row, reply | {"url": "https://down.org"}, "sonnet", "0.22", None, tmp_path,
                   None, "2026-12-03")["check"] == OP.NOT_OPENED


def test_held_for_review():
    from ti.studies.unfccc_delegates.lookups.one_pass import held_for_review
    done = {"a": {"fossil": "tier_2"}, "b": {"fossil": "tier_2"}, "c": {"fossil": "tier_1"}}
    out = held_for_review(done, {"a": "all", "b": "fossil"})
    assert out == {"b": {"fossil": "unknown"}, "c": {"fossil": "tier_1"}}


class _Msg:
    def __init__(self, text, stop="end_turn"):
        self.content = [type("B", (), {"type": "text", "text": text})()]
        self.stop_reason, self.usage = stop, None


class _Api:
    """A fake Anthropic client: records each request and answers from a table by case key."""
    def __init__(self, answers):
        self.answers, self.sent = answers, []
        self.messages = self

    def create(self, **params):
        self.sent.append(params)
        k = params["messages"][0]["content"].split("\n")[0].split()[-1]
        a = self.answers[k]
        return a if isinstance(a, _Msg) else _Msg(json.dumps(a))


def test_run_saves_checked_records_and_never_sends_a_held_or_saved_key(tmp_path, monkeypatch):
    from ti.tools.web import llm, pages
    monkeypatch.setattr(pages, "fetch", lambda url, client, cache=None: {
        "ok": True, "text": "We produce oil and gas."})
    rows = [{"key": k, "delegation": "A", "organisation": k} for k in ("k1", "k2", "k3", "k4")]
    (tmp_path / "k3.json").write_text("{}")                                   # already saved
    api = _Api({"k1": {"identified": "yes", "fossil": "tier_1", "renewable": "no",
                       "url": "https://x.org", "quote": "produce oil and gas", "kind": "business_and_commercial"},
                "k4": _Msg("", "refusal")})
    out = OP.run(rows, api, None, llm.Usage(), "claude-sonnet-5-5", "0.22", tmp_path, None,
                 held={"k2"}, workers=1)
    sent = [p["messages"][0]["content"] for p in api.sent]
    assert [s.split("\n")[0] for s in sent] == ["case: k1", "case: k4"]      # not k2, not k3
    assert out[0]["check"] == OP.ON_PAGE and out[0]["client"] == "Anthropic API"
    # a refusal is a failed look-up, not a negative: nothing saved, so the key runs again
    assert out[1] == {"key": "k4", "error": "NoAnswer: the model refused this case"}
    assert not (tmp_path / "k4.json").exists()
    assert api.sent[0]["tools"] == OP.API_TOOLS and api.sent[0]["model"] == "claude-sonnet-5-5"
    assert "Never search for or return a person's name" in api.sent[0]["system"][0]["text"]


def test_run_saves_nothing_when_the_api_fails(tmp_path):
    from ti.tools.web import llm

    class Down:
        messages = property(lambda self: self)
        def create(self, **params):
            raise RuntimeError("overloaded")

    out = OP.run([{"key": "k1", "delegation": "A", "organisation": "X"}], Down(), None,
                 llm.Usage(), "m", "0.22", tmp_path, None, held=set(), workers=1)
    assert "error" in out[0] and not (tmp_path / "k1.json").exists()      # retried next run


def test_plan_sorts_keys_and_the_held_file_holds_block_7():
    o = orgs()
    k = [OP.key(d, n) for d, n in zip(o["delegation"], o["organisation"], strict=False)]
    p = OP.plan([k[0], {"key": k[1]}, "nokey0000000", k[0]], o, OP.RECORDS / "none", {k[1]})
    assert [r["organisation"] for r in p["todo"]] == ["Gas Co"]
    assert p["held"] == [k[1]] and p["missing"] == ["nokey0000000"]
    if not (OP.DIR / "blocks" / "block7.json").exists():
        pytest.skip("the held-keys files are private data and are not here")
    held = OP.held_keys()
    assert {"a5d2392ca826", "c3d57364d597"} <= held
    assert set(json.loads((OP.DIR / "blocks" / "block7.json").read_text())) <= held


def test_save_still_says_claude_code_by_default(tmp_path):
    rec = OP.save({"key": "k", "delegation": "A", "organisation": "X"}, {}, "m", "0.22", None,
                  tmp_path, None, "2026-12-07")
    assert rec["client"] == "Claude Code"


def test_one_pass_uses_the_study_wide_page_cache():
    from ti.tools.web import page_cache
    assert OP.PAGES == page_cache.STUDY / "data" / "processed" / "pages"
    assert OP.PAGES == OP.ROOT / "data" / "processed" / "pages"


def test_plan_takes_an_entry_that_carries_its_own_name_but_only_with_its_own_key():
    o = orgs()
    good = {"key": OP.key("Kenya", "Old Oil Ltd"), "delegation": "Kenya", "organisation": "Old Oil Ltd"}
    bad = {"key": "nokey0000001", "delegation": "Kenya", "organisation": "Other Ltd"}
    p = OP.plan([good, bad], o, OP.RECORDS / "none", set())
    assert [r["organisation"] for r in p["todo"]] == ["Old Oil Ltd"]
    assert p["missing"] == ["nokey0000001"]


def test_the_general_tool_serves_another_study(tmp_path, monkeypatch):
    """ti.tools.web.one_pass knows no study: the prompt, the fields and the folder are the caller's."""
    from ti.tools.web import llm, pages
    from ti.tools.web import one_pass as tool
    monkeypatch.setattr(pages, "fetch", lambda url, client, cache=None: {"ok": True, "text": "Founded in 1999."})
    agent = tmp_path / "agent.md"
    agent.write_text("---\nmodel: sonnet\n---\nFind the founding year.")
    system = tool.system_prompt(agent)
    api = _Api({"a1": {"year": "1999", "url": "https://x.org", "quote": "founded in 1999"}})

    def one(row):
        reply = tool.ask(f"case: {row['key']}", api, llm.Usage(), "m", system)
        check = tool.check(reply["url"], reply["quote"], None, None)
        return tool.write(tmp_path / "records", row["key"], {"key": row["key"], **reply, "check": check})

    out = tool.run_all([{"key": "a1"}, {"key": "held"}], one, tmp_path / "records", {"held"}, workers=1)
    assert [r["key"] for r in out] == ["a1"] and out[0]["check"] == pages.ON_PAGE
    assert api.sent[0]["system"][0]["text"] == "Find the founding year."
    assert tool.load(tmp_path / "records")["a1"]["year"] == "1999"
    assert tool.check("https://x.org", "", None, None) == ""
    assert pages.check_quote("anything", {"ok": False}) == pages.NOT_OPENED


def test_pairs_reads_delegation_and_organisation_from_the_working_table(tmp_path):
    """The canonical layout: `run` and `save` find an organisation from delegates_working.csv alone."""
    w = tmp_path / "delegates_working.csv"
    pd.DataFrame({"Nominated by": ["Chile", "Chile", "Peru", "Peru"], "Name": ["a", "b", "c", "d"],
                  "Home organization": ["Acme Oil", "Acme Oil", "", "Ministry of Energy"]}).to_csv(w, index=False)
    orgs = OP.pairs(w)
    assert orgs.to_dict("records") == [{"delegation": "Chile", "organisation": "Acme Oil"},
                                       {"delegation": "Peru", "organisation": "Ministry of Energy"}]
    k = OP.key("Chile", "Acme Oil")
    assert OP.find(orgs, k) == {"key": k, "delegation": "Chile", "organisation": "Acme Oil"}
    p = OP.plan([k, "nokey"], orgs, tmp_path / "records", held=set())
    assert [r["key"] for r in p["todo"]] == [k] and p["missing"] == ["nokey"]


def test_run_dry_starts_from_the_canonical_table_and_sends_nothing(tmp_path, monkeypatch, capsys):
    w = tmp_path / "delegates_working.csv"
    pd.DataFrame({"Nominated by": ["Chile"], "Home organization": ["Acme Oil"]}).to_csv(w, index=False)
    monkeypatch.setattr(OP.tables, "WORKING", w)
    monkeypatch.setattr(OP, "RECORDS", tmp_path / "records")
    monkeypatch.setattr(OP, "past_cost_per_case", lambda: None)
    keys = tmp_path / "keys.json"
    keys.write_text(json.dumps([OP.key("Chile", "Acme Oil")]))
    OP.main(["run", str(keys), "--dry-run"])
    assert capsys.readouterr().out.startswith("1 to look up")


@pytest.mark.parametrize("command", ["queue", "never-searched"])
def test_the_queue_commands_stop_with_the_reason_instead_of_a_missing_file(command):
    with pytest.raises(SystemExit, match="no longer written"):
        OP.main([command])
