"""Open web pages, keep their text as the snapshot, and choose the part a model reads.

Every page is fetched by code, not by the model, and its text is saved with the date
it was opened. That saved text is the snapshot rule 2 asks for, and it is what the
quote check compares against: a quote counts only if it is on the page we fetched.

The model is shown the opening of each page and the paragraphs that mention the
organisation's name, not the whole page; the check still uses the whole text.
"""

from __future__ import annotations

import contextlib
import datetime as dt
import hashlib
import ipaddress
import json
import re
import socket
from pathlib import Path
from urllib.parse import urlparse

import httpx

from ti.tools import plaintext, runlog

USER_AGENT = "research-organisation-lookup/0.1 (public-interest research; httpx)"
MAX_BYTES = 5_000_000
TIMEOUT = 20.0
HEAD_WORDS = 1500
PAGE_WORDS = 3000
LOGIN = re.compile(r"/(login|log-in|signin|sign-in|sso|auth|account/login)\b", re.I)
SKIP_TAGS = ("script", "style", "noscript", "svg", "nav", "footer", "form", "header")


# The three outcomes of checking a quote against the page it cites. One vocabulary for every study.
ON_PAGE, NOT_ON_PAGE, NOT_OPENED = "quote on page", "quote not on page", "could not open"


def client(timeout: float = 30) -> httpx.Client:
    """The one HTTP client for opening pages: our user agent, redirects followed."""
    return httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=timeout, follow_redirects=True)


def check_quote(quote: str, page: dict) -> str:
    """ON_PAGE, NOT_ON_PAGE or NOT_OPENED for a quote and a fetched page (the result of `fetch`)."""
    if not page.get("ok"):
        return NOT_OPENED
    return ON_PAGE if quote_on_page(quote, page.get("text") or "") else NOT_ON_PAGE


def quote_span_on(quote: str, page: dict) -> tuple[int, int] | None:
    """Where the quote is in the text of a fetched page; None when the page did not open or the
    quote is not on it."""
    return quote_span(quote, page.get("text") or "") if page.get("ok") else None


def today() -> str:
    return dt.date.today().isoformat()


def _key(url: str) -> str:
    return hashlib.sha256(url.encode()).hexdigest()[:24]


def safe_url(url: str) -> bool:
    """Only public http(s) addresses: no files, no local or private hosts."""
    try:
        u = urlparse(url)
    except ValueError:
        return False
    if u.scheme not in ("http", "https") or not u.hostname:
        return False
    host = u.hostname.lower()
    if host in ("localhost",) or host.endswith(".local") or host.endswith(".internal"):
        return False
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return True
    return ip.is_global


RESOLVE = socket.getaddrinfo  # a test replaces this; nothing else should


def resolves_public(url: str) -> bool:
    """False when the host name of a public-looking address resolves to a local or private machine
    (a name such as `intranet.example.org` pointing at 10.0.0.5). A name that does not resolve is left to
    the request, which then fails as a network error. Limit: the name is looked up again when the page is
    opened, so a server that changes its answer between the two look-ups is not caught."""
    host = urlparse(url).hostname or ""
    try:
        ipaddress.ip_address(host)
        return True  # a literal address: safe_url has judged it
    except ValueError:
        pass
    try:
        found = RESOLVE(host, None)
    except OSError:
        return True
    return all(ipaddress.ip_address(info[4][0].split("%")[0]).is_global for info in found)


NOT_PUBLIC = "not a public web address"
REDIRECTED_AWAY = "redirected to a non-public address"
TOO_MANY_REDIRECTS = "too many redirects"
TOO_LARGE = "larger than the size limit"
MAX_REDIRECTS = 10


def public(url: str) -> bool:
    return safe_url(url) and resolves_public(url)


def get_public(
    client: httpx.Client, url: str, max_bytes: int, **kw
) -> tuple[httpx.Response | None, bytes, str | None]:
    """The one way this workspace opens an address it was given: (response, body, error).

    Redirects are followed one step at a time and every address on the way is checked, so a
    public page cannot send the request on to a local or private machine. The body is read in
    pieces and dropped as soon as it passes max_bytes, so a huge file is never held in memory.
    The body of an error page (status 400 and up) is not read. Network errors are raised
    (httpx.HTTPError) for the caller to word."""
    for step in range(MAX_REDIRECTS + 1):
        if not public(url):
            return None, b"", REDIRECTED_AWAY if step else NOT_PUBLIC
        with client.stream("GET", url, follow_redirects=False, **kw) as r:
            if r.next_request is not None:
                url = str(r.next_request.url)
                continue
            if r.status_code >= 400:
                return r, b"", None
            raw = b""
            for chunk in r.iter_bytes():
                raw += chunk
                if len(raw) > max_bytes:
                    return r, b"", TOO_LARGE
            return r, raw, None
    return None, b"", TOO_MANY_REDIRECTS


