"""The public copy of a library: context dropped, e-mail addresses replaced, source files unchanged."""

import json

from ti.tools.library import cli as lit
from ti.tools.library.catalogue import public


def _library(tmp_path):
    root = tmp_path / "data" / "literature" / "demo-literature"
    (root / "processed" / "records").mkdir(parents=True)
    entries = [
        {
            "id": "a",
            "title": "Write to info@example.org",
            "context": "copied passage, contact x.y@uni.edu",
            "anchor": "report",
            "status": "read",
            "open_access": {"copies": [{"license": "cc-by"}, {"license": None}]},
        },
        {
            "id": "b",
            "title": "Plain",
            "context": None,
            "found_via": ["c (para 2) mail z@q.co.uk"],
            "status": "in",
            "open_access": {"copies": [{"license": "cc-by-nc-nd"}]},
        },
        {"id": "c", "title": "Screened out", "status": "out"},
    ]
    (root / "ledger.jsonl").write_text("".join(json.dumps(e) + "\n" for e in entries))
    (root / "processed" / "records" / "a.json").write_text(
        json.dumps(
            {
                "id": "a",
                "citation": {"contact": "author@example.org"},
                "findings": [{"quote": "q", "page": 3}],
            }
        )
    )
    (root / "processed" / "catalogue.md").write_text("# Catalogue\nsee me@example.org\n")
    return root


def test_write_drops_context_and_scrubs_emails(tmp_path):
    root = _library(tmp_path)
    before = (root / "ledger.jsonl").read_text()
    counts = public.write(root)
    out = tmp_path / "data" / "public" / "literature" / "demo-literature"
    assert counts["out"] == str(out)

    ledger = [json.loads(line) for line in (out / "ledger.jsonl").read_text().splitlines()]
    assert all("context" not in e for e in ledger)
    assert ledger[0]["title"] == "Write to [e-mail removed]"
    assert ledger[1]["found_via"] == ["c (para 2) mail [e-mail removed]"]
    record = json.loads((out / "records.jsonl").read_text())
    assert record["citation"]["contact"] == "[e-mail removed]"
    assert record["findings"] == [{"quote": "q", "page": 3}]
    assert "@" not in (out / "catalogue.md").read_text()
    # title, found_via, record, catalogue; the one in the dropped context is not counted
    assert counts["emails_removed"] == 4
    assert counts["ledger_entries"] == 2 and counts["reading_records"] == 1
    assert (root / "ledger.jsonl").read_text() == before


def test_cli_public_with_out(tmp_path, capsys):
    root = _library(tmp_path)
    out = tmp_path / "elsewhere"
    lit.main(["--root", str(root), "public", "--out", str(out)])
    assert (out / "ledger.jsonl").is_file()
    assert json.loads(capsys.readouterr().out)["ledger_entries"] == 2


def test_write_shortens_home_folders(tmp_path):
    root = _library(tmp_path)
    (root / "processed" / "records" / "b.json").write_text(
        json.dumps(
            {
                "id": "b",
                "pages_read": "text at /Users/some-one/work/lib/b.txt and /home/other/x.pdf",
            }
        )
    )
    counts = public.write(root)
    text = (
        tmp_path / "data" / "public" / "literature" / "demo-literature" / "records.jsonl"
    ).read_text()
    assert "some-one" not in text and "/home/other" not in text and "~/work/lib/b.txt" in text
    assert counts["home_folders_shortened"] == 2


def test_screened_out_links_are_counted_not_listed(tmp_path):
    root = _library(tmp_path)
    counts = public.write(root)
    out = tmp_path / "data" / "public" / "literature" / "demo-literature"
    assert [json.loads(x)["id"] for x in (out / "ledger.jsonl").read_text().splitlines()] == [
        "a",
        "b",
    ]
    assert counts["ledger_by_status"] == {"in": 1, "out": 1, "read": 1}
    assert json.loads((out / "summary.json").read_text())["ledger_entries"] == 2


def test_public_index_holds_only_openly_licensed_sources_and_can_be_searched(tmp_path):
    import numpy as np
    import pandas as pd

    from ti.tools.library import paths
    from ti.tools.library.search import index

    root = _library(tmp_path)
    (root / paths.CHUNKS).mkdir(parents=True)
    (root / paths.INDEX).mkdir(parents=True)
    rows = [
        {
            "loc": "p.1",
            "section": None,
            "text": "lobbying at the climate talks, ask a@b.org",
            "source_id": "a",
            "title": "A",
            "chunk": 0,
        },
        {
            "loc": "p.1",
            "section": None,
            "text": "copyrighted words about lobbying",
            "source_id": "b",
            "title": "B",
            "chunk": 0,
        },
        {
            "loc": "p.2",
            "section": None,
            "text": "delegates and badges",
            "source_id": "a",
            "title": "A",
            "chunk": 1,
        },
    ]
    pd.DataFrame(rows).to_parquet(root / paths.PASSAGES)
    np.save(root / paths.VECTORS, np.eye(3, dtype=np.float32))
    (root / paths.INDEX_META).write_text(
        json.dumps({"built": "2026-12-23", "embedding_model": "m", "embedding_dimensions": 3})
    )
    counts = public.write(root)
    out = tmp_path / "data" / "public" / "literature" / "demo-literature"
    df = pd.read_parquet(out / paths.PASSAGES)
    assert (
        df.source_id.tolist() == ["a", "a"]
        and set(df.licence) == {"cc-by"}
        and "@" not in " ".join(df.text)
    )
    assert np.load(out / paths.VECTORS).tolist() == [[1, 0, 0], [0, 0, 1]]
    meta = json.loads((out / paths.INDEX_META).read_text())
    assert (
        meta["sources"] == 1
        and meta["sources_in_full_index"] == 2
        and meta["licences"] == {"a": "cc-by"}
    )
    assert counts["index_sources_left_out"] == 1
    (out / paths.VECTORS).unlink()  # keyword search alone needs no model
    assert index.search("lobbying", root=out, k=1)[0]["source_id"] == "a"
