"""Load a library's claim chunks into a Weaviate Cloud cluster, for search by meaning and keyword.

Why (2026-12-10): researchers search the library from Claude Desktop through a connector.
GitHub's connector finds words, not meaning; a free Weaviate Cloud cluster does both (hybrid
search) and serves its own connector at ``https://<cluster>/v1/mcp``. Nothing is hosted by us.

What is sent: the rows of ``processed/claims.jsonl`` (see ``ti.tools.library.search.claims``) and nothing else.
These are citations, short claims and quotes from published sources. No delegate data, no
PDF, no full text.

The cluster address and key come from the environment and are never written to a file here:

    WEAVIATE_URL       https://<cluster>.weaviate.cloud
    WEAVIATE_API_KEY   an admin key (loading needs write access)

Without ``send=True`` nothing leaves this machine: the function reports what it would send.
Sending is repeatable: each chunk has a fixed identifier made from its chunk_id, so a second
run overwrites the same objects instead of adding copies.

Built from Weaviate's REST reference as read on 2026-12-10 and NOT YET RUN against a real
cluster. The reference gives no plain-JSON example for the ``text2vec-weaviate`` embedding
service, so ``collection()`` follows the general collection format; if the cluster refuses
it, its message is shown whole.
"""

from __future__ import annotations

import json
import os
import uuid
from pathlib import Path

import httpx

from ti.tools.library import paths

COLLECTION = "Claim"
# Weaviate's own multilingual model (the libraries hold English, German and French sources).
MODEL = "Snowflake/snowflake-arctic-embed-l-v2.0"
# Weaviate Embeddings on a free cluster: at most 200 objects per batch, 2,000 requests a day.
BATCH = 200
NAMESPACE = uuid.UUID("6f0e2a54-3c1b-5d47-9a8e-7b1c2d3e4f50")  # fixed, so identifiers repeat

# name -> (type, searched by keyword, usable as a filter)
PROPERTIES = {
    "text": ("text", True, False),  # the only property turned into a vector
    "chunk_id": ("text", False, True),
    "library": ("text", False, True),
    "source_id": ("text", False, True),
    "kind": ("text", False, True),
    "label": ("text", True, False),
    "claim": ("text", False, False),
    "quote": ("text", False, False),
    "page": ("text", False, False),
    "quote_check": ("text", False, False),
    "stated_by_authors": ("boolean", False, True),
    "citation": ("text", False, False),
    "authors": ("text", True, False),
    "year": ("int", False, True),
    "title": ("text", True, False),
    "url": ("text", False, False),
    "source_type": ("text", False, True),
    "peer_reviewed": ("text", False, True),
    "questions": ("text[]", False, True),
    "topic": ("text", False, True),
    "file_name": ("text", False, False),
    "record": ("text", False, False),
}
EXACT = {
    "chunk_id",
    "library",
    "source_id",
    "kind",
    "peer_reviewed",
    "questions",
    "topic",
    "source_type",
}


def collection() -> dict:
    """The collection definition: one vector per chunk, made from ``text`` only."""
    props = []
    for name, (dtype, searchable, filterable) in PROPERTIES.items():
        p = {"name": name, "dataType": [dtype], "indexFilterable": filterable}
        if dtype.startswith("text"):
            p["indexSearchable"] = searchable
            p["tokenization"] = "field" if name in EXACT else "word"
        props.append(p)
    return {
        "class": COLLECTION,
        "description": "One claim, definition, indicator, finding or limitation from a reading "
        "record of a research source, with its exact quote, page and citation.",
        "vectorConfig": {
            "default": {
                "vectorizer": {"text2vec-weaviate": {"model": MODEL, "properties": ["text"]}},
                "vectorIndexType": "hnsw",
            }
        },
        "properties": props,
    }


def object_id(chunk_id: str) -> str:
    return str(uuid.uuid5(NAMESPACE, chunk_id))


def objects(chunks: list[dict]) -> list[dict]:
    """Chunks as Weaviate objects. Only known properties are sent; empty values are left out."""
    out = []
    for c in chunks:
        props = {k: c[k] for k in PROPERTIES if c.get(k) not in (None, "", [])}
        out.append({"class": COLLECTION, "id": object_id(c["chunk_id"]), "properties": props})
    return out


def read_chunks(root: Path | str) -> list[dict]:
    path = Path(root) / paths.CLAIMS
    if not path.is_file():
        raise FileNotFoundError(f"{path} is missing: run `rag claims` for this library first")
    return [
        json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()
    ]


def run(roots: list[str], send: bool = False, replace: bool = False, env=None, client=None) -> dict:
    """Load the chunks of each library folder in ``roots``. Returns what was (or would be) sent."""
    env = os.environ if env is None else env
    chunks = [c for root in roots for c in read_chunks(root)]
    objs = objects(chunks)
    batches = [objs[i : i + BATCH] for i in range(0, len(objs), BATCH)]
    report = {
        "collection": COLLECTION,
        "objects": len(objs),
        "batches": len(batches),
        "libraries": sorted({c["library"] for c in chunks}),
        "sent": False,
    }
    if not send:
        report["note"] = "nothing was sent; add --send to upload"
        return report

    url, key = env.get("WEAVIATE_URL", "").rstrip("/"), env.get("WEAVIATE_API_KEY", "")
    if not url or not key:
        raise SystemExit("Set WEAVIATE_URL and WEAVIATE_API_KEY in the environment first.")
    if not url.startswith("https://"):
        raise SystemExit("WEAVIATE_URL must start with https://")
    client = client or httpx.Client(
        base_url=f"{url}/v1", timeout=120, headers={"Authorization": f"Bearer {key}"}
    )

    def check(r, what):
        if r.status_code >= 400:
            raise SystemExit(f"Weaviate refused to {what} ({r.status_code}): {r.text[:2000]}")
        return r

    exists = client.get(f"/schema/{COLLECTION}").status_code == 200
    if exists and replace:
        check(client.delete(f"/schema/{COLLECTION}"), "delete the collection")
        exists = False
    if not exists:
        check(client.post("/schema", json=collection()), "create the collection")

    failed = []
    for batch in batches:
        r = check(client.post("/batch/objects", json={"objects": batch}), "take a batch")
        for obj in r.json():
            errors = ((obj.get("result") or {}).get("errors") or {}).get("error") or []
            if errors:
                failed.append(
                    {
                        "chunk_id": (obj.get("properties") or {}).get("chunk_id"),
                        "error": errors[0].get("message", "")[:300],
                    }
                )
    report |= {"sent": True, "failed": len(failed), "first_failures": failed[:10]}
    return report
