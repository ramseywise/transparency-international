"""Calls to the language model: one at a time, or as a batch at half the price.

Everything about the model that a result has to record (which model, how many tokens,
what it cost) is collected here, so the run log and each record can say it (rule 11).

A run can also keep a trace of every call: `Usage(trace_dir=...)` stores, per call, the whole request
(system prompt, tools, messages) and every response as it came back, with a checksum of the prompt. A
reviewer reads one with `read_trace` and runs the same code over the stored responses, with no request
sent, by passing `Replay(trace)` where the client goes. Traces hold organisation names and the text the
model was given: they stay under data/processed and are never published.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import threading
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

from ti import layout
from ti.tools import runlog, schemas

ROOT = layout.STUDY
AGENTS = ROOT / ".claude" / "agents"
MODEL_IDS = {"sonnet": "claude-sonnet-5-5", "haiku": "claude-haiku-5-5", "opus": "claude-opus-5-5"}
# Dollars per million tokens: input, output, cache read, cache write (5-minute).
PRICES = {
    "claude-sonnet-5-5": (2.0, 10.0, 0.10, 2.5),
    "claude-haiku-5-5": (0.10, 0.50, 0.01, 0.125),
    "claude-opus-5-5": (4.0, 20.0, 0.40, 5.0),
}
SEARCH_PRICE = 10.0 / 1000  # per web search
CHECKER = "claude-haiku-5-5"
MAX_CONTINUES = 5
# The most one run may spend, by this module's own estimate, unless the run says otherwise
# (TI_MAX_DOLLARS in the environment, or Usage(ceiling=...); "none" lifts it on purpose).
DEFAULT_CEILING = 50.0
CEILING_ENV = "TI_MAX_DOLLARS"
# A batch can take a day; one that has not ended after this long is cancelled, not waited on for ever.
MAX_BATCH_WAIT = 26 * 3600.0
# One request waits this long for the model and no longer (the client's own default is ten
# minutes with no say of ours); a turn with several searches takes a few minutes at most.
REQUEST_TIMEOUT = 300.0
# One deadline per run: after this long no further request is sent (TI_MAX_MINUTES in the
# environment, or Usage(max_seconds=...); "none" lifts it on purpose). A batch has its own wait.
DEFAULT_MAX_SECONDS = 8 * 3600.0
DEADLINE_ENV = "TI_MAX_MINUTES"


class SpendCeiling(RuntimeError):
    """The run reached its spend ceiling: nothing further is sent."""


class RunDeadline(RuntimeError):
    """The run reached its deadline: nothing further is sent."""


class BatchTimeout(RuntimeError):
    """A batch did not end within the time allowed and was cancelled."""


class UnknownModel(ValueError):
    """The model has no price here, so its cost cannot be counted: nothing is sent."""


class PartialReply(RuntimeError):
    """The server paused the turn more often than a call may continue it: the reply is not whole.
    `msg` and `blocks` hold what had come back; the requests made are counted and traced."""

    def __init__(self, text: str, msg=None, blocks=None):
        super().__init__(text)
        self.msg, self.blocks = msg, list(blocks or [])


def price(model: str) -> tuple[float, float, float, float]:
    """Dollars per million tokens for `model`. A model without a price raises: it is never costed
    at another model's rate, because the spend ceiling would then count the wrong money."""
    try:
        return PRICES[model]
    except KeyError:
        raise UnknownModel(
            f"no price is held for the model {model!r} (known: {', '.join(sorted(PRICES))}): "
            "nothing was sent. Add its price to PRICES in ti.tools.web.llm first."
        ) from None


def default_ceiling() -> float | None:
    raw = os.environ.get(CEILING_ENV, "").strip().lower()
    if not raw:
        return DEFAULT_CEILING
    if raw in ("none", "off"):
        return None
    try:
        value = float(raw)
    except ValueError:
        raise SystemExit(
            f"{CEILING_ENV}={raw!r} is not a number of dollars: nothing was sent."
        ) from None
    if value <= 0:
        raise SystemExit(f"{CEILING_ENV} must be above zero (or 'none'): nothing was sent.")
    return value


def default_max_seconds() -> float | None:
    raw = os.environ.get(DEADLINE_ENV, "").strip().lower()
    if not raw:
        return DEFAULT_MAX_SECONDS
    if raw in ("none", "off"):
        return None
    try:
        value = float(raw)
    except ValueError:
        raise SystemExit(
            f"{DEADLINE_ENV}={raw!r} is not a number of minutes: nothing was sent."
        ) from None
    if value <= 0:
        raise SystemExit(f"{DEADLINE_ENV} must be above zero (or 'none'): nothing was sent.")
    return value * 60.0


def agent_model(agent: str) -> str:
    """The model an agent file pins, as a full model id: the script uses the same model."""
    text = (AGENTS / f"{agent}.md").read_text()
    m = re.search(r"^model:\s*(\S+)", text, flags=re.M)
    alias = m.group(1) if m else "sonnet"
    return MODEL_IDS.get(alias, alias)


