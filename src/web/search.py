"""Web search run by code, through the Tavily search API, for the hybrid pipeline.

Code sends the queries, keeps every answer with its date, and a reader then works only from
what was kept. The key is read from the environment or the workspace's `.env` (gitignored) and
is never printed or stored. A basic search costs one credit; when the plan's credits are used
up the API answers 432 or 433, and `BudgetExhausted` is raised so the run stops and the case
goes to the evidence-finder agent instead (decision of 2026-11-29). Each answer is cached by
query, so a resumed run spends nothing twice.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import time
from pathlib import Path

import httpx

from .pages import today

TAVILY = "https://api.tavily.com"
ROOT = Path(__file__).resolve().parents[2]
KEY_RE = re.compile(r"""^\s*TAVILY_API_KEY\s*=\s*["']?([^"'\s]+)""", re.M)
OUT_OF_CREDITS = {432, 433}
MAX_RESULTS = 5


class BudgetExhausted(RuntimeError):
    """The search plan's credits are used up (or its spending limit is reached)."""


class NoKey(RuntimeError):
    """No search key in the environment or in .env."""


def api_key(env_file: Path | None = None) -> str:
    key = os.environ.get("TAVILY_API_KEY", "").strip()
    if key:
        return key
    path = env_file or ROOT / ".env"
    m = KEY_RE.search(path.read_text()) if path.exists() else None
    if not m:
        raise NoKey("TAVILY_API_KEY is not set in the environment or in .env")
    return m.group(1)


def _headers(key: str) -> dict:
    return {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}


def usage(http: httpx.Client, key: str) -> dict:
    """{'used': n, 'limit': n, 'left': n} for the key's plan."""
    r = http.get(f"{TAVILY}/usage", headers=_headers(key))
    r.raise_for_status()
    acct = r.json().get("account") or {}
    used, limit = acct.get("plan_usage") or 0, acct.get("plan_limit")
    return {"used": used, "limit": limit,
            "left": None if limit is None else max(limit - used, 0)}


def _cache_path(cache: Path, query: str, max_results: int) -> Path:
    h = hashlib.sha256(f"tavily:{max_results}:{query}".encode()).hexdigest()[:24]
    return cache / f"search-{h}.json"


def search(query: str, http: httpx.Client, key: str, cache: Path | None = None,
           max_results: int = MAX_RESULTS) -> dict:
    """{'query', 'searched', 'service', 'credits', 'results': [{url, title, snippet, score}]}.

    `credits` is 0 when the answer came from the cache."""
    if cache is not None:
        path = _cache_path(cache, query, max_results)
        if path.exists():
            return json.loads(path.read_text()) | {"credits": 0}
    body = {"query": query, "search_depth": "basic", "max_results": max_results,
            "include_answer": False, "include_raw_content": False}
    for attempt in range(3):
        r = http.post(f"{TAVILY}/search", headers=_headers(key), json=body)
        if r.status_code == 429 and attempt < 2:  # rate limit, not the budget: wait and retry
            time.sleep(2 * (attempt + 1))
            continue
        break
    if r.status_code in OUT_OF_CREDITS:
        raise BudgetExhausted(f"search service answered {r.status_code}: credits used up")
    r.raise_for_status()
    results = [{"url": x.get("url"), "title": x.get("title"), "snippet": x.get("content"),
                "score": x.get("score")} for x in r.json().get("results", []) if x.get("url")]
    out = {"query": query, "searched": today(), "service": "tavily basic", "credits": 1,
           "results": results}
    if cache is not None:
        cache.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(out | {"credits": 1}, ensure_ascii=False))
    return out
