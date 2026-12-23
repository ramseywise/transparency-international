"""Turn each collected PDF into lines of text, with the page each line is on.

Output: ``processed/proceedings/lines.parquet``, one row per line:
id, page, line, text, text_raw, size, small.

``size`` is the largest font size on the line. The body size of a document is the size most of its
characters are set in. Text clearly smaller than that is a footnote or a footnote mark:

- a line that is small throughout is flagged ``small`` (a footnote); later steps leave it out;
- a small piece inside a normal line (the mark after a word) is dropped from ``text`` and kept in
  ``text_raw``.

Nothing is thrown away: ``text_raw`` always holds the line as it stands in the PDF.
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path

import pandas as pd
import pymupdf

SMALL = 0.86  # a span below this share of the body size counts as small


def pdf_lines(raw: bytes) -> list[dict]:
    """Lines of one PDF in reading order."""
    doc = pymupdf.open(stream=raw, filetype="pdf")
    pages = []
    sizes: Counter = Counter()
    for pno, page in enumerate(doc, start=1):
        for block in page.get_text("dict").get("blocks", []):
            for ln in block.get("lines", []):
                spans = [
                    (s.get("text", ""), round(float(s.get("size", 0)), 1))
                    for s in ln.get("spans", [])
                ]
                if not "".join(t for t, _ in spans).strip():
                    continue
                for t, z in spans:
                    sizes[z] += len(t.strip())
                pages.append((pno, spans))
    doc.close()
    if not pages:
        return []
    body = sizes.most_common(1)[0][0]
    out = []
    for n, (pno, spans) in enumerate(pages, start=1):
        raw_text = "".join(t for t, _ in spans)
        big = "".join(t for t, z in spans if z >= SMALL * body or not t.strip())
        small = not big.strip()
        out.append(
            {
                "page": pno,
                "line": n,
                "text": (raw_text if small else big).strip(),
                "text_raw": raw_text.strip(),
                "size": max(z for _, z in spans),
                "small": small,
            }
        )
    return out


def run(study: Path) -> dict:
    raw_root = study / "data" / "raw" / "proceedings"
    out_root = study / "data" / "processed" / "proceedings"
    docs = pd.read_parquet(out_root / "documents.parquet")
    rows, counts = [], {"files": 0, "extracted": 0, "not_pdf": 0, "no_text": 0, "failed": 0}
    problems = []
    for doc_id, rel in zip(docs["id"], docs["file_en"], strict=True):
        if not rel:
            continue
        counts["files"] += 1
        path = raw_root / rel
        if path.suffix.lower() != ".pdf":
            counts["not_pdf"] += 1
            problems.append({"id": int(doc_id), "problem": f"not a PDF ({path.suffix})"})
            continue
        try:
            lines = pdf_lines(path.read_bytes())
        except Exception as e:  # a damaged file must not stop the run; it is listed
            counts["failed"] += 1
            problems.append(
                {"id": int(doc_id), "problem": f"could not be read: {type(e).__name__}"}
            )
            continue
        if not lines:
            counts["no_text"] += 1
            problems.append({"id": int(doc_id), "problem": "no text layer (scanned?)"})
            continue
        counts["extracted"] += 1
        rows += [{"id": int(doc_id), **ln} for ln in lines]
    cols = ["id", "page", "line", "text", "text_raw", "size", "small"]
    pd.DataFrame(rows, columns=cols).to_parquet(out_root / "lines.parquet", index=False)
    pd.DataFrame(problems, columns=["id", "problem"]).to_csv(
        out_root / "extract-problems.csv", index=False
    )
    counts["lines"] = len(rows)
    return counts
