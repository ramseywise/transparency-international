"""One page cache for the whole study (decision 2026-12-07).

Every look-up route used to keep its own copy of the pages it opened: `one-pass/pages/`, each
wave's `pages/`, `lookup_cache/pages/`. The same page was fetched again by each route, and a
quote checked by one route could not be found in the copy another route held. New work now
reads and writes one folder, `data/processed/pages/`, under the same key as `ti.tools.web.pages.fetch`.
Each stored page keeps its own `fetched` date, so the access date of a quote does not change.

A folder that already has its own `pages/` (an earlier wave) keeps using it, so re-running an
old wave's gate checks the same copy as before. `merge` copies an old cache into the shared one
without overwriting anything; the old folder stays where it is.
"""

from __future__ import annotations

import shutil
from pathlib import Path

from ti import layout

STUDY = layout.STUDY
PAGES = STUDY / "data" / "processed" / "pages"


def choose(folder: Path, shared: Path | None = None) -> Path:
    """The page cache for work in `folder`: its own `pages/` if it has one, else the shared one.
    PAGES is read at call time, so tests can point it at a temporary folder."""
    own = folder / "pages"
    return own if own.is_dir() else (shared or PAGES)


def merge(source: Path, into: Path = PAGES) -> dict:
    """Copy each cached page in `source` into `into` unless a page with that key is there."""
    copied = kept = 0
    into.mkdir(parents=True, exist_ok=True)
    for f in sorted(source.glob("*.json")):
        target = into / f.name
        if target.exists():
            kept += 1
        else:
            shutil.copy2(f, target)
            copied += 1
    return {"source": str(source), "copied": copied, "already_there": kept}


if __name__ == "__main__":
    import json
    import sys

    for arg in sys.argv[1:]:
        print(json.dumps(merge(Path(arg))))
