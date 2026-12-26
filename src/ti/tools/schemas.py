"""The shape of the records this workspace stores, stated as JSON Schemas and checked when one is written.

A stored record used to be a plain dictionary: a misspelt field or a number where text belongs was written
without complaint and found, if at all, by whatever read it later. Each schema here states what a record
must hold; `require` refuses one that does not, before it reaches the disk, and
tests/tools/test_schemas.py checks every record already on file against the same schemas.

  RUN_LINE         one line of a look-up run log (ti.tools.web.runs.manifest)
  LEDGER_ROW       one line of a library's ledger (ti.tools.library.catalogue.ledger)
  READING_RECORD   one source as read by a helper (data/literature/<study>-literature/processed/records)
  TRACE            one stored model call (ti.tools.web.llm)

The look-up record's schema is the study's (its labels are the codebook's):
ti.studies.unfccc_delegates.lookups.schema.RECORD.

The schemas describe the records as they are on file today, including shapes kept for old rows (an author
list stored as one string, `peer_reviewed` as yes/no text or as true/false). They are not a tidier design
to migrate to. A schema changes when a record's fields change, in the same commit.
"""

from __future__ import annotations

from jsonschema import Draft202012Validator

_VALIDATORS: dict[int, Draft202012Validator] = {}


class Invalid(ValueError):
    """A record does not match its schema. Nothing was written."""


def _validator(schema: dict) -> Draft202012Validator:
    v = _VALIDATORS.get(id(schema))
    if v is None:
        Draft202012Validator.check_schema(schema)
        v = _VALIDATORS[id(schema)] = Draft202012Validator(schema)
    return v


def errors(record: object, schema: dict) -> list[str]:
    """What is wrong with `record`, one plain line per fault, each naming its field. Empty if nothing."""
    out = []
    for e in sorted(_validator(schema).iter_errors(record), key=lambda e: list(map(str, e.path))):
        where = ".".join(str(p) for p in e.path) or "record"
        out.append(f"{where}: {e.message[:200]}")
    return out


def require(record: object, schema: dict, what: str = "record") -> None:
    """Raise Invalid, naming every fault, unless `record` matches `schema`."""
    if faults := errors(record, schema):
        raise Invalid(f"{what} does not match its schema: " + "; ".join(faults[:8]))


def _opt(*types: str) -> dict:
    return {"type": [*types, "null"]}


TEXT, COUNT = {"type": "string"}, {"type": "integer", "minimum": 0}
DAY = {"type": "string", "pattern": r"^\d{4}-\d{2}-\d{2}$"}

RUN_LINE = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "title": "One line of a look-up run log",
    "type": "object",
    "required": [
        "org_id",
        "date",
        "command",
        "git_commit",
        "codebook_version",
        "model",
        "client",
        "requested",
        "held",
        "already_saved",
        "not_in_table",
        "saved",
        "errors",
        "quote_on_page",
        "outcomes",
        "calls",
        "estimated_dollars",
        "dollars_per_case",
    ],
    "properties": {
        "org_id": {"const": "_run"},
        "date": DAY,
        "command": TEXT,
        "git_commit": TEXT,
        "codebook_version": TEXT,
        "model": {"type": "string", "minLength": 1},
        "client": {"type": "string", "minLength": 1},
        "prompt_sha256": {"type": "string", "pattern": "^[0-9a-f]{64}$"},
        "traces": TEXT,
        # set only on the line of a run that stopped before its end: what stopped it
        "aborted": {"type": "string", "minLength": 1},
        **{
            k: COUNT
            for k in (
                "requested",
                "held",
                "already_saved",
                "not_in_table",
                "saved",
                "errors",
                "quote_on_page",
                "input_tokens",
                "output_tokens",
                "cache_read_tokens",
                "cache_write_tokens",
                "web_searches",
                "calls",
            )
        },
        "outcomes": {"type": "object", "additionalProperties": COUNT},
        "estimated_dollars": {"type": "number", "minimum": 0},
        "dollars_per_case": {"type": ["number", "null"], "minimum": 0},
    },
    "additionalProperties": False,
}

LEDGER_ROW = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "title": "One source in a library's ledger",
    "type": "object",
    "required": ["id", "found_via", "status"],
    "properties": {
        "id": {"type": "string", "minLength": 1},
        "title": _opt("string"),
        # a list of names; one string on some older rows
        "authors": {
            "anyOf": [_opt("string"), {"type": "array", "items": _opt("string")}],
        },
        "year": _opt("integer"),
        "type": _opt("string"),
        # true/false from OpenAlex, yes/no/unknown from a reader
        "peer_reviewed": {"anyOf": [_opt("boolean"), {"enum": ["yes", "no", "unknown"]}]},
        "doi_or_url": _opt("string"),
        "found_via": {"type": "array", "items": TEXT},
        "status": {"enum": ["candidate", "in", "out", "read"]},
        "reason": _opt("string"),
        "file": _opt("string"),
        "text": _opt("string"),
        "link_kind": {"enum": ["external", "internal", "download", "reference", None]},
        "anchor": _opt("string"),
        "context": _opt("string"),
        "source_type": _opt("string"),
        "tier": {"type": ["integer", "null"], "minimum": 1, "maximum": 5},
        "tier_reason": _opt("string"),
        "question": _opt("string"),
        "found_by_search": {"anyOf": [{"type": "null"}, {"type": "array", "items": TEXT}]},
        "cited_by_count": {"type": ["integer", "null"], "minimum": 0},
        "open_access": {
            "anyOf": [
                {"type": "null"},
                {"type": "object"},
            ]
        },
        "code_links": {"anyOf": [{"type": "null"}, {"type": "array", "items": {"type": "object"}}]},
        "original": _opt("string"),  # the address as first found, where it was later corrected
    },
    "additionalProperties": False,
}

_LIST = {"type": "array"}
READING_RECORD = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "title": "One source as read by a helper",
    "description": (
        "Written by a language model (the source-reader helper), so a reader may add fields of its own; "
        "the fields every record must hold are fixed."
    ),
    "type": "object",
    "required": [
        "id",
        "citation",
        "question",
        "data",
        "method",
        "definitions",
        "proxies",
        "findings",
        "limitations",
        "reference_lists_or_datasets",
        "relevant_to",
        "pages_read",
    ],
    "properties": {
        "id": {"type": "string", "minLength": 1},
        "citation": {"type": "object"},
        "question": _opt("string"),
        "data": _opt("string"),
        "method": _opt("string"),
        "definitions": _LIST,
        "proxies": _LIST,
        "findings": _LIST,
        "limitations": _LIST,
        "reference_lists_or_datasets": _LIST,
        "relevant_to": _LIST,
        "pages_read": TEXT,
        "read_on": TEXT,
        "read_by": {"type": ["string", "object"]},
    },
    "additionalProperties": True,
}

TRACE = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "title": "One stored model call: what was sent and what came back",
    "type": "object",
    "required": [
        "schema_version",
        "name",
        "date",
        "model",
        "prompt_sha256",
        "request",
        "responses",
    ],
    "properties": {
        "schema_version": {"const": 1},
        "name": {"type": "string", "minLength": 1},
        "date": {"type": "string"},
        "model": {"type": "string", "minLength": 1},
        "prompt_sha256": {"type": "string", "pattern": "^[0-9a-f]{64}$"},
        "request": {"type": "object", "required": ["model", "messages"]},
        "responses": {"type": "array", "items": {"type": "object"}},
    },
    "additionalProperties": False,
}
