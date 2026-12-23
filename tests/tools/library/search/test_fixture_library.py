"""The search code on a made-up library that is in git, so ranking is checked everywhere (design D3).

The real libraries are not in the repository, so `test_search_quality.py` is skipped on GitHub. This
test builds an index from ten invented texts (`tests/fixtures/search-library/`) and asks fourteen
questions worded differently from the texts. It runs the same code a real search runs: passages,
keyword scores, fusion, and the comparison table.

What it shows: a change that breaks ranking is caught on every machine. What it does not show: how
good search is on a real library. The texts are short and invented, the stand-in for the meaning
model is a count of letter groups, and the floors below were measured on these texts on 2026-12-23.
"""

import hashlib
import json
from pathlib import Path

import numpy as np
import pytest

from ti.tools.library import paths
from ti.tools.library.search import compare, index

FIXTURE = Path(__file__).resolve().parents[3] / "fixtures" / "search-library"
SOURCES = json.loads((FIXTURE / "sources.json").read_text())["sources"]
QUESTIONS = json.loads((FIXTURE / "questions.json").read_text())

# Measured on 2026-12-23, of 14 questions: keyword only, 10 ranked first and 13 in the first five;
# fused with the stand-in vectors, 9 and 13. The floors sit one below what was measured, so a small
# change in tie order does not fail the test and a broken ranker does. They are regression floors on
# invented texts, set after measuring; they are not a quality threshold for any study.
FLOOR_KEYWORD_FIRST = 9
FLOOR_KEYWORD_FIRST_FIVE = 12
FLOOR_FUSED_FIRST = 8
FLOOR_FUSED_FIRST_FIVE = 12


def stand_in_vectors(texts: list[str]) -> np.ndarray:
    """A fixed, model-free stand-in for the meaning model: counts of three-letter groups, hashed
    into 256 places and scaled to length one. The same text always gives the same vector."""
    out = np.zeros((len(texts), 256), dtype="float32")
    for row, text in enumerate(texts):
        t = " ".join(text.lower().split())
        for i in range(len(t) - 2):
            place = int.from_bytes(hashlib.sha256(t[i : i + 3].encode()).digest()[:2], "big") % 256
            out[row, place] += 1
        norm = np.linalg.norm(out[row])
        if norm:
            out[row] /= norm
    return out


def write_library(root: Path) -> None:
    text = root / paths.TEXT
    text.mkdir(parents=True)
    for s in SOURCES:
        doc = {
            "id": s["id"],
            "kind": "html",
            "title": s["heading"],
            "sections": [
                {
                    "heading": s["heading"],
                    "level": 2,
                    "paragraphs": [{"n": 1, "text": s["text"]}],
                }
            ],
        }
        (text / f"{s['id']}.json").write_text(json.dumps(doc))
        row = {"id": s["id"], "status": "in", "text": f"literature/{paths.TEXT}/{s['id']}.json"}
        with open(root / paths.LEDGER, "a") as fh:
            fh.write(json.dumps(row) + "\n")


@pytest.fixture
def keyword_only(tmp_path):
    write_library(tmp_path)
    meta = index.build(tmp_path, embed=False)
    assert meta["sources"] == len(SOURCES) and not meta["screened_in_without_passages"]
    return tmp_path


@pytest.fixture
def with_vectors(tmp_path, monkeypatch):
    monkeypatch.setattr(index, "_embed", stand_in_vectors)
    write_library(tmp_path)
    index.build(tmp_path, embed=True)
    assert (tmp_path / paths.VECTORS).exists()
    return tmp_path


def test_the_fixture_is_sound():
    by_id = {s["id"]: s["text"] for s in SOURCES}
    assert len(by_id) == len(SOURCES) == 10 and len(QUESTIONS) == 14
    for q in QUESTIONS:
        assert q["phrase"] in by_id[q["source"]], q
    assert {q["source"] for q in QUESTIONS} == set(by_id)  # every text is asked about


def test_keyword_ranking_finds_the_answering_text(keyword_only):
    rows = {r["method"]: r for r in compare.compare(QUESTIONS, keyword_only)}
    got = rows["keyword only"]
    assert got["questions"] == 14
    assert got["first"] >= FLOOR_KEYWORD_FIRST, got
    assert got["first_5"] >= FLOOR_KEYWORD_FIRST_FIVE, got
    # with no vectors the fused order is the keyword order, and "meaning only" has nothing to rank
    assert rows["fused (as search)"]["first"] == got["first"]
    assert rows["meaning only"]["first_10"] == 0


def test_fused_ranking_finds_the_answering_text(with_vectors):
    rows = {r["method"]: r for r in compare.compare(QUESTIONS, with_vectors)}
    got = rows["fused (as search)"]
    assert got["first"] >= FLOOR_FUSED_FIRST, got
    assert got["first_5"] >= FLOOR_FUSED_FIRST_FIVE, got
    assert rows["meaning only"]["first_10"] > 0  # the vectors were read and ranked on


def test_search_returns_the_source_and_place_of_the_answer(keyword_only):
    hits = index.search(
        "ex-minister wait before joining an industry they oversaw", keyword_only, k=3
    )
    assert hits[0]["source_id"] == "cooling"
    assert hits[0]["loc"] == "para 1" and hits[0]["section"] == "Cooling-off periods"


def test_an_unrelated_question_scores_nothing_on_keywords(keyword_only):
    hits = index.search("zebra xylophone quasar", keyword_only, k=3)
    assert all(h["keyword"] == 0 for h in hits)
