"""Command line: ``uv run python -I -m ti.studies.unfccc_proceedings collect|probe|extract|segment|diff|groups``."""

from __future__ import annotations

import argparse
import json

from ti import layout

ROOT = layout.STUDY


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m ti.studies.unfccc_proceedings")
    ap.add_argument("step", choices=["collect", "probe", "extract", "segment", "diff", "groups"])
    ap.add_argument(
        "--study",
        default="",
        help="a study folder under the workspace; by default the workspace itself, where data/ is",
    )
    ap.add_argument(
        "--languages", nargs="*", default=["en"], help="collect: which languages (default en)"
    )
    ap.add_argument("--limit", type=int, help="collect, probe: at most this many files or records")
    ap.add_argument(
        "--delay", type=float, default=1.0, help="collect, probe: seconds between requests"
    )
    ap.add_argument(
        "--ods",
        action="store_true",
        help="collect: also ask the UN Official Document System, by symbol, for records with no "
        "English file (run probe first and use this only if the hit rate is worth it)",
    )
    a = ap.parse_args(argv)
    study = ROOT / a.study

    if a.step == "collect":
        from . import collect

        out = collect.collect(
            study, languages=tuple(a.languages), delay=a.delay, limit=a.limit, ods=a.ods
        )
    elif a.step == "probe":
        from . import collect

        out = collect.probe(study, delay=a.delay, limit=a.limit)
    elif a.step == "extract":
        from . import extract

        out = extract.run(study)
    elif a.step == "groups":
        from . import groups

        out = groups.run(study)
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
