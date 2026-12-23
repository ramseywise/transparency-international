"""Offline tests for search/compare.py and for the one-way dependencies of the split search modules."""

import ast
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from ti.tools.library import paths
from ti.tools.library.search import compare, index

TEXTS = [
    ("s1", "p.1", "lobbying register disclosure rules for lobbyists " + "filler " * 8),
    ("s2", "p.2", "carbon budget emissions scenario temperature pathways " + "filler " * 8),
    (
        "s3",
        "p.3",
        "accreditation of observer organisations at the climate conference " + "filler " * 8,
    ),
    ("s4", "p.4", "delegations badges party overflow registration " + "filler " * 8),
    ("s1", "p.5", "lobbying meetings transparency of contacts with officials " + "filler " * 8),
    ("s5", "p.6", "fossil fuel industry presence at negotiations " + "filler " * 8),
]


def _fake_embed(texts):
    """A tiny deterministic 'meaning': counts of a few topic words, so meaning and keyword can disagree."""
    topics = ["lobbying", "carbon", "accreditation", "badges", "fossil", "transparency"]
    v = np.array(
        [[t.lower().count(w) + 0.1 * (i + 1) for i, w in enumerate(topics)] for t in texts],
        dtype=np.float32,
    )
    return v / np.linalg.norm(v, axis=1, keepdims=True)


@pytest.fixture
def root(tmp_path, monkeypatch):
    monkeypatch.setattr(index, "_embed", _fake_embed)
    df = pd.DataFrame(
        [
            {"source_id": s, "loc": loc, "section": None, "text": t, "title": None, "chunk": i}
            for i, (s, loc, t) in enumerate(TEXTS)
        ]
    )
    for made in (paths.PASSAGES, paths.VECTORS):
        (tmp_path / made).parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(tmp_path / paths.PASSAGES, index=False)
    with open(tmp_path / paths.VECTORS, "wb") as fh:
        np.save(fh, _fake_embed(df["text"].tolist()))
    return tmp_path


QUESTIONS = [
    {"q": "register of lobbyists", "source": "s1", "phrase": "lobbying register"},
    {
        "q": "transparency of meetings with officials",
        "source": "s1",
        "phrase": "transparency of contacts",
    },
    {"q": "who is accredited", "source": "s3", "phrase": "accreditation of observer"},
    {"q": "badges for delegations", "source": "s4", "phrase": "party overflow"},
    {"q": "an answer that is not there", "source": "s2", "phrase": "no such phrase"},
]


def test_fused_numbers_equal_what_search_gives(root):
    rows = {r["method"]: r for r in compare.compare(QUESTIONS, root)}
    fused = rows["fused (as search)"]
    found = []
    for q in QUESTIONS:
        hits = index.search(q["q"], root, 10)
        found.append(next((i + 1 for i, h in enumerate(hits) if compare.is_hit(q, h)), None))
    assert fused["first"] == sum(r == 1 for r in found)
    assert fused["first_5"] == sum(bool(r and r <= 5) for r in found)
    assert fused["first_10"] == sum(bool(r) for r in found)
    assert fused["mrr"] == round(sum(1 / r for r in found if r) / len(QUESTIONS), 3)
    assert fused["first_10"] >= 3  # the made-up index does answer most questions


def test_each_method_is_ranked_on_its_own_score(root):
    r = compare.ranks(QUESTIONS[0], root)
    assert r["keyword"] == 1  # "lobbying register" text shares the most query words
    assert set(r) == {"keyword", "meaning", "fused"}
    assert all(x is None or 1 <= x <= compare.DEPTH for x in r.values())


def test_rows_cover_the_same_questions_and_counts_are_nested(root):
    rows = compare.compare(QUESTIONS, root)
    assert [r["questions"] for r in rows] == [len(QUESTIONS)] * 3
    for r in rows:
        assert r["first"] <= r["first_5"] <= r["first_10"] <= len(QUESTIONS)
        assert 0 <= r["mrr"] <= 1


def test_index_without_vectors_has_no_meaning_row_hits(root):
    (root / paths.VECTORS).unlink()
    rows = {r["method"]: r for r in compare.compare(QUESTIONS, root)}
    assert rows["meaning only"]["first_10"] == 0


def test_load_questions_filters_by_library_and_csv_is_written(tmp_path, root):
    f = tmp_path / "q.json"
    f.write_text(json.dumps([*QUESTIONS[:2], {**QUESTIONS[2], "library": "eia"}]))
    assert len(compare.load_questions(f)) == 2
    assert len(compare.load_questions(f, "eia")) == 1
    out = tmp_path / "t" / "out.csv"
    compare.write_csv(compare.compare(QUESTIONS, root), out)
    lines = out.read_text().splitlines()
    assert lines[0] == "method,questions,first,first_5,first_10,mrr" and len(lines) == 4
    assert "fused (as search)" in compare.as_text(compare.compare(QUESTIONS, root))


def _imports(module: str) -> set[str]:
    src = Path(index.__file__).with_name(module + ".py").read_text()
    found = set()
    for node in ast.walk(ast.parse(src)):
        if isinstance(node, ast.ImportFrom) and node.module:
            found.add(node.module.rsplit(".", 1)[-1])
            found.update(a.name for a in node.names)
        elif isinstance(node, ast.Import):
            found.update(a.name.rsplit(".", 1)[-1] for a in node.names)
    return found


def test_split_modules_depend_one_way():
    """keyword, fusion and passages are pure; embedding and store depend on nothing in the search folder;
    only index (and compare, which reads index) pull the parts together."""
    parts = {"passages", "embedding", "keyword", "fusion", "store", "index", "compare", "chunks"}
    for pure in ("keyword", "fusion", "passages", "embedding", "store"):
        assert not _imports(pure) & parts, (
            f"{pure} imports another search module: {_imports(pure) & parts}"
        )
    assert not _imports("fusion") & {"store", "embedding", "fastembed"}
    assert not _imports("keyword") & {"store", "embedding", "fastembed", "pandas"}
    assert {"keyword", "fusion", "store", "embedding"} <= _imports("index")
    assert "compare" not in _imports("index")


def test_old_index_names_still_resolve():
    for name in (
        "build",
        "search",
        "passages",
        "half_published",
        "EMBED_MODEL",
        "MIN_WORDS",
        "MAX_WORDS",
        "_embed",
        "_bm25",
        "_tokens",
        "_write_meta",
        "_sha256",
        "os",
    ):
        assert hasattr(index, name), name
