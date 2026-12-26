import json

import pandas as pd
import pytest

from ti.studies.unfccc_delegates.lookups import one_pass as OP


def orgs():
    return pd.DataFrame(
        {
            "delegation": ["A", "A", "B", "B", "B"],
            "organisation": ["Gas Co", "Small Co", "Ministry", "Wind Co", "Known Co"],
            "delegates": ["5", "1", "9", "3", "7"],
            "kind_final": [
                "business_and_commercial",
                "business_and_commercial",
                "public_sector",
                "business_and_commercial",
                "business_and_commercial",
            ],
            "fossil_final": ["unknown", "unknown", "", "unknown", "tier: tier_1"],
        }
    )


def test_queue_is_business_unknown_largest_first_above_the_cut():
    q = OP.queue(orgs())
    assert q["organisation"].tolist() == ["Gas Co", "Wind Co"]  # no ministry, none settled
    assert OP.queue(orgs(), 1)["organisation"].tolist() == ["Gas Co", "Wind Co", "Small Co"]
    assert q["key"].is_unique and q["key"][0] == OP.key("A", "gas  co")


def test_queue_leaves_out_banks_and_consultancies_that_a_search_cannot_settle():
    o = orgs().assign(sector_final=["64-66", "", "", "D35.1", ""])
    assert OP.queue(o)["organisation"].tolist() == ["Wind Co"]


def test_clean_gives_no_claim_without_a_quote_or_an_identity():
    full = {
        "identified": "yes",
        "fossil": "tier_1",
        "renewable": "yes",
        "url": "https://x.org",
        "quote": "produces oil",
        "kind": "business_and_commercial",
        "sector": "oil",
    }
    assert OP.clean(full)["fossil"] == "tier_1"
    assert OP.clean(full | {"quote": ""})["fossil"] == "unknown"
    assert OP.clean(full | {"identified": "no"})["renewable"] == "unknown"
    assert OP.clean(full | {"fossil": "tier_9"})["fossil"] == "unknown"


def test_save_checks_the_quote_on_the_page(tmp_path, monkeypatch):
    from ti.tools.web import pages

    monkeypatch.setattr(
        pages,
        "fetch",
        lambda url, client, cache=None: {
            "ok": url != "https://down.org",
            "text": "We produce oil and gas in three countries.",
        },
    )
    row = {"key": "k1", "delegation": "A", "organisation": "Gas Co"}
    reply = {
        "identified": "yes",
        "fossil": "tier_1",
        "renewable": "no",
        "url": "https://x.org",
        "quote": "produce oil and gas",
        "kind": "business_and_commercial",
        "sector": "oil and gas",
    }
    out = OP.save(row, reply, "sonnet", "0.22", None, tmp_path, None, "2026-12-03")
    assert out["check"] == OP.ON_PAGE and out["model"] == "sonnet"
    assert json.loads((tmp_path / "k1.json").read_text())["codebook_version"] == "0.22"
    assert (
        OP.save(
            row,
            reply | {"quote": "sells solar panels"},
            "sonnet",
            "0.22",
            None,
            tmp_path,
            None,
            "2026-12-03",
        )["check"]
        == OP.NOT_ON_PAGE
    )
    assert (
        OP.save(
            row,
            reply | {"url": "https://down.org"},
            "sonnet",
            "0.22",
            None,
            tmp_path,
            None,
            "2026-12-03",
        )["check"]
        == OP.NOT_OPENED
    )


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

    monkeypatch.setattr(
        pages,
        "fetch",
        lambda url, client, cache=None: {"ok": True, "text": "We produce oil and gas."},
    )
    rows = [{"key": k, "delegation": "A", "organisation": k} for k in ("k1", "k2", "k3", "k4")]
    (tmp_path / "k3.json").write_text("{}")  # already saved
    api = _Api(
        {
            "k1": {
                "identified": "yes",
                "fossil": "tier_1",
                "renewable": "no",
                "url": "https://x.org",
                "quote": "produce oil and gas",
                "kind": "business_and_commercial",
            },
            "k4": _Msg("", "refusal"),
        }
    )
    out = OP.run(
        rows,
        api,
        None,
        llm.Usage(),
        "claude-sonnet-5-5",
        "0.22",
        tmp_path,
        None,
        held={"k2"},
        workers=1,
    )
    sent = [p["messages"][0]["content"] for p in api.sent]
    assert [s.split("\n")[0] for s in sent] == ["case: k1", "case: k4"]  # not k2, not k3
    assert out[0]["check"] == OP.ON_PAGE and out[0]["client"] == "Anthropic API"
    # a refusal is a failed look-up, not a negative: nothing saved, so the key runs again
    # (the named outcome was added on 2026-12-23, so a refusal, a failed save and a provider error differ)
    assert out[1] == {
        "key": "k4",
        "error": "NoAnswer: the model refused this case",
        "outcome": "no_answer",
    }
    assert not (tmp_path / "k4.json").exists()
    assert api.sent[0]["tools"] == OP.API_TOOLS and api.sent[0]["model"] == "claude-sonnet-5-5"
    assert "Never search for or return a person's name" in api.sent[0]["system"][0]["text"]