@dataclass
class Usage:
    input: int = 0
    output: int = 0
    cache_read: int = 0
    cache_write: int = 0
    searches: int = 0
    calls: int = 0
    by_model: dict = field(default_factory=dict)
    ceiling: float | None = field(default_factory=default_ceiling)
    max_seconds: float | None = field(default_factory=default_max_seconds)
    started: float = field(default_factory=lambda: time.monotonic())
    trace_dir: Path | None = (
        None  # where each call's request and responses are kept; None keeps none
    )
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False, compare=False)

    def add(self, model: str, u, batch: bool = False) -> None:
        if u is None:
            return
        vals = (
            getattr(u, "input_tokens", 0) or 0,
            getattr(u, "output_tokens", 0) or 0,
            getattr(u, "cache_read_input_tokens", 0) or 0,
            getattr(u, "cache_creation_input_tokens", 0) or 0,
        )
        stu = getattr(u, "server_tool_use", None)
        n_search = (getattr(stu, "web_search_requests", 0) or 0) if stu else 0
        with self._lock:
            self._add(model, vals, n_search, batch)

    def _add(self, model, vals, n_search, batch) -> None:
        self.input += vals[0]
        self.output += vals[1]
        self.cache_read += vals[2]
        self.cache_write += vals[3]
        self.searches += n_search
        self.calls += 1
        p = price(model)
        dollars = sum(v * r for v, r in zip(vals, p, strict=True)) / 1e6 * (0.5 if batch else 1.0)
        dollars += n_search * SEARCH_PRICE
        self.by_model[model] = self.by_model.get(model, 0.0) + dollars

    @property
    def dollars(self) -> float:
        return round(sum(self.by_model.values()), 4)

    def check(self) -> None:
        """Called before every request. Requests already under way when the ceiling or the
        deadline is reached still finish, so a run with several workers can end a little past it."""
        if self.max_seconds is not None and time.monotonic() - self.started >= self.max_seconds:
            raise RunDeadline(
                f"run deadline reached: {self.max_seconds / 60:.0f} minutes "
                f"(set {DEADLINE_ENV} to raise it)"
            )
        if self.ceiling is not None and self.dollars >= self.ceiling:
            raise SpendCeiling(
                f"spend ceiling reached: about ${self.dollars:.2f} of ${self.ceiling:.2f} "
                f"(set {CEILING_ENV} to raise it)"
            )

    def as_dict(self) -> dict:
        return {
            "input_tokens": self.input,
            "output_tokens": self.output,
            "cache_read_tokens": self.cache_read,
            "cache_write_tokens": self.cache_write,
            "web_searches": self.searches,
            "calls": self.calls,
            "estimated_dollars": self.dollars,
        }


def make_client():
    import anthropic

    return anthropic.Anthropic(max_retries=4, timeout=REQUEST_TIMEOUT)


