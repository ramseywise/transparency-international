"""Which half of search finds the answer: keyword only, meaning only, or the fusion `search` uses?

For each benchmark question (a source and a phrase from the answering passage) the passages are ranked
three ways from the same scores `index.search` computes, and the answering passage is looked for in the
first ten. A hit is the same as in the search-quality test: a passage from the named source that contains the
phrase. Reported per method: questions with the answer ranked first, in the first five, in the first ten,
and the mean reciprocal rank (1 / rank of the answering passage; 0 when it is not in the first ten).

These numbers are for a person to read, on a small set of questions. They are not a gate and nothing is
tuned from them.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

import pandas as pd

from ti.tools.library.search import index

DEPTH = 10
METHODS = {"keyword": "keyword only", "meaning": "meaning only", "fused": "fused (as search)"}
COLUMNS = ["method", "questions", "first", "first_5", "first_10", "mrr"]


def load_questions(file: Path | str, library: str = "unfccc") -> list[dict]:
    """The questions of one library from a question file (a question without "library" is unfccc's)."""
    return [t for t in json.loads(Path(file).read_text()) if t.get("library", "unfccc") == library]


def is_hit(question: dict, hit: dict) -> bool:
    return hit["source_id"] == question["source"] and question["phrase"] in hit["text"]


def _rank_of(question: dict, ordered: pd.DataFrame) -> int | None:
    top = ordered.head(DEPTH)
    for i, h in enumerate(top[["source_id", "text"]].to_dict("records")):
        if is_hit(question, h):
            return i + 1
    return None


def ranks(question: dict, root: Path | str) -> dict[str, int | None]:
    """Rank (1-10, or None) of the answering passage under each method."""
    df = index.scored(question["q"], root)
    out = {
        "keyword": _rank_of(question, df.sort_values("keyword", ascending=False, kind="stable")),
        "meaning": None,
        "fused": None,
    }
    if df["meaning"].notna().any():
        out["meaning"] = _rank_of(
            question, df.sort_values("meaning", ascending=False, kind="stable")
        )
    # the same ordering `index.search` uses
    out["fused"] = _rank_of(question, df.sort_values("score", ascending=False))
    return out


def compare(questions: list[dict], root: Path | str) -> list[dict]:
    """One row per method over the same questions: first, first_5, first_10 (counts) and mrr."""
    per_question = [ranks(q, root) for q in questions]
    n = len(questions)
    rows = []
    for key, label in METHODS.items():
        rs = [r[key] for r in per_question]
        rows.append(
            {
                "method": label,
                "questions": n,
                "first": sum(r == 1 for r in rs),
                "first_5": sum(bool(r and r <= 5) for r in rs),
                "first_10": sum(bool(r and r <= 10) for r in rs),
                "mrr": round(sum(1 / r for r in rs if r) / n, 3) if n else 0.0,
            }
        )
    return rows


def as_text(rows: list[dict]) -> str:
    widths = {c: max(len(c), *(len(str(r[c])) for r in rows)) for c in COLUMNS}

    def line(vals):
        return "  ".join(
            str(v).ljust(widths[c]) if c == "method" else str(v).rjust(widths[c])
            for c, v in zip(COLUMNS, vals, strict=True)
        )

    return "\n".join([line(COLUMNS), *(line([r[c] for c in COLUMNS]) for r in rows)])


def write_csv(rows: list[dict], out: Path | str) -> None:
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)