def test_run_saves_nothing_when_the_api_fails(tmp_path):
    from ti.tools.web import llm

    class Down:
        messages = property(lambda self: self)

        def create(self, **params):
            raise RuntimeError("overloaded")

    out = OP.run(
        [{"key": "k1", "delegation": "A", "organisation": "X"}],
        Down(),
        None,
        llm.Usage(),
        "claude-sonnet-5-5",
        "0.22",
        tmp_path,
        None,
        held=set(),
        workers=1,
    )
    assert "error" in out[0] and not (tmp_path / "k1.json").exists()  # retried next run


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
    rec = OP.save(
        {"key": "k", "delegation": "A", "organisation": "X"},
        {},
        "m",
        "0.22",
        None,
        tmp_path,
        None,
        "2026-12-07",
    )
    assert rec["client"] == "Claude Code"


def test_one_pass_uses_the_study_wide_page_cache():
    from ti.tools.web import page_cache

    assert OP.PAGES == page_cache.STUDY / "data" / "processed" / "pages"
    assert OP.PAGES == OP.ROOT / "data" / "processed" / "pages"


def test_plan_takes_an_entry_that_carries_its_own_name_but_only_with_its_own_key():
    o = orgs()
    good = {
        "key": OP.key("Kenya", "Old Oil Ltd"),
        "delegation": "Kenya",
        "organisation": "Old Oil Ltd",
    }
    bad = {"key": "nokey0000001", "delegation": "Kenya", "organisation": "Other Ltd"}
    p = OP.plan([good, bad], o, OP.RECORDS / "none", set())
    assert [r["organisation"] for r in p["todo"]] == ["Old Oil Ltd"]
    assert p["missing"] == ["nokey0000001"]


def test_the_general_tool_serves_another_study(tmp_path, monkeypatch):
    """ti.tools.web.one_pass knows no study: the prompt, the fields and the folder are the caller's."""
    from ti.tools.web import llm, pages
    from ti.tools.web import one_pass as tool

    monkeypatch.setattr(
        pages, "fetch", lambda url, client, cache=None: {"ok": True, "text": "Founded in 1999."}
    )
    agent = tmp_path / "agent.md"
    agent.write_text("---\nmodel: sonnet\n---\nFind the founding year.")
    system = tool.system_prompt(agent)
    api = _Api({"a1": {"year": "1999", "url": "https://x.org", "quote": "founded in 1999"}})

    def one(row):
        reply = tool.ask(f"case: {row['key']}", api, llm.Usage(), "claude-sonnet-5-5", system)
        check = tool.check(reply["url"], reply["quote"], None, None)
        return tool.write(
            tmp_path / "records", row["key"], {"key": row["key"], **reply, "check": check}
        )

    out = tool.run_all(
        [{"key": "a1"}, {"key": "held"}], one, tmp_path / "records", {"held"}, workers=1
    )
    assert [r["key"] for r in out] == ["a1"] and out[0]["check"] == pages.ON_PAGE
    assert api.sent[0]["system"][0]["text"] == "Find the founding year."
    assert tool.load(tmp_path / "records")["a1"]["year"] == "1999"
    assert tool.check("https://x.org", "", None, None) == ""
    assert pages.check_quote("anything", {"ok": False}) == pages.NOT_OPENED


