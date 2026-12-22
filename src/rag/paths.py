"""Where a library keeps each kind of file.

Each study keeps its own library in ``<study>/literature/``, for example ``unfccc/literature/``;
the tools themselves are in ``src/rag/``. A library is a study's own knowledge base: its
screening decisions and topics belong to that study and are not inherited by another (rule 13).
The names below are relative to a library's folder, so the layout is defined once:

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

BASE = Path(".")  # the workspace root; a study's library is BASE/<study>/LIBRARY
LIBRARY = Path("literature")
# Names that cannot be a study: top-level folders of code. Which libraries exist is decided by the
# ledger file (see libraries()), not by this set.
NOT_LIBRARIES = {"src", "tests", "literature"}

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
    """The libraries that exist: the studies whose ``<study>/literature/`` holds a ledger."""
    base = Path(base)
    if not base.is_dir():
        return []
    return sorted(p.name for p in base.iterdir()
                  if p.is_dir() and not p.name.startswith(".") and (p / LIBRARY / LEDGER).is_file())


def library(name: str | None = None, base: Path | str = BASE) -> Path:
    """The folder of one library. With no name, the only library there is.

    A name need not exist yet: a new study starts its library by naming it. With no name and
    none or several libraries, this stops and says which exist, and never picks one.
    """
    base = Path(base)
    if name:
        if name in NOT_LIBRARIES or Path(name).name != name:
            raise ValueError(f"'{name}' is not a library name")
        return base / name / LIBRARY
    found = libraries(base)
    if len(found) == 1:
        return base / found[0] / LIBRARY
    raise ValueError(
        f"name the library: {', '.join(found)}" if found else f"no library found under {base}/"
    )
