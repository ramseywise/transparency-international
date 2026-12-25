"""Ask one case of the model with web search, and check the quote it gives. No study is known here.

ask         one API call with server web search and fetch (at most three of each); a refusal or a reply
            without JSON raises NoAnswer, so nothing is saved and the case runs again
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


class NoAnswer(RuntimeError):
    """The look-up produced no answer (a refusal, or a reply with no JSON). Not a finding: nothing is saved."""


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
    """One look-up through the API. A refusal or a reply without JSON raises NoAnswer: it is a failed
    look-up, not "searched and not found", so the caller writes no record and the case runs again.
    `trace` names the stored copy of the call when the run keeps traces (llm.Usage.trace_dir)."""
    from ti.tools.web import llm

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
    if msg.stop_reason == "refusal":
        raise NoAnswer("the model refused this case")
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


def page_flags(url: str, quote: str, client, cache: Path | None) -> list[str]:
    """What on the cited page reads as an instruction to a model; empty when there is none, no page
    or nothing to check. The page comes from the cache `check` has just filled."""
    from ti.tools.web import pages, untrusted

    if not url or not quote:
        return []
    return untrusted.flags(pages.fetch(url, client, cache).get("text") or "")
