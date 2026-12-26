"""Build graph.json for the source map from every study's library.

Nodes are the indexed sources of each library (``processed/chunks/passages.parquet``), with
what the ledger and the reading record say about them. Edges:

- ``cites``: the ledger's ``found_via`` names another indexed source of the same library;
- ``similar``: each source's ``K`` closest texts in the same library (cosine of mean vectors).

Nothing here changes a library; the map is rebuilt from the files each time.
"""

from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from ti.tools.libmap.topics import UNPLACED, place
from ti.tools.library import paths

K = 3
MAP_CONFIG = "map.json"  # in <study>/literature/: name, question labels, named topics
MULTI = "multi"  # a source tagged with several questions that have no shared label
UNKNOWN = "unknown"


def study_config(lib: Path, study: str) -> dict:
    p = lib / MAP_CONFIG
    cfg = json.loads(p.read_text()) if p.is_file() else {}
    cfg.setdefault("name", study.upper())
    cfg.setdefault("questions", {})
    cfg.setdefault("topics", {})
    cfg.setdefault("topic_of", {})
    return cfg


def topic(question: str | None, labels: dict) -> str:
    """The question group of a source from the ledger's ``question`` tag.

    Tags are read in order. With one question (Q1, Q2, ...) that question; with several, their
    joint label if the study has one (``Q1+Q2``), else ``multi``; with no question, the first
    other tag the study labels (``method``, ``context``); else ``unknown``.
    """
    tags = [t.strip() for t in (question or "").split(",") if t.strip()]
    qs = sorted({t for t in tags if re.fullmatch(r"Q\d+", t)}, key=lambda t: int(t[1:]))
    if len(qs) == 1:
        return qs[0]
    if qs:
        joint = "+".join(qs)
        return joint if joint in labels else MULTI
    return next((t for t in tags if t in labels), UNKNOWN)


def questions(question: str | None) -> list[str]:
    """Every research question (Q1, Q2, ...) a source is tagged with, in number order.

    Used by the page's question filter: a source tagged ``Q1, Q2`` matches both Q1 and Q2.
    """
    tags = {t.strip() for t in (question or "").split(",")}
    return sorted((t for t in tags if re.fullmatch(r"Q\d+", t)), key=lambda t: int(t[1:]))


def read_jsonl(p: Path) -> dict:
    out = {}
    if p.is_file():
        for line in p.read_text().splitlines():
            if line.strip():
                r = json.loads(line)
                out[r["id"]] = r
    return out


def clip(s: object, n: int) -> str:
    """Text cut to ``n`` characters, ending in an ellipsis when cut."""
    s = " ".join(str(s or "").split())
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


def items(rows: object, key: str, n: int, width: int) -> list[dict]:
    """The first ``n`` entries of a record list (findings, limitations): text and page.

    Entries may be dicts (``key`` holds the text) or plain strings.
    """
    out = []
    for r in (rows if isinstance(rows, list) else [])[:n]:
        text, page = (r.get(key), r.get("page")) if isinstance(r, dict) else (r, None)
        if text:
            out.append({"text": clip(text, width), "page": page})
    return out


def oa_pdf(ledger_row: dict) -> str | None:
    """A legal open-access PDF that OpenAlex lists for the source, if any.

    A repository copy (arXiv, a university archive) comes before the
    publisher's own PDF: publisher sites often refuse a direct PDF link.
    """
    oa = ledger_row.get("open_access")
    copies = oa.get("copies") if isinstance(oa, dict) else None
    pdfs = [c for c in copies or [] if isinstance(c, dict) and c.get("pdf")]
    pdfs.sort(key=lambda c: c.get("version") == "publishedVersion")
    return pdfs[0]["pdf"] if pdfs else None


DOI = re.compile(r"\b(10\.\d{4,9}/[^\s;,()]+)")
URL = re.compile(r"https?://[^\s;,()]+")
ARXIV = re.compile(r"arXiv:\s*(\d{4}\.\d{4,5}(?:v\d+)?)", re.I)
DOMAIN = re.compile(r"^((?:www\.)?[a-z0-9-]+(?:\.[a-z0-9-]+)*\.[a-z]{2,}(?:/[^\s;,()]*)?)", re.I)


def link(raw: object) -> str | None:
    """A clickable address from a recorded DOI or URL, which may carry notes.

    A full URL is kept when the text starts with one; otherwise a DOI goes
    to doi.org, then any URL, an arXiv id, or a bare web address. A PII or
    ISBN gives nothing.
    """
    s = str(raw or "").strip()
    if not s:
        return None
    if URL.match(s):
        return URL.match(s).group(0).rstrip(".")
    for rx, fmt in (
        (DOI, "https://doi.org/{}"),
        (URL, "{}"),
        (ARXIV, "https://arxiv.org/abs/{}"),
        (DOMAIN, "https://{}"),
    ):
        m = rx.search(s) if rx is not DOMAIN else rx.match(s)
        if m:
            return fmt.format((m.group(1) if m.groups() else m.group(0)).rstrip("."))
    return None


def mean_vectors(df: pd.DataFrame, vec: np.ndarray, ids: list[str]) -> np.ndarray:
    codes = pd.Categorical(df.source_id, categories=ids).codes
    V = np.zeros((len(ids), vec.shape[1]))
    np.add.at(V, codes, vec)
    V /= np.bincount(codes, minlength=len(ids))[:, None]
    return V / np.linalg.norm(V, axis=1, keepdims=True)


