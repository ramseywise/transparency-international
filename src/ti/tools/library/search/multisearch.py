"""Search every study's library at once and return one merged list.

Each library has its own index, built separately. The scores in ``index.search`` are not
comparable between them: the fused score is made of ranks inside one library, the keyword score
depends on that library's own word counts, and the meaning score depends on the vectors of that
library's build. So hits are never merged by score. Each library gives its own top ``k``, and the
lists are interleaved by rank: the best hit of each library first (in library-name order), then
the second best of each, and so on, cut to ``k``. The same query gives the same list.

A library that cannot be searched (no index, a broken index) is named in the result with the
reason. It is never dropped silently, and it does not stop the other libraries from being searched.
"""

from __future__ import annotations

from pathlib import Path

from ti.tools.library.search import index


def interleave(by_library: dict[str, list[dict]], k: int) -> list[dict]:
    """The hits of every library by rank, library-name order within a rank, tagged and cut to k."""
    names = sorted(by_library)
    merged: list[dict] = []
    depth = max((len(h) for h in by_library.values()), default=0)
    for rank in range(depth):
        for name in names:
            if rank < len(by_library[name]):
                merged.append({"library": name, **by_library[name][rank]})
    return merged[:k]


def _reason(e: BaseException) -> str:
    if isinstance(e, SystemExit):
        return str(e.code) if e.code else "search stopped"
    return str(e) or type(e).__name__


def search_libraries(
    query: str,
    libraries: dict[str, Path | str],
    k: int = 8,
    source: str | None = None,
    skip: dict[str, str] | None = None,
) -> dict:
    """Search each library and merge. ``libraries`` maps a study name to its library folder.

    ``skip`` names libraries already known to be unsearchable, with the reason. Returns
    ``hits`` (each tagged with ``library``), ``searched`` and ``not_searched`` (name -> reason),
    and, when ``source`` is given, ``without_source``: searched libraries that hold no passage
    of that source.
    """
    not_searched = dict(skip or {})
    by_library: dict[str, list[dict]] = {}
    searched: list[str] = []
    without_source: list[str] = []
    for name in sorted(libraries):
        if name in not_searched:
            continue
        try:
            hits = index.search(query, libraries[name], k, source)
        except (SystemExit, Exception) as e:  # noqa: BLE001 - any failure is reported, not hidden
            not_searched[name] = _reason(e)
            continue
        searched.append(name)
        by_library[name] = hits
        if source and not hits:
            without_source.append(name)
    out = {
        "hits": interleave(by_library, k),
        "searched": searched,
        "not_searched": dict(sorted(not_searched.items())),
    }
    if source:
        out["without_source"] = without_source
    return out
