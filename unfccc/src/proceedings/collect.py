"""Download the UNFCCC session-document index and the files it lists.

The index is one JSON file (gzip-compressed) at ``/documents/metadata/all``. Each record lists its
files by language; a file sits at ``/documents/<id>/files/<language>/<filename>`` (the address the
site's own pages use; checked 2026-12-09).

What is written:

raw/proceedings/unfccc-index/<date>/all.json.gz   the index exactly as downloaded
raw/proceedings/unfccc-docs/<id>/<language>/<filename>
raw/proceedings/manifest.csv                      one row per download attempt
processed/proceedings/documents.parquet           one row per record, public fields only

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


def _append_manifest(path: Path, rows: list[dict]) -> None:
    new = not path.exists()
    with path.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=MANIFEST_COLUMNS)
        if new:
            w.writeheader()
        w.writerows(rows)


def collect(
    study: Path,
    client: httpx.Client | None = None,
    languages: tuple[str, ...] = ("en",),
    delay: float = DELAY,
    limit: int | None = None,
    index_file: Path | None = None,
    day: str | None = None,
) -> dict:
    """Download the index (or read ``index_file``), then every listed file not already held.
    Returns the counts. Safe to run again: a file on disk is not fetched twice."""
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
            "index_dumped_at": index.get("dumpedAt"),
        }
        rows, fetched = [], 0
        for item in plan(records, languages):
            counts["planned"] += 1
            if item["status"] == "unsafe name":
                counts["unsafe name"] += 1
                rows.append({**item, "date": day})
                continue
            dest = raw_root / item["path"]
            if dest.exists() and dest.stat().st_size > 0:
                counts["held"] += 1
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
            if status == 200 and body:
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
            _append_manifest(raw_root / "manifest.csv", rows)

        out_root.mkdir(parents=True, exist_ok=True)
        docs = pd.DataFrame([public_record(r) for r in records])
        held = {
            (i["id"], i["language"]): i["path"]
            for i in plan(records, languages)
            if i["path"] and (raw_root / i["path"]).exists()
        }
        docs["file_en"] = [held.get((i, "en"), "") for i in docs["id"]]
        docs["index_date"] = day
        docs.to_parquet(out_root / "documents.parquet", index=False)
        counts["documents_rows"] = len(docs)
        return counts
    finally:
        if own_client:
            client.close()
