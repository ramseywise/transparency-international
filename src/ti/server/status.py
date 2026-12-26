"""Which studies exist, what each holds, and the status of each document.

A study is a name with a decision log in at least one folder under `docs/`. A document's status
(draft, sent, approved, superseded) is read from its decision log and nowhere else.
"""

from __future__ import annotations

import re
from pathlib import Path

from ti.server.policy import DOCS, NOT_TOPICS, NotAvailable, _served, _study_of

LOG = "decisions.md"


def _parts(root: Path, study: str) -> list[Path]:
    """The folders under docs/ that hold a study's documents, one per part of the study."""
    docs = root / DOCS
    if not docs.is_dir():
        return []
    return [
        p
        for p in sorted(docs.iterdir())
        if p.is_dir()
        and not p.name.startswith(".")
        and p.name not in NOT_TOPICS
        and _study_of(p.name) == study
    ]


def _log_folders(root: Path, study: str) -> list[Path]:
    """The parts of a study that hold a decision log (docs/<study>-<part>/decisions.md).
    Archived folders inside a part are never read for a log."""
    return [p for p in _parts(root, study) if (p / LOG).is_file()]


def _log_names(root: Path, study: str) -> list[str]:
    return [str((p / LOG).relative_to(root)) for p in _log_folders(root, study)]


def _logs_phrase(root: Path, study: str) -> str:
    return " and ".join(_log_names(root, study)) or f"{DOCS}/{study}/{LOG}"


def list_studies(root: Path) -> list[dict]:
    """Every study: a name with at least one folder docs/<study>/ or docs/<study>-<part>/
    that holds a decision log."""
    docs = root / DOCS
    names = (
        sorted(
            {_study_of(p.name) for p in docs.iterdir() if p.is_dir() and not p.name.startswith(".")}
        )
        if docs.is_dir()
        else []
    )
    return [
        {
            "study": n,
            "parts": [p.name for p in _parts(root, n)],
            "documents": len(_documents(root, n)),
        }
        for n in names
        if _log_folders(root, n)
    ]


def _study_folder(root: Path, study: str) -> Path:
    """Checks the study exists. Documents are named from the workspace root."""
    names = [s["study"] for s in list_studies(root)]
    if study not in names:
        raise NotAvailable(f"No study '{study}'. Studies here: {', '.join(names) or 'none'}.")
    return root


def _documents(root: Path, study: str) -> list[Path]:
    found = []
    for part in _parts(root, study):
        found += [
            p
            for p in part.rglob("*")
            if p.is_file() and _served(root, study, p) and _is_itself(root, study, p)
        ]
    return sorted(found)


def _is_itself(root: Path, study: str, path: Path) -> bool:
    """A link is served only if the file it points to is a served document too. Search and the
    listing read every path this returns, so a link in a study folder to a file elsewhere (the
    data folder, another workspace) must not be listed or read under the link's name."""
    real = path.resolve()
    return real.is_relative_to(root.resolve()) and _served(root.resolve(), study, real)


DOCUMENT_STATUSES = ("draft", "sent", "approved", "superseded")
FULL_LOG = "decisions-full-log.md"
STATUS_HEADING = "## Document status"
NOT_RECORDED = {
    "status": "not recorded",
    "meaning": "No status for this document in the study's decision log. Treat it as a draft.",
}


def _status_table(text: str) -> dict[str, dict]:
    _, found, rest = text.partition("\n" + STATUS_HEADING)
    if not found:
        return {}
    section = re.split(r"\n## ", rest, maxsplit=1)[0]
    out = {}
    for line in section.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 4 or not line.lstrip().startswith("|"):
            continue
        name, status = cells[0].strip("`"), cells[1].lower()
        if status in DOCUMENT_STATUSES:
            out[name] = {"status": status, "version": cells[2], "recorded": cells[3]}
    return out


def document_status(root: Path, study: str) -> dict[str, dict]:
    """The status of each document, from the table under '## Document status' in the log.

    The status is read from the decision log and nowhere else, so a client cannot take a
    draft for an approved text. A document not in the table is 'not recorded'.

    A study that condensed its log keeps the older one beside it as decisions-full-log.md. A
    document the short log no longer lists (an old version, now archived) takes its status
    from that older table, marked with the file it came from. The short log wins where
    both have a row.
    """
    out = {}
    places = _log_folders(root, study)
    for place in places:
        older = place / FULL_LOG
        if older.is_file():
            for name, row in _status_table(older.read_text()).items():
                out[_placed(root, place, name)] = {**row, "log": str(older.relative_to(root))}
    for place in places:
        for name, row in _status_table((place / LOG).read_text()).items():
            out[_placed(root, place, name)] = row
    return out


def _placed(root: Path, place: Path, name: str) -> str:
    """The path of a document a log names, as the workspace now holds it.

    A log written before its documents moved still says docs/codebook.md or
    docs/proceedings/brief.md for what is now docs/<study>-<part>/.... The name is kept as
    written when a file is there. Otherwise a first folder that names another part of the
    study is read as that part, and anything else is looked for beside the log.
    """
    if (root / name).is_file() or not name.startswith(f"{DOCS}/"):
        return name
    tail = Path(name).parts[1:]
    if len(tail) > 1:
        other = place.parent / f"{_study_of(place.name)}-{tail[0]}"
        if other.joinpath(*tail[1:]).is_file():
            return str(other.joinpath(*tail[1:]).relative_to(root))
    for i in range(len(tail)):
        beside = place.joinpath(*tail[i:])
        if beside.is_file():
            return str(beside.relative_to(root))
    return name


THE_LOG = {
    "status": "record",
    "meaning": "The decision log itself: the record of what was decided, and by whom.",
}


def _status_of(statuses: dict[str, dict], document: str) -> dict:
    parts = Path(document).parts
    if parts[-1:] == (LOG,) and parts[:1] == (DOCS,) and len(parts) == 3:
        return THE_LOG
    return statuses.get(document, NOT_RECORDED)
