"""Write the public copy of one library: what a reader of the knowledge base may see, without what may not be
published.

Why (Ramsey, 2026-12-23): the repository is public. The library's ledger and reading records are what lets
someone outside see which sources were considered, why each was kept or dropped, and what each says. As
stored they cannot be published: the ledger's ``context`` field holds passages copied from crawled pages
(about a quarter of the unfccc ledger's 22 MB) and e-mail addresses turn up in ``context``, ``title`` and
``anchor``. The PDFs, saved pages, extracted text, passages and index stay private (copyright); code
rebuilds them from the raw files.

What it writes, under ``data/public/literature/<study>-literature/`` (the source files are not changed):

    ledger.jsonl    every source considered, with ``context`` removed and e-mail addresses replaced
    records.jsonl   the reading records, one per line, with e-mail addresses replaced
    catalogue.md    the sources by topic, with e-mail addresses replaced

``data/public/`` is still ignored by git. It is published only when a line in ``.gitignore`` says so, after
the copy has been looked at.

    uv run python -I -m ti.tools.library --library unfccc public
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from ti.tools.library import paths

# Fields left out of the public ledger, with the reason.
DROPPED = {
    "context": "text copied from the crawled page around a link; not ours to publish, and holds e-mail addresses",
}
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
EMAIL_MARK = "[e-mail removed]"


def scrub(value, counter: list[int]):
    """The value with every e-mail address replaced, in strings at any depth; counter[0] counts them."""
    if isinstance(value, str):
        new, n = EMAIL.subn(EMAIL_MARK, value)
        counter[0] += n
        return new
    if isinstance(value, list):
        return [scrub(v, counter) for v in value]
    if isinstance(value, dict):
        return {k: scrub(v, counter) for k, v in value.items()}
    return value


def public_dir(root: Path) -> Path:
    """data/public/literature/<library folder name>, beside data/literature/."""
    return root.resolve().parents[1] / paths.PUBLIC_HOME / root.name


def write(root: Path | str, out: Path | str | None = None) -> dict:
    """Write the public copy of the library at ``root``; return the counts."""
    root = Path(root)
    out = Path(out) if out else public_dir(root)
    out.mkdir(parents=True, exist_ok=True)
    emails = [0]
    counts = {"library": root.name, "out": str(out)}

    ledger = root / paths.LEDGER
    n = 0
    with ledger.open(encoding="utf-8") as src, (out / "ledger.jsonl").open("w", encoding="utf-8") as dst:
        for line in src:
            if not line.strip():
                continue
            entry = json.loads(line)
            for field in DROPPED:
                entry.pop(field, None)
            dst.write(json.dumps(scrub(entry, emails), ensure_ascii=False) + "\n")
            n += 1
    counts["ledger_entries"] = n

    records = sorted((root / paths.RECORDS).glob("*.json"))
    with (out / "records.jsonl").open("w", encoding="utf-8") as dst:
        for f in records:
            record = json.loads(f.read_text(encoding="utf-8"))
            dst.write(json.dumps(scrub(record, emails), ensure_ascii=False) + "\n")
    counts["reading_records"] = len(records)

    catalogue = root / paths.CATALOGUE
    if catalogue.is_file():
        (out / "catalogue.md").write_text(scrub(catalogue.read_text(encoding="utf-8"), emails),
                                          encoding="utf-8")
    counts["catalogue"] = catalogue.is_file()

    counts["emails_removed"] = emails[0]
    counts["fields_dropped"] = sorted(DROPPED)
    counts["ledger_mb"] = round((out / "ledger.jsonl").stat().st_size / 1e6, 1)
    return counts
