"""The Tavily adapter and the code-run gather step (hybrid pipeline, 2026-11-29). No network."""
from __future__ import annotations

import json

import httpx
import pytest

from lookup import gather
from web import pages, search

ABOUT = b"""<html><head><title>Nordgas</title></head><body>
<p>Nordgas AS operates a gas pipeline between Bergen and Oslo.</p></body></html>"""


def client(credits_left: int = 100, calls: list | None = None):
    state = {"left": credits_left}

    def handler(request: httpx.Request):
        url = str(request.url)
        if url.startswith("https://www.wikidata.org/"):
            return httpx.Response(200, json={"search": []})
        if url.startswith("https://api.gleif.org/"):
            return httpx.Response(200, json={"data": []})
        if url == "https://api.tavily.com/search":
            assert request.headers["Authorization"] == "Bearer k"
            q = json.loads(request.content)["query"]
            if calls is not None:
                calls.append(q)
            if state["left"] <= 0:
                return httpx.Response(432, json={"detail": "limit"})
            state["left"] -= 1
            return httpx.Response(200, json={"results": [
                {"url": "https://nordgas.example/about", "title": "About", "content": "gas",
                 "score": 0.9},
                {"url": "https://www.northdata.com/nordgas", "title": "copy", "content": "x"}]})
        if url == "https://api.tavily.com/usage":
            return httpx.Response(200, json={"account": {"plan_usage": 3, "plan_limit": 1000}})
        if url.startswith("https://nordgas.example/"):
            return httpx.Response(200, headers={"content-type": "text/html"}, content=ABOUT)
        return httpx.Response(404)
    return httpx.Client(transport=httpx.MockTransport(handler))


CASE = {"case": "P-1", "name": "Nordgas", "nominated_by": "Norway", "other_spellings": []}


def test_key_from_env_file_never_from_elsewhere(tmp_path, monkeypatch):
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    env = tmp_path / ".env"
    env.write_text('OTHER=1\nTAVILY_API_KEY="tvly-abc"\n')
    assert search.api_key(env) == "tvly-abc"
    with pytest.raises(search.NoKey):
        search.api_key(tmp_path / "missing.env")
    monkeypatch.setenv("TAVILY_API_KEY", "tvly-env")
    assert search.api_key(env) == "tvly-env"


def test_usage_reports_credits_left():
    assert search.usage(client(), "k") == {"used": 3, "limit": 1000, "left": 997}


def test_search_is_cached_and_costs_once(tmp_path):
    calls = []
    http = client(calls=calls)
    a = search.search('"Nordgas" oil gas', http, "k", tmp_path)
    b = search.search('"Nordgas" oil gas', http, "k", tmp_path)
    assert a["credits"] == 1 and b["credits"] == 0 and len(calls) == 1
    assert a["results"][0]["url"] == "https://nordgas.example/about"


def test_out_of_credits_raises_budget_exhausted(tmp_path):
    with pytest.raises(search.BudgetExhausted):
        search.search("x", client(credits_left=0), "k", tmp_path)


def test_gather_runs_six_queries_and_keeps_pages_for_the_gate(tmp_path):
    calls = []
    s = gather.gather(CASE, client(calls=calls), "k", tmp_path,
                      skip=lambda u: "northdata" in u)
    assert len(calls) == 6 and s["credits"] == 6
    assert calls[0] == '"Nordgas" Norway'
    ident, fossil, docs = gather.queries("Nordgas", "Norway")
    assert [x["query"] for x in s["searches"]] == [ident, *fossil, *docs] and len(fossil) == 4
    assert docs == ['"Nordgas" annual report']
    results = {p["url"]: p["result"] for p in s["pages"]}
    assert results["https://nordgas.example/about"] == "opened"
    assert results["https://www.northdata.com/nordgas"].startswith("not opened")
    # the gate's cache holds the page under pages.fetch's key, so the quote can be found again
    kept = pages.fetch("https://nordgas.example/about", client(credits_left=0), tmp_path / "pages")
    assert pages.quote_on_page("operates a gas pipeline between Bergen and Oslo", kept["text"])
    md = (tmp_path / "gathered" / "P-1.md").read_text()
    assert "operates a gas pipeline" in md and "northdata" in md
    assert max(len(ln) for ln in md.splitlines()) <= 1000
    # a second run spends nothing
    again = gather.gather(CASE, client(credits_left=0), "k", tmp_path)
    assert again["credits"] == 0


def test_identity_only_costs_one_and_the_full_pass_reuses_it(tmp_path):
    calls = []
    s = gather.gather(CASE, client(calls=calls), "k", tmp_path, identity_only=True)
    assert calls == ['"Nordgas" Norway'] and s["credits"] == 1 and s["scope"] == "identity only"
    full = gather.gather(CASE, client(calls=calls), "k", tmp_path)
    assert full["credits"] == 5 and full["scope"] == "full" and len(calls) == 6


def test_register_waits_and_retries_on_too_many_requests(monkeypatch):
    from lookup import registries
    waits, state = [], {"n": 0}
    monkeypatch.setattr(registries.time, "sleep", waits.append)

    def handler(request):
        state["n"] += 1
        if state["n"] == 1:
            return httpx.Response(429, headers={"retry-after": "7"})
        return httpx.Response(200, json={"search": []})
    http = httpx.Client(transport=httpx.MockTransport(handler))
    assert registries.wikidata("Nordgas", http) == [] and waits == [7.0]
