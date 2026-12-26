"""Ask one case of the model with web search, and check the quote it gives. No study is known here.

ask         one API call with server web search and fetch (at most three of each); a refusal, a reply
            without JSON, or a search or fetch that the service did not run (unavailable, rate
            limit) raises NoAnswer, so nothing is saved and the case runs again
check       re-opens the cited page and tests that the quote is on it
page_flags  what on that page reads as an instruction to a model (ti.tools.web.untrusted): recorded,
            never obeyed
"""

from __future__ import annotations

from pathlib import Path

# The limit every look-up prompt states: three searches and three pages.
API_TOOLS = [
    {"type": "web_search_20260209", "name": "web_search", "max_uses": 3},
    {"type": "web_fetch_20260209", "name": "web_fetch", "max_uses": 3},
]
CLIENT = "Anthropic API"


# A search or a page fetch can fail inside a reply that otherwise succeeded: the block is there, its
# content is an error with a code. These codes say the service did not do the work, so an answer
# written after one rests on a search that never ran ("the search failed" gives "unknown", never
# "negative": .claude/docs/evidence-standards.md). The other codes (a page that cannot be opened, the
# limit of uses reached, a query too long) say something about the page or the budget; they are part
# of what the look-up found and would fail again on every retry, so they do not raise.
TOOL_RESULTS = {
    "web_search_tool_result": "web_search_tool_result_error",
    "web_fetch_tool_result": "web_fetch_tool_result_error",
}
TRANSIENT_TOOL_ERRORS = ("unavailable", "too_many_requests")


class NoAnswer(RuntimeError):
    """The look-up produced no answer (a refusal, a reply with no JSON, or a search the service did
    not run). Not a finding: nothing is saved."""


def _field(o, name: str):
    return o.get(name) if isinstance(o, dict) else getattr(o, name, None)


def tool_errors(blocks) -> list[tuple[str, str]]:
    """(tool result type, error code) for every search or fetch in the reply that came back as an
    error, in order."""
    out = []
    for b in blocks:
        kind = _field(b, "type")
        content = _field(b, "content")
        if kind in TOOL_RESULTS and _field(content, "type") == TOOL_RESULTS[kind]:
            out.append((kind, str(_field(content, "error_code") or "")))
    return out


def system_prompt(agent: Path) -> str:
    """An agent file without its front matter: one prompt for the helper and for the API."""
    text = agent.read_text()
    return text.split("---", 2)[2].strip() if text.startswith("---") else text.strip()


def ask(
    prompt: str,
    api,
    usage,
    model: str,
    system: str,
    tools: list | None = None,
    trace: str | None = None,
) -> dict:
    """One look-up through the API. A refusal, a reply without JSON, a reply the service never
    finished, or a search or fetch the service did not run raises NoAnswer: it is a failed look-up, not "searched and not found", so the caller
    writes no record and the case runs again.
    `trace` names the stored copy of the call when the run keeps traces (llm.Usage.trace_dir)."""
    from ti.tools import runlog

    with runlog.step(runlog.TOOL, "lookup"):
        return _ask(prompt, api, usage, model, system, tools, trace)


def _ask(prompt, api, usage, model, system, tools, trace) -> dict:
    from ti.tools.web import llm

    try:
        msg, blocks = llm.call(
            api,
            usage,
            trace=trace,
            model=model,
            max_tokens=4000,
            system=llm.cached_system(system),
            tools=API_TOOLS if tools is None else tools,
            messages=[{"role": "user", "content": prompt}],
        )
    except llm.PartialReply as e:
        raise NoAnswer(str(e)) from None
    if msg.stop_reason == "refusal":
        raise NoAnswer("the model refused this case")
    failed = [
        f"{kind}: {code}" for kind, code in tool_errors(blocks) if code in TRANSIENT_TOOL_ERRORS
    ]
    if failed:
        raise NoAnswer(f"a search or fetch did not run ({'; '.join(failed)})")
    try:
        return llm.json_of(blocks)
    except ValueError:
        raise NoAnswer("the reply held no JSON object") from None


def check(url: str, quote: str, client, cache: Path | None) -> str:
    """Re-open the page and test that the quote is on it. Blank when there is nothing to check."""
    from ti.tools.web import pages

    if not url or not quote:
        return ""
    return pages.check_quote(quote, pages.fetch(url, client, cache))


def quote_span(url: str, quote: str, client, cache: Path | None) -> list[int] | None:
    """Where the quote is in the text of the cited page, as [start, end]; None when there is
    nothing to check or it is not there. The page comes from the cache `check` has just filled."""
    from ti.tools.web import pages

    if not url or not quote:
        return None
    span = pages.quote_span_on(quote, pages.fetch(url, client, cache))
    return list(span) if span else None


def page_flags(url: str, quote: str, client, cache: Path | None) -> list[str]:
    """What on the cited page reads as an instruction to a model; empty when there is none, no page
    or nothing to check. The page comes from the cache `check` has just filled."""
    from ti.tools.web import pages, untrusted

    if not url or not quote:
        return []
    return untrusted.flags(pages.fetch(url, client, cache).get("text") or "")
