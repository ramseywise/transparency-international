"""What the MCP server may read from the workspace, as plain functions.

Everything here is read-only. Nothing in this module writes, deletes or
downloads. Three limits are built in, not left to the client:

- the `data/` folder is never served (raw files, and tables that name people);
- only text documents in a study's own folders under `docs/` are served;
- every answer says what was searched, so an empty result is not read as "does not exist".
"""

from __future__ import annotations

import contextlib
import csv
import json
import os
import re
import sys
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


# ---------------------------------------------------------------- the guide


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
        skills.append(
            {"skill": path.parent.name, "description": head.get("description", "")}
        )
    return {"skills": skills, "note": CANNOT_RUN_HERE}


def get_skill(root: Path, skill: str) -> dict:
    """The instructions of one skill, as written."""
    names = [s["skill"] for s in list_skills(root)["skills"]]
    if skill.lstrip("/") not in names:
        raise NotAvailable(f"No skill '{skill}'. Available: {', '.join(names)}.")
    path = root / SKILLS / skill.lstrip("/") / "SKILL.md"
    return {"skill": path.parent.name, "text": path.read_text(), "note": CANNOT_RUN_HERE}


# ---------------------------------------------------------------- studies


LOG = "decisions.md"
NOT_TOPICS = ("archived",)


def _study_of(name: str) -> str:
    """The study a folder under docs/ belongs to: `unfccc-delegates` and `unfccc-proceedings`
    are two parts of `unfccc`; `eia` is the one part of `eia`. The register is `layout.STUDY_PARTS`;
    a folder not in it belongs to the study named before its first hyphen."""
    from ti import layout

    for study, parts in layout.STUDY_PARTS.items():
        if name in parts:
            return study
    return name.split("-")[0]


def _parts(root: Path, study: str) -> list[Path]:
    """The folders under docs/ that hold a study's documents, one per part of the study."""
    docs = root / DOCS
    if not docs.is_dir():
        return []
    return [p for p in sorted(docs.iterdir())
            if p.is_dir() and not p.name.startswith(".") and p.name not in NOT_TOPICS
            and _study_of(p.name) == study]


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
    names = sorted({_study_of(p.name) for p in docs.iterdir()
                    if p.is_dir() and not p.name.startswith(".")}) if docs.is_dir() else []
    return [{"study": n, "parts": [p.name for p in _parts(root, n)],
             "documents": len(_documents(root, n))}
            for n in names if _log_folders(root, n)]


def _study_folder(root: Path, study: str) -> Path:
    """Checks the study exists. Documents are named from the workspace root."""
    names = [s["study"] for s in list_studies(root)]
    if study not in names:
        raise NotAvailable(f"No study '{study}'. Studies here: {', '.join(names) or 'none'}.")
    return root


