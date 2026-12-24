"""Calls to the language model: one at a time, or as a batch at half the price.

Everything about the model that a result has to record (which model, how many tokens,
what it cost) is collected here, so the run log and each record can say it (rule 11).
"""

from __future__ import annotations

import json
import os
import re
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

from ti import layout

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


class SpendCeiling(RuntimeError):
    """The run reached its spend ceiling: nothing further is sent."""


class BatchTimeout(RuntimeError):
    """A batch did not end within the time allowed and was cancelled."""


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
        p = PRICES.get(model, PRICES["claude-sonnet-5-5"])
        dollars = sum(v * r for v, r in zip(vals, p, strict=True)) / 1e6 * (0.5 if batch else 1.0)
        dollars += n_search * SEARCH_PRICE
        self.by_model[model] = self.by_model.get(model, 0.0) + dollars

    @property
    def dollars(self) -> float:
        return round(sum(self.by_model.values()), 4)

    def check(self) -> None:
        """Called before every request. Requests already under way when the ceiling is reached
        still finish, so a run with several workers can end a little above it."""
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

    return anthropic.Anthropic(max_retries=4)


def call(client, usage: Usage, **params):
    """One request, continued if the server pauses a long search turn. Returns the final
    message and every content block across the continuations, in order."""
    messages = list(params.pop("messages"))
    blocks: list = []
    for _ in range(MAX_CONTINUES):
        usage.check()
        msg = client.messages.create(messages=messages, **params)
        usage.add(params["model"], msg.usage)
        blocks += list(msg.content)
        if msg.stop_reason != "pause_turn":
            return msg, blocks
        messages = messages + [{"role": "assistant", "content": msg.content}]
    return msg, blocks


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

    reqs = [
        Request(custom_id=cid, params=MessageCreateParamsNonStreaming(**p))
        for cid, p in requests.items()
    ]
    usage.check()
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
