"""The source map: question groups, topic placement, and graph.json across several studies."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from ti.tools.libmap.graph import MULTI, UNKNOWN, build, clip, items, link, oa_pdf, topic, write
from ti.tools.libmap.topics import UNPLACED, clusters, place
from ti.tools.library import paths


def make_library(base: Path, study: str, sources: dict, cfg: dict | None = None) -> None:
    """A library with one ledger row, one record and two passages per source.

    ``sources`` maps id to (vector, ledger fields).
    """
    lib = paths.library(study, base)
    (lib / paths.RECORDS).mkdir(parents=True)
    (lib / paths.PASSAGES).parent.mkdir(parents=True)
    (lib / paths.VECTORS).parent.mkdir(parents=True)
    rows, vecs = [], []
    with open(lib / paths.LEDGER, "w") as f:
        for i, (v, fields) in sources.items():
            f.write(json.dumps({"id": i, **fields}) + "\n")
            (lib / paths.RECORDS / f"{i}.json").write_text(
                json.dumps(
                    {
                        "citation": {"title": f"Title {i}", "year": 2020},
                        "question": f"asks {i}",
                        "definitions": [{"term": "lobbying"}],
                        "method": f"method {i}",
                        "findings": [{"claim": f"claim {i}", "page": 3}, "plain claim"],
                    }
                )
            )
            for _ in range(2):
                rows.append({"source_id": i, "title": f"t {i}", "text": "lobbying text"})
                vecs.append(v)
    pd.DataFrame(rows).to_parquet(lib / paths.PASSAGES)
    np.save(lib / paths.VECTORS, np.array(vecs, dtype=float))
    if cfg is not None:
        (lib / "map.json").write_text(json.dumps(cfg))


@pytest.mark.parametrize(
    "tags,expected",
    [
        ("Q2", "Q2"),
        ("Q2, context", "Q2"),
        ("Q2, Q1", "Q1+Q2"),
        ("Q1, Q3", MULTI),
        ("context, method", "context"),
        ("other", UNKNOWN),
        (None, UNKNOWN),
    ],
)
def test_topic(tags, expected):
    labels = {"Q1": "", "Q2": "", "Q1+Q2": "", "method": "", "context": ""}
    assert topic(tags, labels) == expected


def test_place_named_and_nearest():
    V = np.array([[1, 0], [0, 1], [0.9, 0.1], [0.1, 0.9], [1, 0]], dtype=float)
    V /= np.linalg.norm(V, axis=1, keepdims=True)
    ids = ["a", "b", "c", "d", "e"]
    lt, placed = place(ids, V, {"a": "A", "b": "B", "e": UNPLACED})
    assert lt == {"a": "A", "b": "B", "c": "A", "d": "B", "e": UNPLACED}
    assert placed == {"c", "d"}


def test_place_without_topics_leaves_all_unplaced():
    lt, placed = place(["a", "b"], np.eye(2), {})
    assert set(lt.values()) == {UNPLACED} and not placed


def test_clusters_largest_first():
    V = np.array([[1, 0], [1, 0.01], [1, 0.02], [0, 1]], dtype=float)
    V /= np.linalg.norm(V, axis=1, keepdims=True)
    assert clusters(V, 0.1) == [[0, 1, 2], [3]]


def two_studies(base: Path) -> None:
    make_library(
        base,
        "alpha",
        {
            "a1": (
                [1, 0, 0],
                {
                    "question": "Q1",
                    "source_type": "academic",
                    "open_access": {
                        "copies": [
                            {"pdf": None, "landing": "https://x.org"},
                            {"pdf": "https://x.org/a1.pdf"},
                        ]
                    },
                },
            ),
            "a2": ([0.9, 0.1, 0], {"question": "Q1, Q2", "found_via": ["a1 (references)"]}),
            "a3": ([0, 1, 0], {"question": "method", "found_via": ["lead researcher"]}),
        },
        {
            "name": "Alpha",
            "questions": {"Q1": "q one", "Q2": "q two", "method": "Method"},
            "topics": {"A": "first", "B": "second"},
            "topic_of": {"a1": "A", "a3": "B"},
        },
    )
    make_library(
        base,
        "beta",
        {
            "b1": ([1, 0, 0], {"question": "Q1", "found_via": ["a1 (references)"]}),
            "b2": ([0, 0, 1], {}),
        },
    )


def test_build_two_studies(tmp_path):
    two_studies(tmp_path)
    G = build(tmp_path, k=1)
    by = {n["id"]: n for n in G["nodes"]}
    assert {n["study"] for n in G["nodes"]} == {"alpha", "beta"}
    assert G["meta"]["sources"] == 5 and set(G["meta"]["studies"]) == {"alpha", "beta"}
    assert by["a2"]["topic"] == MULTI  # no joint Q1+Q2 label in alpha
    assert by["a3"]["lead"] and by["a1"]["kind"] == "academic" and by["b2"]["kind"] == UNKNOWN
    assert by["a2"]["lt"] == "A" and by["a2"]["lt_near"] and not by["a1"]["lt_near"]
    assert {by["b1"]["lt"], by["b2"]["lt"]} == {UNPLACED}  # beta has no map.json
    assert G["meta"]["studies"]["beta"]["name"] == "BETA"
    assert by["a1"]["title"] == "Title a1" and by["a1"]["passages"] == 2
    # edges never cross studies; b1's found_via names a source in another library
    for e in G["edges"]:
        assert by[e["source"]]["study"] == by[e["target"]]["study"]
    cites = {(e["source"], e["target"]) for e in G["edges"] if e["type"] == "cites"}
    assert cites == {("a1", "a2")}


def test_build_refuses_an_id_in_two_studies(tmp_path):
    make_library(tmp_path, "alpha", {"x": ([1, 0], {})})
    make_library(tmp_path, "beta", {"x": ([0, 1], {})})
    with pytest.raises(ValueError, match="more than one library"):
        build(tmp_path)


def test_build_refuses_mismatched_index(tmp_path):
    make_library(tmp_path, "alpha", {"x": ([1, 0], {}), "y": ([0, 1], {})})
    np.save(paths.library("alpha", tmp_path) / paths.VECTORS, np.eye(2)[:1])
    with pytest.raises(ValueError, match="rebuild the index"):
        build(tmp_path)


def test_write_page_and_graph(tmp_path):
    two_studies(tmp_path / "ws")
    write(tmp_path / "out", tmp_path / "ws", k=1)
    G = json.loads((tmp_path / "out" / "graph.json").read_text())
    assert len(G["nodes"]) == 5
    assert "graph.json" in (tmp_path / "out" / "index.html").read_text()


def test_clip():
    assert clip("  a\n b  ", 10) == "a b"
    assert clip("abcdefghij", 5) == "abcd…" and clip(None, 5) == ""


def test_items_takes_dicts_and_strings_and_caps():
    rows = [{"claim": "one", "page": 2}, "two", {"claim": ""}, {"claim": "four"}]
    assert items(rows, "claim", 10, 50) == [
        {"text": "one", "page": 2},
        {"text": "two", "page": None},
        {"text": "four", "page": None},
    ]
    assert len(items(rows, "claim", 1, 50)) == 1 and items(None, "claim", 3, 50) == []


@pytest.mark.parametrize(
    "row,expected",
    [
        ({}, None),
        ({"open_access": None}, None),
        ({"open_access": "yes"}, None),
        ({"open_access": {"copies": [{"pdf": None}, {"pdf": "https://p.pdf"}]}}, "https://p.pdf"),
        (
            {
                "open_access": {
                    "copies": [
                        {"pdf": "https://pub.pdf", "version": "publishedVersion"},
                        {"pdf": "https://repo.pdf", "version": "acceptedVersion"},
                    ]
                }
            },
            "https://repo.pdf",
        ),
    ],
)
def test_oa_pdf(row, expected):
    assert oa_pdf(row) == expected


def test_build_carries_record_detail(tmp_path):
    two_studies(tmp_path)
    by = {n["id"]: n for n in build(tmp_path, k=1)["nodes"]}
    assert by["a1"]["method"] == "method a1" and by["a1"]["nfindings"] == 2
    assert by["a1"]["findings"][0] == {"text": "claim a1", "page": 3}
    assert by["a1"]["pdf"] == "https://x.org/a1.pdf" and by["a2"]["pdf"] is None
    assert by["a1"]["limitations"] == [] and by["a1"]["data"] == ""


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("https://doi.org/10.1/x", "https://doi.org/10.1/x"),
        ("https://a.org/p; also https://b.org", "https://a.org/p"),
        ("doi:10.1016/j.eiar.2006.12.001", "https://doi.org/10.1016/j.eiar.2006.12.001"),
        ("10.1002/wcc.497 (taken from the source id)", "https://doi.org/10.1002/wcc.497"),
        ("10.1080/0707.25; https://shs.hal.science/h", "https://doi.org/10.1080/0707.25"),
        ("arXiv:2307.13106v1", "https://arxiv.org/abs/2307.13106v1"),
        ("www.u4.no/r/BR2505", "https://www.u4.no/r/BR2505"),
        (
            "climateintegrity.org/big-oil-lies-report",
            "https://climateintegrity.org/big-oil-lies-report",
        ),
        ("PII: S0195-9255(00)00036-6 (DOI not printed in text)", None),
        ("ISBN 978-3-96076-292-8", None),
        (None, None),
    ],
)
def test_link(raw, expected):
    assert link(raw) == expected


def test_build_only_read_drops_unread_before_neighbours(tmp_path):
    two_studies(tmp_path)
    (paths.library("alpha", tmp_path) / paths.RECORDS / "a2.json").unlink()
    full, part = build(tmp_path, k=1), build(tmp_path, k=1, only_read=True)
    assert "a2" in {n["id"] for n in full["nodes"]}
    assert {n["id"] for n in part["nodes"]} == {"a1", "a3", "b1", "b2"}
    assert all("a2" not in (e["source"], e["target"]) for e in part["edges"])
    assert part["meta"]["only_read"] and part["meta"]["studies"]["alpha"]["sources"] == 2


@pytest.mark.parametrize(
    "tags, expected",
    [
        ("Q1", ["Q1"]),
        ("Q2, Q1", ["Q1", "Q2"]),
        ("Q10,Q2", ["Q2", "Q10"]),
        ("context", []),
        (None, []),
        ("Q1, Q1", ["Q1"]),
    ],
)
def test_questions(tags, expected):
    from ti.tools.libmap.graph import questions

    assert questions(tags) == expected
