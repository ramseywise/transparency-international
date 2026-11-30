"""Make the classifier's extract of the codebook from docs/codebook.md, by code, so that the two
never drift apart.

The classifier reads the codebook once per organisation. Sections 1 (purpose), 8 (codebook and
script), 9 (open questions for the lead researcher) and the change log are background for
people: no rule the classifier applies is only there (tier 3 and F4 are set by code, as the
agent's own instructions say). Leaving them out cuts the text by about 37% (decisions.md,
2026-11-26). The rules are copied word for word; nothing is reworded. docs/codebook.md stays the
approved, complete version.

Run from the workspace root:
    PYTHONPATH=unfccc/src uv run python -I -m analysis.codebook_extract
"""
from __future__ import annotations

import hashlib
import re

from analysis.wave_inputs import BASE, STUDY

SOURCE = STUDY / "docs" / "codebook.md"
OUT = BASE / "codebook-classifier.md"
KEEP = ("2", "3", "4", "5", "6", "7", "10")
HEADING = re.compile(r"^## (\d+)\.|^## ", re.M)


def sections(text: str) -> tuple[str, dict[str, str]]:
    """The text before the first section, and each numbered section by its number. Unnumbered
    sections (the change log) are left out."""
    parts = {}
    starts = [m for m in HEADING.finditer(text)]
    for m, nxt in zip(starts, starts[1:] + [None]):
        if m.group(1):
            parts[m.group(1)] = text[m.start(): nxt.start() if nxt else len(text)].rstrip() + "\n"
    return text[: starts[0].start()], parts


def build(text: str) -> str:
    head, parts = sections(text)
    version = re.search(r"\*\*Version:\*\* ([0-9.]+)", head).group(1)
    digest = hashlib.sha256(text.encode()).hexdigest()[:12]
    top = (f"# Codebook {version}: extract for the classifier\n\n"
           f"Made by code (`analysis.codebook_extract`) from `unfccc/docs/codebook.md` "
           f"(sha256 {digest}). Sections 2 to 7 and 10, word for word. Sections 1, 8, 9 and the "
           "change log are left out; tier 3 and F4 are set by code. The full codebook is the "
           "approved version; where the two differ, it decides.\n\n")
    return top + "\n".join(parts[k] for k in KEEP)


def is_current() -> bool:
    return OUT.exists() and OUT.read_text() == build(SOURCE.read_text())


def main() -> None:
    OUT.write_text(build(SOURCE.read_text()))
    full, ext = len(SOURCE.read_text().split()), len(OUT.read_text().split())
    print(f"{OUT.relative_to(STUDY.parent)}: {ext} words (full codebook {full})")


if __name__ == "__main__":
    main()
