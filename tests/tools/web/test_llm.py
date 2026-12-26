"""A paid run stops at its spend ceiling, and a batch is not waited on for ever."""

from types import SimpleNamespace

import pytest

from ti.tools.web import llm, runs

MODEL = "claude-sonnet-5-5"


def tokens(output: int):
    return SimpleNamespace(input_tokens=0, output_tokens=output)


class Api:
    """A stand-in for the client: every request costs `output` output tokens."""

    def __init__(self, output: int = 1_000_000):
        self.sent = 0
        self.messages = SimpleNamespace(create=self.create)
        self.output = output

    def create(self, **params):
        self.sent += 1
        return SimpleNamespace(usage=tokens(self.output), content=[], stop_reason="end_turn")


def test_no_request_is_sent_once_the_ceiling_is_reached():
    api, usage = Api(), llm.Usage(ceiling=15.0)  # a request here costs $10
    llm.call(api, usage, model=MODEL, messages=[])
    llm.call(api, usage, model=MODEL, messages=[])
    with pytest.raises(llm.SpendCeiling, match="spend ceiling reached"):
        llm.call(api, usage, model=MODEL, messages=[])
    assert api.sent == 2 and usage.dollars == 20.0


def test_the_ceiling_comes_from_the_environment_and_has_a_default(monkeypatch):
    monkeypatch.delenv(llm.CEILING_ENV, raising=False)
    assert llm.Usage().ceiling == llm.DEFAULT_CEILING
    monkeypatch.setenv(llm.CEILING_ENV, "7.5")
    assert llm.Usage().ceiling == 7.5
    monkeypatch.setenv(llm.CEILING_ENV, "none")
    assert llm.Usage().ceiling is None
    for bad in ("lots", "0", "-3"):
        monkeypatch.setenv(llm.CEILING_ENV, bad)
        with pytest.raises(SystemExit, match="nothing was sent"):
            llm.Usage()


def test_a_case_stopped_by_the_ceiling_is_named_so_and_runs_again(tmp_path):
    def one(row):
        raise llm.SpendCeiling("spend ceiling reached")

    out = runs.run_all([{"key": "a"}], one, tmp_path, held=set(), workers=1)
    assert out[0]["outcome"] == runs.NOT_SENT_CEILING == runs.outcome(out[0])
    assert runs.NOT_SENT_CEILING in runs.FAILED_OUTCOMES and not list(tmp_path.iterdir())


class Batches:
    def __init__(self, ends_after: int):
        self.polls, self.ends_after, self.cancelled = 0, ends_after, []

    def _state(self):
        done = self.polls >= self.ends_after
        return SimpleNamespace(id="batch_1", processing_status="ended" if done else "in_progress")

    def create(self, requests):
        return self._state()

    def retrieve(self, id):
        self.polls += 1
        return self._state()

    def cancel(self, id):
        self.cancelled.append(id)

    def results(self, id):
        msg = SimpleNamespace(usage=tokens(10))
        yield SimpleNamespace(custom_id="a", result=SimpleNamespace(type="succeeded", message=msg))


def batch(monkeypatch, ends_after: int, **kw):
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    b = Batches(ends_after)
    api = SimpleNamespace(messages=SimpleNamespace(batches=b))
    request = {"a": {"model": MODEL, "max_tokens": 10, "messages": []}}
    return b, lambda: llm.run_batch(api, llm.Usage(ceiling=None), request, log=lambda m: None, **kw)


def test_a_batch_that_ends_is_read(monkeypatch):
    b, run = batch(monkeypatch, ends_after=3)
    assert run()["a"] is not None and b.cancelled == []


def test_a_batch_that_never_ends_is_cancelled_at_the_deadline(monkeypatch):
    b, run = batch(monkeypatch, ends_after=10**9, poll=30, max_wait=90)
    with pytest.raises(llm.BatchTimeout, match="batch_1"):
        run()
    assert b.cancelled == ["batch_1"] and b.polls == 3


def test_no_batch_is_sent_over_the_ceiling(monkeypatch):
    usage = llm.Usage(ceiling=1.0)
    usage.add(MODEL, tokens(1_000_000))
    with pytest.raises(llm.SpendCeiling):
        llm.run_batch(SimpleNamespace(), usage, {"a": {"model": MODEL, "messages": []}})


def test_no_request_is_sent_once_the_run_deadline_has_passed(monkeypatch):
    now = [1000.0]
    monkeypatch.setattr(llm.time, "monotonic", lambda: now[0])
    api, usage = Api(output=1), llm.Usage(ceiling=None, max_seconds=60.0)
    llm.call(api, usage, model=MODEL, messages=[])
    now[0] += 61
    with pytest.raises(llm.RunDeadline, match="run deadline reached"):
        llm.call(api, usage, model=MODEL, messages=[])
    assert api.sent == 1
    assert runs.failure(llm.RunDeadline("x")) == runs.NOT_SENT_DEADLINE in runs.FAILED_OUTCOMES


def test_the_deadline_comes_from_the_environment_and_has_a_default(monkeypatch):
    monkeypatch.delenv(llm.DEADLINE_ENV, raising=False)
    assert llm.Usage().max_seconds == llm.DEFAULT_MAX_SECONDS
    monkeypatch.setenv(llm.DEADLINE_ENV, "30")
    assert llm.Usage().max_seconds == 1800.0
    monkeypatch.setenv(llm.DEADLINE_ENV, "none")
    assert llm.Usage().max_seconds is None
    monkeypatch.setenv(llm.DEADLINE_ENV, "soon")
    with pytest.raises(SystemExit, match="nothing was sent"):
        llm.Usage()


def test_the_client_waits_a_set_time_for_one_request(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "not-a-key")
    assert llm.make_client().timeout == llm.REQUEST_TIMEOUT < 600
