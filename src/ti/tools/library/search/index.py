"""A small search index over the extracted literature.

Each source is split into passages (a paragraph of a web page; a few
neighbouring blocks of a PDF page). A search combines two rankings: keyword
match (BM25) and meaning (a small multilingual embedding model that runs on
this computer; nothing is sent anywhere). Results always carry the source id
and the page or section, so a passage can be quoted and checked.

This module is the public face and the two entry points, `build` and `search`.
The parts live beside it, one per job, and are re-exported here under their
old names: passages.py (cutting), embedding.py (meaning vectors), keyword.py
(BM25), fusion.py (reciprocal rank fusion), store.py (meta.json, checksums, the
"publishing" marker). `_embed` is looked up here at call time, so a test that
replaces `index._embed` replaces it for both `build` and `search`.
"""

from __future__ import annotations

import json
import os  # noqa: F401  (tests patch index.os.replace; store.py and build use the same os module)
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from ti.tools.library import paths
from ti.tools.library.search import embedding, fusion, keyword, store
from ti.tools.library.search import rerank as rerank_stage
from ti.tools.library.search.embedding import EMBED_MODEL
from ti.tools.library.search.passages import MAX_WORDS, MIN_WORDS, passages
from ti.tools.library.search.store import half_published

_bm25 = keyword.bm25
_tokens = keyword.tokens
_sha256 = store.sha256
_write_meta = store.write_meta


def _embed(texts: list[str]) -> np.ndarray:
    return embedding.embed(texts)


def build(root: Path | str = "literature", embed: bool = True) -> dict:
    """Index the text of every source screened in (ledger status "in" or "read").

    Text files of sources screened out stay on disk but are left out, so a search never
    returns a source the study decided not to use.
    """
    from ti.tools.library.catalogue.ledger import Ledger

    root = Path(root)
    ids = {
        Path(r["text"]).stem: r["id"]
        for r in Ledger(root).rows
        if r.get("status") in ("in", "read") and r.get("text")
    }
    wanted = {f"{stem}.json" for stem in ids}
    ids = list(ids.values())
    files = sorted((root / paths.TEXT).glob("*.json"))
    rows = []
    for f in files:
        if f.name in wanted:
            rows += passages(json.loads(f.read_text()))
    if not rows:
        raise SystemExit(
            "Nothing to index: no source screened in has text in processed/text/. "
            "Run the crawl or extract step first."
        )
    df = pd.DataFrame(rows)
    for made in (paths.PASSAGES, paths.VECTORS):
        (root / made).parent.mkdir(parents=True, exist_ok=True)
    # Everything is made beside the old index first and moved into place only when all of it
    # exists, so a build that stops half way (the embedding step is the slow one) leaves the
    # old passages and the old vectors together, never new passages with old vectors.
    new_passages = root / paths.PASSAGES.with_name(paths.PASSAGES.name + ".new")
    new_vectors = root / paths.VECTORS.with_name(paths.VECTORS.name + ".new")
    try:
        df.to_parquet(new_passages, index=False)
        if embed:
            vecs = _embed(df["text"].tolist())
            if len(vecs) != len(df):
                raise RuntimeError(
                    f"{len(vecs)} vectors for {len(df)} passages; the index was not replaced."
                )
            with open(new_vectors, "wb") as fh:
                np.save(fh, vecs)
    except BaseException:
        for half in (new_passages, new_vectors):
            half.unlink(missing_ok=True)
        raise
    # Moving two files into place is two steps. meta.json says "publishing" from before the first until
    # after the second, and `search` refuses an index that says so: a build that stops between the two
    # moves cannot leave old passages silently paired with new vectors, even when the counts are equal.
    _write_meta(root, {"publishing": True, "started": date.today().isoformat()})
    if embed:
        os.replace(new_vectors, root / paths.VECTORS)
    else:
        (root / paths.VECTORS).unlink(missing_ok=True)
    os.replace(new_passages, root / paths.PASSAGES)
    meta = {
        "built": date.today().isoformat(),
        "sources": int(df["source_id"].nunique()),
        "passages": len(df),
        "embedding_model": EMBED_MODEL if embed else None,
        "embedding_dimensions": int(vecs.shape[1]) if embed else None,
        "passage_words": [MIN_WORDS, MAX_WORDS],
        # what this pair of files is, for a later check by hand (not recomputed at each search)
        "files": {
            m.name: _sha256(root / m)
            for m in (paths.PASSAGES, paths.VECTORS)
            if (root / m).exists()
        },
        "text_files_not_screened_in": sum(f.name not in wanted for f in files),
        # screened in, but the saved text gives no passage (an empty or script-only page)
        "screened_in_without_passages": sorted(set(ids) - set(df["source_id"])),
    }
    _write_meta(root, meta)
    return meta


def scored(query: str, root: Path | str = "literature") -> pd.DataFrame:
    """Every passage of the index with its three scores: `keyword`, `meaning` (NaN when the index has no
    vectors) and `score`, the two fused. `search` ranks on `score`; `compare` also ranks on the other two."""
    root = Path(root)
    if not (root / paths.PASSAGES).exists():
        raise SystemExit("No index yet. Run: uv run python -m ti.tools.library index")
    if half_published(root):
        raise SystemExit(
            "The index is out of step: the last build stopped while replacing its files, so the "
            "passages and vectors may not belong together. "
            "Rebuild it: uv run python -m ti.tools.library index"
        )
    df = pd.read_parquet(root / paths.PASSAGES)
    kw = _bm25(query, [_tokens(t) for t in df["text"]])
    score_lists = [kw]
    vec_path = root / paths.VECTORS
    sem = None
    if vec_path.exists():
        vectors = np.load(vec_path)
        if len(vectors) != len(df):
            raise SystemExit(
                f"The index is out of step: {len(df)} passages but {len(vectors)} vectors. "
                "Rebuild it: uv run python -m ti.tools.library index"
            )
        sem = vectors @ _embed([query])[0]
        score_lists.append(sem)
    # Reciprocal rank fusion: a passage ranked well by either method rises.
    df["score"] = fusion.fuse(*score_lists)
    df["keyword"] = kw
    df["meaning"] = sem if sem is not None else np.nan
    return df


def _rerank(query: str, texts: list[str]) -> list[float]:
    return rerank_stage.scores(query, texts)


def search(
    query: str,
    root: Path | str = "literature",
    k: int = 8,
    source: str | None = None,
    rerank: bool = False,
) -> list[dict]:
    """The first `k` passages by fused score. With `rerank`, the first rerank.POOL of them are read
    again by a cross-encoder and put in its order (rerank.py says what that gains and costs)."""
    df = scored(query, root)
    if source:
        df = df[df["source_id"] == source]
    top = df.sort_values("score", ascending=False)
    if rerank and len(top):
        top = top.head(max(k, rerank_stage.POOL)).copy()
        top["rerank"] = _rerank(query, top["text"].tolist())
        top = top.sort_values("rerank", ascending=False, kind="stable")
    top = top.head(k)
    hits = top[["source_id", "loc", "section", "text", "keyword", "meaning"]].to_dict("records")
    for h in hits:
        if not isinstance(h["section"], str):
            h["section"] = None  # PDFs have pages, not sections
    return hits
