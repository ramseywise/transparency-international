"""Claim chunks copy the reading records word for word, and the loader sends nothing unasked."""

import json

import httpx
import pytest

from ti.tools.library import paths
from ti.tools.library.search import claims, weaviate_load

RECORD = {
    "id": "src1",
    "citation": {
        "authors": ["A. Author", "B. Writer"],
        "year": 2020,
        "title": "A study of lobbying",
        "venue_or_publisher": "Journal of Things",
        "doi_or_url": "https://example.org/s",
        "type": "journal article",
        "peer_reviewed": "yes",
    },
    "question": "Who lobbies?",
    "data": "Registers.",
    "method": "Counting.",
    "definitions": [
        {
            "term": "Lobbying",
            "definition": "Any contact meant to influence.",
            "quote": "any contact meant to influence",
            "page": 3,
        }
    ],
    "proxies": [],
    "findings": [
        {
            "claim": "Half were firms.",
            "quote": "half of them were firms",
            "page": "12-13",
            "quote_check": "found on a different page",
        },
        {"quote": "no statement here", "page": 1},
    ],
    "limitations": [
        {"point": "One year only.", "stated_by_authors": True, "quote": "", "page": None}
    ],
    "reference_lists_or_datasets": [
        {"name": "The register", "what_it_is": "A list of firms.", "page": 2}
    ],
    "odd_field": [{"point": "Kept as a note.", "quote": "kept", "page": 9}],
    "relevant_to": ["Q1"],
}


def library(tmp_path):
    root = tmp_path / "study" / "literature"
    (root / paths.RECORDS).mkdir(parents=True)
    (root / paths.RECORDS / "src1.json").write_text(json.dumps(RECORD), encoding="utf-8")
    (root / paths.LEDGER).write_text(
        json.dumps({"id": "src1", "file": "study/literature/raw/pdfs/Q1/src1.pdf"}) + "\n",
        encoding="utf-8",
    )
    (root / "map.json").write_text(
        json.dumps({"topics": {"A": "Lobbying"}, "topic_of": {"src1": "A"}}), encoding="utf-8"
    )
    return root


def test_one_chunk_per_item_with_its_quote_page_and_citation(tmp_path):
    chunks = claims.build(library(tmp_path))
    kinds = [c["kind"] for c in chunks]
    # the finding with no statement is dropped; the unknown field is kept as a note
    assert kinds == ["summary", "definition", "finding", "limitation", "dataset", "note"]
    d = chunks[1]
    assert d["chunk_id"] == "study:src1#definition-1"
    assert (d["label"], d["claim"], d["quote"], d["page"]) == (
        "Lobbying",
        "Any contact meant to influence.",
        "any contact meant to influence",
        "3",
    )
    assert d["citation"] == "A. Author, B. Writer (2020). A study of lobbying. Journal of Things."
    assert d["file_name"] == "src1.pdf" and d["topic"] == "Lobbying" and d["questions"] == ["Q1"]
    assert "any contact meant to influence" in d["text"] and "A. Author" in d["text"]
    assert len({c["chunk_id"] for c in chunks}) == len(chunks)


def test_a_flagged_quote_keeps_its_flag(tmp_path):
    chunks = claims.build(library(tmp_path))
    finding = next(c for c in chunks if c["kind"] == "finding")
    assert finding["quote_check"] == "found on a different page"
    assert finding["page"] == "12-13"
    assert all(c["quote_check"] == "" for c in chunks if c["kind"] != "finding")


def test_write_reports_counts(tmp_path):
    root = library(tmp_path)
    res = claims.write(root)
    lines = (root / paths.CLAIMS).read_text(encoding="utf-8").splitlines()
    assert res["chunks"] == len(lines) == 6
    assert res["sources"] == 1 and res["flagged_quotes"] == 1
    assert res["without_quote"] == 1  # the limitation with an empty quote


def test_loader_sends_nothing_unless_asked(tmp_path):
    root = library(tmp_path)
    claims.write(root)
    res = weaviate_load.run([str(root)], env={})  # no address, no key: still fine, nothing is sent
    assert res["sent"] is False and res["objects"] == 6 and res["batches"] == 1


def test_loader_needs_address_and_key_to_send(tmp_path):
    root = library(tmp_path)
    claims.write(root)
    with pytest.raises(SystemExit):
        weaviate_load.run([str(root)], send=True, env={})
    with pytest.raises(SystemExit):
        weaviate_load.run(
            [str(root)], send=True, env={"WEAVIATE_URL": "http://x", "WEAVIATE_API_KEY": "k"}
        )


def test_loader_creates_the_collection_and_reports_failures(tmp_path):
    root = library(tmp_path)
    claims.write(root)
    seen = []

    def handler(request):
        seen.append((request.method, request.url.path))
        if request.method == "GET":
            return httpx.Response(404)
        if request.url.path.endswith("/schema"):
            body = json.loads(request.content)
            assert body["class"] == "Claim"
            assert body["vectorConfig"]["default"]["vectorizer"]["text2vec-weaviate"][
                "properties"
            ] == ["text"]
            return httpx.Response(200, json=body)
        objs = json.loads(request.content)["objects"]
        out = [{"properties": o["properties"], "result": {"status": "SUCCESS"}} for o in objs]
        out[0]["result"] = {"status": "FAILED", "errors": {"error": [{"message": "bad"}]}}
        return httpx.Response(200, json=out)

    client = httpx.Client(base_url="https://c.example/v1", transport=httpx.MockTransport(handler))
    res = weaviate_load.run(
        [str(root)],
        send=True,
        client=client,
        env={"WEAVIATE_URL": "https://c.example", "WEAVIATE_API_KEY": "k"},
    )
    assert [m for m, _ in seen] == ["GET", "POST", "POST"]
    assert res["sent"] and res["failed"] == 1 and res["first_failures"][0]["error"] == "bad"


def test_objects_have_repeatable_ids_and_no_empty_values():
    chunk = {
        "chunk_id": "study:src1#finding-1",
        "text": "t",
        "quote": "",
        "year": None,
        "questions": [],
    }
    a, b = weaviate_load.objects([chunk]), weaviate_load.objects([chunk])
    assert a[0]["id"] == b[0]["id"]
    assert set(a[0]["properties"]) == {"chunk_id", "text"}
