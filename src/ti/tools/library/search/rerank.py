"""An optional second look at the first results: a cross-encoder reads the question and each passage
together and re-orders them. It runs on this computer (nothing is sent anywhere). Off by default.

Why it is here, and why it is off. Measured on 2026-12-25 over the first 30 fused results, with the
search questions of tests/fixtures (benchmark v1, 26 questions; candidates, 60 questions):

                                  ranked first      in the first five    seconds per question
  fused (as shipped)              17/26   6/60      21/26   21/60        -
  ms-marco-MiniLM-L-12 (English)  19/26  12/60      22/26   28/60        0.5
  bge-reranker-v2-m3-int8         20/26  20/60      23/26   32/60        2.9

The multilingual model moved 26 questions up and 4 down, so it earns its place as an option. It stays
off by default because the frozen search check and every recorded search were made without it, it adds
a 0.6 GB download on first use and about three seconds a question, and changing what a search returns
by default is a decision to log first (rule 9). It cannot find what the first stage missed: the
answering passage was among the first 30 for 23 of 26 and 34 of 60 questions.
"""

from __future__ import annotations

RERANK_MODEL = "BAAI/bge-reranker-v2-m3-int8"
POOL = 30  # how many of the fused results the reranker reads
_models: dict = {}


def scores(query: str, texts: list[str]) -> list[float]:
    """One relevance score per text, higher is better."""
    from fastembed.rerank.cross_encoder import TextCrossEncoder

    if RERANK_MODEL not in _models:
        _models[RERANK_MODEL] = TextCrossEncoder(RERANK_MODEL)
    return [float(s) for s in _models[RERANK_MODEL].rerank(query, texts)]
