"""Write the public copy of one library: what a reader of the knowledge base may see, without what may not be
published.

Why (Ramsey, 2026-12-23): the repository is public. The library's ledger and reading records are what lets
someone outside see which sources were considered, why each was kept or dropped, and what each says. As
stored they cannot be published: the ledger's ``context`` field holds passages copied from crawled pages
(about a quarter of the unfccc ledger's 22 MB) and e-mail addresses turn up in ``context``, ``title`` and
``anchor``. The PDFs, saved pages, extracted text, passages and index stay private (copyright); code
rebuilds them from the raw files.

What it writes, under ``data/public/literature/<study>-literature/`` (the source files are not changed):

    ledger.jsonl    every source kept (screened in or read), with ``context`` removed and e-mail addresses
                    replaced; the links screened out are counted in summary.json
    processed/      the search index for the sources with an open licence on file (passages and vectors)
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
# A reading record sometimes says where on this computer the text was read from; the folder names the user.
HOME = re.compile(r"/(?:Users|home)/[^/\s\"']+/")
HOME_MARK = "~/"
# The public ledger lists the sources that were kept; the links that were screened out or never screened
# (most of the file) are counted in the summary and not listed.
KEPT = {"in", "read"}
# A passage is the text of its source. It is published only where a copy of the source is on file under a
# licence that allows passing the text on. No licence on file is not a licence.
OPEN_LICENCES = {"cc-by", "cc-by-sa", "cc0", "public-domain", "cc-by-nc", "cc-by-nc-sa"}


def scrub(value, counter: list[int]):
    """The value with every e-mail address replaced and every home folder shortened, in strings at any
    depth; counter[0] counts the addresses and, when there is one, counter[1] the folders."""
    if isinstance(value, str):
        new, n = EMAIL.subn(EMAIL_MARK, value)
        counter[0] += n
        new, n = HOME.subn(HOME_MARK, new)
        if len(counter) > 1:
            counter[1] += n
        return new
    if isinstance(value, list):
        return [scrub(v, counter) for v in value]
    if isinstance(value, dict):
        return {k: scrub(v, counter) for k, v in value.items()}
    return value


def open_licence(entry: dict) -> str:
    """The first licence on file for the source that allows its text to be passed on, else ""."""
    copies = (entry.get("open_access") or {}).get("copies") or []
    found = sorted({str(c.get("license")) for c in copies} & OPEN_LICENCES)
    return found[0] if found else ""


def write_index(root: Path, out: Path, licences: dict[str, str], counter: list[int]) -> dict:
    """The search index for the openly licensed sources only: the same three files, in the same places
    under ``out``, so a search with ``--root <out>`` works by keyword and by meaning."""
    import numpy as np
    import pandas as pd

    from ti.tools.library.search import index

    src_p, src_v, src_m = root / paths.PASSAGES, root / paths.VECTORS, root / paths.INDEX_META
    if not src_p.is_file() or index.half_published(root):
        return {"index": "no index to copy"}
    df = pd.read_parquet(src_p)
    keep = df["source_id"].isin(licences).to_numpy()
    part = df[keep].reset_index(drop=True)
    part["text"] = [scrub(x, counter) for x in part["text"]]
    part["licence"] = part["source_id"].map(licences)
    (out / paths.CHUNKS).mkdir(parents=True, exist_ok=True)
    (out / paths.INDEX).mkdir(parents=True, exist_ok=True)
    part.to_parquet(out / paths.PASSAGES, index=False)
    meta = json.loads(src_m.read_text(encoding="utf-8")) if src_m.is_file() else {}
    vectors = False
    if src_v.is_file():
        v = np.load(src_v)
        if len(v) == len(df):
            np.save(out / paths.VECTORS, v[keep])
            vectors = True
    if not vectors:
        (out / paths.VECTORS).unlink(missing_ok=True)
    kept = sorted(set(part["source_id"]))
    public_meta = {"built": meta.get("built"), "sources": len(kept), "passages": len(part),
                   "embedding_model": meta.get("embedding_model") if vectors else None,
                   "embedding_dimensions": meta.get("embedding_dimensions") if vectors else None,
                   "passage_words": meta.get("passage_words"),
                   "subset": "sources with an open licence on file; the full index is not published",
                   "sources_in_full_index": int(df["source_id"].nunique()), "passages_in_full_index": len(df),
                   "licences": {s: licences[s] for s in kept}}
    (out / paths.INDEX_META).write_text(json.dumps(public_meta, indent=1), encoding="utf-8")
    return {"index_sources": len(kept), "index_passages": len(part), "index_vectors": vectors,
            "index_sources_left_out": int(df["source_id"].nunique()) - len(kept)}


def public_dir(root: Path) -> Path:
    """data/public/literature/<library folder name>, beside data/literature/."""
    return root.resolve().parents[1] / paths.PUBLIC_HOME / root.name


def write(root: Path | str, out: Path | str | None = None) -> dict:
    """Write the public copy of the library at ``root``; return the counts."""
    root = Path(root)
    out = Path(out) if out else public_dir(root)
    out.mkdir(parents=True, exist_ok=True)
    emails = [0, 0]
    counts = {"library": root.name, "out": str(out)}

    ledger = root / paths.LEDGER
    n = 0
    statuses: dict[str, int] = {}
    licences: dict[str, str] = {}
    with ledger.open(encoding="utf-8") as src, (out / "ledger.jsonl").open("w", encoding="utf-8") as dst:
        for line in src:
            if not line.strip():
                continue
            entry = json.loads(line)
            status = str(entry.get("status") or "none")
            statuses[status] = statuses.get(status, 0) + 1
            if status not in KEPT:
                continue
            if open_licence(entry):
                licences[entry["id"]] = open_licence(entry)
            for field in DROPPED:
                entry.pop(field, None)
            dst.write(json.dumps(scrub(entry, emails), ensure_ascii=False) + "\n")
            n += 1
    counts["ledger_entries"] = n
    counts["ledger_by_status"] = dict(sorted(statuses.items()))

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

    counts.update(write_index(root, out, licences, emails))
    counts["emails_removed"] = emails[0]
    counts["home_folders_shortened"] = emails[1]
    counts["fields_dropped"] = sorted(DROPPED)
    counts["ledger_mb"] = round((out / "ledger.jsonl").stat().st_size / 1e6, 1)
    (out / "summary.json").write_text(json.dumps({k: v for k, v in counts.items() if k != "out"}, indent=1),
                                      encoding="utf-8")
    return counts
