"""Stored records have a stated shape: a record that does not fit is refused, and what is on file fits."""

import json

import pytest

from ti import layout
from ti.studies.unfccc_delegates.lookups import records as lookup_records
from ti.studies.unfccc_delegates.lookups.schema import RECORD
from ti.tools import schemas
from ti.tools.library.catalogue.ledger import Ledger
from ti.tools.web import llm, pages, runs

GOOD = {
    "key": "k1",
    "delegation": "A",
    "organisation": "Gas Co",
    "identified": "yes",
    "kind": "business_and_commercial",
    "sector": "oil",
    "fossil": "tier_1",
    "renewable": "no",
    "url": "https://x.org",
    "quote": "produce oil",
    "note": "",
    "check": "quote on page",
    "model": "claude-sonnet-5-5",
    "client": "Claude Code",
    "codebook_version": "0.26",
    "date": "2026-12-25",
    "expert_checked": "no",
}


def test_errors_name_the_field_and_require_refuses():
    assert schemas.errors(GOOD, RECORD) == []
    faults = schemas.errors(GOOD | {"fossil": "tier_9", "date": "25/12/2026", "fosil": "x"}, RECORD)
    assert sorted(f.split(":")[0] for f in faults) == ["date", "fossil", "record"]
    assert "fosil" in " ".join(faults)  # a misspelt field is a fault, not a silent extra
    missing = {k: v for k, v in GOOD.items() if k != "check"}
    with pytest.raises(schemas.Invalid, match="'check' is a required property"):
        schemas.require(missing, RECORD, "look-up record k1")


def test_a_lookup_record_that_does_not_fit_is_not_written(tmp_path, monkeypatch):
    monkeypatch.setattr(pages, "fetch", lambda url, client, cache=None: {"ok": True, "text": "oil"})
    row = {"key": "k1", "delegation": "A", "organisation": "Gas Co"}
    reply = {"identified": "yes", "fossil": "tier_1", "url": "https://x.org", "quote": "oil"}
    args = (row, reply, "claude-sonnet-5-5", "0.26", None, tmp_path, None)
    out = lookup_records.save(*args, date="2026-12-25")
    assert schemas.errors(out, RECORD) == [] and (tmp_path / "k1.json").exists()
    (tmp_path / "k1.json").unlink()
    with pytest.raises(schemas.Invalid, match="date"):
        lookup_records.save(*args, date="yesterday")
    with pytest.raises(schemas.Invalid, match="prompt_sha256"):
        lookup_records.save(*args, date="2026-12-25", more={"prompt_sha256": "short"})
    assert not list(tmp_path.glob("*.json"))


def test_a_ledger_row_that_does_not_fit_stops_the_save(tmp_path):
    led = Ledger(tmp_path)
    led.add("https://x.org/a", title="A paper", found_via="search")
    led.save()
    before = led.path.read_text()
    assert schemas.errors(json.loads(before.splitlines()[0]), schemas.LEDGER_ROW) == []
    led.rows[0]["status"] = "maybe"
    with pytest.raises(schemas.Invalid, match="status"):
        led.save()
    led.rows[0] |= {"status": "in", "tear": 2}
    with pytest.raises(schemas.Invalid, match="tear"):
        led.save()
    assert led.path.read_text() == before


def test_the_run_line_is_checked_and_holds_the_prompt_checksum(tmp_path):
    plan = {"todo": ["k1"], "held": [], "saved": [], "missing": []}
    more = {"prompt_sha256": llm.prompt_sha256("the prompt"), "traces": "data/processed/t"}
    line = runs.manifest(
        "run", "m", "0.26", plan, [], llm.Usage().as_dict(), "2026-12-25", tmp_path, more
    )
    assert schemas.errors(line, schemas.RUN_LINE) == [] and line["traces"] == "data/processed/t"
    with pytest.raises(schemas.Invalid, match="date"):
        runs.manifest("run", "m", "0.26", plan, [], llm.Usage().as_dict(), "today", tmp_path)


def _on_file(pattern_root, pattern):
    return sorted(pattern_root.glob(pattern)) if pattern_root.is_dir() else []


def _check(paths, schema, read):
    """Every fault, by field, counted: a failing record's path is named, never its content."""
    bad = {}
    for p in paths:
        for i, rec in enumerate(read(p)):
            for fault in schemas.errors(rec, schema):
                bad.setdefault(fault.split(":")[0], []).append(f"{p.name}#{i}")
    return {field: (len(where), where[:3]) for field, where in bad.items()}


def _lines(p):
    return [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]


def _one(p):
    return [json.loads(p.read_text(encoding="utf-8"))]


def test_every_lookup_record_on_file_fits_its_schema():
    files = _on_file(layout.DATA / "one-pass", "records*/*.json")
    if not files:
        pytest.skip("no look-up records here")
    assert _check(files, RECORD, _one) == {}


def test_every_ledger_row_on_file_fits_its_schema():
    files = _on_file(layout.STUDY / "data/literature", "*-literature/ledger.jsonl")
    if not files:
        pytest.skip("no library here")
    assert _check(files, schemas.LEDGER_ROW, _lines) == {}


def test_every_reading_record_on_file_fits_its_schema():
    files = _on_file(layout.STUDY / "data/literature", "*-literature/processed/records/*.json")
    if not files:
        pytest.skip("no reading records here")
    assert _check(files, schemas.READING_RECORD, _one) == {}
