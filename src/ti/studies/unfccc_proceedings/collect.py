"""Download the UNFCCC session-document index and the files it lists.

The index is one JSON file (gzip-compressed) at ``/documents/metadata/all``. Each record lists its
files by language; a file sits at ``/documents/<id>/files/<language>/<filename>`` (the address the
site's own pages use; checked 2026-12-09).

What is written:

raw/proceedings/unfccc-index/<date>/all.json.gz   the index exactly as downloaded
raw/proceedings/unfccc-docs/<id>/<language>/<filename>
raw/proceedings/ods/<id>/en/<symbol>.pdf          only with ``ods=True`` (see below)
raw/proceedings/manifest.csv                      one row per download attempt
processed/proceedings/documents.parquet           one row per record, public fields only
processed/proceedings/downloads.csv               every manifest row, with source and terms filled

A body is kept only if it is the kind of file its name says (a PDF starts with ``%PDF``). A site
that sits behind a bot filter can answer 200 with a challenge page; saved once under a document's
name it would never be fetched again, so it is refused: a manifest row, no file. A file already
held that is not what its name says is counted and left out of ``file_en``; it is not deleted.

Second route (closed): a record with a symbol and no English file could be asked for at the UN
Official Document System by symbol (``ods_url``). That site's robots file forbids automated access
to the address (``ODS_CLOSED``), so the command line refuses it and ``probe`` does not ask it.
``probe`` measures what the records' own pages at the UNFCCC site show; it saves no document.

The manifest's first nine columns are as before; ``source``, ``terms`` and ``attribution`` were
added on 2026-12-26. A manifest written before that keeps its nine columns untouched, and later
rows go to ``manifest-2.csv`` beside it; ``read_manifest`` reads both.

Submission records in the index carry a contact person's name, email and phone. The study works at
organisation level, so only the fields in ``PUBLIC_FIELDS`` reach ``data/processed/``; the raw index
stays in ``data/raw/``, which is not tracked.
"""

from __future__ import annotations

import csv
import gzip
import hashlib
import json
import re
import time
from datetime import date
from pathlib import Path
from urllib.parse import quote

import httpx
import pandas as pd

BASE = "https://docs.unfccc.int"
INDEX_URL = f"{BASE}/documents/metadata/all"
USER_AGENT = "research-collector/0.1 (httpx)"
TIMEOUT = 60.0
DELAY = 1.0
MAX_BYTES = 50_000_000
ODS = "https://documents.un.org/api/symbol/access"
# The route is built and tested against a stand-in, and is not used against the live site.
ODS_CLOSED = (
    "the UN Official Document System is not asked: https://documents.un.org/robots.txt, read "
    "2026-12-26, says 'User-agent: *' with 'Disallow: /doc', 'Disallow: /access' and "
    "'Disallow: /api', and the route's address is under /api"
)
# Where a record's own page is taken to be. Not verified against the site: the probe reports the
# HTTP status of every page, so a wrong address shows as refusals, not as "no English file".
LANDING = BASE + "/documents/{id}"

# What each source lets its files be used for. Neither terms page could be read by a script on
# 2026-12-26 (unfccc.int returned an empty page, un.org answered 403), so the terms are unknown
# until a person reads them: "not read" is the answer, not a gap to fill from memory.
SOURCES = {
    "unfccc-index": {
        "terms": "not read (https://unfccc.int/this-site/terms-of-use gave no text, 2026-12-26)",
        "attribution": "UNFCCC secretariat, docs.unfccc.int",
    },
    "ods": {
        "terms": "not read (https://www.un.org/en/about-us/terms-of-use answered 403, 2026-12-26)",
        "attribution": "United Nations Official Document System, documents.un.org",
    },
}

# The first bytes a file of each kind starts with.
MAGIC = {
    ".pdf": (b"%PDF",),
    ".docx": (b"PK\x03\x04",),
    ".xlsx": (b"PK\x03\x04",),
    ".pptx": (b"PK\x03\x04",),
    ".zip": (b"PK\x03\x04",),
    ".doc": (b"\xd0\xcf\x11\xe0",),
    ".xls": (b"\xd0\xcf\x11\xe0",),
    ".ppt": (b"\xd0\xcf\x11\xe0",),
}
HTML = re.compile(rb"^\s*(<!doctype html|<html|<head|<script|<body)", re.I)


