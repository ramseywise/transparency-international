"""Where a library keeps each kind of file.

Each study keeps its own library in ``data/literature/<study>-literature/``, for example
``data/literature/unfccc-literature/``; the tools themselves are in ``src/ti/tools/library/``. A library is a
study's own knowledge base: its screening decisions and topics belong to that study and are not
inherited by another (rule 13). The names below are relative to a library's folder, so the layout
is defined once:

    ledger.jsonl, fetch-log.jsonl   the catalogue and the record of every download
    raw/pdfs/<topic>/, raw/pages/<topic>/
                                    downloaded files, exactly as served; never changed in
                                    content. A new download lands at the top of pdfs/ or
                                    pages/ and the export step moves it to its topic folder
    processed/text/                 1. the text extracted from each raw file
    processed/chunks/               2. that text cut into passages (passages.parquet)
    processed/index/                3. one vector per passage (vectors.npy) and meta.json
    processed/records/              reading records (quotes, pages, claims)
    processed/claims.jsonl          the records as one chunk per claim, for search (rebuilt by `claims`)
    processed/reader-picks/         passages picked for a reader (a reading aid, not the index)
    processed/screening.json        export of the ledger with screening counts
    processed/flow.md               PRISMA-style flow counts and search saturation (`flow`)
    processed/catalogue.md          sources by topic (rebuilt on export)
    processed/open-access.md        open copies found for paywalled sources
"""

from __future__ import annotations

from pathlib import Path

BASE = Path(".")  # the workspace root; a study's library is BASE/HOME/<study>-literature
HOME = Path("data") / "literature"
SUFFIX = "-literature"
# The public copy of each library (catalogue/public.py), relative to data/: data/public/literature/<study>-literature/
PUBLIC_HOME = Path("public") / "literature"

LEDGER = Path("ledger.jsonl")
FETCH_LOG = Path("fetch-log.jsonl")
RAW = Path("raw")
PDFS = RAW / "pdfs"
PAGES = RAW / "pages"

PROCESSED = Path("processed")
RECORDS = PROCESSED / "records"
OPEN_ACCESS = PROCESSED / "open-access.md"
CATALOGUE = PROCESSED / "catalogue.md"
TEXT = PROCESSED / "text"
CHUNKS = PROCESSED / "chunks"
PASSAGES = CHUNKS / "passages.parquet"
INDEX = PROCESSED / "index"
VECTORS = INDEX / "vectors.npy"
INDEX_META = INDEX / "meta.json"
READER_PICKS = PROCESSED / "reader-picks"
SCREENING = PROCESSED / "screening.json"
CLAIMS = PROCESSED / "claims.jsonl"
FLOW = PROCESSED / "flow.md"


def libraries(base: Path | str = BASE) -> list[str]:
    """The libraries that exist: the studies whose ``<study>-literature/`` holds a ledger."""
    home = Path(base) / HOME
    if not home.is_dir():
        return []
    return sorted(
        p.name.removesuffix(SUFFIX)
        for p in home.iterdir()
        if p.is_dir()
        and p.name.endswith(SUFFIX)
        and p.name != SUFFIX
        and not p.name.startswith(".")
        and (p / LEDGER).is_file()
    )


def library(name: str | None = None, base: Path | str = BASE) -> Path:
    """The folder of one library. With no name, the only library there is.

    A name need not exist yet: a new study starts its library by naming it. With no name and
    none or several libraries, this stops and says which exist, and never picks one.
    """
    base = Path(base)
    if name:
        if Path(name).name != name or name.startswith(".") or name.endswith(SUFFIX):
            raise ValueError(f"'{name}' is not a library name (give the study, for example 'eia')")
        return base / HOME / f"{name}{SUFFIX}"
    found = libraries(base)
    if len(found) == 1:
        return base / HOME / f"{found[0]}{SUFFIX}"
    raise ValueError(
        f"name the library: {', '.join(found)}"
        if found
        else f"no library found under {base / HOME}/"
    )


def on_disk(stored: str | Path, root: Path | str) -> Path:
    """Where a path stored in a ledger or download log is now.

    Paths are stored as written at the time, from the workspace root. Libraries have moved since
    (``<study>/literature/`` until 2026-12-22), so a stored path that is no longer there is read
    from its ``raw/`` or ``processed/`` part on, inside the library ``root``. The ledger itself
    is not rewritten.
    """
    p = Path(stored)
    if p.exists():
        return p
    for marker in (RAW.name, PROCESSED.name):
        if marker in p.parts:
            return Path(root).joinpath(*p.parts[p.parts.index(marker) :])
    return p
