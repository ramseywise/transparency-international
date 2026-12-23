"""A manifest of the participant lists in data/raw/cop-delegates/: name, size, checksum.

The lists themselves name people and are never published. The manifest names no one: it lets anyone
who downloads the same workbooks from the UNFCCC confirm they hold the files the tables were built from.
The address each file was downloaded from was not recorded at the time, so `url` says "not recorded"
(rule 3) until someone fills it in from the UNFCCC site.

  uv run python -I -m ti.studies.unfccc_delegates.prepare.raw_manifest          writes manifest.csv beside the lists
  uv run python -I -m ti.studies.unfccc_delegates.prepare.raw_manifest --check  exits 1 if a list differs from it
"""
from __future__ import annotations

import csv
import hashlib
import sys
from pathlib import Path

from ti import layout

FOLDER = layout.STUDY / "data" / "raw" / "cop-delegates"
NAME = "manifest.csv"
COLS = ("filename", "bytes", "sha256", "source", "url")
SOURCE = "UNFCCC, list of participants"


def rows(folder: Path = FOLDER, known: dict | None = None) -> list[dict]:
    """One row per list. A url already written in the manifest by hand is kept."""
    known = known or {}
    files = sorted(p for p in folder.iterdir() if p.is_file() and p.name != NAME and not p.name.startswith("."))
    return [{"filename": p.name, "bytes": p.stat().st_size,
             "sha256": hashlib.sha256(p.read_bytes()).hexdigest(), "source": SOURCE,
             "url": known.get(p.name, {}).get("url") or "not recorded"} for p in files]


def read(folder: Path = FOLDER) -> dict:
    f = folder / NAME
    return {r["filename"]: r for r in csv.DictReader(f.open())} if f.exists() else {}


def write(folder: Path = FOLDER) -> list[dict]:
    out = rows(folder, read(folder))
    with (folder / NAME).open("w", newline="") as f:
        w = csv.DictWriter(f, COLS)
        w.writeheader()
        w.writerows(out)
    return out


def changed(folder: Path = FOLDER) -> list[str]:
    """Lists added, removed or altered since the manifest was written."""
    old, new = read(folder), {r["filename"]: r for r in rows(folder)}
    return sorted(k for k in old.keys() | new.keys()
                  if old.get(k, {}).get("sha256") != new.get(k, {}).get("sha256"))


if __name__ == "__main__":
    if "--check" in sys.argv:
        bad = changed()
        print("lists that differ from the manifest:", ", ".join(bad) if bad else "none")
        raise SystemExit(1 if bad else 0)
    print(len(write()), "lists in", (FOLDER / NAME).relative_to(layout.STUDY))
