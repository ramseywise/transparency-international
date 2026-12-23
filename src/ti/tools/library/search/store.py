"""The index on disk: meta.json, checksums, and the "publishing" marker of a build that moved files in two steps."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

from ti.tools.library import paths


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def write_meta(root: Path, meta: dict) -> None:
    """meta.json replaced in one step, so a reader sees the old one or the new one, never half of one."""
    path = root / paths.INDEX_META
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".new")
    tmp.write_text(json.dumps(meta, indent=1))
    os.replace(tmp, path)


def half_published(root: Path | str) -> bool:
    """True when a build stopped while moving its files into place (see `index.build`)."""
    path = Path(root) / paths.INDEX_META
    try:
        return bool(json.loads(path.read_text()).get("publishing"))
    except (OSError, ValueError):
        return False
