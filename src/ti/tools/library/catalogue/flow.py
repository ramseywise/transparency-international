"""The flow of sources through a library, and whether searching has stopped finding new ones.

Two things, both read from the ledger and the reading records, and written to
``processed/flow.md`` (and returned as a dict):

1. **Flow counts** in the shape of a PRISMA 2020 flow diagram (Page et al. 2021, BMJ 372:n71,
   template for new reviews with databases and other sources): how sources were identified,
   how many were screened and excluded (with reasons), sought, not retrieved, and read.
   Each source is counted once, under its first route in this order: supplied by the
   researcher, found by a logged search, found through links in a held source, other.
   Sources still waiting to be screened are reported as such, never folded into "excluded".

2. **Search saturation**, for a stopping rule written down before searching. For each logged
   search: how many sources it found, how many were screened in, and how many relevant ones
   no other search found. Sample coverage (Good-Turing) is ``1 - f1 / N``: f1 is the number of
   relevant sources found by exactly one search, N the number of times any search found a
   relevant source. Near 1, new searches mostly re-find what is held; low, they still turn up
   new sources. It is advisory: the stopping rule, not this number, decides.

Reason for adding (2026-12-22): to report the literature search in the standard flow form and to
make "when do we stop searching" a rule written in advance (CLAUDE.md rule 9), not a feeling.
Ideas borrowed (not text) from the slr-prisma and paper-search-pro skills listed in
awesome-academic-skills.
"""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

from ti.tools.library import paths
from ti.tools.library.catalogue.ledger import Ledger

ROUTES = ("supplied by the researcher", "logged searches", "links in held sources", "other")
RELEVANT = ("in", "read")
TOP_REASONS = 8

_DATED = re.compile(r"^screened[^:]*?\d{4}-\d{2}-\d{2}[^:]*:\s*", re.I)


def route(row: dict) -> str:
    if "supplied" in (row.get("reason") or "").lower():
        return ROUTES[0]
    if row.get("found_by_search"):
        return ROUTES[1]
    if row.get("found_via"):
        return ROUTES[2]
    return ROUTES[3]


def reason_group(reason: str | None) -> str:
    """A screening reason without its date prefix and detail, for grouping."""
    text = _DATED.sub("", (reason or "").strip())
    text = re.split(r"[;:(]| - | — ", text, maxsplit=1)[0].strip().rstrip(".").lower()
    return text[:60] or "no reason given"


def _is_duplicate(row: dict) -> bool:
    return row["status"] == "out" and (row.get("reason") or "").lower().startswith("duplicate")


def _missing(row: dict) -> str:
    """Why a screened-in source is not held (the same terms as ti.tools.library.catalogue.screening)."""
    reason = (row.get("reason") or "").lower()
    for why in ("download failed", "no web address"):
        if why in reason:
            return why
    return "not downloaded"


def build(root: Path | str) -> dict:
    root = Path(root)
    rows = Ledger(root).rows
    read = {r["id"] for r in rows if (root / paths.RECORDS / f"{r['id']}.json").exists()}
    status = {r["id"]: ("read" if r["id"] in read else r["status"]) for r in rows}

    identified = Counter(route(r) for r in rows)
    duplicates = [r for r in rows if _is_duplicate(r)]
    rest = [r for r in rows if not _is_duplicate(r)]
    waiting = [r for r in rest if status[r["id"]] == "candidate"]
    screened = [r for r in rest if status[r["id"]] != "candidate"]
    excluded = [r for r in screened if status[r["id"]] == "out"]
    sought = [r for r in screened if status[r["id"]] in RELEVANT]
    not_retrieved = [r for r in sought if status[r["id"]] != "read" and not r.get("file")]
    held_unread = [r for r in sought if status[r["id"]] != "read" and r.get("file")]

    reasons = Counter(reason_group(r.get("reason")) for r in excluded)
    top = reasons.most_common(TOP_REASONS)
    if len(reasons) > TOP_REASONS:
        top.append(("other reasons", sum(reasons.values()) - sum(n for _, n in top)))
    why_missing = Counter(_missing(r) for r in not_retrieved)

    # saturation over logged searches
    per_query: dict[str, dict] = {}
    finds = Counter()  # relevant source -> how many searches found it
    for r in rows:
        for q in r.get("found_by_search") or []:
            d = per_query.setdefault(q, {"query": q, "found": 0, "relevant": 0, "only_here": 0})
            d["found"] += 1
            if status[r["id"]] in RELEVANT:
                d["relevant"] += 1
                finds[r["id"]] += 1
    for r in rows:
        if finds.get(r["id"]) == 1:  # found by one search: the only entry in its list
            per_query[r["found_by_search"][0]]["only_here"] += 1
    f1, n = sum(1 for v in finds.values() if v == 1), sum(finds.values())
    coverage = round(1 - f1 / n, 2) if n else None

    return {
        "identified": {k: identified.get(k, 0) for k in ROUTES},
        "total": len(rows),
        "duplicates_removed": len(duplicates),
        "waiting_to_be_screened": len(waiting),
        "screened": len(screened),
        "excluded": len(excluded),
        "excluded_reasons": top,
        "sought": len(sought),
        "not_retrieved": len(not_retrieved),
        "not_retrieved_reasons": why_missing.most_common(TOP_REASONS),
        "held_not_yet_read": len(held_unread),
        "read": sum(1 for r in sought if status[r["id"]] == "read"),
        "searches": sorted(per_query.values(), key=lambda d: (-d["relevant"], d["query"])),
        "relevant_from_searches": len(finds),
        "found_by_one_search_only": f1,
        "coverage": coverage,
    }