def test_pairs_reads_delegation_and_organisation_from_the_working_table(tmp_path):
    """The canonical layout: `run` and `save` find an organisation from delegates_working.csv alone."""
    w = tmp_path / "delegates_working.csv"
    pd.DataFrame(
        {
            "Nominated by": ["Chile", "Chile", "Peru", "Peru"],
            "Name": ["a", "b", "c", "d"],
            "Home organization": ["Acme Oil", "Acme Oil", "", "Ministry of Energy"],
        }
    ).to_csv(w, index=False)
    orgs = OP.pairs(w)
    assert orgs.to_dict("records") == [
        {"delegation": "Chile", "organisation": "Acme Oil"},
        {"delegation": "Peru", "organisation": "Ministry of Energy"},
    ]
    k = OP.key("Chile", "Acme Oil")
    assert OP.find(orgs, k) == {"key": k, "delegation": "Chile", "organisation": "Acme Oil"}
    p = OP.plan([k, "nokey"], orgs, tmp_path / "records", held=set())
    assert [r["key"] for r in p["todo"]] == [k] and p["missing"] == ["nokey"]


def test_run_dry_starts_from_the_canonical_table_and_sends_nothing(tmp_path, monkeypatch, capsys):
    w = tmp_path / "delegates_working.csv"
    pd.DataFrame({"Nominated by": ["Chile"], "Home organization": ["Acme Oil"]}).to_csv(
        w, index=False
    )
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


def test_a_record_is_written_whole_or_not_at_all(tmp_path, monkeypatch):
    """Plan step 1: a write that fails leaves the old record, no half file, and no "already saved"."""
    import os

    from ti.tools.web import records as store

    store.write(tmp_path, "k", {"key": "k", "fossil": "tier_1"})
    monkeypatch.setattr(os, "replace", lambda a, b: (_ for _ in ()).throw(OSError("disk full")))
    with pytest.raises(store.CouldNotSave, match="disk full"):
        store.write(tmp_path, "k", {"key": "k", "fossil": "none_found"})
    with pytest.raises(store.CouldNotSave):
        store.write(tmp_path, "new", {"key": "new"})
    assert store.load(tmp_path) == {"k": {"key": "k", "fossil": "tier_1"}}  # the old record, whole
    assert not store.saved(tmp_path, "new") and [f.name for f in tmp_path.iterdir()] == ["k.json"]
    with pytest.raises(store.CouldNotSave, match="TypeError"):  # not JSON: nothing written
        store.write(tmp_path, "bad", {"key": {1, 2}})


def test_every_way_a_case_can_end_has_its_own_name(tmp_path, monkeypatch):
    from ti.tools.web import llm, pages, runs

    monkeypatch.setattr(
        pages,
        "fetch",
        lambda url, client, cache=None: {
            "ok": "down" not in url,
            "text": "We produce oil and gas.",
        },
    )
    full = {
        "identified": "yes",
        "fossil": "tier_1",
        "renewable": "no",
        "url": "https://x.org",
        "quote": "produce oil and gas",
        "kind": "business_and_commercial",
    }

    api = _Api(
        {
            "on": full,
            "off": full | {"quote": "sells solar"},
            "shut": full | {"url": "https://down.org"},
            "none": {"identified": "no"},
            "refused": _Msg("", "refusal"),
            "words": _Msg("no json here"),
        }
    )
    real = api.create
    api.create = lambda **p: (
        (_ for _ in ()).throw(RuntimeError("overloaded"))
        if "case: api" in p["messages"][0]["content"]
        else real(**p)
    )
    rows = [
        {"key": k, "delegation": "A", "organisation": k}
        for k in ("on", "off", "shut", "none", "refused", "words", "api", "held")
    ]
    out = OP.run(
        rows,
        api,
        None,
        llm.Usage(),
        "claude-sonnet-5-5",
        "0.26",
        tmp_path,
        None,
        held={"held"},
        workers=1,
    )
    assert {r["key"]: runs.outcome(r) for r in out} == {
        "on": "completed",
        "off": "quote_not_on_page",
        "shut": "page_not_opened",
        "none": "nothing_to_check",
        "refused": "no_answer",
        "words": "no_answer",
        "api": "provider_error",
    }
    assert sorted(p.stem for p in tmp_path.glob("*.json")) == [
        "none",
        "off",
        "on",
        "shut",
    ]  # failures save nothing
    line = runs.manifest(
        "c",
        "m",
        "0.26",
        {"todo": rows[:7], "held": ["held"], "saved": [], "missing": ["x"]},
        out,
        llm.Usage().as_dict(),
        "2026-12-23",
        tmp_path,
    )
    assert line["outcomes"] == {
        "completed": 1,
        "held": 1,
        "no_answer": 2,
        "not_in_table": 1,
        "nothing_to_check": 1,
        "page_not_opened": 1,
        "provider_error": 1,
        "quote_not_on_page": 1,
    }
    assert (
        line["saved"] == 4 and line["errors"] == 3 and line["quote_on_page"] == 1
    )  # the old counts still hold


