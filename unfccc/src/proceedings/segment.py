"""Split each document into the units negotiators argue over.

Output: ``processed/proceedings/segments.parquet``, one row per unit:

kind        'unnumbered' (title lines, preambular paragraphs), 'paragraph', 'option', 'bracket'
label       '5', '5 / Option 1', '5 / Option 1 / [2]' ...
paragraph   the paragraph number as written ('5', '12 bis'), empty for unnumbered text
parent      seg of the unit a bracket or option sits in
depth       how deep a bracket is nested (1 = outermost)
text        the unit's text, footnotes left out
n_brackets  bracketed passages inside the unit
balanced    False when the square brackets in the unit do not pair up
page        page the unit starts on

Rules (all by pattern, no model):
- a paragraph starts at a line that begins with a number and a full stop ('5.', '12 bis.', '[7.');
- inside a paragraph, a line that begins 'Option 1', 'Alt 2', 'Alternative 3' starts an option;
  a paragraph with options keeps its own row (the chapeau before the first option, often empty);
- every pair of square brackets is one 'bracket' row;
- unnumbered text is cut wherever a line ends a sentence-like block (ends with , ; : or .).
"""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

PARA = re.compile(r"^\[?\s*(\d{1,3}(?:\s?(?:bis|ter|quater|alt)\.?)?)\.(?:\s+(.*))?$", re.I)
OPTION = re.compile(r"^\[?\s*((?:Option|Alt|Alternative)\s+\d+[a-z]?)\b[.:]?\s*(.*)$", re.I)
FURNITURE = re.compile(
    r"^(\d{1,3}|FCCC/\S+|GE\.\d\d-\d+\s*\(E\)|United Nations|Distr\.: \w+|Original: \w+)$"
)


def clean(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def brackets(text: str) -> tuple[list[dict], bool]:
    """Every [ ... ] pair in the text, outermost first by position, with its nesting depth."""
    out, stack, balanced = [], [], True
    for i, ch in enumerate(text):
        if ch == "[":
            stack.append(i)
        elif ch == "]":
            if not stack:
                balanced = False
                continue
            start = stack.pop()
            out.append(
                {"start": start, "depth": len(stack) + 1, "text": text[start + 1 : i].strip()}
            )
    if stack:
        balanced = False
    return sorted(out, key=lambda b: b["start"]), balanced


def segment(lines: list[dict]) -> list[dict]:
    """Units of one document from its lines ({'page', 'text', 'small'}), in order."""
    units: list[dict] = []
    cur: dict | None = None
    para = ""

    def start(kind: str, label: str, page: int, first: str = "") -> None:
        nonlocal cur
        cur = {
            "kind": kind,
            "label": label,
            "paragraph": para,
            "page": page,
            "parts": [first] if first else [],
        }
        units.append(cur)

    for ln in lines:
        text = ln["text"].strip()
        if ln.get("small") or not text or FURNITURE.match(text):
            continue
        m = PARA.match(text)
        # a number alone on a line, or followed by a capital or an opening bracket: a paragraph
        if m and (not m.group(2) or re.match(r"[\[A-Z(“\"]", m.group(2))):
            para = clean(m.group(1))
            start("paragraph", para, ln["page"], m.group(2) or "")
            continue
        o = OPTION.match(text)
        if o and para:
            name = clean(o.group(1)).title()
            start("option", f"{para} / {name}", ln["page"], o.group(2))
            continue
        if cur is None or (
            cur["kind"] == "unnumbered" and cur["parts"] and re.search(r"[,;:.]$", cur["parts"][-1])
        ):
            start("unnumbered", "", ln["page"], text)
            continue
        cur["parts"].append(text)

    rows, n = [], 0
    for u in units:
        text = clean(" ".join(u["parts"]))
        if not text and u["kind"] != "paragraph":
            continue
        found, balanced = brackets(text)
        n += 1
        seg = n
        rows.append(
            {
                "seg": seg,
                "kind": u["kind"],
                "label": u["label"],
                "paragraph": u["paragraph"],
                "parent": 0,
                "depth": 0,
                "text": text,
                "n_brackets": len(found),
                "balanced": balanced,
                "page": u["page"],
            }
        )
        for k, b in enumerate(found, start=1):
            if not b["text"]:
                continue
            n += 1
            rows.append(
                {
                    "seg": n,
                    "kind": "bracket",
                    "label": f"{u['label']} / [{k}]".strip(" /"),
                    "paragraph": u["paragraph"],
                    "parent": seg,
                    "depth": b["depth"],
                    "text": b["text"],
                    "n_brackets": 0,
                    "balanced": True,
                    "page": u["page"],
                }
            )
    # an option's parent is the paragraph row it sits under
    last_para = 0
    for r in rows:
        if r["kind"] == "paragraph":
            last_para = r["seg"]
        elif r["kind"] == "option":
            r["parent"] = last_para
    return rows


COLUMNS = [
    "id",
    "seg",
    "kind",
    "label",
    "paragraph",
    "parent",
    "depth",
    "text",
    "n_brackets",
    "balanced",
    "page",
]


def run(study: Path) -> dict:
    out_root = study / "data" / "processed" / "proceedings"
    lines = pd.read_parquet(out_root / "lines.parquet").sort_values(["id", "line"])
    rows = []
    for doc_id, grp in lines.groupby("id", sort=True):
        rows += [
            {"id": int(doc_id), **r}
            for r in segment(grp[["page", "text", "small"]].to_dict("records"))
        ]
    df = pd.DataFrame(rows, columns=COLUMNS)
    df.to_parquet(out_root / "segments.parquet", index=False)
    return {
        "documents": int(df["id"].nunique()),
        "segments": len(df),
        "by_kind": {k: int(v) for k, v in df["kind"].value_counts().items()},
        "documents_without_numbered_paragraphs": int(
            df["id"].nunique() - df[df["kind"] == "paragraph"]["id"].nunique()
        ),
        "units_with_unbalanced_brackets": int((~df["balanced"]).sum()),
    }