def wrong_type(head: bytes, filename: str) -> str:
    """'' when the first bytes fit the file name; otherwise what to write in the manifest. A PDF
    may carry a few bytes before its header, so the first 1024 are searched. A name with an
    extension not listed here is refused only when the bytes are a web page."""
    ext = Path(filename).suffix.lower()
    if ext == ".pdf":
        ok = b"%PDF" in head[:1024]
    elif ext in MAGIC:
        ok = head.startswith(MAGIC[ext])
    else:
        ok = ext in (".htm", ".html") or not HTML.match(head)
    if ok:
        return ""
    what = "a web page" if HTML.match(head) else "another kind of file"
    return f"refused: not a {ext.lstrip('.') or 'document'} file ({what})"


def ods_url(symbol: str) -> str:
    return f"{ODS}?s={quote(symbol, safe='')}&l=en&t=pdf"


def source_of(url: str) -> str:
    """Which source an address belongs to, from the address itself."""
    if url.startswith(ODS):
        return "ods"
    return "unfccc-index" if url.startswith(BASE) else ""


def safe_name(name: str) -> bool:
    """A plain file name: no folder part, no leading dot, no control characters. The name comes
    from the site, so it is checked before it is used as a path."""
    return (
        bool(name)
        and len(name) <= 200
        and name == Path(name).name
        and "\\" not in name
        and not name.startswith(".")
        and all(ord(c) >= 32 for c in name)
    )


MANIFEST_COLUMNS = [
    "id",
    "language",
    "filename",
    "url",
    "date",
    "status",
    "bytes",
    "sha256",
    "path",
    "source",
    "terms",
    "attribution",
]

# The only index fields copied to data/processed/. Contact fields and free-text fields of
# submissions (which can name people) are left out on purpose.
PUBLIC_FIELDS = [
    "id",
    "title",
    "portal",
    "symbol",
    "version",
    "codocMainItemId",
    "prevDocumentId",
    "nextDocumentId",
    "publicationDate",
    "changed",
    "unpublished",
    "notes",
    "organizationName",
    "onBehalfOf",
    "submissionDate",
]


def read_index(raw: bytes) -> dict:
    """The index as a dict, whether or not the bytes are still gzip-compressed."""
    if raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    return json.loads(raw)


def file_url(doc_id: int | str, language: str, filename: str) -> str:
    return f"{BASE}/documents/{doc_id}/files/{quote(language)}/{quote(filename)}"


def _titles(value) -> str:
    """'a; b' from a term or a list of terms ({'title': ...})."""
    if isinstance(value, dict):
        value = [value]
    if not isinstance(value, list):
        return ""
    return "; ".join(
        str(v.get("title", "")).strip() for v in value if isinstance(v, dict) and v.get("title")
    )


def public_record(rec: dict) -> dict:
    """One flat row for documents.parquet: public fields only, no contact details."""
    row = {k: rec.get(k) for k in PUBLIC_FIELDS}
    row["id"] = int(rec["id"])
    row["version"] = None if rec.get("version") is None else float(rec["version"])
    for k in ("prevDocumentId", "nextDocumentId"):
        row[k] = None if rec.get(k) is None else int(rec[k])
    row["session"] = _titles(rec.get("session"))
    row["bodies"] = _titles(rec.get("bodies"))
    row["document_type"] = _titles(rec.get("documentType"))
    row["agenda_items"] = _titles(rec.get("agendaItems"))
    row["agenda_item_keys"] = _titles(rec.get("agendaItemKeys"))
    row["topics"] = _titles(rec.get("topics"))
    row["keywords"] = _titles(rec.get("keywords"))
    row["submitting_country"] = _titles(rec.get("submittingCountry"))
    row["submitting_entity_type"] = _titles(rec.get("submittingEntityType"))
    row["languages"] = "; ".join(sorted(rec.get("attachments") or {}))
    return row


