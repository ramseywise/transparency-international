"""Reading documents: the operating guide, the skills, a study's documents, and a word search of them."""

from __future__ import annotations

import re
from pathlib import Path

from ti.server.policy import (
    EMPTY_IS_NOT_ABSENT,
    GUIDE_FILES,
    MAX_CHARS,
    NotAvailable,
    _served,
)
from ti.server.status import (
    _documents,
    _logs_phrase,
    _status_of,
    _study_folder,
    document_status,
    list_studies,
)


def operating_guide(root: Path, part: str | None = None) -> dict:
    """The rules for working in this workspace: CLAUDE.md, or one of the documents it points to."""
    available = [p for p in GUIDE_FILES if (root / p).is_file()]
    wanted = part or "CLAUDE.md"
    if wanted not in available:
        raise NotAvailable(f"No guide document '{wanted}'. Available: {', '.join(available)}.")
    return {
        "document": wanted,
        "text": (root / wanted).read_text(),
        "other_documents": [p for p in available if p != wanted],
        "note": (
            "This server is read-only. It hands over each skill's instructions "
            "(list_skills, get_skill) but runs nothing: code, helper agents and the "
            "raw-file safeguard named in the guide work only in Claude Code. In any other "
            "client, follow the rules by hand and say which steps could not be run. "
            ".claude/docs/research-workflows.md says, for each kind of request, which "
            "workflow it needs, which checks must run before the result is trusted, and "
            "how to sort open questions so the researcher is asked only the research ones."
        ),
    }


# ---------------------------------------------------------------- the skills

SKILLS = ".claude/skills"
CANNOT_RUN_HERE = (
    "A skill is a set of instructions. This server only hands them over: it runs no "
    "Python, no helper agents and no checks. Follow the steps that are reading, "
    "planning and writing; for a step that runs code, a helper or a check, say that "
    "it could not be run here and that Ramsey or Claude Code has to run it."
)


def _skill_head(text: str) -> dict:
    """The name and description from a skill file's front matter."""
    head: dict[str, str] = {}
    if text.startswith("---"):
        for line in text.split("---", 2)[1].splitlines():
            key, sep, value = line.partition(":")
            if sep and key.strip() in ("name", "description"):
                head[key.strip()] = value.strip()
    return head


def list_skills(root: Path) -> dict:
    """Each workflow skill in the workspace, with what it is for."""
    skills = []
    for path in sorted((root / SKILLS).glob("*/SKILL.md")):
        head = _skill_head(path.read_text())
        skills.append({"skill": path.parent.name, "description": head.get("description", "")})
    return {"skills": skills, "note": CANNOT_RUN_HERE}


def get_skill(root: Path, skill: str) -> dict:
    """The instructions of one skill, as written."""
    names = [s["skill"] for s in list_skills(root)["skills"]]
    if skill.lstrip("/") not in names:
        raise NotAvailable(f"No skill '{skill}'. Available: {', '.join(names)}.")
    path = root / SKILLS / skill.lstrip("/") / "SKILL.md"
    return {"skill": path.parent.name, "text": path.read_text(), "note": CANNOT_RUN_HERE}


def get_study(
    root: Path,
    study: str,
    document: str | None = None,
    offset: int = 0,
    max_chars: int = MAX_CHARS,
) -> dict:
    """Without `document`: what the study holds. With it: the text of that document."""
    folder = _study_folder(root, study)
    statuses = document_status(root, study)
    if document is None:
        return {
            "study": study,
            "documents": [
                {
                    "document": str(p.relative_to(folder)),
                    "characters": p.stat().st_size,
                    "status": _status_of(statuses, str(p.relative_to(folder)))["status"],
                }
                for p in _documents(root, study)
            ],
            "not_served": (
                "The data/ folder (raw files and tables that name people), the code and "
                "the notebooks are not available through this server."
            ),
            "next": "Call get_study again with one 'document' to read it. Start with "
            f"{_logs_phrase(root, study)} and the technical requirements beside it.",
        }
    try:
        path: Path | None = (folder / document).resolve()
    except (ValueError, OSError):
        # a name the file system cannot hold (a NUL byte, a name too long) is not a served document
        path = None
    if (
        path is None
        or not path.is_relative_to(folder.resolve())
        or not path.is_file()
        or not _served(folder.resolve(), study, path)
    ):
        listed = ", ".join(str(p.relative_to(folder)) for p in _documents(root, study))
        raise NotAvailable(f"'{document}' is not a served document of '{study}'. Served: {listed}.")
    text = path.read_text(errors="replace")
    offset = max(0, offset)
    piece = text[offset : offset + max(1, min(max_chars, MAX_CHARS))]
    end = offset + len(piece)
    return {
        "study": study,
        "document": document,
        "text": piece,
        "total_characters": len(text),
        "next_offset": end if end < len(text) else None,
        "status": _status_of(statuses, document),
        "status_note": (
            f"The status comes from the table 'Document status' in {_logs_phrase(root, study)}. "
            "Approval applies only to the version named there; a document that is not "
            "'approved' must not be quoted as the study's position."
        ),
    }


def _units(text: str) -> list[tuple[int, str]]:
    """The pieces a search matches against, each with its first line number.

    A paragraph is one piece. A table row is a piece of its own: a decision log is one
    long table, and matching it whole would return it for almost any query.
    """
    units: list[tuple[int, str]] = []
    start = 0
    held: list[str] = []
    for number, line in enumerate([*text.splitlines(), ""], start=1):
        is_row = line.lstrip().startswith("|")
        if held and (not line.strip() or is_row):
            units.append((start, "\n".join(held)))
            held = []
        if is_row:
            if not re.fullmatch(r"[\s|:-]+", line):
                units.append((number, line))
        elif line.strip():
            if not held:
                start = number
            held.append(line)
    return units


def search_research(root: Path, query: str, study: str | None = None, limit: int = 10) -> dict:
    """Find paragraphs and table rows in study documents that contain every word of the query."""
    words = [w for w in re.findall(r"\w+", query.lower()) if len(w) > 1]
    if not words:
        raise NotAvailable("The query has no words to search for.")
    studies = [study] if study else [s["study"] for s in list_studies(root)]
    hits, searched = [], []
    for name in studies:
        folder = _study_folder(root, name)
        statuses = document_status(root, name)
        for path in _documents(root, name):
            if path.suffix.lower() != ".md":
                continue
            searched.append(str(path.relative_to(root)))
            for line, unit in _units(path.read_text(errors="replace")):
                low = unit.lower()
                if all(w in low for w in words):
                    hits.append(
                        {
                            "study": name,
                            "document": str(path.relative_to(folder)),
                            "status": _status_of(statuses, str(path.relative_to(folder)))["status"],
                            "line": line,
                            "text": unit.strip()[:1200],
                            "score": sum(low.count(w) for w in words),
                        }
                    )
    hits.sort(key=lambda h: -h["score"])
    limit = max(1, min(limit, 50))
    return {
        "query": query,
        "results": hits[:limit],
        "found": len(hits),
        "searched": searched,
        "note": (
            "Word match only: a paragraph or table row is found if it contains every word "
            "of the query. "
            "Results may come from drafts; check the study's decision log for what is approved. "
            + EMPTY_IS_NOT_ABSENT
        ),
    }
