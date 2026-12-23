"""One JSON record per looked-up case, and the keys that are never sent. No study is known here.

A record is written beside its final place, read back, and only then moved in. So a record file is
either the whole old one or the whole new one: a run that stops while writing, or a disk that fills,
cannot leave half a record that a later run would take as "already saved" and never look up again.
"""

from __future__ import annotations

import json
import os
from pathlib import Path


class CouldNotSave(RuntimeError):
    """The record could not be written whole. Nothing was put in its place, so the case runs again."""


def write(records: Path, key: str, record: dict) -> dict:
    """Write records/<key>.json in one step. The temporary file's name does not end in .json, so
    `load` and `saved` never see it."""
    final, tmp = records / f"{key}.json", records / f".{key}.json.tmp"
    try:
        records.mkdir(parents=True, exist_ok=True)
        tmp.write_text(json.dumps(record, indent=1, ensure_ascii=False))
        if json.loads(tmp.read_text()) != json.loads(json.dumps(record)):
            raise ValueError("the file read back differs from the record")
        os.replace(tmp, final)
    except (OSError, ValueError, TypeError) as e:
        tmp.unlink(missing_ok=True)
        raise CouldNotSave(f"{key}: {type(e).__name__}: {e}") from e
    return record


def load(records: Path) -> dict:
    return (
        {p.stem: json.loads(p.read_text()) for p in sorted(records.glob("*.json"))}
        if records.exists()
        else {}
    )


def saved(records: Path, key: str) -> bool:
    return (records / f"{key}.json").exists()


def held_keys(path: Path) -> set[str]:
    """Keys never sent to a web search until released: {"held": [{"key": ...}, ...]}."""
    return {e["key"] for e in json.loads(path.read_text())["held"]} if path.exists() else set()