def test_a_failed_save_is_named_and_the_case_runs_again(tmp_path, monkeypatch):
    import os

    from ti.tools.web import llm, pages, runs

    monkeypatch.setattr(pages, "fetch", lambda url, client, cache=None: {"ok": True, "text": "x"})
    monkeypatch.setattr(os, "replace", lambda a, b: (_ for _ in ()).throw(OSError("read-only")))
    out = OP.run(
        [{"key": "k", "delegation": "A", "organisation": "X"}],
        _Api({"k": {"identified": "no"}}),
        None,
        llm.Usage(),
        "claude-sonnet-5-5",
        "0.26",
        tmp_path,
        None,
        held=set(),
        workers=1,
    )
    assert runs.outcome(out[0]) == "could_not_save" and not OP.load(tmp_path)


def _record(**over):
    return {
        "key": "k",
        "delegation": "A",
        "organisation": "Gas Co",
        "identified": "yes",
        "kind": "business_and_commercial",
        "sector": "oil",
        "fossil": "tier_1",
        "renewable": "no",
        "url": "https://x.org",
        "quote": "produce oil",
        "note": "",
        "check": OP.ON_PAGE,
        "model": "m",
        "client": "Anthropic API",
        "codebook_version": "0.26",
        "date": "2026-12-23",
        "expert_checked": "no",
    } | over


def test_a_record_reads_as_five_separate_things():
    """Plan step 3: how it ran, what the check found, what was proposed, what a person decided, publication."""
    from ti.studies.unfccc_delegates.lookups.schema import NOT_DECIDED, Lookup

    r = Lookup.read(_record())
    assert (r.ran.model, r.ran.codebook_version, r.ran.date) == ("m", "0.26", "2026-12-23")
    assert (
        r.check == OP.ON_PAGE and r.proposed.fossil == "tier_1" and r.decided.expert_checked == "no"
    )
    assert r.publish == NOT_DECIDED  # never read off the record: someone has to say so
    assert r.used()["org_onepass_fossil"] == "tier_1"
    # a proposal is never used on its own: the check and the person's hold decide
    assert Lookup.read(_record(check=OP.NOT_ON_PAGE)).used() is None
    assert Lookup.read(_record(check=OP.NOT_OPENED)).used() is None
    assert Lookup.read(_record(), held="all").used() is None
    assert Lookup.read(_record(), held="fossil").used()["org_onepass_fossil"] == "unknown"
    assert (
        Lookup.read(_record(), held="fossil").proposed.fossil == "tier_1"
    )  # the proposal itself is kept
    with pytest.raises(ValueError, match="unknown check"):
        Lookup.read(_record(check="looks fine"))


def test_an_older_record_still_reads_and_a_missing_field_is_never_a_finding():
    from ti.studies.unfccc_delegates.lookups.schema import Lookup

    old = Lookup.read({"key": "k", "organisation": "X", "fossil": "none_found", "lookup": "wave 3"})
    assert old.check == "" and old.used() is None and old.proposed.fossil == "none_found"
    assert (
        old.proposed.renewable == "unknown"
        and old.proposed.identified == "no"
        and old.ran.model == ""
    )
    assert old.other == (("lookup", "wave 3"),)  # kept, not dropped
    assert Lookup.read({}).proposed.fossil == "unknown"


