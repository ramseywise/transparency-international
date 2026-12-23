"""Searching every study's library at once: tagged hits, interleaved by rank, gaps reported.

Offline: the libraries are tiny temporary ones, indexed by keyword only (no embedding model).
"""

import json

import pytest

from ti.server import workspace as ws
from ti.tools.library import cli, paths
from ti.tools.library.search import multisearch
from ti.tools.library.search.index import build


def _doc(id_, text, title=None):
    return {
        "id": id_,
        "kind": "html",
        "title": title or id_.title(),
        "sections": [{"heading": None, "level": 0, "paragraphs": [{"n": 1, "text": text}]}],
    }


def _library(base, study, docs, index=True):
    """A library at <base>/<study>/literature/ holding these (id, text) documents."""
    lib = paths.library(study, base)
    (lib / paths.TEXT).mkdir(parents=True)
    with open(lib / paths.LEDGER, "w") as fh:
        for id_, text in docs:
            (lib / paths.TEXT / f"{id_}.json").write_text(json.dumps(_doc(id_, text)))
            fh.write(
                json.dumps(
                    {
                        "id": id_,
                        "title": id_.title(),
                        "status": "in",
                        "text": f"{study}/literature/{paths.TEXT}/{id_}.json",
                    }
                )
                + "\n"
            )
    if index:
        build(lib, embed=False)
    return lib


CLIMATE = "Climate lobbying disclosure rules require public registers of meetings with officials."
WEAKER = "Budgets and annexes are listed here."


@pytest.fixture
def base(tmp_path):
    _library(tmp_path, "alpha", [("a-strong", CLIMATE), ("a-weak", WEAKER)])
    _library(
        tmp_path, "beta", [("b-strong", CLIMATE + " Beta adds ethics rules."), ("b-weak", WEAKER)]
    )
    return tmp_path


def _folders(base, *names):
    return {n: paths.library(n, base) for n in names}


def test_interleave_takes_the_best_of_each_library_first_in_name_order():
    by_library = {
        "beta": [{"id": "b1"}, {"id": "b2"}, {"id": "b3"}],
        "alpha": [{"id": "a1"}, {"id": "a2"}],
    }
    merged = multisearch.interleave(by_library, k=10)
    assert [(h["library"], h["id"]) for h in merged] == [
        ("alpha", "a1"),
        ("beta", "b1"),
        ("alpha", "a2"),
        ("beta", "b2"),
        ("beta", "b3"),
    ]
    assert [h["id"] for h in multisearch.interleave(by_library, k=3)] == ["a1", "b1", "a2"]
    assert multisearch.interleave({}, k=3) == []


def test_every_hit_is_tagged_with_its_library_and_the_order_is_stable(base):
    out = multisearch.search_libraries("climate lobbying", _folders(base, "beta", "alpha"), k=4)
    assert out["searched"] == ["alpha", "beta"] and out["not_searched"] == {}
    assert [(h["library"], h["source_id"]) for h in out["hits"]][:2] == [
        ("alpha", "a-strong"),
        ("beta", "b-strong"),
    ]
    assert {h["library"] for h in out["hits"]} == {"alpha", "beta"}
    assert len(out["hits"]) == 4
    again = multisearch.search_libraries("climate lobbying", _folders(base, "alpha", "beta"), k=4)
    ids = lambda r: [(h["library"], h["source_id"], h["loc"]) for h in r["hits"]]  # noqa: E731
    assert ids(again) == ids(out)


def test_a_library_without_an_index_is_named_and_the_others_are_still_searched(base):
    _library(base, "gamma", [("g1", CLIMATE)], index=False)
    out = multisearch.search_libraries("climate", _folders(base, "alpha", "beta", "gamma"), k=6)
    assert out["searched"] == ["alpha", "beta"]
    assert list(out["not_searched"]) == ["gamma"] and "No index" in out["not_searched"]["gamma"]
    assert {h["library"] for h in out["hits"]} == {"alpha", "beta"}


def test_a_broken_index_is_reported_not_raised(base):
    (paths.library("beta", base) / paths.PASSAGES).write_text("half written")
    out = multisearch.search_libraries("climate", _folders(base, "alpha", "beta"))
    assert out["searched"] == ["alpha"] and "beta" in out["not_searched"]


def test_a_source_filter_is_looked_for_in_each_library(base):
    out = multisearch.search_libraries("climate", _folders(base, "alpha", "beta"), source="b-weak")
    assert {(h["library"], h["source_id"]) for h in out["hits"]} == {("beta", "b-weak")}
    assert out["without_source"] == ["alpha"]


