"""Turn the reading records into small, self-contained "claim chunks" for search.

A reading record already holds what a reader needs from a source: its definitions, the
indicators it used, its findings, its limitations, and the lists and datasets it names,
each with an exact quote and a page. This module writes one chunk per such item, plus one
summary chunk per source (question, data, method). Each chunk carries its own citation, so
a search hit can be quoted and cited without opening anything else.

Why (2026-12-10): researchers reach the library from Claude Desktop through connectors, with
no code running on their side. Searching the full texts (43 MB for unfccc) fills a context
window with passages nobody chose; the records are the passages a reader already chose. The
chunks are one file, ``processed/claims.jsonl``, which a hosted search service can load (see
``ti.tools.library.search.weaviate_load``) and which is small enough to search by keyword in the repository.

No model is used and nothing is rewritten: every word in a chunk comes from the record. A
quote that the quote check flagged keeps its flag (``quote_check``), so a flagged quote is
never presented as checked.
"""

from __future__ import annotations

import json
from pathlib import Path

from ti.tools.library import paths

# record field -> (kind, the keys that hold the label and the statement)
FIELDS = {
    "definitions": ("definition", "term", "definition"),
    "proxies": ("indicator", "concept", "indicator"),
    "findings": ("finding", None, "claim"),
    "limitations": ("limitation", None, "point"),
    "recommendations": ("recommendation", None, "claim"),
    "recommendations_not_findings": ("recommendation", None, "point"),
    "recommendations_separate_from_findings": ("recommendation", None, "point"),
    "context_notes": ("context", None, "point"),
    "context_rules": ("context", None, "point"),
    "reference_lists_or_datasets": ("dataset", "name", "what_it_is"),
}
STATEMENT_KEYS = ("claim", "point", "definition", "indicator", "what_it_is")
KIND_LABEL = {
    "summary": "Source summary",
    "definition": "Definition",
    "indicator": "Indicator",
    "finding": "Finding",
    "limitation": "Limitation",
    "recommendation": "Recommendation",
    "context": "Context",
    "dataset": "List or dataset",
    "note": "Note",
}


def _authors(citation: dict) -> str:
    a = citation.get("authors") or []
    if isinstance(a, str):
        return a
    a = [str(x) for x in a if x]
    if len(a) > 3:
        return f"{a[0]} et al."
    return ", ".join(a)


def cite(citation: dict) -> str:
    """One-line citation from a record's citation fields. Missing parts are left out."""
    who = _authors(citation) or "Unknown author"
    year = citation.get("year") or "n.d."
    parts = [f"{who} ({year})", str(citation.get("title") or "").strip()]
    if citation.get("venue_or_publisher"):
        parts.append(str(citation["venue_or_publisher"]).strip())
    return ". ".join(p.rstrip(".") for p in parts if p) + "."


def _text(kind: str, label: str, statement: str, quote: str, short: str) -> str:
    """What the search engine reads: kind, statement, quote, and who said it."""
    head = f"{KIND_LABEL.get(kind, kind)}: " + (f"{label}: " if label else "") + statement
    lines = [head.strip()]
    if quote:
        lines.append(f'Quote: "{quote}"')
    lines.append(f"Source: {short}")
    return "\n".join(lines)


def _library_context(root: Path) -> tuple[dict, dict]:
    """Ledger rows by id, and the library's map (question and topic names), if present."""
    rows = {}
    ledger = root / paths.LEDGER
    if ledger.is_file():
        for line in ledger.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                rows[row.get("id")] = row
    lib_map = {}
    if (root / "map.json").is_file():
        lib_map = json.loads((root / "map.json").read_text(encoding="utf-8"))
    return rows, lib_map