def test_the_typed_reading_and_the_table_columns_are_one_rule(tmp_path):
    from ti.tools.web import records as store

    records = tmp_path / "records"
    orgs_ = pd.DataFrame({"delegation": ["A"] * 4, "organisation": ["On", "Off", "Held", "Half"]})
    for name, over in (("On", {}), ("Off", {"check": OP.NOT_ON_PAGE}), ("Held", {}), ("Half", {})):
        k = OP.key("A", name)
        store.write(records, k, _record(key=k, organisation=name, **over))
    (tmp_path / "held_for_review.json").write_text(
        json.dumps({OP.key("A", "Held"): "all", OP.key("A", "Half"): "fossil"})
    )
    table = OP.columns(orgs_, records)
    typed = OP.typed(records)
    for _, row in table.iterrows():
        used = typed[OP.key("A", row["organisation"])].used()
        assert {c: row[c] for c in OP.COLS} == (used or {c: "" for c in OP.COLS})
    assert table["org_onepass_fossil"].tolist() == ["tier_1", "", "", "unknown"]


def test_the_typed_reading_agrees_with_the_columns_on_every_real_record():
    if not OP.RECORDS.exists():
        pytest.skip("the look-up records are private data and are not here")
    done = OP.held_for_review(
        {k: r for k, r in OP.load().items() if r.get("check") == OP.ON_PAGE}, OP.holds()
    )
    typed = {k: r.used() for k, r in OP.typed().items()}
    assert {k for k, u in typed.items() if u} == set(done)
    for k, r in done.items():
        assert typed[k] == dict(
            zip(
                OP.COLS,
                (
                    r["kind"],
                    r["sector"],
                    r["fossil"],
                    r["renewable"],
                    r["url"],
                    r["quote"],
                    r["check"],
                ),
                strict=True,
            )
        )


def test_the_records_that_rest_on_a_page_can_be_listed(tmp_path, capsys, monkeypatch):
    """Plan D12: from a source forwards to the findings that used it. Unused records are not listed."""
    from ti.tools.web import records as store

    records = tmp_path / "records"
    store.write(records, "a", _record(key="a"))
    store.write(records, "b", _record(key="b", check=OP.NOT_ON_PAGE))
    store.write(records, "c", _record(key="c", url="https://other.org"))
    store.write(records, "d", _record(key="d"))
    (tmp_path / "held_for_review.json").write_text(json.dumps({"d": "all"}))
    assert OP.resting_on("https://x.org", records) == ["a"]
    monkeypatch.setattr(OP, "RECORDS", records)
    OP.main(["source", "https://x.org"])
    assert capsys.readouterr().out.strip() == "1 used record(s) rest on https://x.org: a"


def test_the_records_behind_a_label_can_be_listed(tmp_path, capsys, monkeypatch):
    """Plan D12, the other direction: from a label of the final list back to the records in use for
    the organisations it counts. Unused and held records are not listed; no name is printed."""
    from ti.studies.unfccc_delegates.lookups import records as study_records
    from ti.tools.web import records as store

    working = tmp_path / "working.csv"
    working.write_text(
        "Nominated by,Home organization,fossil_tier\n"
        "Norland,Alpha Oil,Tier 1\n"
        "Norland,Alpha Oil,Tier 1\n"
        "Norland,Beta Gas,Tier 1\n"
        "Norland,Gamma Pipes,Tier 1\n"
        "Norland,Delta Bank,Tier 3\n"
        "Norland,,Tier 1\n"
    )
    records = tmp_path / "records"
    ka, kb, kd = (OP.key("Norland", n) for n in ("Alpha Oil", "Beta Gas", "Delta Bank"))
    store.write(records, ka, _record(key=ka))
    store.write(records, kb, _record(key=kb, check=OP.NOT_ON_PAGE))  # kept, never used
    store.write(records, kd, _record(key=kd))  # another label
    got = OP.behind("fossil_tier", "Tier 1", working, records)
    assert got == {"delegates": 4, "organisations": 3, "keys": [ka], "without_record": 2}
    monkeypatch.setattr(OP, "RECORDS", records)
    monkeypatch.setattr(study_records.tables, "WORKING", working)
    OP.main(["finding", "fossil_tier", "Tier 1"])
    out = capsys.readouterr().out.strip()
    assert out.startswith("fossil_tier = Tier 1: 4 delegate(s), 3 organisation(s); 1 with a used")
    assert out.endswith(ka) and "Alpha" not in out


