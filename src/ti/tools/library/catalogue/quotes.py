"""Check that every quote in a reading record really is in the source.

A reading record is written by a language model. This check uses no model: each
quote is looked up in the text extracted from the source. A quote that cannot be
found is either a misquote or an invented one, and must be fixed or removed before
the record is used.

Results per quote:
  ok            found, and on the page the record gives (PDF) or anywhere (web page)
  wrong_page    found, but on a different page from the one given
  not_found     not in the source text
  too_short     fewer than MIN_CHARS characters of wording, which would be found in
                almost any text and so proves nothing

The pieces of a quote with an ellipsis must be in the source in the order the quote
gives them: the same pieces in another order are a different sentence.

A quote that is found comes back with where it is: `span`, (start, end) in the text of the
source as `source_text` joins it (`Source.original[start:end]` is the passage). A quote must
begin and end at the edge of a word, and there is one exact comparison: nothing "close enough"
counts as found.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from ti.tools import plaintext
from ti.tools.library import paths

MIN_CHARS = 15
RESULTS = ("ok", "wrong_page", "not_found", "too_short")
QUOTE_FIELDS = ("definitions", "proxies", "findings", "limitations")
_ELLIPSIS = re.compile(r"\s*(?:\[\s*(?:\.\.\.|…)\s*\]|\(\s*(?:\.\.\.|…)\s*\)|\.\.\.|…)\s*")
_TRANSLATE = str.maketrans(
    {
        "‘": "'",
        "’": "'",
        "‚": "'",
        "“": '"',
        "”": '"',
        "„": '"',
        "«": '"',
        "»": '"',
        "–": "-",
        "—": "-",
        "‐": "-",
        "‑": "-",
        "−": "-",
        "­": "",
        " ": " ",
    }
)


def normalise(text: str) -> str:
    """Lower case, plain quotes and dashes, single spaces. Wording is not touched."""
    # invisible characters (some PDF exports put a zero-width space round every word) are not
    # wording; plaintext.visible removes them, and the research server and the look-up use the
    # same function before they look for instruction-like text
    text = plaintext.visible(text).translate(_TRANSLATE)
    return re.sub(r"\s+", " ", text).strip().lower()


def _strings(node) -> list[str]:
    if isinstance(node, str):
        return [node]
    if isinstance(node, dict):
        return [s for v in node.values() for s in _strings(v)]
    if isinstance(node, list):
        return [s for v in node for s in _strings(v)]
    return []


@dataclass(frozen=True)
class Source:
    """A text as it was extracted, and its comparison form (folded once, used for every quote)."""

    original: str
    folded: plaintext.Folded

    @classmethod
    def of(cls, text: str) -> Source:
        return cls(text, plaintext.fold(text))


def source_text(doc: dict) -> tuple[Source, dict[int, tuple[str, str]]]:
    """The whole text of an extracted source, and the text of each page if it has pages."""
    if doc.get("pages"):
        # running text and table cells are kept apart, so that a table at the foot of a
        # page does not sit between the two halves of a sentence that crosses the page break
        pages = {
            p["page"]: (" ".join(_strings(p.get("blocks"))), " ".join(_strings(p.get("tables"))))
            for p in doc["pages"]
        }
        whole = " ".join([t for t, _ in pages.values()] + [t for _, t in pages.values()])
        return Source.of(whole), pages
    parts = [doc.get("title") or "", doc.get("description") or ""]
    parts += _strings(doc.get("sections")) + _strings(doc.get("figures"))
    return Source.of(" ".join(parts)), {}


def _segments(quote: str) -> list[str]:
    """A quote with an ellipsis is checked piece by piece."""
    quote = quote.strip().strip('"“”')
    pieces = (plaintext.fold(p).text.strip(" .,;:") for p in _ELLIPSIS.split(quote))
    return [s for s in pieces if len(s) >= 3]


def _page_number(page) -> int | None:
    if isinstance(page, int):
        return page
    m = re.fullmatch(r"\s*(?:pp?\.?\s*)?(\d+)\s*", str(page or ""))
    return int(m.group(1)) if m else None


def in_order(segs: list[str], text: Source) -> tuple[int, int] | None:
    """Where the pieces are, first to last, when every piece is in the text, each one after the
    end of the piece before it and each at the edges of words; None otherwise."""
    return plaintext.find_in_order(segs, text.folded, text.original)


def check_quote(quote: str, page, whole: Source, pages: dict) -> str:
    return locate(quote, page, whole, pages)[0]


def locate(quote: str, page, whole: Source, pages: dict) -> tuple[str, tuple[int, int] | None]:
    """The result for one quote and, when it is in the source, its span in `whole.original`."""
    segs = _segments(quote)
    span = in_order(segs, whole) if segs else None
    if span is None:
        return "not_found", None
    if sum(len(s) for s in segs) < MIN_CHARS:
        return "too_short", span
    n = _page_number(page)
    if pages and n is not None:
        # a quote may run over a page break, so the next page counts as well
        (text, tables), (next_text, next_tables) = (
            pages.get(n, ("", "")),
            pages.get(n + 1, ("", "")),
        )
        # running text first and tables after, the order source_text joins them in
        here = Source.of(" ".join((text, next_text, tables, next_tables)))
        if in_order(segs, here) is None:
            return "wrong_page", span
    return "ok", span


def check_record(record: dict, doc: dict) -> list[dict]:
    whole, pages = source_text(doc)
    out = []
    for field in QUOTE_FIELDS:
        for i, item in enumerate(record.get(field) or []):
            quote = (item or {}).get("quote")
            if not quote:
                continue
            result, span = locate(quote, item.get("page"), whole, pages)
            out.append(
                {
                    "id": record.get("id"),
                    "field": field,
                    "item": i,
                    "page": item.get("page"),
                    "quote": quote,
                    "result": result,
                    "span": list(span) if span else None,
                }
            )
    return out


def check_all(root: Path | str = "literature", ids: list[str] | None = None) -> dict:
    """Check every reading record under root/processed/records against root/processed/text."""
    root = Path(root)
    results, problems = [], []
    for path in sorted((root / paths.RECORDS).glob("*.json")):
        if ids and path.stem not in ids:
            continue
        try:
            record = json.loads(path.read_text())
        except json.JSONDecodeError as e:
            problems.append({"id": path.stem, "problem": f"the record is not valid JSON: {e}"})
            continue
        text = root / paths.TEXT / f"{path.stem}.json"
        if not text.exists():
            problems.append({"id": path.stem, "problem": "no extracted text to check against"})
            continue
        results += check_record(record | {"id": path.stem}, json.loads(text.read_text()))
    tally = {k: sum(r["result"] == k for r in results) for k in RESULTS}
    return {
        "records": len({r["id"] for r in results}),
        "quotes": len(results),
        **tally,
        "share_ok": round(tally["ok"] / len(results), 3) if results else None,
        "problems": problems,
        "failures": [r for r in results if r["result"] != "ok"],
    }