def from_record(
    record: dict, library: str, row: dict | None = None, lib_map: dict | None = None
) -> list[dict]:
    """The chunks of one reading record: a summary, then one per item, in the record's order."""
    row, lib_map = row or {}, lib_map or {}
    sid = record["id"]
    citation = record.get("citation") or {}
    short = (
        f"{_authors(citation) or 'Unknown author'} ({citation.get('year') or 'n.d.'}), "
        f"{citation.get('title') or sid}"
    )
    topic_code = (lib_map.get("topic_of") or {}).get(sid) or ""
    raw_file = row.get("file") or ""
    base = {
        "library": library,
        "source_id": sid,
        "citation": cite(citation),
        "authors": _authors(citation),
        "year": citation.get("year") if isinstance(citation.get("year"), int) else None,
        "title": citation.get("title") or "",
        "url": citation.get("doi_or_url") or row.get("doi_or_url") or "",
        "source_type": citation.get("type") or "",
        "peer_reviewed": str(citation.get("peer_reviewed") or ""),
        "questions": [str(q) for q in record.get("relevant_to") or []],
        "topic": (lib_map.get("topics") or {}).get(topic_code, ""),
        # where the original is: the file name to look for in the shared drive
        "file_name": Path(raw_file).name if raw_file else "",
        "record": (paths.library(library) / paths.RECORDS / f"{sid}.json").as_posix(),
    }

    def chunk(kind: str, n: int, label: str, statement: str, quote: str, page, extra: dict) -> dict:
        return {
            "chunk_id": f"{library}:{sid}#{kind}-{n}",
            "kind": kind,
            **base,
            "label": label,
            "claim": statement,
            "quote": quote,
            "page": "" if page is None else str(page),
            **extra,
            "text": _text(kind, label, statement, quote, short),
        }

    summary = " ".join(
        f"{name}: {record[key].strip()}"
        for name, key in (("Question", "question"), ("Data", "data"), ("Method", "method"))
        if isinstance(record.get(key), str) and record[key].strip()
    )
    out = []
    if summary:
        out.append(chunk("summary", 1, "", summary, "", None, {"quote_check": ""}))

    counts: dict[str, int] = {}
    for field, items in record.items():
        if not (isinstance(items, list) and items and all(isinstance(i, dict) for i in items)):
            continue
        kind, label_key, statement_key = FIELDS.get(field, ("note", None, None))
        for item in items:
            statement = item.get(statement_key) if statement_key else None
            if not statement:  # an item written with another key, or an unknown field
                statement = next((item[k] for k in STATEMENT_KEYS if item.get(k)), None)
            if not statement:
                continue
            counts[kind] = counts.get(kind, 0) + 1
            extra = {"quote_check": str(item.get("quote_check") or "")}
            if "stated_by_authors" in item:
                extra["stated_by_authors"] = bool(item["stated_by_authors"])
            out.append(
                chunk(
                    kind,
                    counts[kind],
                    str(item.get(label_key) or "") if label_key else "",
                    str(statement).strip(),
                    str(item.get("quote") or "").strip(),
                    item.get("page"),
                    extra,
                )
            )
    return out


def build(root: Path | str, library: str | None = None) -> list[dict]:
    """Every chunk of a library, sources in id order."""
    root = Path(root)
    library = library or root.parent.name
    rows, lib_map = _library_context(root)
    out = []
    for path in sorted((root / paths.RECORDS).glob("*.json")):
        record = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(record, dict) and record.get("id"):
            out += from_record(record, library, rows.get(record["id"]), lib_map)
    return out


def write(root: Path | str, library: str | None = None) -> dict:
    """Write ``processed/claims.jsonl`` and return the counts."""
    root = Path(root)
    chunks = build(root, library)
    target = root / paths.CLAIMS
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8") as f:
        for c in chunks:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")
    kinds: dict[str, int] = {}
    for c in chunks:
        kinds[c["kind"]] = kinds.get(c["kind"], 0) + 1
    return {
        "file": str(target),
        "chunks": len(chunks),
        "sources": len({c["source_id"] for c in chunks}),
        "by_kind": dict(sorted(kinds.items())),
        "flagged_quotes": sum(bool(c["quote_check"]) for c in chunks),
        "without_quote": sum(
            not c["quote"] and c["kind"] not in ("summary", "dataset") for c in chunks
        ),
    }