def html_text(raw: bytes, encoding: str | None = None) -> tuple[str, str | None]:
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(raw, "lxml", from_encoding=encoding)
    title = soup.title.get_text(" ", strip=True) if soup.title else None
    for tag in soup(SKIP_TAGS):
        tag.decompose()
    lines = [ln.strip() for ln in soup.get_text("\n").splitlines()]
    text = "\n".join(ln for ln in lines if ln)
    return text, title


def pdf_text(raw: bytes) -> str:
    import pymupdf

    with pymupdf.open(stream=raw, filetype="pdf") as doc:
        return "\n\n".join(f"[page {i + 1}]\n{p.get_text()}" for i, p in enumerate(doc))


def looks_like_login(url: str, text: str) -> bool:
    if LOGIN.search(urlparse(url).path):
        return True
    head = text[:3000].lower()
    return (
        "password" in head and ("sign in" in head or "log in" in head) and len(text.split()) < 400
    )


def json_text(value) -> str:
    """The values of a JSON document as lines of text, keys kept beside their values."""
    lines: list[str] = []

    def walk(v, key=""):
        if isinstance(v, dict):
            for k, x in v.items():
                walk(x, k)
        elif isinstance(v, list):
            for x in v:
                walk(x, key)
        elif v is not None:
            lines.append(f"{key}: {v}" if key else str(v))

    walk(value)
    return "\n".join(lines)


RETRY_STATUS = {408, 425, 429, 500, 502, 503, 504}


def retryable(error: str | None) -> bool:
    """A failure that may pass on another try (the network, a rate limit, a server fault). Such a page
    is never saved: a saved copy would turn one busy minute into "the quote is not on the page" for good."""
    if error == "network":
        return True
    return (
        bool(error)
        and error.startswith("HTTP ")
        and error[5:].isdigit()
        and int(error[5:]) in RETRY_STATUS
    )


def fetch(url: str, client: httpx.Client, cache: Path | None = None) -> dict:
    """The page at `url` as {url, final_url, kind, title, text, fetched, ok, error}.

    A saved copy is used if there is one, so a resumed run quotes the same text."""
    if cache is not None:
        path = cache / f"{_key(url)}.json"
        if path.exists():
            return json.loads(path.read_text())
    with runlog.step(runlog.TOOL, "fetch") as seen:
        page = _fetch(url, client)
        if not page["ok"]:
            seen["error_class"] = "PageNotOpened"
    if cache is not None and (page["ok"] or not retryable(page["error"])):
        cache.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(page, ensure_ascii=False))
    return page


def _fetch(url: str, client: httpx.Client) -> dict:
    page = {
        "url": url,
        "final_url": url,
        "kind": None,
        "title": None,
        "text": "",
        "fetched": today(),
        "ok": False,
        "error": None,
    }
    try:
        r, raw, error = get_public(client, url, MAX_BYTES, timeout=TIMEOUT)
    except httpx.HTTPError as e:
        page["error"] = "network"
        page["detail"] = type(e).__name__
        return page
    if r is not None:
        page["final_url"] = str(r.url)
    if error == TOO_LARGE:
        error = "larger than 5 MB"
    if not error and r is not None and r.status_code >= 400:
        error = f"HTTP {r.status_code}"
    if error or r is None:
        page["error"] = error
        return page
    ctype = r.headers.get("content-type", "").lower()
    encoding = r.encoding
    if "pdf" in ctype or raw[:5] == b"%PDF-":
        page["kind"] = "pdf"
        try:
            page["text"] = pdf_text(raw)
        except Exception as e:  # a broken PDF is a failed page, not a failed run
            page["error"] = f"unreadable PDF ({type(e).__name__})"
            return page
    elif "html" in ctype or "xml" in ctype or not ctype:
        page["kind"] = "html"
        page["text"], page["title"] = html_text(raw, encoding)
    elif "json" in ctype or ctype.startswith("text/plain"):
        # Register APIs (for example the Czech ARES) answer in JSON: keep its values as text,
        # with escaped characters decoded, so a quoted register field can be found.
        page["kind"] = "data"
        text = raw.decode(encoding or "utf-8", errors="replace")
        if "json" in ctype:
            with contextlib.suppress(ValueError):
                text = json_text(json.loads(text))
        page["text"] = text
    else:
        page["error"] = f"not a page or PDF ({ctype})"
        return page
    if looks_like_login(page["final_url"], page["text"]):
        page["error"] = "needs a login"
        page["text"] = ""
        return page
    if not page["text"].strip():
        page["error"] = "no text"
        return page
    page["ok"] = True
    return page


