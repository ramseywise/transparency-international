"""Library search, scored on questions with a known answer (tests/fixtures/search-questions.json).

Each question names the source that answers it and a phrase from the answering passage. It counts as found when
a passage from that source holding that phrase is among the first results. Do not edit a question to make it
pass: a miss is information. tests/tools/library/search/test_search_quality.py gates on these same ranks.
"""
import json
from collections import defaultdict

from ti import layout
from ti.tools.library import paths

QUESTIONS = layout.STUDY / "tests/fixtures/search-questions.json"


def ranks(workspace=layout.STUDY) -> list[tuple[dict, int | None]]:
    """(question, rank of the answering passage among the first eight, or None), for each indexed library."""
    from ti.tools.library.search import index

    out = []
    for t in json.loads(QUESTIONS.read_text()):
        root = paths.library(t.get("library", "unfccc"), workspace)
        if not (root / paths.VECTORS).exists():
            continue
        hits = index.search(t["q"], root, 8)
        rank = next((i + 1 for i, h in enumerate(hits)
                     if h["source_id"] == t["source"] and t["phrase"] in h["text"]), None)
        out.append((t, rank))
    return out


def score(result: list[tuple[dict, int | None]]) -> dict:
    by = defaultdict(list)
    for t, r in result:
        by[t.get("library", "unfccc")].append(r)
    return {lib: {"questions": len(rs), "first": sum(r == 1 for r in rs),
                  "first_five": sum(bool(r and r <= 5) for r in rs)} for lib, rs in sorted(by.items())}


def run() -> dict:
    return score(ranks()) if QUESTIONS.exists() else {"skipped": "no question file"}
