"""Command line: ``uv run python -I -m ti.studies.unfccc_proceedings collect|probe|extract|segment|diff|eyecheck|eyecheck-all|eyecheck-score|eyecheck-all-score|wording|survival|eu|enb|report|groups|group-statements``."""

from __future__ import annotations

import argparse
import json

from ti import layout

ROOT = layout.STUDY


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m ti.studies.unfccc_proceedings")
    ap.add_argument(
        "step",
        choices=[
            "collect",
            "probe",
            "extract",
            "segment",
            "diff",
            "eyecheck",
            "eyecheck-all",
            "eyecheck-score",
            "eyecheck-all-score",
            "wording",
            "survival",
            "eu",
            "enb",
            "report",
            "groups",
            "group-statements",
        ],
    )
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
        help="collect: refused. The UN Official Document System's robots file forbids automated "
        "access to the address this route uses",
    )
    a = ap.parse_args(argv)
    study = ROOT / a.study

    if a.step == "collect":
        from . import collect

        if a.ods:
            raise SystemExit(f"--ods is refused: {collect.ODS_CLOSED}. Nothing was sent.")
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
    elif a.step == "group-statements":
        from . import group_statements

        out = group_statements.run(study)
    elif a.step == "segment":
        from . import segment

        out = segment.run(study)
    elif a.step == "eyecheck":
        from . import diff

        out = diff.eye_check_run(study)
    elif a.step == "eyecheck-all":
        from . import diff

        out = diff.eye_check_run(study, everything=True)
    elif a.step in ("eyecheck-score", "eyecheck-all-score"):
        from . import diff

        try:
            out = diff.eye_check_score_run(study, everything=a.step == "eyecheck-all-score")
        except ValueError as e:
            raise SystemExit(str(e)) from e
    elif a.step == "wording":
        from . import wording

        out = wording.run(study)
    elif a.step == "survival":
        from . import survival

        out = survival.run(study)
    elif a.step == "eu":
        from . import eu

        out = eu.run(study)
    elif a.step == "report":
        from . import report

        out = report.run(study)
    elif a.step == "enb":
        from . import enb

        out = enb.run(study)
    else:
        from . import diff

        out = diff.run(study)
    print(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