def _name_tokens(names: list[str]) -> list[str]:
    """Distinctive words of the names: 4+ letters, or an acronym of 2+ capitals."""
    out = set()
    for n in names:
        for w in re.findall(r"[^\W\d_][\w&'-]*", n):
            if len(w) >= 4 or (len(w) >= 2 and w.isupper()):
                out.add(w.lower())
    stop = {
        "gmbh",
        "group",
        "company",
        "limited",
        "association",
        "international",
        "the",
        "national",
        "foundation",
        "institute",
        "and",
        "for",
    }
    return sorted(out - stop)


def excerpt(
    text: str,
    names: list[str],
    head: int = HEAD_WORDS,
    limit: int = PAGE_WORDS,
    terms: tuple[str, ...] = (),
) -> str:
    """The opening `head` words, then the paragraphs that name the organisation, then (room
    left) the paragraphs with one of `terms`, to `limit`; shown in page order. Annual reports and
    statutes say "the Group" or "the Company" where they state an activity or an owner, so the
    name alone misses the paragraphs the fossil question turns on."""
    words = text.split()
    if len(words) <= limit:
        return text
    paras = [p for p in re.split(r"\n+", text) if p.strip()]
    keep, used = [], 0
    for i, p in enumerate(paras):
        n = len(p.split())
        if used + n > head:
            break
        keep.append(i)
        used += n
    opening = set(keep)
    for words_ in (_name_tokens(names), [t.lower() for t in terms]):
        if not words_:
            continue
        for i, p in enumerate(paras):
            if i in keep:
                continue
            low = p.lower()
            if any(t in low for t in words_):
                n = len(p.split())
                if used + n > limit:
                    continue
                keep.append(i)
                used += n
    out = [paras[i] if i in opening else "[...]\n" + paras[i] for i in sorted(keep)]
    return "\n".join(out) + "\n[... the rest of the page is not shown]"


def needs_browser(page: dict) -> str | None:
    """Why a fetched HTML page holds no content to check against, or None.

    Some sites send code a cookie-consent screen, or an empty shell that a browser fills in.
    The agent's reader may have seen the real text, so a quote missing from such a page is
    "could not check", never "wrong"."""
    if page.get("kind") != "html":
        return None
    text = page.get("text") or ""
    n = len(text.split())
    title = (page.get("title") or "").strip()
    shell = {title.lower(), "skip to main content", "skip to content"}
    if n < 3 or not [ln for ln in text.splitlines() if ln.strip().lower() not in shell]:
        return "nothing but the title: the page needs a browser"
    if n < 400 and "cookie" in text[:1500].lower():
        return "only a cookie-consent screen"
    return None


def normalise(s: str) -> str:
    """For comparing a quote with a page: one kind of space, quote mark and dash; no case."""
    s = s.replace("­", "")
    s = re.sub(r"[‘’‚‛′`´]", "'", s)
    s = re.sub(r"[“”„‟″«»]", '"', s)
    s = re.sub(r"[‐-―−]", "-", s)
    s = re.sub(r"-\s*\n\s*", "", s)  # words broken across lines in PDFs
    return re.sub(r"\s+", " ", s).strip().lower()


# A quote shorter than this (a name, a single word) is on almost any page about the
# organisation and supports no finding, so it is never counted as checked.
MIN_QUOTE_CHARS = 15


# Encyclopaedia footnote markers inside a sentence ("party [5] [6] ."), which a quote leaves out
# and the pronunciation an encyclopaedia puts after a name ("s.a. ( french pronunciation:
# [ sɛ̃ ɡɔbɛ̃ ] ) is a"), which a quote of the sentence leaves out (wave 2, 2026-11-26)
MARKERS = re.compile(
    r"\[\s*(\d+|[a-z]|note \d+|citation needed)\s*\]"
    r"|\(\s*[^()]{0,40}pronunciation:\s*\[[^\]]*\]\s*\)"
)
SPACE = re.compile(r"\s+")


def quote_span(quote: str, page_text: str) -> tuple[int, int] | None:
    """Where the quote is on the page: (start, end) with `page_text[start:end]` the passage, or
    None when it is not there. The comparison is exact after folding (case, spaces, quote marks,
    dashes, hidden characters, words a PDF broke across lines); a quote must begin and end at the
    edge of a word, so "Ann" is not found inside "Annual". There is no "close enough"."""
    q = plaintext.fold(quote, join_broken_words=True)
    needle = q.text.strip(" .\"'")
    if len(needle) < MIN_QUOTE_CHARS:
        return None
    page = plaintext.fold(page_text, join_broken_words=True)
    found = plaintext.find(needle, page, page_text)
    if found:
        return found
    # HTML breaks lines inside inline markup ("\nName\n", "LEGMC\n)"): same characters, spacing ignored
    found = plaintext.find(SPACE.sub("", needle), page.without(SPACE), page_text)
    if found:
        return found
    unmarked = SPACE.sub("", MARKERS.sub("", needle))
    return plaintext.find(unmarked, page.without(MARKERS).without(SPACE), page_text)


def quote_on_page(quote: str, page_text: str) -> bool:
    return quote_span(quote, page_text) is not None
