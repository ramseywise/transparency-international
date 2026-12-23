"""A checksum for every library raw file the download log does not cover.

The download log (`fetch-log.jsonl`) holds a checksum for each file it downloaded. Files supplied by hand, or
downloaded before checksums were logged, have none, so a change to them went unnoticed (rule 1). This writes
`processed/raw-checksums.json` in the library: path inside the library -> sha256 and the date it was taken.

It proves no change since the day it was taken, not since the download. An entry is never overwritten: a file
that changed later must fail the test, not get a new checksum.

Run from the workspace root:
    uv run python -I -m ti.tools.library.catalogue.raw_checksums [--library <study>]    (all libraries if none named)
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import sys
from pathlib import Path

from ti.tools.library import paths

BASELINE = paths.PROCESSED / "raw-checksums.json"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def logged(library: Path) -> set[Path]:
    """The files on disk that the download log holds a checksum for."""
    log = library / paths.FETCH_LOG
    out: set[Path] = set()
    if not log.exists():
        return out
    for line in log.read_text().splitlines():
        if line.strip():
            rec = json.loads(line)
            if rec.get("path") and rec.get("sha256") and not rec.get("duplicate_of"):
                out.add(paths.on_disk(rec["path"], library).resolve())
    return out


def read(library: Path) -> dict[str, dict]:
    path = library / BASELINE
    return json.loads(path.read_text()) if path.exists() else {}


def uncovered(library: Path) -> list[Path]:
    """Raw files with neither a logged checksum nor a baseline entry."""
    have, held = logged(library), read(library)
    raw = library / paths.RAW
    files = (
        sorted(p for p in raw.rglob("*") if p.is_file() and not p.name.startswith("."))
        if raw.is_dir()
        else []
    )
    return [p for p in files if p.resolve() not in have and str(p.relative_to(library)) not in held]


def baseline(library: Path, today: str | None = None) -> int:
    """Add an entry for each uncovered raw file; existing entries are kept. Returns how many were added."""
    today = today or dt.date.today().isoformat()
    held = read(library)
    new = uncovered(library)
    for p in new:
        held[str(p.relative_to(library))] = {"sha256": sha256(p), "taken": today}
    if new:
        (library / BASELINE).parent.mkdir(parents=True, exist_ok=True)
        (library / BASELINE).write_text(
            json.dumps(dict(sorted(held.items())), indent=1), encoding="utf-8"
        )
    return len(new)


def changed(library: Path) -> list[str]:
    """Baseline entries whose file is still there and no longer matches."""
    return sorted(
        rel
        for rel, e in read(library).items()
        if (library / rel).exists() and sha256(library / rel) != e["sha256"]
    )


def main(argv: list[str]) -> None:
    names = [argv[argv.index("--library") + 1]] if "--library" in argv else paths.libraries()
    for name in names:
        root = paths.library(name)
        print(f"{root.name}: {baseline(root)} checksum(s) added to {BASELINE}")


if __name__ == "__main__":
    main(sys.argv[1:])