def _plain(o):
    """Anything a request or a response holds, as plain JSON values."""
    if o is None or isinstance(o, (str, int, float, bool)):
        return o
    if hasattr(o, "model_dump"):
        return o.model_dump(mode="json")
    if isinstance(o, dict):
        return {str(k): _plain(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_plain(v) for v in o]
    if hasattr(o, "__dict__"):
        return {k: _plain(v) for k, v in vars(o).items() if not callable(v)}
    return str(o)


def prompt_sha256(system, tools=None) -> str:
    """One checksum for the prompt a call ran under: the system text and the tools, nothing of the case.
    Two results with the same checksum were made with the same prompt."""
    text = json.dumps({"system": _plain(system), "tools": _plain(tools)}, sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()


def trace_name(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]", "_", name)[:150] + ".json"


def write_trace(folder: Path, name: str, request: dict, responses: list) -> Path:
    """Keep one call: the request as sent first, and every response in the order it came back."""
    trace = {
        "schema_version": 1,
        "name": name,
        "date": datetime.now(UTC).isoformat(timespec="seconds"),
        "model": request["model"],
        "prompt_sha256": prompt_sha256(request.get("system"), request.get("tools")),
        "request": _plain(request),
        "responses": [_plain(r) for r in responses],
    }
    schemas.require(trace, schemas.TRACE, f"trace {name}")
    path = folder / trace_name(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(trace, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    os.replace(tmp, path)
    return path


def read_trace(path: Path) -> dict:
    trace = json.loads(path.read_text(encoding="utf-8"))
    schemas.require(trace, schemas.TRACE, f"trace {path.name}")
    return trace


def _attrs(o):
    if isinstance(o, dict):
        return SimpleNamespace(**{k: _attrs(v) for k, v in o.items()})
    return [_attrs(v) for v in o] if isinstance(o, list) else o


class Replay:
    """A stand-in for the client that answers from a stored trace and sends nothing: pass it where the
    client goes and the same code reads the stored responses again, in order."""

    def __init__(self, trace: dict):
        self.trace, self._left = trace, list(trace["responses"])
        self.messages = SimpleNamespace(create=self._create)

    def _create(self, **params):
        if prompt_sha256(params.get("system"), params.get("tools")) != self.trace["prompt_sha256"]:
            raise ValueError(
                "the prompt replayed is not the prompt of the trace: the stored responses answer "
                "another prompt"
            )
        if not self._left:
            raise ValueError("the trace holds no further response")
        return _attrs(self._left.pop(0))


def call(client, usage: Usage, trace: str | None = None, **params):
    """One request, continued if the server pauses a long search turn. Returns the final
    message and every content block across the continuations, in order. With `usage.trace_dir` set
    the request and every response are kept under the name `trace` (or the message id).
    A model without a price raises UnknownModel before anything is sent. A turn still paused after
    MAX_CONTINUES requests raises PartialReply: an unfinished reply is never returned as a whole one."""
    price(params["model"])
    messages = list(params.pop("messages"))
    first, responses = list(messages), []
    blocks: list = []
    try:
        for _ in range(MAX_CONTINUES):
            usage.check()
            with runlog.step(runlog.MODEL, str(params.get("model", ""))):
                msg = client.messages.create(messages=messages, **params)
            responses.append(msg)
            usage.add(params["model"], msg.usage)
            blocks += list(msg.content)
            if msg.stop_reason != "pause_turn":
                return msg, blocks
            messages = messages + [{"role": "assistant", "content": msg.content}]
        raise PartialReply(
            f"the turn was still paused after {MAX_CONTINUES} requests: the reply is not whole",
            msg,
            blocks,
        )
    finally:
        if usage.trace_dir is not None and responses:
            name = trace or str(getattr(responses[0], "id", "") or f"call-{usage.calls}")
            write_trace(usage.trace_dir, name, {**params, "messages": first}, responses)


def text_of(blocks) -> str:
    return "".join(getattr(b, "text", "") for b in blocks if getattr(b, "type", "") == "text")


def json_of(blocks) -> dict:
    """The JSON object in a reply. Structured output returns it as the whole text; otherwise
    the last fenced or bare object is taken."""
    text = text_of(blocks).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    fenced = re.findall(r"```(?:json)?\s*\n(.*?)\n```", text, flags=re.S)
    for cand in reversed(fenced):
        try:
            return json.loads(cand)
        except json.JSONDecodeError:
            continue
    start, end = text.find("{"), text.rfind("}")
    if start >= 0 and end > start:
        return json.loads(text[start : end + 1])
    raise ValueError("The reply held no JSON object.")


def structured(schema: dict) -> dict:
    return {"format": {"type": "json_schema", "schema": schema}}


def cached_system(text: str) -> list[dict]:
    return [{"type": "text", "text": text, "cache_control": {"type": "ephemeral"}}]


def run_batch(
    client,
    usage: Usage,
    requests: dict[str, dict],
    poll: float = 30.0,
    log=print,
    max_wait: float = MAX_BATCH_WAIT,
) -> dict[str, object]:
    """Send `requests` ({custom_id: params}) as one batch at half price and wait for it.

    Returns {custom_id: message or None}. A batch can take up to a day; most finish
    within an hour. One that has not ended after `max_wait` seconds is cancelled and
    BatchTimeout is raised with its id, so a stuck batch cannot hold a run for ever. Searches cannot pause in a batch, so only steps without web search
    are sent this way (classification and the check)."""
    from anthropic.types.message_create_params import MessageCreateParamsNonStreaming
    from anthropic.types.messages.batch_create_params import Request

    for p in requests.values():
        price(p["model"])
    reqs = [
        Request(custom_id=cid, params=MessageCreateParamsNonStreaming(**p))
        for cid, p in requests.items()
    ]
    usage.check()
    with runlog.step(runlog.MODEL, "batch", requests=len(reqs)):
        batch = client.messages.batches.create(requests=reqs)
    log(f"Batch {batch.id} sent with {len(reqs)} requests; waiting for it to finish.")
    waited = 0.0
    while batch.processing_status != "ended":
        if waited >= max_wait:
            client.messages.batches.cancel(batch.id)
            raise BatchTimeout(
                f"batch {batch.id} had not ended after {waited / 3600:.1f} hours and was cancelled; "
                "requests it had finished are still billed and can be read from the batch by its id"
            )
        time.sleep(poll)
        waited += poll
        batch = client.messages.batches.retrieve(batch.id)
    out: dict[str, object] = {cid: None for cid in requests}
    for r in client.messages.batches.results(batch.id):
        if r.result.type == "succeeded":
            msg = r.result.message
            usage.add(requests[r.custom_id]["model"], msg.usage, batch=True)
            out[r.custom_id] = msg
    return out


FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.S)


def parse(text: str) -> dict:
    """The JSON object in a reply given as plain text (a helper's or a model's)."""
    t = FENCE.sub("", text.strip())
    start, end = t.find("{"), t.rfind("}")
    if start < 0 or end < start:
        raise ValueError("no JSON object in the reply")
    return json.loads(t[start : end + 1])


def append_jsonl(path: Path, rec: dict) -> None:
    """Add one record as one line to a log file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
