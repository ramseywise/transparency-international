"""The run log: every line of one run carries one run id, and a failure names its error class."""

import json
from types import SimpleNamespace

import pytest

from ti.tools import runlog
from ti.tools.web import llm, lookup

MODEL = "claude-sonnet-5-5"
SECRET = "A Person of Example Ltd"


def reply(text: str):
    usage = SimpleNamespace(input_tokens=1, output_tokens=1)
    block = SimpleNamespace(type="text", text=text)
    return SimpleNamespace(usage=usage, content=[block], stop_reason="end_turn", id="m1")


class Api:
    """A stand-in for the model client: the replies in order; an exception is raised, not returned."""

    def __init__(self, *replies):
        self.left = list(replies)
        self.messages = SimpleNamespace(create=self.create)

    def create(self, **params):
        out = self.left.pop(0)
        if isinstance(out, Exception):
            raise out
        return out


@pytest.fixture
def log(tmp_path, monkeypatch):
    monkeypatch.delenv(runlog.ENV, raising=False)
    path = tmp_path / "log" / "run.jsonl"
    runlog.start("test", to=path)
    yield path
    runlog._process.clear()
    runlog._context.set(None)


def ask(api):
    return lookup.ask(f"What is {SECRET}?", api, llm.Usage(ceiling=None), MODEL, "system", tools=[])


def test_one_lookup_writes_a_line_for_each_call_under_one_run_id(log):
    assert ask(Api(reply('{"kind": "business"}'))) == {"kind": "business"}
    with pytest.raises(ConnectionError):
        ask(Api(ConnectionError(f"could not reach the service for {SECRET}")))
    lines = runlog.read(log)
    assert [(r["kind"], r["name"], r["outcome"]) for r in lines] == [
        ("model", MODEL, "ok"),
        ("tool", "lookup", "ok"),
        ("model", MODEL, "error"),
        ("tool", "lookup", "error"),
    ]
    assert {r["run_id"] for r in lines} == {runlog.run_id()} and {r["entry"] for r in lines} == {
        "test"
    }
    assert all(r["duration_ms"] >= 0 for r in lines)
    assert [r.get("error_class") for r in lines] == [
        None,
        None,
        "ConnectionError",
        "ConnectionError",
    ]


def test_a_reply_that_is_no_answer_is_a_failed_lookup_and_a_finished_model_call(log):
    with pytest.raises(lookup.NoAnswer):
        ask(Api(reply("no object here")))
    model, tool = runlog.read(log)
    assert (model["outcome"], tool["outcome"], tool["error_class"]) == ("ok", "error", "NoAnswer")


def test_no_line_holds_the_query_the_page_or_the_error_text(log):
    with pytest.raises(ConnectionError):
        ask(Api(ConnectionError(SECRET)))
    assert SECRET not in log.read_text() and "What is" not in log.read_text()
    assert set(json.loads(log.read_text().splitlines()[0])) <= set(runlog.FIELDS)


def test_a_new_run_has_a_new_id_and_the_environment_can_move_or_stop_the_log(
    log, tmp_path, monkeypatch
):
    first = runlog.run_id()
    assert runlog.start("test", to=log) != first
    monkeypatch.setenv(runlog.ENV, str(tmp_path / "other.jsonl"))
    runlog.write(runlog.TOOL, "fetch", 0.25, "PageNotOpened")
    (line,) = runlog.read(tmp_path / "other.jsonl")
    assert (line["duration_ms"], line["outcome"], line["error_class"]) == (
        250,
        "error",
        "PageNotOpened",
    )
    monkeypatch.setenv(runlog.ENV, "off")
    runlog.write(runlog.TOOL, "fetch", 0.1)
    assert not log.exists() and len(runlog.read(tmp_path / "other.jsonl")) == 1


def test_a_server_request_is_a_run_of_its_own(log, monkeypatch):
    monkeypatch.setenv(runlog.ENV, str(log))  # a server writes to the error stream unless told

    @runlog.request("server")
    def get_thing(name: str) -> str:
        if name == "missing":
            raise KeyError(name)
        return name

    assert get_thing("a") == "a" and get_thing("b") == "b"
    with pytest.raises(KeyError):
        get_thing("missing")
    lines = runlog.read(log)
    assert len({r["run_id"] for r in lines}) == 3 and {r["name"] for r in lines} == {"get_thing"}
    assert lines[-1]["error_class"] == "KeyError" and {r["entry"] for r in lines} == {"server"}
