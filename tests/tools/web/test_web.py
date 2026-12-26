"""The shared web code (src/ti/tools/web/): the safe-address rule, page fetching, quote checking."""

import importlib
import json

import httpx
import pytest

from ti.tools.web import pages


def test_the_web_code_lives_in_src_web_not_in_a_study():
    assert importlib.util.find_spec("ti.tools.web.pages") and importlib.util.find_spec(
        "ti.tools.web.one_pass"
    )
    with pytest.raises(ModuleNotFoundError):
        importlib.import_module("lookup.pages")


@pytest.mark.parametrize(
    "url,ok",
    [
        ("https://example.org/a", True),
        ("http://localhost/x", False),
        ("file:///etc/passwd", False),
        ("http://10.0.0.1/", False),
        ("https://intranet.local/", False),
    ],
)
def test_only_public_addresses_are_opened(url, ok):
    assert pages.safe_url(url) is ok


@pytest.mark.parametrize(
    "address,ok",
    [
        ("93.184.216.34", True),
        ("10.0.0.5", False),
        ("127.0.0.1", False),
        ("169.254.169.254", False),
        ("::1", False),
    ],
)
def test_a_public_name_that_points_at_a_private_machine_is_not_opened(monkeypatch, address, ok):
    monkeypatch.setattr(pages, "RESOLVE", lambda host, port: [(2, 1, 6, "", (address, 0))])
    assert pages.resolves_public("https://intranet.example.org/") is ok
    called = []

    def handler(request):
        called.append(1)
        return httpx.Response(200, text="<p>x</p>", headers={"content-type": "text/html"})

    page = pages.fetch(
        "https://intranet.example.org/", httpx.Client(transport=httpx.MockTransport(handler)), None
    )
    assert page["ok"] is ok and bool(called) is ok
    assert ok or page["error"] == "not a public web address"


def test_a_redirect_to_a_name_on_a_private_machine_is_refused(monkeypatch):
    monkeypatch.setattr(
        pages,
        "RESOLVE",
        lambda host, port: [
            (2, 1, 6, "", ("10.0.0.5" if host == "inside.example.org" else "93.184.216.34", 0))
        ],
    )

    def handler(request):
        if request.url.host == "example.org":
            return httpx.Response(302, headers={"location": "https://inside.example.org/secret"})
        return httpx.Response(200, text="<p>secret</p>", headers={"content-type": "text/html"})

    page = pages.fetch(
        "https://example.org/a", httpx.Client(transport=httpx.MockTransport(handler)), None
    )
    assert (
        not page["ok"]
        and page["error"] == "redirected to a non-public address"
        and "secret" not in page["text"]
    )


def test_a_name_that_does_not_resolve_is_left_to_the_request(monkeypatch):
    def fail(host, port):
        raise OSError("no such host")

    monkeypatch.setattr(pages, "RESOLVE", fail)
    assert pages.resolves_public("https://nowhere.example.org/") is True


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


@pytest.mark.parametrize(
    "status,kept", [(429, False), (503, False), (500, False), (404, True), (403, True)]
)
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
    # a word or a name is on the page, and is no evidence of anything
    assert not pages.quote_on_page("coal", text)
    assert not pages.quote_on_page("The Group is", text)


def test_the_quote_check_says_where_the_quote_is():
    text = (
        "Intro.\nThe Group is active in “coal mining” [5] and\nsteel-\nmaking across Annual cycles."
    )
    span = pages.quote_span('the group is active in "coal mining" and steelmaking', text)
    assert span is not None
    assert text[span[0] : span[1]].startswith("The Group is active") and text[: span[1]].endswith(
        "making"
    )
    assert pages.quote_span("The Group is active in solar power", text) is None
    assert pages.quote_span("too short", text) is None
    assert pages.quote_span_on("The Group is active in", {"ok": False, "text": text}) is None


def test_a_quote_is_not_found_inside_a_longer_word():
    text = "The Annual General Meeting elected Ann Example Holdings as auditor."
    assert pages.quote_on_page("General Meeting elected Ann Example Holdings", text)
    assert not pages.quote_on_page("nual General Meeting elected", text)  # starts inside "Annual"
    assert not pages.quote_on_page(
        "The Annual General Meeting elected An", text
    )  # ends inside "Ann"