def test_the_old_import_path_still_gives_every_name():
    """Plan step 4: the split keeps `one_pass as OP` whole for the eighteen modules that use it."""
    from ti.tools.web import one_pass as tool

    for name in (
        "key",
        "pairs",
        "find",
        "held_keys",
        "queue",
        "never_searched",
        "todo",
        "clean",
        "check",
        "save",
        "load",
        "held_for_review",
        "columns",
        "system_prompt",
        "case_prompt",
        "lookup",
        "plan",
        "run",
        "manifest",
        "codebook_version",
        "past_cost_per_case",
        "main",
        "run_command",
        "ROOT",
        "DIR",
        "RECORDS",
        "PAGES",
        "HELD",
        "RUNS",
        "AGENT",
        "NO_QUEUE_TABLE",
        "MIN_DELEGATES",
        "SKIP_SECTORS",
        "FOSSIL",
        "RENEWABLE",
        "COLS",
        "API_TOOLS",
        "ON_PAGE",
        "NOT_ON_PAGE",
        "NOT_OPENED",
        "NoAnswer",
    ):
        assert hasattr(OP, name), name
    for name in (
        "API_TOOLS",
        "CLIENT",
        "NoAnswer",
        "system_prompt",
        "ask",
        "check",
        "write",
        "load",
        "saved",
        "held_keys",
        "run_all",
        "manifest",
        "past_cost_per_case",
        "ON_PAGE",
    ):
        assert hasattr(tool, name), name


def test_a_run_that_keeps_traces_names_each_call_and_its_prompt_on_the_record(
    tmp_path, monkeypatch
):
    from ti.studies.unfccc_delegates.lookups import workflow
    from ti.studies.unfccc_delegates.lookups.schema import RECORD
    from ti.tools import schemas
    from ti.tools.web import llm, pages

    monkeypatch.setattr(
        pages,
        "fetch",
        lambda url, client, cache=None: {"ok": True, "text": "We produce oil and gas."},
    )
    answer = {
        "identified": "yes",
        "fossil": "tier_1",
        "url": "https://x.org",
        "quote": "produce oil and gas",
    }
    rows = [{"key": "k1", "delegation": "A", "organisation": "k1"}]
    records, traces = tmp_path / "records", tmp_path / "traces"
    usage = llm.Usage(trace_dir=traces)
    (out,) = OP.run(
        rows,
        _Api({"k1": answer}),
        None,
        usage,
        "claude-sonnet-5-5",
        "0.26",
        records,
        None,
        workers=1,
    )
    assert out["trace"] == "k1.json" and schemas.errors(out, RECORD) == []
    trace = llm.read_trace(traces / out["trace"])
    assert trace["request"]["messages"][0]["content"].startswith("case: k1")
    # the record, the trace and the run line carry one checksum for the prompt they were made under
    assert out["prompt_sha256"] == trace["prompt_sha256"]
    assert out["prompt_sha256"] == workflow.prompt_version(workflow.system_prompt())
    line = workflow.manifest(
        "run",
        "claude-sonnet-5-5",
        "0.26",
        {"todo": ["k1"], "held": [], "saved": [], "missing": []},
        [out],
        usage.as_dict(),
        "2026-12-25",
        workflow.TRACES,
    )
    assert line["prompt_sha256"] == out["prompt_sha256"]
    assert line["traces"] == "data/processed/one-pass/traces"
    # without a trace folder a record names its prompt and no trace
    (plain,) = OP.run(
        rows,
        _Api({"k1": answer}),
        None,
        llm.Usage(),
        "claude-sonnet-5-5",
        "0.26",
        tmp_path / "again",
        None,
        workers=1,
    )
    assert "trace" not in plain and plain["prompt_sha256"] == out["prompt_sha256"]


# Issue 17 (2026-12-26): the case ceiling is counted by code, and a stopped run keeps its log line.


def _many(tmp_path, monkeypatch, n):
    w = tmp_path / "delegates_working.csv"
    names = [f"Acme Oil {i}" for i in range(n)]
    pd.DataFrame({"Nominated by": ["Chile"] * n, "Home organization": names}).to_csv(w, index=False)
    monkeypatch.setattr(OP.tables, "WORKING", w)
    monkeypatch.setattr(OP, "RECORDS", tmp_path / "records")
    monkeypatch.setattr(OP, "RUNS", tmp_path / "runs.jsonl")
    monkeypatch.setattr(OP, "past_cost_per_case", lambda: None)
    keys = tmp_path / "keys.json"
    keys.write_text(json.dumps([OP.key("Chile", x) for x in names]))
    return keys