def plan(records: list[dict], languages: tuple[str, ...] = ("en",)) -> list[dict]:
    """Every file to hold: one entry per record and language. A file name that is not a plain
    name (it comes from the site, so it is not trusted as a path) is listed with status
    'unsafe name'."""
    out = []
    for rec in records:
        for lang, att in sorted((rec.get("attachments") or {}).items()):
            if languages and lang not in languages:
                continue
            name = (att or {}).get("filename") or ""
            ok = safe_name(name) and bool(re.fullmatch(r"[a-z]{2,3}", lang))
            out.append(
                {
                    "id": int(rec["id"]),
                    "language": lang,
                    "filename": name,
                    "url": file_url(rec["id"], lang, name) if ok else "",
                    "path": f"unfccc-docs/{int(rec['id'])}/{lang}/{name}" if ok else "",
                    "status": "planned" if ok else "unsafe name",
                }
            )
    return out


def without_english(records: list[dict]) -> list[dict]:
    """Records with a symbol and no English file in the index: the ones a second route is for."""
    return [
        r
        for r in records
        if str(r.get("symbol") or "").strip() and "en" not in (r.get("attachments") or {})
    ]


def plan_ods(records: list[dict]) -> list[dict]:
    """One entry per record that has a symbol and no English file, to ask ODS for by symbol."""
    out = []
    for rec in without_english(records):
        symbol = str(rec["symbol"]).strip()
        name = re.sub(r"[^A-Za-z0-9._-]", "_", symbol).lstrip(".") + ".pdf"
        ok = safe_name(name)
        out.append(
            {
                "id": int(rec["id"]),
                "language": "en",
                "filename": name,
                "url": ods_url(symbol) if ok else "",
                "path": f"ods/{int(rec['id'])}/en/{name}" if ok else "",
                "status": "planned" if ok else "unsafe name",
            }
        )
    return out


def _get(client: httpx.Client, url: str) -> tuple[int, bytes]:
    with client.stream("GET", url) as r:
        if r.status_code != 200:
            return r.status_code, b""
        chunks, size = [], 0
        for chunk in r.iter_raw():
            size += len(chunk)
            if size > MAX_BYTES:
                return 413, b""
            chunks.append(chunk)
        return 200, b"".join(chunks)


def _header(path: Path) -> list[str]:
    with path.open(newline="", encoding="utf-8") as f:
        return next(csv.reader(f), [])


def manifest_path(raw_root: Path) -> Path:
    """The file new rows go to. A manifest with the earlier nine columns is left as it is."""
    first = raw_root / "manifest.csv"
    if not first.exists() or _header(first) == MANIFEST_COLUMNS:
        return first
    return raw_root / "manifest-2.csv"


def _with_source(row: dict) -> dict:
    """The row with source, terms and attribution filled from its address where they are empty."""
    source = row.get("source") or source_of(row.get("url") or "")
    known = SOURCES.get(source, {})
    return {
        **row,
        "source": source,
        "terms": row.get("terms") or known.get("terms", ""),
        "attribution": row.get("attribution") or known.get("attribution", ""),
    }


def _append_manifest(path: Path, rows: list[dict]) -> None:
    new = not path.exists()
    with path.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=MANIFEST_COLUMNS)
        if new:
            w.writeheader()
        w.writerows(_with_source(r) for r in rows)


def read_manifest(raw_root: Path) -> pd.DataFrame:
    """Every download attempt on record, old file and new, each with its source and terms."""
    rows: list[dict] = []
    for name in ("manifest.csv", "manifest-2.csv"):
        path = raw_root / name
        if path.exists():
            with path.open(newline="", encoding="utf-8") as f:
                rows += [_with_source(r) for r in csv.DictReader(f)]
    return pd.DataFrame(rows, columns=MANIFEST_COLUMNS)


def _head(path: Path) -> bytes:
    with path.open("rb") as f:
        return f.read(1024)


