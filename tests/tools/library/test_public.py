"""The public copy of a library: context dropped, e-mail addresses replaced, source files unchanged."""

import json

from ti.tools.library import cli as lit
from ti.tools.library.catalogue import public


def _library(tmp_path):
    root = tmp_path / "data" / "literature" / "demo-literature"
    (root / "processed" / "records").mkdir(parents=True)
    entries = [
        {"id": "a", "title": "Write to info@example.org", "context": "copied passage, contact x.y@uni.edu",
         "anchor": "report", "status": "read"},
        {"id": "b", "title": "Plain", "context": None, "found_via": ["c (para 2) mail z@q.co.uk"]},
    ]
    (root / "ledger.jsonl").write_text("".join(json.dumps(e) + "\n" for e in entries))
    (root / "processed" / "records" / "a.json").write_text(json.dumps(
        {"id": "a", "citation": {"contact": "author@example.org"}, "findings": [{"quote": "q", "page": 3}]}))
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
