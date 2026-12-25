"""Each API call can be kept, read and replayed: the request, every response, the prompt's checksum."""

import json
from types import SimpleNamespace as NS

import pytest

from ti.tools import schemas
from ti.tools.web import llm, lookup

ANSWER = {"identified": "yes", "fossil": "tier_1"}


def message(text, stop="end_turn", mid="msg_1"):
    return NS(
        id=mid,
        stop_reason=stop,
        content=[NS(type="text", text=text)],
        usage=NS(input_tokens=10, output_tokens=5),
    )


class Api:
    def __init__(self, *replies):
        self.replies, self.sent = list(replies), []
        self.messages = NS(create=self.create)

    def create(self, **params):
        self.sent.append(params)
        return self.replies.pop(0)


def ask(api, usage, system="the prompt", trace="A|gas co"):
    return lookup.ask("case: k1", api, usage, "claude-sonnet-5-5", system, trace=trace)


def test_no_trace_is_kept_unless_the_run_asks(tmp_path):
    assert ask(Api(message(json.dumps(ANSWER))), llm.Usage()) == ANSWER
    assert list(tmp_path.iterdir()) == []


def test_a_call_is_kept_with_its_request_and_every_response(tmp_path):
    api = Api(message("", "pause_turn"), message(json.dumps(ANSWER), mid="msg_2"))
    assert ask(api, llm.Usage(trace_dir=tmp_path)) == ANSWER
    (path,) = tmp_path.iterdir()
    assert path.name == llm.trace_name("A|gas co") == "A_gas_co.json"
    t = llm.read_trace(path)
    assert schemas.errors(t, schemas.TRACE) == []
    assert t["request"]["messages"] == [{"role": "user", "content": "case: k1"}]
    assert t["request"]["system"][0]["text"] == "the prompt" and t["model"] == "claude-sonnet-5-5"
    assert [r["id"] for r in t["responses"]] == ["msg_1", "msg_2"]
    assert t["prompt_sha256"] == llm.prompt_sha256(
        llm.cached_system("the prompt"), lookup.API_TOOLS
    )


def test_a_failed_call_keeps_what_came_back(tmp_path):
    api = Api(message("no json here"))
    with pytest.raises(lookup.NoAnswer):
        ask(api, llm.Usage(trace_dir=tmp_path))
    (path,) = tmp_path.iterdir()
    assert llm.read_trace(path)["responses"][0]["content"][0]["text"] == "no json here"


def test_a_trace_replays_to_the_same_answer_and_sends_nothing(tmp_path):
    ask(Api(message("", "pause_turn"), message(json.dumps(ANSWER))), llm.Usage(trace_dir=tmp_path))
    trace = llm.read_trace(tmp_path / "A_gas_co.json")
    usage = llm.Usage()
    assert ask(llm.Replay(trace), usage) == ANSWER
    assert usage.calls == 2 and list(tmp_path.iterdir()) == [tmp_path / "A_gas_co.json"]


def test_a_trace_is_not_replayed_under_another_prompt(tmp_path):
    ask(Api(message(json.dumps(ANSWER))), llm.Usage(trace_dir=tmp_path))
    trace = llm.read_trace(tmp_path / "A_gas_co.json")
    with pytest.raises(ValueError, match="not the prompt of the trace"):
        ask(llm.Replay(trace), llm.Usage(), system="a changed prompt")
    replay = llm.Replay(trace)
    ask(replay, llm.Usage())
    with pytest.raises(ValueError, match="no further response"):
        ask(replay, llm.Usage())


def test_the_prompt_checksum_ignores_the_case_and_follows_the_prompt():
    a = llm.prompt_sha256(llm.cached_system("p"), lookup.API_TOOLS)
    assert a == llm.prompt_sha256(llm.cached_system("p"), list(lookup.API_TOOLS))
    assert a != llm.prompt_sha256(llm.cached_system("p2"), lookup.API_TOOLS)
    assert a != llm.prompt_sha256(llm.cached_system("p"), [])


def test_a_trace_missing_a_part_is_refused(tmp_path):
    (tmp_path / "t.json").write_text(json.dumps({"schema_version": 1, "name": "t"}))
    with pytest.raises(schemas.Invalid, match="required"):
        llm.read_trace(tmp_path / "t.json")
