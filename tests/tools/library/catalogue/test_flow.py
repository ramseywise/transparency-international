"""Flow counts in the PRISMA shape, and search saturation, from a small ledger."""

from ti.tools.library import cli as lit
from ti.tools.library import paths
from ti.tools.library.catalogue import flow
from ti.tools.library.catalogue.ledger import Ledger


def _library(tmp_path):
    root = tmp_path / "study" / "literature"
    led = Ledger(root)
    led.add("https://a.org/1", id="given", status="read", reason="supplied by the researcher")
    led.add("https://a.org/2", id="s-both", status="in", file="pdfs/2.pdf", found_by_search="q1")
    led.add("https://a.org/2", found_by_search="q2")
    led.add("https://a.org/3", id="s-one", status="in", found_by_search="q1")
    led.add(
        "https://a.org/4",
        id="s-off",
        status="out",
        found_by_search="q2",
        reason="screened on title and context, 2026-11-24: off topic",
    )
    led.add(
        "https://a.org/5", id="link-off", status="out", found_via="given (p.3)", reason="off topic"
    )
    led.add("https://a.org/6", id="link-wait", found_via="given (p.4)")
    led.add(
        "https://a.org/7",
        id="twin",
        status="out",
        found_via="given (p.5)",
        reason="duplicate: already held",
    )
    led.add(
        "https://a.org/8",
        id="gone",
        status="in",
        found_via="given (p.6)",
        reason="download failed: HTTP 403",
    )
    led.save()
    (root / paths.RECORDS).mkdir(parents=True)
    (root / paths.RECORDS / "given.json").write_text("{}")
    return root


def test_flow_counts(tmp_path):
    d = flow.build(_library(tmp_path))
    assert d["identified"] == {
        "supplied by the researcher": 1,
        "logged searches": 3,
        "links in held sources": 4,
        "other": 0,
    }
    assert d["total"] == 8 and d["duplicates_removed"] == 1
    assert d["waiting_to_be_screened"] == 1  # never counted as excluded
    assert (d["screened"], d["excluded"], d["sought"]) == (6, 2, 4)
    assert dict(d["excluded_reasons"]) == {"off topic": 2}  # date prefix stripped
    assert (d["not_retrieved"], d["held_not_yet_read"], d["read"]) == (2, 1, 1)
    assert dict(d["not_retrieved_reasons"]) == {"download failed": 1, "not downloaded": 1}


def test_saturation(tmp_path):
    d = flow.build(_library(tmp_path))
    by_q = {s["query"]: s for s in d["searches"]}
    assert by_q["q1"] == {"query": "q1", "found": 2, "relevant": 2, "only_here": 1}
    assert by_q["q2"] == {"query": "q2", "found": 2, "relevant": 1, "only_here": 0}
    # relevant finds: s-both twice, s-one once -> f1 = 1, N = 3
    assert d["found_by_one_search_only"] == 1 and d["coverage"] == round(1 - 1 / 3, 2)


def test_no_searches_means_no_coverage(tmp_path):
    root = tmp_path / "s" / "literature"
    led = Ledger(root)
    led.add("https://a.org/1", id="x", status="in", found_via="seed")
    led.save()
    d = flow.build(root)
    assert d["coverage"] is None and d["searches"] == []
    assert "cannot be measured" in flow.markdown(d)


def test_cli_writes_flow_md(tmp_path, capsys):
    root = _library(tmp_path)
    lit.main(["--root", str(root), "flow"])
    text = (root / paths.FLOW).read_text()
    assert "PRISMA 2020" in text and "```mermaid" in text and "| q1 | 2 | 2 | 1 |" in text
    assert "8 sources" in capsys.readouterr().out
