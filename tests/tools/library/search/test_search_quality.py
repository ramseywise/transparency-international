"""Does search find the right passage? Checked against questions with a known answer.

Each question in tests/fixtures/search-questions.json names the source that answers it
and a phrase from the answering passage, and may name the study library it is in
("library"; unfccc when absent). A question counts as found when a passage from that
source containing that phrase is among the first results.

Each library is scored on its own questions. The thresholds sit just under the unfccc
result measured on 2026-11-24 (17 of 22 first, 20 of 22 in the first five), so the test
fails if search gets worse. They are applied only to a library with at least MIN_GATED
questions: with fewer, one miss moves the share by a third and the threshold means
nothing. A smaller library's result is printed as its baseline, not gated.

Do not edit a question to make it pass: a miss is information. Known misses on
2026-11-24: the question asked in German, and the question asking for a definition.
eia (2026-11-29, 3 questions): 1 first, 1 in the first five; the UNEP screening-lists
passage and the Sadler UK-statements passage are not in the first five.

Skipped when the unfccc library has not been indexed (for example on a fresh copy);
questions for another library are left out when that library has no index.
"""

import json
from collections import defaultdict

import pytest

from ti import layout
from ti.tools.library import paths

# Questions without a "library" field are about the UNFCCC study's library.
WORKSPACE = layout.STUDY
ROOT = paths.library("unfccc", WORKSPACE)
QUESTIONS = layout.STUDY / "tests" / "fixtures" / "search-questions.json"
MIN_GATED = 10

pytestmark = pytest.mark.skipif(
    not (ROOT / paths.VECTORS).exists() or not QUESTIONS.exists(),
    reason="the literature index has not been built",
)


def ranks() -> list[tuple[dict, int | None]]:
    from ti.tools.library.search import index

    out = []
    for t in json.loads(QUESTIONS.read_text()):
        root = paths.library(t.get("library", "unfccc"), WORKSPACE)
        if not (root / paths.VECTORS).exists():
            continue
        hits = index.search(t["q"], root, 8)
        rank = next((i + 1 for i, h in enumerate(hits)
                     if h["source_id"] == t["source"] and t["phrase"] in h["text"]), None)
        out.append((t, rank))
    return out


def test_search_finds_the_answering_passage():
    by_library = defaultdict(list)
    for t, r in ranks():
        by_library[t.get("library", "unfccc")].append((t, r))
    assert by_library, "no questions"
    failures = []
    for lib, result in sorted(by_library.items()):
        first = sum(r == 1 for _, r in result)
        top5 = sum(bool(r and r <= 5) for _, r in result)
        missed = [t["q"] for t, r in result if not r or r > 5]
        n = len(result)
        gated = n >= MIN_GATED
        print(f"\nsearch quality [{lib}{'' if gated else ', not gated'}]: "
              f"{first} of {n} first, {top5} of {n} in the first five; missed: {missed}")
        if gated and top5 / n < 0.85:
            failures.append(f"{lib}: only {top5} of {n} in the first five; missed: {missed}")
        if gated and first / n < 0.70:
            failures.append(f"{lib}: only {first} of {n} ranked first")
    assert not failures, "; ".join(failures)
