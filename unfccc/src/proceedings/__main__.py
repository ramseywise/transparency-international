"""Command line: ``uv run python -I -m proceedings collect|extract|segment|diff``."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m proceedings")
    ap.add_argument("step", choices=["collect", "extract", "segment", "diff"])
    ap.add_argument("--study", default="unfccc")
    ap.add_argument(
        "--languages", nargs="*", default=["en"], help="collect: which languages (default en)"
    )
    ap.add_argument("--limit", type=int, help="collect: download at most this many files")
    ap.add_argument("--delay", type=float, default=1.0, help="collect: seconds between downloads")
    a = ap.parse_args(argv)
    study = ROOT / a.study

    if a.step == "collect":
        from . import collect

        out = collect.collect(study, languages=tuple(a.languages), delay=a.delay, limit=a.limit)
    elif a.step == "extract":
        from . import extract

        out = extract.run(study)
    elif a.step == "segment":
        from . import segment

        out = segment.run(study)
    else:
        from . import diff

        out = diff.run(study)
    print(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