def markdown(d: dict, library: str = "") -> str:
    idn = d["identified"]
    lines = [
        f"# Flow of sources{' - ' + library if library else ''}",
        "",
        "Written by `rag flow` from the ledger and the reading records. Each source is counted "
        "once, under its first route of identification.",
        "",
        "## Flow (PRISMA 2020 shape)",
        "",
        "| Stage | n |",
        "|---|---:|",
    ]
    lines += [f"| Identified: {k} | {v} |" for k, v in idn.items()]
    lines += [
        f"| Identified, all routes | {d['total']} |",
        f"| Duplicates removed | {d['duplicates_removed']} |",
        f"| Not yet screened | {d['waiting_to_be_screened']} |",
        f"| Screened | {d['screened']} |",
        f"| Excluded at screening | {d['excluded']} |",
        f"| Sought (screened in) | {d['sought']} |",
        f"| Not retrieved | {d['not_retrieved']} |",
        f"| Held, not yet read | {d['held_not_yet_read']} |",
        f"| Read (reading record) | {d['read']} |",
        "",
        "### Reasons for exclusion",
        "",
        "| Reason | n |",
        "|---|---:|",
    ]
    lines += [f"| {r} | {n} |" for r, n in d["excluded_reasons"]] or ["| none | 0 |"]
    lines += ["", "### Why sources were not retrieved", "", "| Reason | n |", "|---|---:|"]
    lines += [f"| {r} | {n} |" for r, n in d["not_retrieved_reasons"]] or ["| none | 0 |"]
    lines += ["", "### Diagram", "", "```mermaid", "flowchart TD"]
    for i, (k, v) in enumerate(idn.items()):
        lines.append(f'  I{i}["Identified: {k} (n = {v})"] --> D')
    lines += [
        f'  D["After duplicates removed (n = {d["total"] - d["duplicates_removed"]})"] --> S',
        f'  D --> W["Not yet screened (n = {d["waiting_to_be_screened"]})"]',
        f'  S["Screened (n = {d["screened"]})"] --> X["Excluded (n = {d["excluded"]})"]',
        f'  S --> G["Sought (n = {d["sought"]})"]',
        f'  G --> N["Not retrieved (n = {d["not_retrieved"]})"]',
        f'  G --> H["Held, not yet read (n = {d["held_not_yet_read"]})"]',
        f'  G --> R["Read (n = {d["read"]})"]',
        "```",
        "",
        "## Search saturation",
        "",
    ]
    if not d["searches"]:
        lines.append(
            "No logged searches in the ledger (`found_by_search` is empty), so coverage "
            "cannot be measured."
        )
    else:
        cov = (
            "not measurable (no relevant source came from a search)"
            if d["coverage"] is None
            else f"{d['coverage']:.2f}"
        )
        lines += [
            f"Sample coverage: {cov} ({d['found_by_one_search_only']} of "
            f"{d['relevant_from_searches']} relevant sources were found by one search only). "
            "Advisory: the stopping rule in the search log decides.",
            "",
            "| Search | Found | Screened in | Found by no other search |",
            "|---|---:|---:|---:|",
        ]
        lines += [
            f"| {s['query'].replace('|', '/')} | {s['found']} | {s['relevant']} | {s['only_here']} |"
            for s in d["searches"]
        ]
    return "\n".join(lines) + "\n"


def write(root: Path | str) -> dict:
    root = Path(root)
    d = build(root)
    out = root / paths.FLOW
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(markdown(d, root.parent.name))
    return d | {"written": str(out)}
