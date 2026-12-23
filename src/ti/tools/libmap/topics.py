"""Library topics: draft clusters to name, then placement of sources added since.

A study's named topics are kept in ``<study>/literature/map.json`` as ``topic_of`` (source id to
letter) and ``topics`` (letter to label). A source indexed after the topics were named is placed
in the topic whose centre (mean of its members' vectors) is nearest, and marked as placed.
"""

from __future__ import annotations

import math
import re
from collections import Counter

import numpy as np
from scipy.cluster.hierarchy import fcluster, linkage

UNPLACED = "X"  # a source kept out of the topics on purpose (for example, a scan with no text)

_STOP_WORDS = """
    the of and to in a is that for on as by with are be this from or it an at which their was
    were has have not its they but can also more these such than other been between how into our
    there may one two all who what when would will about we us he she his her them those within
    upon however both while use used using through over et al pp doi www http https org com page
    de la el en los las del que por para con une des les est"""
STOP = set(_STOP_WORDS.split())


def clusters(V: np.ndarray, cut: float) -> list[list[int]]:
    """Average-linkage clusters of unit vectors, merged while the mean cosine distance <= cut.

    Largest first; within a size, by first member. Deterministic for the same vectors.
    """
    if len(V) == 0:
        return []
    if len(V) == 1:
        return [[0]]
    Z = linkage(V, method="average", metric="cosine")
    labels = fcluster(Z, t=cut, criterion="distance")
    groups: dict[int, list[int]] = {}
    for k, lab in enumerate(labels):
        groups.setdefault(int(lab), []).append(k)
    return sorted(groups.values(), key=lambda m: (-len(m), m[0]))


def words(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-z][a-z-]{2,}", text.lower()) if w not in STOP]


def distinctive_terms(texts_by_source: dict[str, list[str]], members: list[str], n: int = 10):
    """Words used far more inside the cluster than across the library (log ratio)."""
    per = {s: Counter(w for t in ts for w in words(t)) for s, ts in texts_by_source.items()}
    bg = Counter()
    for c in per.values():
        bg.update(c)
    total = sum(bg.values())
    fg = Counter()
    for s in members:
        fg.update(per.get(s, Counter()))
    size = sum(fg.values())
    df = Counter(w for s in members for w in per.get(s, {}))
    need = max(1, len(members) // 3)
    score = {
        w: math.log((c + 1) / (size + 1)) - math.log((bg[w] + 1) / (total + 1))
        for w, c in fg.items()
        if c >= 10 and df[w] >= need
    }
    return sorted(score, key=lambda w: (-score[w], w))[:n]


def place(ids: list[str], V: np.ndarray, topic_of: dict[str, str]) -> tuple[dict[str, str], set]:
    """The topic of every source: as named where named, else the nearest topic centre.

    Returns (topic by id, ids that were placed by nearest centre). With no named topics every
    source is unplaced (``X``).
    """
    named = {i: t for i, t in topic_of.items() if t != UNPLACED}
    row = {i: k for k, i in enumerate(ids)}
    letters = sorted({t for i, t in named.items() if i in row})
    out = {i: topic_of[i] for i in ids if i in topic_of}
    placed: set[str] = set()
    if not letters:
        return {i: out.get(i, UNPLACED) for i in ids}, placed
    C = np.stack([V[[row[i] for i, t in named.items() if t == x and i in row]].mean(0)
                  for x in letters])
    C /= np.linalg.norm(C, axis=1, keepdims=True)
    for i in ids:
        if i not in out:
            out[i] = letters[int(np.argmax(C @ V[row[i]]))]
            placed.add(i)
    return out, placed
