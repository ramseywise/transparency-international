"""What the MCP server may read from the workspace, as plain functions.

This module is kept so `from ti.server import workspace` keeps working. The code is split by job:

- `policy`: what may be read, and the refusal (`NotAvailable`);
- `status`: which studies exist, what each holds, and each document's status;
- `decisions`: finding and searching a study's decision log;
- `reader`: the operating guide, the skills, a study's documents and a word search of them;
- `search`: the literature library, its search and a source's reading record.

Everything is read-only. Nothing here writes, deletes or downloads.
"""

# ruff: noqa: F401  (every import here is a re-export)
from __future__ import annotations

from mcp.server.mcpserver.exceptions import ToolError

from ti.server.decisions import _parse_log, get_decisions
from ti.server.policy import (
    DOCS,
    EMPTY_IS_NOT_ABSENT,
    GUIDE_FILES,
    MAX_CHARS,
    NOT_TOPICS,
    PERSON_COLUMNS,
    SERVED_TYPES,
    NotAvailable,
    _lists_people,
    _served,
    _study_of,
    workspace_root,
)
from ti.server.reader import (
    CANNOT_RUN_HERE,
    SKILLS,
    _skill_head,
    _units,
    get_skill,
    get_study,
    list_skills,
    operating_guide,
    search_research,
)
from ti.server.search import (
    LEDGER_FIELDS,
    _hit,
    _index_message,
    _ledger,
    _library,
    _library_name,
    _record_path,
    _score,
    _search_all_libraries,
    get_evidence,
    index_state,
    search_literature,
)
from ti.server.status import (
    DOCUMENT_STATUSES,
    FULL_LOG,
    LOG,
    NOT_RECORDED,
    STATUS_HEADING,
    THE_LOG,
    _documents,
    _log_folders,
    _log_names,
    _logs_phrase,
    _parts,
    _placed,
    _status_of,
    _status_table,
    _study_folder,
    document_status,
    list_studies,
)
