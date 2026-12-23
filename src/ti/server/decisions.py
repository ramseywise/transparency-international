"""Finding and searching a study's decision log (decisions.md)."""

from __future__ import annotations

import json
import re
from pathlib import Path

from ti.server.policy import EMPTY_IS_NOT_ABSENT
from ti.server.status import (
    FULL_LOG,
    LOG,
    _log_folders,
    _logs_phrase,
    _parts,
    _study_folder,
    document_status,
)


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
