"""Run the evals and rewrite evals/results.md. See evals/__init__.py."""

import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))  # `python -I` leaves the workspace root off the path

from evals import library, lookup, rules  # noqa: E402

EVALS = {"lookup": lookup, "rules": rules, "library": library}
RESULTS = Path(__file__).parent / "results.md"


def report(results: dict, day: str) -> str:
    lines = [
        "# Eval results",
        "",
        f"Written by `evals/run.py` on {day}. Counts only; no organisation or person is named. PROVISIONAL.",
        "",
    ]
    for name, r in results.items():
        doc = (EVALS[name].__doc__ or "").strip().splitlines()[0]
        lines += [
            f"## {name}",
            "",
            doc,
            "",
            "```json",
            json.dumps(r, indent=2, ensure_ascii=False),
            "```",
            "",
        ]
    return "\n".join(lines)


def main(argv: list[str]) -> None:
    names = argv or list(EVALS)
    if unknown := [n for n in names if n not in EVALS]:
        raise SystemExit(f"usage: evals/run.py [{'|'.join(EVALS)}]; unknown: {', '.join(unknown)}")
    results = {n: EVALS[n].run() for n in names}
    text = report(results, date.today().isoformat())
    print(text)
    if not argv:  # only a full run replaces the file, so it never shows a part as the whole
        RESULTS.write_text(text)


if __name__ == "__main__":
    main(sys.argv[1:])