def test_cli_search_without_a_library_searches_all_and_says_what_it_could_not(
    base, monkeypatch, capsys
):
    _library(base, "gamma", [("g1", CLIMATE)], index=False)
    monkeypatch.chdir(base)
    cli.main(["search", "climate lobbying", "-k", "3"])
    shown = capsys.readouterr().out
    assert "[alpha: a-strong," in shown and "[beta: b-strong," in shown
    assert "Libraries searched: alpha, beta." in shown
    assert "NOT searched: gamma" in shown and "not evidence of absence" in shown
    cli.main(["search", "climate lobbying", "--json"])
    data = json.loads(capsys.readouterr().out)
    assert data["searched"] == ["alpha", "beta"] and list(data["not_searched"]) == ["gamma"]
    assert all("library" in h for h in data["hits"])


def test_cli_search_with_a_library_named_is_as_before(base, monkeypatch, capsys):
    monkeypatch.chdir(base)
    cli.main(["--library", "alpha", "search", "climate lobbying", "--json"])
    hits = json.loads(capsys.readouterr().out)
    assert isinstance(hits, list) and {h["source_id"] for h in hits} == {"a-strong", "a-weak"}
    assert all("library" not in h for h in hits)


def test_cli_still_asks_for_a_name_for_other_commands(base, monkeypatch):
    monkeypatch.chdir(base)
    with pytest.raises(SystemExit, match="name the library"):
        cli.main(["export"])


def test_cli_search_stops_when_no_library_can_be_searched(tmp_path, monkeypatch):
    _library(tmp_path, "a", [("x", CLIMATE)], index=False)
    _library(tmp_path, "b", [("y", CLIMATE)], index=False)
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit, match="No library could be searched"):
        cli.main(["search", "climate"])


# ------------------------------------------------------------------ the MCP tool


@pytest.fixture(autouse=True)
def _no_embedding_model(monkeypatch):
    """The MCP server needs vectors.npy to exist; searching it must not load the real model."""
    import numpy as np

    from ti.tools.library.search import index

    monkeypatch.setattr(index, "_embed", lambda texts: np.zeros((len(texts), 4)))


def _mcp_root(base):
    (base / "CLAUDE.md").write_text("# Guide\n")
    return base


def test_mcp_search_without_a_library_merges_tags_and_reports(base):
    _library(base, "gamma", [("g1", CLIMATE)], index=False)
    _write_vectors(base, "alpha", "beta")
    out = ws.search_literature(_mcp_root(base), "climate lobbying", k=4)
    assert out["library"] is None
    assert [(r["library"], r["source_id"]) for r in out["results"]][:2] == [
        ("alpha", "a-strong"),
        ("beta", "b-strong"),
    ]
    assert out["results"][0]["title"] == "A-Strong"
    assert out["libraries_searched"] == ["alpha", "beta"]
    assert [x["library"] for x in out["libraries_not_searched"]] == ["gamma"]
    assert "missing" in out["libraries_not_searched"][0]["reason"]
    assert set(out["index"]) == {"alpha", "beta"}
    assert "NOT SEARCHED: gamma" in out["note"] and "does not show" in out["note"]


def test_mcp_search_with_a_library_named_keeps_the_single_library_reply(base):
    _write_vectors(base, "alpha", "beta")
    out = ws.search_literature(_mcp_root(base), "climate", library="alpha")
    # one library or all: the reply has the same fields (tests/server/test_contract.py, 2026-12-23)
    assert out["library"] == "alpha" and out["libraries_searched"] == ["alpha"]
    assert {r["source_id"] for r in out["results"]} <= {"a-strong", "a-weak"}


def test_mcp_search_finds_a_source_id_in_whichever_library_holds_it(base):
    _write_vectors(base, "alpha", "beta")
    out = ws.search_literature(_mcp_root(base), "climate", source_id="b-weak")
    assert {(r["library"], r["source_id"]) for r in out["results"]} == {("beta", "b-weak")}
    with pytest.raises(ws.NotAvailable, match="No source with id 'nobody'"):
        ws.search_literature(_mcp_root(base), "climate", source_id="nobody")


def test_mcp_search_says_so_when_no_library_can_be_searched(base):
    with pytest.raises(ws.NotAvailable, match="alpha: search index unusable"):
        ws.search_literature(_mcp_root(base), "climate")


def _write_vectors(base, *studies):
    """The server checks that vectors.npy exists and agrees with the passages."""
    import numpy as np
    import pandas as pd

    for study in studies:
        lib = paths.library(study, base)
        n = len(pd.read_parquet(lib / paths.PASSAGES))
        np.save(lib / paths.VECTORS, np.zeros((n, 4)))
