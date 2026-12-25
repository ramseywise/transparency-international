"""Library search, scored on questions with a known answer (tests/fixtures/search-questions.json).

Two sets: benchmark v1 (frozen, gated by the test) and the candidates (reported, never gated until a person has
reviewed them). Each question names the source that answers it and a phrase from the answering passage. It counts as found when
a passage from that source holding that phrase is among the first results. Do not edit a question to make it
pass: a miss is information. tests/tools/library/search/test_search_quality.py gates on these same ranks.
"""

import json
from collections import defaultdict
from math import sqrt

from ti import layout
from ti.tools.library import paths

QUESTIONS = (
    layout.STUDY / "tests/fixtures/search-questions.json"
)  # benchmark v1, frozen (checksum in the test)
CANDIDATES = (
    layout.STUDY / "tests/fixtures/search-questions-candidates.json"
)  # reported, never gated until reviewed
SETS = {"benchmark_v1": QUESTIONS, "candidates": CANDIDATES}


def ranks(
    workspace=layout.STUDY, questions=QUESTIONS, rerank: bool = False
) -> list[tuple[dict, int | None]]:
    """(question, rank of the answering passage among the first eight, or None), for each indexed library.
    `rerank` scores the search with its optional reranking stage; `run` and the gate leave it off."""
    from ti.tools.library.search import index

    out = []
    for t in json.loads(questions.read_text()):
        root = paths.library(t.get("library", "unfccc"), workspace)
        if not (root / paths.VECTORS).exists():
            continue
        hits = index.search(t["q"], root, 8, rerank=rerank)
        rank = next(
            (
                i + 1
                for i, h in enumerate(hits)
                if h["source_id"] == t["source"] and t["phrase"] in h["text"]
            ),
            None,
        )
        out.append((t, rank))
    return out


def score(result: list[tuple[dict, int | None]]) -> dict:
    by = defaultdict(list)
    for t, r in result:
        by[t.get("library", "unfccc")].append(r)
    return {
        lib: {
            "questions": len(rs),
            "first": sum(r == 1 for r in rs),
            "first_five": sum(bool(r and r <= 5) for r in rs),
        }
        for lib, rs in sorted(by.items())
    }


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """95% Wilson score interval for k of n."""
    if not n:
        return (0.0, 1.0)
    p = k / n
    d = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / d
    half = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, centre - half), min(1.0, centre + half))


def _share(k: int, n: int) -> dict:
    lo, hi = wilson(k, n)
    return {"k": k, "share": round(k / n, 3) if n else None, "ci95": [round(lo, 3), round(hi, 3)]}


def _row(rs: list[int | None]) -> dict:
    n = len(rs)
    return {
        "n": n,
        "ranked_first": _share(sum(r == 1 for r in rs), n),
        "first_five": _share(sum(bool(r and r <= 5) for r in rs), n),
    }


def source_kinds(lib: str, workspace=layout.STUDY) -> dict[str, str]:
    """source id -> "pdf", "web page" or "unknown", from the file the ledger names for it."""
    ledger = paths.library(lib, workspace) / paths.LEDGER
    kinds = {}
    if ledger.exists():
        for line in ledger.read_text().splitlines():
            e = json.loads(line)
            ext = (e.get("file") or "").rsplit(".", 1)[-1].lower()
            kinds[e["id"]] = {"pdf": "pdf", "html": "web page", "htm": "web page"}.get(
                ext, "unknown"
            )
    return kinds


def slices(result: list[tuple[dict, int | None]], kinds: dict[str, str]) -> dict:
    """The same counts by source kind, source language and question language. A slice's n is always shown:
    small slices are not to be over-read. A dimension no question records (source language in v1) is left out."""
    dims = {
        "source_kind": lambda t: kinds.get(t["source"], "unknown"),
        "source_language": lambda t: t.get("source_lang"),
        "question_language": lambda t: t.get("lang"),
    }
    out = {}
    for name, key in dims.items():
        groups = defaultdict(list)
        for t, r in result:
            groups[key(t)].append(r)
        if set(groups) <= {None}:
            continue
        out[name] = {
            str(v or "not recorded"): _row(rs)
            for v, rs in sorted(groups.items(), key=lambda x: str(x[0]))
        }
    return out


def summary(result: list[tuple[dict, int | None]], workspace=layout.STUDY) -> dict:
    """Per library: n, ranked first and in the first five with 95% Wilson intervals, then the same by slice."""
    by = defaultdict(list)
    for t, r in result:
        by[t.get("library", "unfccc")].append((t, r))
    return {
        lib: {**_row([r for _, r in rs]), "slices": slices(rs, source_kinds(lib, workspace))}
        for lib, rs in sorted(by.items())
    }


def run() -> dict:
    """Both question sets, each with intervals and slices. Only benchmark v1 is gated by the test."""
    out = {}
    for name, file in SETS.items():
        out[name] = (
            summary(ranks(questions=file)) if file.exists() else {"skipped": "no question file"}
        )
    return out