def build_library(
    base: Path, study: str, k: int = K, only_read: bool = False
) -> tuple[list, list, dict]:
    lib = paths.library(study, base)
    cfg = study_config(lib, study)
    df = pd.read_parquet(lib / paths.PASSAGES)
    vec = np.load(lib / paths.VECTORS)
    if len(df) != len(vec):
        raise ValueError(f"{study}: {len(df)} passages but {len(vec)} vectors; rebuild the index")
    ledger = read_jsonl(lib / paths.LEDGER)
    records = {
        p.stem: json.loads(p.read_text()) for p in sorted((lib / paths.RECORDS).glob("*.json"))
    }
    if only_read:  # drop sources with no reading record before any neighbours are found
        keep = df.source_id.isin(records).to_numpy()
        df, vec = df[keep].reset_index(drop=True), vec[keep]
    ids = sorted(df.source_id.unique())
    V = mean_vectors(df, vec, ids)
    count = df.source_id.value_counts()
    first_title = df.groupby("source_id").title.first()
    lt, placed = place(ids, V, cfg["topic_of"])

    nodes = []
    for i in ids:
        L, R = ledger.get(i, {}), records.get(i, {})
        c = R.get("citation") or {}
        nodes.append(
            {
                "id": i,
                "study": study,
                "title": c.get("title") or L.get("title") or first_title.get(i) or i,
                "year": c.get("year") or L.get("year"),
                "kind": L.get("source_type") or UNKNOWN,
                "topic": topic(L.get("question"), cfg["questions"]),
                "qs": questions(L.get("question")),
                "read": bool(R),
                "question": (R.get("question") or "")[:400],
                "terms": [d["term"] for d in R.get("definitions", []) if d.get("term")][:12],
                "method": clip(R.get("method"), 600),
                "data": clip(R.get("data"), 400),
                "findings": items(R.get("findings"), "claim", 6, 300),
                "nfindings": len(R.get("findings") or []),
                "limitations": items(R.get("limitations"), "point", 4, 250),
                "url": link(c.get("doi_or_url")) or link(L.get("doi_or_url")),
                "pdf": oa_pdf(L),
                "passages": int(count[i]),
                "lead": any("lead researcher" in f for f in (L.get("found_via") or [])),
                "lt": lt[i],
                "lt_near": i in placed,
            }
        )

    idset, edges = set(ids), {}
    for i in ids:
        for f in ledger.get(i, {}).get("found_via") or []:
            src = f.split(" (")[0]
            if src in idset and src != i:
                edges[tuple(sorted((src, i)))] = {"source": src, "target": i, "type": "cites"}
    S = V @ V.T
    np.fill_diagonal(S, -np.inf)
    for a, i in enumerate(ids):
        for b in np.argsort(-S[a], kind="stable")[: min(k, len(ids) - 1)]:
            key = tuple(sorted((i, ids[b])))
            if key not in edges:
                edges[key] = {
                    "source": i,
                    "target": ids[b],
                    "type": "similar",
                    "score": round(float(S[a, b]), 3),
                }

    used = {n["lt"] for n in nodes}
    info = {
        "name": cfg["name"],
        "sources": len(ids),
        "read": sum(n["read"] for n in nodes),
        "questions": {
            **cfg["questions"],
            MULTI: "More than one question",
            UNKNOWN: "No question assigned",
        },
        "topics": {t: lab for t, lab in cfg["topics"].items() if t in used},
        "placed": len(placed),
    }
    if UNPLACED in used:
        info["topics"][UNPLACED] = cfg["topics"].get(UNPLACED, "Not placed in a topic")
    return nodes, list(edges.values()), info


def build(base: Path | str = paths.BASE, k: int = K, only_read: bool = False) -> dict:
    base = Path(base)
    nodes, edges, studies = [], [], {}
    for study in paths.libraries(base):
        if not (paths.library(study, base) / paths.PASSAGES).is_file():
            continue  # a library with nothing indexed yet has nothing to draw
        n, e, info = build_library(base, study, k, only_read)
        clash = {x["id"] for x in n} & {x["id"] for x in nodes}
        if clash:
            raise ValueError(f"source ids in more than one library: {sorted(clash)[:5]}")
        nodes += n
        edges += e
        studies[study] = info
    return {
        "nodes": nodes,
        "edges": edges,
        "meta": {
            "sources": len(nodes),
            "read": sum(n["read"] for n in nodes),
            "k": k,
            "built": date.today().isoformat(),
            "only_read": only_read,
            "studies": studies,
        },
    }


def write(
    out: Path | str, base: Path | str = paths.BASE, k: int = K, only_read: bool = True
) -> dict:
    """graph.json and the page into ``out``, ready to publish together.

    The published page shows only sources with a reading record, since its
    panel is built from that record; ``only_read=False`` keeps every indexed source.
    """
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    G = build(base, k, only_read)
    (out / "graph.json").write_text(json.dumps(G, ensure_ascii=False))
    (out / "index.html").write_text((Path(__file__).parent / "page" / "index.html").read_text())
    return G