def collect(
    study: Path,
    client: httpx.Client | None = None,
    languages: tuple[str, ...] = ("en",),
    delay: float = DELAY,
    limit: int | None = None,
    index_file: Path | None = None,
    day: str | None = None,
    ods: bool = False,
) -> dict:
    """Download the index (or read ``index_file``), then every listed file not already held.
    Returns the counts. Safe to run again: a file on disk is not fetched twice. With ``ods``,
    records with a symbol and no English file are also asked for at ODS."""
    day = day or date.today().isoformat()
    raw_root = study / "data" / "raw" / "proceedings"
    out_root = study / "data" / "processed" / "proceedings"
    own_client = client is None
    if own_client:
        client = httpx.Client(
            headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT, follow_redirects=True
        )
    try:
        if index_file:
            raw = Path(index_file).read_bytes()
        else:
            status, raw = _get(client, INDEX_URL)
            if status != 200:
                raise RuntimeError(f"index download failed: HTTP {status}")
            target = raw_root / "unfccc-index" / day / "all.json.gz"
            if not target.exists():  # a raw file is never overwritten
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(raw if raw[:2] == b"\x1f\x8b" else gzip.compress(raw))
        index = read_index(raw)
        records = index["documentMetadata"]

        counts = {
            "records": len(records),
            "planned": 0,
            "held": 0,
            "downloaded": 0,
            "failed": 0,
            "unsafe name": 0,
            "refused_wrong_type": 0,
            "held_wrong_type": [],
            "index_dumped_at": index.get("dumpedAt"),
        }
        rows, fetched = [], 0
        wanted = plan(records, languages) + (plan_ods(records) if ods else [])
        for item in wanted:
            counts["planned"] += 1
            if item["status"] == "unsafe name":
                counts["unsafe name"] += 1
                rows.append({**item, "date": day})
                continue
            dest = raw_root / item["path"]
            if dest.exists() and dest.stat().st_size > 0:
                counts["held"] += 1
                if wrong_type(_head(dest), item["filename"]):
                    counts["held_wrong_type"].append(item["path"])
                continue
            if limit is not None and fetched >= limit:
                continue
            if fetched and delay:
                time.sleep(delay)
            fetched += 1
            try:
                status, body = _get(client, item["url"])
            except httpx.HTTPError as e:
                status, body = 0, b""
                item["status"] = f"failed: {type(e).__name__}"
            refusal = wrong_type(body, item["filename"]) if status == 200 and body else ""
            if refusal:
                counts["refused_wrong_type"] += 1
                rows.append({**item, "date": day, "status": refusal, "bytes": len(body)})
            elif status == 200 and body:
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(body)
                counts["downloaded"] += 1
                rows.append(
                    {
                        **item,
                        "date": day,
                        "status": "downloaded",
                        "bytes": len(body),
                        "sha256": hashlib.sha256(body).hexdigest(),
                    }
                )
            else:
                counts["failed"] += 1
                if item["status"] == "planned":
                    item["status"] = f"failed: HTTP {status}"
                rows.append({**item, "date": day})
        if rows:
            raw_root.mkdir(parents=True, exist_ok=True)
            _append_manifest(manifest_path(raw_root), rows)

        out_root.mkdir(parents=True, exist_ok=True)
        docs = pd.DataFrame([public_record(r) for r in records])
        held = {
            (i["id"], i["language"]): i["path"]
            for i in wanted
            if i["path"]
            and i["path"] not in counts["held_wrong_type"]
            and (raw_root / i["path"]).exists()
        }
        docs["file_en"] = [held.get((i, "en"), "") for i in docs["id"]]
        read_manifest(raw_root).to_csv(out_root / "downloads.csv", index=False)
        docs["index_date"] = day
        docs.to_parquet(out_root / "documents.parquet", index=False)
        counts["documents_rows"] = len(docs)
        return counts
    finally:
        if own_client:
            client.close()


