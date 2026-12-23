"""What the server may read, and what it refuses.

The one place that says which folders and files are served and which are not: the `data/`
folder is never served, only text documents in a study's own folders under `docs/` are, and a
table with a column naming a person is not. It also holds the refusal (`NotAvailable`) and the
constants the other modules share. It imports nothing from the other server modules.
"""

from __future__ import annotations

import csv
import os
from pathlib import Path

from mcp.server.mcpserver.exceptions import ToolError

DOCS = "docs"
SERVED_TYPES = (".md", ".csv", ".json", ".txt")
GUIDE_FILES = (
    "CLAUDE.md",
    ".claude/docs/research-workflows.md",
    ".claude/docs/research-governance.md",
    ".claude/docs/evidence-standards.md",
    ".claude/docs/new-study-guide.md",
    ".claude/docs/client-setup.md",
    ".claude/docs/architecture.md",
)
MAX_CHARS = 20_000

EMPTY_IS_NOT_ABSENT = (
    "An empty or short result means nothing was found in the places listed under "
    "'searched'. It does not show that the information does not exist."
)


class NotAvailable(ToolError):
    """The request names something this server does not hold or does not serve.

    A ToolError, so the client is shown the message and can correct the request.
    """


def workspace_root() -> Path:
    """The workspace folder: TI_RESEARCH_ROOT if set, otherwise the folder holding this code."""
    env = os.environ.get("TI_RESEARCH_ROOT")
    return Path(env).expanduser().resolve() if env else Path(__file__).resolve().parents[3]


NOT_TOPICS = ("archived",)


def _study_of(name: str) -> str:
    """The study a folder under docs/ belongs to: `unfccc-delegates` and `unfccc-proceedings`
    are two parts of `unfccc`; `eia` is the one part of `eia`. The register is `layout.STUDY_PARTS`;
    a folder not in it is a study of its own, under its whole name, never part of another."""
    from ti import layout

    for study, parts in layout.STUDY_PARTS.items():
        if name in parts:
            return study
    return name


PERSON_COLUMNS = {
    "name",
    "full name",
    "full_name",
    "first name",
    "first_name",
    "last name",
    "last_name",
    "surname",
    "given name",
    "given_name",
    "delegate",
    "delegate name",
    "delegate_name",
    "person",
    "honorific",
    "functional title",
    "functional_title",
}


def _lists_people(path: Path) -> bool:
    """True for a CSV whose first row has a column that names a person.

    The file name rule alone let through a review list of delegates saved under another
    name. A table of people is never served, whatever it is called.
    """
    if path.suffix.lower() != ".csv":
        return False
    try:
        with path.open(newline="", encoding="utf-8-sig", errors="replace") as handle:
            header = next(csv.reader(handle), [])
    except OSError:
        return True
    return any(cell.strip().lower() in PERSON_COLUMNS for cell in header)


def _served(root: Path, study: str, path: Path) -> bool:
    rel = path.relative_to(root)
    return (
        len(rel.parts) >= 3
        and rel.parts[0] == DOCS
        and _study_of(rel.parts[1]) == study
        and rel.parts[1] not in NOT_TOPICS
        and path.suffix.lower() in SERVED_TYPES
        and not path.name.lower().startswith("delegates")
        and not any(part.startswith(".") for part in rel.parts)
        and not _lists_people(path)
    )