PERSON_COLUMNS = {
    "name", "full name", "full_name", "first name", "first_name", "last name", "last_name",
    "surname", "given name", "given_name", "delegate", "delegate name", "delegate_name",
    "person", "honorific", "functional title", "functional_title",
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


def _documents(root: Path, study: str) -> list[Path]:
    found = []
    for part in _parts(root, study):
        found += [p for p in part.rglob("*") if p.is_file() and _served(root, study, p)]
    return sorted(found)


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


def get_study(
    root: Path, study: str, document: str | None = None, offset: int = 0,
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
    path = (folder / document).resolve()
    if not path.is_relative_to(folder.resolve()) or not path.is_file() or not _served(
        folder.resolve(), study, path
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


# ---------------------------------------------------------------- decisions




def _parse_log(text: str) -> tuple[list[dict], list[str]]:
    """The dated rows above '## Open', and the items under it."""
    head, _, open_part = text.partition("\n## Open")
    decisions = []
    for line in head.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) >= 3 and re.fullmatch(r"\d{4}-\d{2}-\d{2}", cells[0]):
            decisions.append(
                {"date": cells[0], "decision": " | ".join(cells[1:-1]), "decided_by": cells[-1]}
            )
    open_part = re.split(r"\n## ", open_part, maxsplit=1)[0]
    still_open = [
        m.group(1).strip() for m in re.finditer(r"^- (.+)$", open_part, flags=re.M)
    ]
    return decisions, still_open


def get_decisions(root: Path, study: str, contains: str | None = None) -> dict:
    """The study's decision log: the dated decisions, and what is still open.

    A study may keep a short log (decisions.md) beside the full record it was
    condensed from (decisions-full-log.md). The short log is always returned. The
    full record is long, so it is searched only when `contains` is given, and what it
    adds is returned apart, since an item open there may have been settled since.
    """
    folder = _study_folder(root, study)
    places = _log_folders(root, study)
    decisions, still_open, searched = [], [], []
    for place in places:
        found, found_open = _parse_log((place / LOG).read_text())
        if len(_parts(root, study)) > 1:  # say which part of the study decided it
            found = [{**d, "log": str((place / LOG).relative_to(folder))} for d in found]
        decisions += found
        still_open += found_open
        searched.append(str((place / LOG).relative_to(folder)))
    fulls = [p / FULL_LOG for p in places if (p / FULL_LOG).is_file()]
    full_names = " and ".join(str(f.relative_to(folder)) for f in fulls)
    out_full = None
    if contains:
        needle = contains.lower()
        decisions = [d for d in decisions if needle in json.dumps(d).lower()]
        still_open = [o for o in still_open if needle in o.lower()]
        if fulls:
            seen = {(d["date"], d["decision"]) for d in decisions}
            more, more_open = [], []
            for full in fulls:
                rows, rows_open = _parse_log(full.read_text())
                more += rows
                more_open += rows_open
                searched.append(str(full.relative_to(folder)))
            out_full = {
                "decisions": [
                    d for d in more
                    if needle in json.dumps(d).lower() and (d["date"], d["decision"]) not in seen
                ],
                "open_when_written": [
                    o for o in more_open if needle in o.lower() and o not in still_open
                ],
                "note": (
                    f"From {full_names}, the older full record. A decision here may have "
                    "been superseded, and an item open here may have been settled since: "
                    f"check {_logs_phrase(root, study)}, and say which log an answer comes from."
                ),
            }
    out = {
        "study": study,
        "decisions": decisions,
        "open": still_open,
        "document_status": document_status(root, study),
        "searched": searched,
        "note": (
            "Only what is recorded here counts as decided. An item under 'open', or a "
            "proposal with no decision row, is not approved. " + EMPTY_IS_NOT_ABSENT
        ),
    }
    if out_full is not None:
        out["full_log"] = out_full
    elif fulls:
        out["full_log"] = {
            "note": f"{full_names} holds the older full record. It is searched only "
                    "when 'contains' is given."
        }
    return out


# ---------------------------------------------------------------- search of study documents


def _units(text: str) -> list[tuple[int, str]]:
    """The pieces a search matches against, each with its first line number.

    A paragraph is one piece. A table row is a piece of its own: a decision log is one
    long table, and matching it whole would return it for almost any query.
    """
    units: list[tuple[int, str]] = []
    start, held = 0, []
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
                    hits.append({
                        "study": name,
                        "document": str(path.relative_to(folder)),
                        "status": _status_of(statuses, str(path.relative_to(folder)))["status"],
                        "line": line,
                        "text": unit.strip()[:1200],
                        "score": sum(low.count(w) for w in words),
                    })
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


# ---------------------------------------------------------------- literature

LEDGER_FIELDS = (
    "id", "title", "authors", "year", "type", "peer_reviewed", "doi_or_url", "status",
    "reason", "source_type", "tier", "tier_reason", "cited_by_count",
)


def _record_path(lib: Path, source_id: str) -> Path:
    """Where a source's reading record sits in a library."""
    from ti.tools.library import paths

    return lib / paths.RECORDS / f"{source_id}.json"


def _library_name(lib: Path) -> str:
    """The study a library folder belongs to: `unfccc` for `unfccc-literature`."""
    from ti.tools.library import paths

    return lib.name.removesuffix(paths.SUFFIX)


def _library(root: Path, library: str | None = None) -> Path:
    """One study's library, `data/literature/<study>-literature/`. With no name, the only one."""
    from ti.tools.library import paths

    base = root
    found = paths.libraries(base)
    if library and library not in found:
        raise NotAvailable(
            f"No library named '{library}'. Libraries held: {', '.join(found) or 'none'}."
        )
    try:
        return paths.library(library, base)
    except ValueError:
        raise NotAvailable(
            "There is more than one library; pass `library`. Libraries held: "
            f"{', '.join(found)}." if found else "No literature library is held in this workspace."
        ) from None


def _ledger(lib: Path):
    from ti.tools.library.catalogue.ledger import Ledger

    return Ledger(lib)


def search_literature(
    root: Path, query: str, k: int = 8, source_id: str | None = None,
    library: str | None = None,
) -> dict:
    """Search the text of the sources held in the library, by keyword and by meaning.

    With no library named and more than one library held, every library is searched and the
    results are merged (see `_search_all_libraries`).
    """
    from ti.tools.library import paths
    from ti.tools.library.search import index

    # An empty query used to return arbitrary passages as if they were matches; refuse it
    # as search_research does, so both searches answer an empty query the same way.
    if not re.findall(r"\w+", query):
        raise NotAvailable("The query has no words to search for.")
    # A source id is a plain name; a path-like one is unknown, and is never turned into a path.
    if source_id and re.search(r"[\\/]|\.\.", source_id):
        raise NotAvailable(
            f"No source with id '{source_id}' in the ledger. Search without source_id "
            "to find ids."
        )
    k = max(1, min(k, 25))
    if library is None and len(paths.libraries(root)) > 1:
        return _search_all_libraries(root, query, k, source_id)
    lib = _library(root, library)
    state = index_state(root, library)
    if state["problem"]:
        raise NotAvailable(_index_message(state["problem"]))
    ledger = _ledger(lib)
    if source_id and source_id not in state["indexed"]:
        if _record_path(lib, source_id).is_file():
            raise NotAvailable(
                f"Source '{source_id}' has a reading record but its text is not in the search "
                f"index (built {state['built']}). Use get_evidence for its quotes; its full "
                "text cannot be searched until the index is rebuilt."
            )
        if ledger.get(source_id) is None:
            raise NotAvailable(
                f"No source with id '{source_id}' in the ledger. Search without source_id "
                "to find ids."
            )
        raise NotAvailable(
            f"Source '{source_id}' is in the ledger but its text is not held or not indexed, "
            "so it cannot be searched. Use get_evidence to see what is recorded about it."
        )
    try:
        # The index may print progress; on a stdio server, stdout belongs to the protocol.
        with contextlib.redirect_stdout(sys.stderr):
            rows = index.search(query, root=lib, k=k, source=source_id)
    except (SystemExit, ValueError, OSError, KeyError) as e:
        raise NotAvailable(_index_message(str(e) or type(e).__name__)) from None
    results = []
    for n, r in enumerate(rows, start=1):
        row = ledger.get(r["source_id"]) or {}
        results.append(_hit(_library_name(lib), n, r, row, lib))
    return {
        "query": query,
        "results": results,
        "library": _library_name(lib),
        # Same keys as the all-libraries answer, so a client reads one shape.
        "libraries_searched": [_library_name(lib)],
        "libraries_not_searched": [],
        "searched": [f"the text of sources downloaded into {lib.relative_to(root)}/ and indexed"],
        "index": {
            "built": state["built"],
            "sources": state["sources"],
            "passages": state["passages"],
        },
        "records_not_indexed": state["records_not_indexed"],
        "note": (
            "These are passages from sources, not checked findings. Quote a passage only "
            "with its source_id and location. Sources that were listed but never "
            "downloaded are not searched. "
            + (
                f"{len(state['records_not_indexed'])} source(s) have a reading record but "
                "are not in the index, so their text was not searched (listed under "
                "'records_not_indexed'). "
                if state["records_not_indexed"]
                else ""
            )
            + EMPTY_IS_NOT_ABSENT
        ),
    }


def _score(value) -> float | None:
    """A score as a plain number, or None when there is none (NaN is not valid JSON)."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return None if number != number else round(number, 6)


def _hit(library: str, rank: int, r: dict, row: dict, lib: Path) -> dict:
    """One passage, in one shape whichever library and whether or not it was named.

    `rank` is the passage's place within its own library (1 is best); scores of different
    libraries are not comparable, so it is the rank that orders them, not the scores.
    """
    return {
        "library": library,
        "source_id": r["source_id"],
        "title": row.get("title"),
        "year": row.get("year"),
        "location": r["loc"],
        "section": r.get("section"),
        "text": r["text"],
        "rank": rank,
        "scores": {"keyword": _score(r.get("keyword")), "meaning": _score(r.get("meaning"))},
        "has_reading_record": _record_path(lib, r["source_id"]).is_file(),
    }


def _search_all_libraries(root: Path, query: str, k: int, source_id: str | None) -> dict:
    """Search every library, one merged list: the best hit of each first, tagged by library.

    A library whose index is missing or broken is listed in `libraries_not_searched` with the
    reason, and the others are still searched.
    """
    from ti.tools.library import paths
    from ti.tools.library.search import multisearch

    names = paths.libraries(root)
    states = {n: index_state(root, n) for n in names}
    skip = {n: f"search index unusable: {st['problem']}"
            for n, st in states.items() if st["problem"]}
    folders = {n: paths.library(n, root) for n in names}
    # The index may print progress; on a stdio server, stdout belongs to the protocol.
    with contextlib.redirect_stdout(sys.stderr):
        found = multisearch.search_libraries(query, folders, k, source_id, skip)
    not_searched = [{"library": n, "reason": r} for n, r in found["not_searched"].items()]
    if not found["searched"]:
        raise NotAvailable(_index_message(
            "; ".join(f"{x['library']}: {x['reason']}" for x in not_searched)))
    if source_id and len(found["without_source"]) == len(found["searched"]):
        recorded = [n for n in names if _record_path(folders[n], source_id).is_file()]
        listed = [n for n in names if _ledger(folders[n]).get(source_id) is not None]
        if recorded:
            raise NotAvailable(
                f"Source '{source_id}' has a reading record in {', '.join(recorded)} but its text "
                "is not in the search index. Use get_evidence for its quotes; its full text "
                "cannot be searched until the index is rebuilt."
            )
        if listed:
            raise NotAvailable(
                f"Source '{source_id}' is in the ledger of {', '.join(listed)} but its text is not "
                "held or not indexed, so it cannot be searched. Use get_evidence to see what is "
                "recorded about it."
            )
        raise NotAvailable(
            f"No source with id '{source_id}' in the ledger of any library searched "
            f"({', '.join(found['searched'])}). Search without source_id to find ids."
        )
    ledgers: dict[str, object] = {}
    seen: dict[str, int] = {}
    results = []
    for r in found["hits"]:
        name = r["library"]
        if name not in ledgers:
            ledgers[name] = _ledger(folders[name])
        row = ledgers[name].get(r["source_id"]) or {}
        seen[name] = seen.get(name, 0) + 1
        results.append(_hit(name, seen[name], r, row, folders[name]))
    searched = found["searched"]
    unindexed = {n: states[n]["records_not_indexed"] for n in searched
                 if states[n]["records_not_indexed"]}
    return {
        "query": query,
        "results": results,
        "library": None,
        "libraries_searched": searched,
        "libraries_not_searched": not_searched,
        "searched": [
            f"the text of sources downloaded into {n}/literature/ and indexed" for n in searched
        ],
        "index": {
            n: {"built": states[n]["built"], "sources": states[n]["sources"],
                "passages": states[n]["passages"]}
            for n in searched
        },
        "records_not_indexed": unindexed,
        "note": (
            "No library was named, so every library was searched. Results are the best passages "
            "of each library taken in turn, not ranked against each other: the order shows the "
            "rank inside a library, not which library answers better. These are passages from "
            "sources, not checked findings. Quote a passage only with its source_id, library and "
            "location. Sources that were listed but never downloaded are not searched. "
            + (
                "NOT SEARCHED: "
                + "; ".join(f"{x['library']} ({x['reason']})" for x in not_searched)
                + ". Nothing was looked up there, so these results say nothing about them. "
                if not_searched
                else ""
            )
            + (
                "Sources with a reading record but no place in the index, by library: "
                + "; ".join(f"{n}: {len(v)}" for n, v in unindexed.items())
                + " (listed under 'records_not_indexed'). "
                if unindexed
                else ""
            )
            + EMPTY_IS_NOT_ABSENT
        ),
    }


def _index_message(detail: str) -> str:
    return (
        f"The literature search index is missing, incomplete or being rebuilt ({detail}). "
        "It is built in Claude Code with the literature tools; this server cannot build it. "
        "The other tools still work: get_evidence gives the checked quotes of every source "
        "that was read, and search_research searches the study documents."
    )


def index_state(root: Path, library: str | None = None) -> dict:
    """When the search index was built, what it holds, and whether its files agree.

    Checked before every search, so a half-written or missing index gives a plain message
    and not a failure deep in the search code.
    """
    from ti.tools.library import paths

    lib = _library(root, library)
    records = sorted(p.stem for p in (lib / paths.RECORDS).glob("*.json"))
    state = {
        "built": None, "sources": None, "passages": None, "indexed": set(),
        "records_not_indexed": records, "problem": None,
    }
    parquet, vectors, meta_path = (
        lib / paths.PASSAGES, lib / paths.VECTORS, lib / paths.INDEX_META
    )
    missing = [p.name for p in (parquet, vectors, meta_path) if not p.is_file()]
    if missing:
        state["problem"] = f"missing: {', '.join(missing)}"
        return state
    try:
        import numpy as np
        import pandas as pd

        meta = json.loads(meta_path.read_text())
        ids = pd.read_parquet(parquet, columns=["source_id"])["source_id"]
        n_vectors = np.load(vectors, mmap_mode="r").shape[0]
    except Exception as e:  # noqa: BLE001 - any unreadable file means the same to the user
        state["problem"] = f"a file cannot be read: {type(e).__name__}"
        return state
    if meta.get("publishing"):   # a build stopped between moving the vectors and the passages into place
        state["problem"] = "the last build stopped while replacing the index files"
        return state
    state.update(
        built=meta.get("built"), sources=meta.get("sources"), passages=meta.get("passages"),
        indexed=set(ids),
    )
    state["records_not_indexed"] = [r for r in records if r not in state["indexed"]]
    if not (len(ids) == n_vectors == meta.get("passages")):
        state["problem"] = (
            f"its files disagree: {len(ids)} passages, {n_vectors} vectors, "
            f"{meta.get('passages')} recorded"
        )
    return state


def get_evidence(root: Path, source_id: str, library: str | None = None) -> dict:
    """One source: its entry in the ledger and, if it was read, its reading record."""
    lib = _library(root, library)
    row = _ledger(lib).get(source_id)
    if row is None:
        raise NotAvailable(
            f"No source with id '{source_id}' in the ledger. Use search_literature to find ids."
        )
    record_path = _record_path(lib, source_id)
    record = json.loads(record_path.read_text()) if record_path.is_file() else None
    state = index_state(root, library)
    return {
        "library": _library_name(lib),
        "source": {k: row.get(k) for k in LEDGER_FIELDS},
        "held": bool(row.get("file")),
        "in_search_index": None if state["problem"] else source_id in state["indexed"],
        "index_built": state["built"],
        "reading_record": record,
        "note": (
            "The reading record holds quotes with page numbers, checked against the "
            "source text."
            if record
            else "This source has no reading record: it has not been read. Its ledger "
                 "entry shows only that it was considered. Do not cite it as read."
        ),
    }
