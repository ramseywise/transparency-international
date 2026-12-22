"""The shared web code (src/web/): the search key, the safe-address rule, quote checking."""

import importlib
import json

import httpx
import pytest

from web import pages, search


def test_the_web_code_lives_in_src_web_not_in_a_study():
    assert importlib.util.find_spec("web.pages") and importlib.util.find_spec("web.search")
    with pytest.raises(ModuleNotFoundError):
        importlib.import_module("lookup.pages")


def test_the_env_file_is_found_in_the_workspace_root():
    assert (search.ROOT / "CLAUDE.md").is_file()


def test_the_search_key_comes_from_the_environment_then_the_env_file(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text('TAVILY_API_KEY = "from-file"\n')
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    assert search.api_key(env) == "from-file"
    monkeypatch.setenv("TAVILY_API_KEY", "from-env")
    assert search.api_key(env) == "from-env"
    monkeypatch.delenv("TAVILY_API_KEY")
    with pytest.raises(search.NoKey):
        search.api_key(tmp_path / "missing.env")


def _client(status=200, body=None):
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(status, json=body or {})

    return httpx.Client(transport=httpx.MockTransport(handler)), calls


def test_a_search_is_cached_and_a_repeat_costs_nothing(tmp_path):
    hit = {"url": "https://a.org", "title": "A", "content": "x"}
    http, calls = _client(body={"results": [hit]})
    first = search.search("q", http, "key", tmp_path)
    again = search.search("q", http, "key", tmp_path)
    assert first["credits"] == 1 and again["credits"] == 0 and len(calls) == 1
    assert again["results"][0]["url"] == "https://a.org"


def test_running_out_of_credits_stops_the_run():
    http, _ = _client(status=432)
    with pytest.raises(search.BudgetExhausted):
        search.search("q", http, "key")


@pytest.mark.parametrize("url,ok", [
    ("https://example.org/a", True), ("http://localhost/x", False), ("file:///etc/passwd", False),
    ("http://10.0.0.1/", False), ("https://intranet.local/", False)])
def test_only_public_addresses_are_opened(url, ok):
    assert pages.safe_url(url) is ok


def test_a_page_is_fetched_once_and_saved_with_its_date(tmp_path):
    html = "<html><title>T</title><body><p>Hello world</p></body></html>"
    calls = []

    def handler(request):
        calls.append(1)
        return httpx.Response(200, text=html, headers={"content-type": "text/html"})

    http = httpx.Client(transport=httpx.MockTransport(handler))
    page = pages.fetch("https://example.org/p", http, tmp_path)
    assert page["ok"] and page["title"] == "T" and "Hello world" in page["text"]
    assert page["fetched"] and pages.fetch("https://example.org/p", http, tmp_path) == page
    assert len(calls) == 1 and len(list(tmp_path.glob("*.json"))) == 1
    assert json.loads(next(tmp_path.glob("*.json")).read_text())["ok"]


@pytest.mark.parametrize("status,kept", [(429, False), (503, False), (500, False), (404, True), (403, True)])
def test_a_page_that_failed_for_now_is_not_saved_and_one_that_is_gone_is(tmp_path, status, kept):
    """A rate limit or a server fault may pass on the next try; a saved copy would fail the quote for good."""
    calls = []

    def handler(request):
        calls.append(request.url)
        return httpx.Response(status)

    http = httpx.Client(transport=httpx.MockTransport(handler))
    url = "https://example.org/busy"
    assert pages.fetch(url, http, tmp_path)["error"] == f"HTTP {status}"
    pages.fetch(url, http, tmp_path)
    assert len(calls) == (1 if kept else 2)
    assert bool(list(tmp_path.glob("*.json"))) is kept


def test_a_quote_counts_only_if_it_is_on_the_page():
    text = "The  Group is\nactive in coal [5] mining."
    assert pages.quote_on_page("The Group is active in coal mining", text)
    assert not pages.quote_on_page("The Group is active in solar", text)
    assert not pages.quote_on_page("", text)