ENGLISH_LINK = re.compile(r"/files/en/[^\"'<>\s]+")
PAGE_TIME = re.compile(r"<time\b|datetime=\"\d{4}-\d{2}-\d{2}")
PROBE_COLUMNS = [
    "id",
    "symbol",
    "date",
    "ods_status",
    "ods_is_pdf",
    "landing_status",
    "landing_is_page",
    "landing_english_link",
    "landing_time_the_index_lacks",
]


def probe(
    study: Path,
    client: httpx.Client | None = None,
    delay: float = DELAY,
    limit: int | None = None,
    index_file: Path | None = None,
    day: str | None = None,
    ods: bool = False,
) -> dict:
    """Measure, for the records with a symbol and no English file, what the record's landing page
    shows. One request per second by default, with the collector's User-Agent. No document is
    saved: the answers are counted and one row per record is written to
    ``processed/proceedings/route-probe.csv``. Reads the newest index already held (or
    ``index_file``); it does not download the index. ODS is asked only with ``ods=True``, which the
    command line never passes (``ODS_CLOSED``); without it the two ODS columns are empty, which
    means "not asked", never "no file"."""
    day = day or date.today().isoformat()
    raw_root = study / "data" / "raw" / "proceedings"
    out_root = study / "data" / "processed" / "proceedings"
    if index_file is None:
        held = sorted((raw_root / "unfccc-index").glob("*/all.json.gz"))
        if not held:
            raise RuntimeError("no index held: run collect first, or give --index-file")
        index_file = held[-1]
    records = without_english(read_index(Path(index_file).read_bytes())["documentMetadata"])
    if limit is not None:
        records = records[:limit]
    own_client = client is None
    if own_client:
        client = httpx.Client(
            headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT, follow_redirects=True
        )

    def ask(url: str) -> tuple[int, bytes]:
        if delay:
            time.sleep(delay)
        # The decoded body, not the bytes as sent: the site compresses its pages, and a compressed
        # page read as it came never looked like a page (found on the first live run, 2026-12-26).
        try:
            r = client.get(url)
            return r.status_code, (r.content if r.status_code == 200 else b"")
        except httpx.HTTPError:
            return 0, b""

    rows = []
    try:
        for rec in records:
            ods_status, body = ask(ods_url(str(rec["symbol"]).strip())) if ods else (None, b"")
            page_status, page = ask(LANDING.format(id=int(rec["id"])))
            is_page = page_status == 200 and bool(HTML.match(page))
            rows.append(
                {
                    "id": int(rec["id"]),
                    "symbol": str(rec["symbol"]).strip(),
                    "date": day,
                    "ods_status": ods_status,
                    "ods_is_pdf": (ods_status == 200 and not wrong_type(body, "x.pdf"))
                    if ods
                    else None,
                    "landing_status": page_status,
                    "landing_is_page": is_page,
                    "landing_english_link": is_page
                    and bool(ENGLISH_LINK.search(page.decode("utf-8", "replace"))),
                    "landing_time_the_index_lacks": is_page
                    and not rec.get("publicationDate")
                    and bool(PAGE_TIME.search(page.decode("utf-8", "replace"))),
                }
            )
    finally:
        if own_client:
            client.close()
    out_root.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(rows, columns=PROBE_COLUMNS)
    df.to_csv(out_root / "route-probe.csv", index=False)
    n = len(df)
    return {
        "records_with_a_symbol_and_no_english_file": n,
        "ods_returned_a_pdf": int(df["ods_is_pdf"].sum()) if ods else None,
        "ods_hit_rate": round(float(df["ods_is_pdf"].mean()), 3) if ods and n else None,
        "ods": "asked" if ods else f"not asked ({ODS_CLOSED})",
        "landing_statuses": {
            str(k): int(v) for k, v in df["landing_status"].value_counts().items()
        },
        "landing_pages_opened": int(df["landing_is_page"].sum()),
        "landing_pages_with_an_english_file": int(df["landing_english_link"].sum()),
        "landing_pages_with_a_time_the_index_lacks": int(df["landing_time_the_index_lacks"].sum()),
        "written": "data/processed/proceedings/route-probe.csv",
    }
