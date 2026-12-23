"""Line each version of a text up with the next and list what changed.

Versions of one text share ``codocMainItemId`` in the index; within it they are ordered by version
number, then publication date. For each consecutive pair, the units of the two versions (paragraphs,
options and unnumbered text; not the bracket rows) are aligned in order:

- identical units are 'unchanged';
- between identical units, a unit is paired with the most similar unit on the other side if they
  are at least ``MATCH`` alike (in order, never crossing), and is 'modified';
- what is left over is 'removed' (old side) or 'added' (new side).

Output: ``processed/proceedings/changes.parquet``, one row per unit pair, and
``processed/proceedings/version-chains.csv``, one row per text with how many versions are held.
All of this is code; no model is involved.
"""

from __future__ import annotations

import re
from difflib import SequenceMatcher
from pathlib import Path

import pandas as pd

MATCH = 0.5
WORD = re.compile(r"\[|\]|[^\s\[\]]+")


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


def words(text: str) -> list[str]:
    return WORD.findall(text)


def similarity(a: str, b: str) -> float:
    """Share of words two units have in common, in order. Brackets and punctuation are ignored, so
    a paragraph that only lost its brackets still counts as the same paragraph."""
    return SequenceMatcher(
        None, re.findall(r"\w+", a.lower()), re.findall(r"\w+", b.lower()), autojunk=False
    ).ratio()


def word_changes(a: str, b: str) -> tuple[str, str]:
    """(words only in the old text, words only in the new text), runs separated by ' | '."""
    wa, wb = words(a), words(b)
    gone, new = [], []
    for tag, i1, i2, j1, j2 in SequenceMatcher(
        None, [w.lower() for w in wa], [w.lower() for w in wb], autojunk=False
    ).get_opcodes():
        if tag in ("delete", "replace"):
            gone.append(" ".join(wa[i1:i2]))
        if tag in ("insert", "replace"):
            new.append(" ".join(wb[j1:j2]))
    return " | ".join(gone), " | ".join(new)


def _pair(old: list[str], new: list[str]) -> list[tuple[int | None, int | None, float]]:
    """Best in-order pairing of two short runs of differing units."""
    n, m = len(old), len(new)
    sim = [[similarity(a, b) for b in new] for a in old]
    best = [[0.0] * (m + 1) for _ in range(n + 1)]
    for i in range(n - 1, -1, -1):
        for j in range(m - 1, -1, -1):
            take = sim[i][j] + best[i + 1][j + 1] if sim[i][j] >= MATCH else -1.0
            best[i][j] = max(take, best[i + 1][j], best[i][j + 1])
    out, i, j = [], 0, 0
    while i < n or j < m:
        if i < n and j < m and sim[i][j] >= MATCH and best[i][j] == sim[i][j] + best[i + 1][j + 1]:
            out.append((i, j, sim[i][j]))
            i, j = i + 1, j + 1
        elif i < n and (j == m or best[i][j] == best[i + 1][j]):
            out.append((i, None, 0.0))
            i += 1
        else:
            out.append((None, j, 0.0))
            j += 1
    return out


def align(old: list[dict], new: list[dict]) -> list[dict]:
    """Rows describing how the units of one version map onto the next. Units are dicts with
    'label', 'text', 'n_brackets'."""
    a, b = [norm(u["text"]) for u in old], [norm(u["text"]) for u in new]
    rows = []

    def row(change: str, i: int | None, j: int | None, sim: float) -> None:
        o, n = (old[i] if i is not None else None), (new[j] if j is not None else None)
        gone, came = word_changes(o["text"], n["text"]) if change == "modified" else ("", "")
        rows.append(
            {
                "change": change,
                "similarity": round(sim, 3),
                "from_label": o["label"] if o else "",
                "to_label": n["label"] if n else "",
                "from_brackets": o["n_brackets"] if o else 0,
                "to_brackets": n["n_brackets"] if n else 0,
                "words_removed": gone,
                "words_added": came,
                "from_text": o["text"] if o else "",
                "to_text": n["text"] if n else "",
            }
        )

    for tag, i1, i2, j1, j2 in SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                row("unchanged", i1 + k, j1 + k, 1.0)
            continue
        for i, j, sim in _pair([o["text"] for o in old[i1:i2]], [n["text"] for n in new[j1:j2]]):
            if i is not None and j is not None:
                row("modified", i1 + i, j1 + j, sim)
            elif i is not None:
                row("removed", i1 + i, None, 0.0)
            else:
                row("added", None, j1 + j, 0.0)
    return rows


def chains(docs: pd.DataFrame) -> dict[str, list[dict]]:
    """Versions of each text, in order. Only records that carry a chain key."""
    d = docs[docs["codocMainItemId"].notna() & (docs["codocMainItemId"].astype(str) != "")].copy()
    d["_v"] = d["version"].fillna(0.0)
    d["_p"] = d["publicationDate"].fillna("")
    d = d.sort_values(["codocMainItemId", "_v", "_p", "id"])
    return {
        str(k): g.drop(columns=["_v", "_p"]).to_dict("records")
        for k, g in d.groupby("codocMainItemId")
    }


def run(study: Path) -> dict:
    out_root = study / "data" / "processed" / "proceedings"
    docs = pd.read_parquet(out_root / "documents.parquet")
    segs = pd.read_parquet(out_root / "segments.parquet")
    units = {
        int(i): g[g["kind"] != "bracket"]
        .sort_values("seg")[["label", "text", "n_brackets"]]
        .to_dict("records")
        for i, g in segs.groupby("id")
    }
    rows, summary = [], []
    for key, versions in chains(docs).items():
        held = [v for v in versions if int(v["id"]) in units]
        summary.append(
            {
                "chain": key,
                "symbol_first": versions[0].get("symbol") or "",
                "title": versions[0].get("title") or "",
                "session": versions[0].get("session") or "",
                "versions_in_index": len(versions),
                "versions_with_text": len(held),
                "versions_withdrawn": sum(1 for v in versions if v.get("unpublished")),
            }
        )
        for prev, nxt in zip(held, held[1:], strict=False):
            for r in align(units[int(prev["id"])], units[int(nxt["id"])]):
                rows.append(
                    {
                        "chain": key,
                        "from_id": int(prev["id"]),
                        "to_id": int(nxt["id"]),
                        "from_version": prev.get("version"),
                        "to_version": nxt.get("version"),
                        "from_symbol": prev.get("symbol") or "",
                        "to_symbol": nxt.get("symbol") or "",
                        **r,
                    }
                )
    cols = [
        "chain",
        "from_id",
        "to_id",
        "from_version",
        "to_version",
        "from_symbol",
        "to_symbol",
        "change",
        "similarity",
        "from_label",
        "to_label",
        "from_brackets",
        "to_brackets",
        "words_removed",
        "words_added",
        "from_text",
        "to_text",
    ]
    ch = pd.DataFrame(rows, columns=cols)
    ch.to_parquet(out_root / "changes.parquet", index=False)
    sm = pd.DataFrame(summary)
    sm.to_csv(out_root / "version-chains.csv", index=False)
    return {
        "texts": len(sm),
        "texts_with_two_or_more_versions_held": int((sm["versions_with_text"] >= 2).sum()),
        "version_pairs_compared": int(ch[["from_id", "to_id"]].drop_duplicates().shape[0]),
        "rows": len(ch),
        "by_change": {k: int(v) for k, v in ch["change"].value_counts().items()},
    }