def test_a_run_over_twenty_cases_is_refused_by_code_unless_its_size_was_approved(
    tmp_path, monkeypatch, capsys
):
    from ti.tools.web import llm, runs

    keys = _many(tmp_path, monkeypatch, 21)
    monkeypatch.setattr(llm, "make_client", lambda: pytest.fail("a client was made"))
    with pytest.raises(runs.CaseCeiling, match="21 cases is over the ceiling of 20"):
        OP.main(["run", str(keys)])
    with pytest.raises(runs.CaseCeiling, match="20 approved"):
        OP.main(["run", str(keys), "--approved-cases", "20"])
    assert not (tmp_path / "runs.jsonl").exists()
    OP.main(["run", str(keys), "--dry-run"])  # a dry run still plans, and says what the run needs
    assert "--approved-cases" in capsys.readouterr().out
    # with the approved number the run starts: here it gets as far as making the client
    with pytest.raises(pytest.fail.Exception, match="a client was made"):
        OP.main(["run", str(keys), "--approved-cases", "21"])
    with pytest.raises(pytest.fail.Exception, match="a client was made"):
        OP.main(["run", str(keys), "--limit", "20"])


def test_a_model_without_a_price_stops_the_run_before_a_client_is_made(tmp_path, monkeypatch):
    from ti.tools.web import llm

    keys = _many(tmp_path, monkeypatch, 1)
    monkeypatch.setattr(llm, "agent_model", lambda agent: "claude-dearer-9")
    monkeypatch.setattr(llm, "make_client", lambda: pytest.fail("a client was made"))
    with pytest.raises(llm.UnknownModel):
        OP.main(["run", str(keys)])
    assert not (tmp_path / "runs.jsonl").exists()


def test_a_run_that_is_stopped_half_way_still_writes_its_line(tmp_path, monkeypatch):
    from ti.studies.unfccc_delegates.lookups import workflow
    from ti.tools.web import llm, pages

    monkeypatch.setattr(
        pages,
        "fetch",
        lambda url, client, cache=None: {"ok": True, "text": "We produce oil and gas."},
    )
    answer = {"identified": "yes", "fossil": "tier_1", "renewable": "no", "url": "https://x.org"}
    answer |= {"quote": "produce oil and gas", "kind": "business_and_commercial"}

    class Stopped(_Api):
        def create(self, **params):
            if len(self.sent) == 1:
                raise KeyboardInterrupt  # the researcher stops the run at the second case
            msg = super().create(**params)
            msg.usage = type("U", (), {"input_tokens": 1_000_000, "output_tokens": 0})()
            return msg

    rows = [{"key": k, "delegation": "A", "organisation": k} for k in ("k1", "k2", "k3")]
    p = {"todo": rows, "held": [], "saved": [], "missing": []}
    log = tmp_path / "runs.jsonl"
    with pytest.raises(KeyboardInterrupt):
        workflow.run_logged(
            "one_pass run x",
            p,
            rows,
            Stopped({"k1": answer, "k3": answer}),
            None,
            llm.Usage(ceiling=None),
            "claude-sonnet-5-5",
            "0.26",
            "2026-12-26",
            records=tmp_path / "records",
            log=log,
            cache=None,
            held=set(),
            workers=1,
        )
    (line,) = [json.loads(x) for x in log.read_text().splitlines()]
    assert line["aborted"] == "KeyboardInterrupt" and line["saved"] == 1
    assert line["outcomes"] == {"completed": 1, "not_finished": 2}
    assert line["estimated_dollars"] == 2.0  # what the finished case cost is on the line
    assert (tmp_path / "records" / "k1.json").exists()
    # a stopped run says nothing about the cost of a case
    assert workflow.past_cost_per_case(log) is None
    # and a run that ends writes the same line without the mark
    _, entry = workflow.run_logged(
        "one_pass run x",
        p,
        rows,
        _Api({"k2": answer, "k3": answer}),
        None,
        llm.Usage(ceiling=None),
        "claude-sonnet-5-5",
        "0.26",
        "2026-12-26",
        records=tmp_path / "records",
        log=log,
        cache=None,
        held=set(),
        workers=1,
    )
    assert "aborted" not in entry and entry["saved"] == 2 and len(log.read_text().splitlines()) == 2
