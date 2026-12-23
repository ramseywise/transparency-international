"""Cut one extracted source into passages (a paragraph run of a web page; neighbouring blocks of a PDF page).

No model, no files: a source's saved text in, a list of passages out.
"""

from __future__ import annotations

MIN_WORDS, MAX_WORDS = 60, 220


def _passages_html(doc: dict) -> list[dict]:
    out = []
    for section in doc["sections"]:
        buf, first = [], None
        last = None

        def flush(buf, first, last, section=section):
            loc = f"para {first}" if first == last else f"paras {first}-{last}"
            out.append({"loc": loc, "section": section["heading"], "text": " ".join(buf)})

        for p in section["paragraphs"]:
            buf.append(p["text"])
            first, last = first or p["n"], p["n"]
            if sum(len(t.split()) for t in buf) >= MIN_WORDS:
                flush(buf, first, last)
                buf, first = [], None
        if buf:
            flush(buf, first, last)
    return out


def _passages_pdf(doc: dict) -> list[dict]:
    out = []
    for page in doc["pages"]:
        buf: list[str] = []
        for block in page["blocks"]:
            words = block.split()
            while len(words) > MAX_WORDS:  # a very long block is cut
                out.append(
                    {
                        "loc": f"p.{page['page']}",
                        "section": None,
                        "text": " ".join(words[:MAX_WORDS]),
                    }
                )
                words = words[MAX_WORDS:]
            buf.append(" ".join(words))
            if sum(len(t.split()) for t in buf) >= MIN_WORDS:
                out.append({"loc": f"p.{page['page']}", "section": None, "text": " ".join(buf)})
                buf = []
        if buf:
            out.append({"loc": f"p.{page['page']}", "section": None, "text": " ".join(buf)})
    return out


def passages(doc: dict) -> list[dict]:
    rows = _passages_pdf(doc) if doc["kind"] == "pdf" else _passages_html(doc)
    for i, r in enumerate(rows):
        r.update(source_id=doc["id"], title=doc.get("title"), chunk=i)
    return [r for r in rows if len(r["text"].split()) >= 5]
