"""The MCP server's contract: what each tool takes, what it returns, how it refuses, what it can reach.

Researchers reach the workspace only through these nine tools, and clients already depend on
their names, parameters and fields. A change to any of them must be made on purpose: it fails
here first. Tests that need the real literature index skip when it is absent (CI has no data).
"""

import asyncio
import json
import re
from pathlib import Path

import pytest

from ti import layout
from ti.server import server
from ti.server import workspace as ws

REPO = layout.STUDY
SERVER_SOURCE = Path(server.__file__).parent

TOOLS = {
    "get_operating_guide",
    "list_skills",
    "get_skill",
    "list_studies",
    "get_study",
    "get_decisions",
    "search_research",
    "search_literature",
    "get_evidence",
}

# name -> {parameter: (type, required)}
INPUTS = {
    "get_operating_guide": {"document": ("string", False)},
    "list_skills": {},
    "get_skill": {"skill": ("string", True)},
    "list_studies": {},
    "get_study": {
        "study": ("string", True),
        "document": ("string", False),
        "offset": ("integer", False),
        "max_chars": ("integer", False),
    },
    "get_decisions": {"study": ("string", True), "contains": ("string", False)},
    "search_research": {
        "query": ("string", True),
        "study": ("string", False),
        "limit": ("integer", False),
    },
    "search_literature": {
        "query": ("string", True),
        "k": ("integer", False),
        "source_id": ("string", False),
        "library": ("string", False),
    },
    "get_evidence": {"source_id": ("string", True), "library": ("string", False)},
}

# Keys of each answer. Extra keys may be added later; none may go (clients read these).
OUTPUT_KEYS = {
    "get_operating_guide": {"document", "text", "other_documents", "note"},
    "list_skills": {"skills", "note"},
    "get_skill": {"skill", "text", "note"},
    "get_study_listing": {"study", "documents", "not_served", "next"},
    "get_study_document": {
        "study",
        "document",
        "text",
        "total_characters",
        "next_offset",
        "status",
        "status_note",
    },
    "get_decisions": {"study", "decisions", "open", "document_status", "searched", "note"},
    "search_research": {"query", "results", "found", "searched", "note"},
    "search_literature": {
        "query",
        "results",
        "library",
        "libraries_searched",
        "libraries_not_searched",
        "searched",
        "index",
        "records_not_indexed",
        "note",
    },
    "get_evidence": {
        "library",
        "source",
        "held",
        "in_search_index",
        "index_built",
        "reading_record",
        "note",
    },
}
LIST_STUDIES_KEYS = {"study", "parts", "documents"}
HIT_KEYS = {
    "library",
    "source_id",
    "title",
    "year",
    "location",
    "section",
    "text",
    "instruction_like",
    "rank",
    "scores",
    "has_reading_record",
}
RESEARCH_HIT_KEYS = {"study", "document", "status", "line", "text", "score"}


def call(name, args=None, root=None, monkeypatch=None):
    if root is not None:
        monkeypatch.setenv("TI_RESEARCH_ROOT", str(root))
    return asyncio.run(server.mcp.call_tool(name, args or {}))


def payload(result):
    """The JSON a client reads: a dict, or a list wrapped as {"result": [...]}."""
    data = result.structured_content
    if data is None:
        data = json.loads(result.content[0].text)
    return data["result"] if isinstance(data, dict) and set(data) == {"result"} else data


def libraries_held():
    from ti.tools.library import paths

    return paths.libraries(REPO)


def indexed_libraries():
    return [n for n in libraries_held() if not ws.index_state(REPO, n)["problem"]]


needs_index = pytest.mark.skipif(
    not indexed_libraries(), reason="no literature index in this checkout (CI has no data)"
)


# ---------------------------------------------------------------- the tools


def test_exactly_these_nine_tools_exist_and_all_are_read_only():
    tools = asyncio.run(server.mcp.list_tools())
    assert {t.name for t in tools} == TOOLS
    for t in tools:
        a = t.annotations
        assert a is not None and a.read_only_hint is True, t.name
        assert not a.destructive_hint, t.name
        assert a.open_world_hint is False, t.name  # reaches nothing outside the workspace


def _param_type(spec):
    if "type" in spec:
        return spec["type"]
    return next(x["type"] for x in spec["anyOf"] if x.get("type") != "null")


def test_each_tool_takes_the_parameters_it_always_took():
    tools = {t.name: t for t in asyncio.run(server.mcp.list_tools())}
    for name, expected in INPUTS.items():
        schema = tools[name].input_schema
        required = set(schema.get("required", []))
        found = {
            p: (_param_type(s), p in required) for p, s in schema.get("properties", {}).items()
        }
        assert found == expected, name


# ---------------------------------------------------------------- output shape, this workspace


def test_answers_have_their_fixed_keys():
    assert OUTPUT_KEYS["get_operating_guide"] <= set(payload(call("get_operating_guide")))
    skills = payload(call("list_skills"))
    assert OUTPUT_KEYS["list_skills"] <= set(skills)
    assert skills["skills"] and all(set(s) == {"skill", "description"} for s in skills["skills"])
    name = skills["skills"][0]["skill"]
    assert OUTPUT_KEYS["get_skill"] <= set(payload(call("get_skill", {"skill": name})))
    studies = payload(call("list_studies"))
    assert isinstance(studies, list) and studies
    assert all(set(s) == LIST_STUDIES_KEYS for s in studies)
    study = studies[0]["study"]
    listing = payload(call("get_study", {"study": study}))
    assert OUTPUT_KEYS["get_study_listing"] <= set(listing)
    assert all({"document", "characters", "status"} <= set(d) for d in listing["documents"])
    doc = listing["documents"][0]["document"]
    assert OUTPUT_KEYS["get_study_document"] <= set(
        payload(call("get_study", {"study": study, "document": doc}))
    )
    assert OUTPUT_KEYS["get_decisions"] <= set(payload(call("get_decisions", {"study": study})))
    out = payload(call("search_research", {"query": "decision"}))
    assert OUTPUT_KEYS["search_research"] <= set(out)
    assert out["results"] and all(set(h) == RESEARCH_HIT_KEYS for h in out["results"])


@needs_index
@pytest.mark.parametrize("library", ["unfccc", "eia"])
def test_literature_hits_carry_what_a_researcher_needs_to_cite_them(library):
    if library not in indexed_libraries():
        pytest.skip(f"no index for {library}")
    out = payload(call("search_literature", {"query": "lobbying", "k": 3, "library": library}))
    assert OUTPUT_KEYS["search_literature"] <= set(out)
    assert out["library"] == library and out["libraries_searched"] == [library]
    assert out["results"], "the query should find passages"
    ranks = []
    for hit in out["results"]:
        assert set(hit) == HIT_KEYS
        assert hit["library"] == library
        assert hit["source_id"] and hit["location"] and hit["text"].strip()
        assert set(hit["scores"]) == {"keyword", "meaning"}
        assert all(v is None or isinstance(v, float) for v in hit["scores"].values())
        ranks.append(hit["rank"])
    assert ranks == list(range(1, len(ranks) + 1))
    # get_evidence on a hit: the same shape in every library
    one = out["results"][0]
    ev = payload(call("get_evidence", {"source_id": one["source_id"], "library": library}))
    assert OUTPUT_KEYS["get_evidence"] <= set(ev) and ev["library"] == library
    assert set(ev["source"]) == set(ws.LEDGER_FIELDS)


@needs_index
def test_a_search_of_every_library_gives_the_same_hit_shape():
    if len(indexed_libraries()) < 2:
        pytest.skip("needs two indexed libraries")
    out = payload(call("search_literature", {"query": "lobbying", "k": 6}))
    assert OUTPUT_KEYS["search_literature"] <= set(out) and out["library"] is None
    assert out["results"] and all(set(h) == HIT_KEYS for h in out["results"])


# ---------------------------------------------------------------- errors, one shape


@pytest.fixture
def error_cases():
    """(tool, arguments) pairs a client could send wrongly. Each must be refused plainly."""
    libs = libraries_held()
    lib = {"library": libs[0]} if libs else {}
    return [
        ("get_study", {"study": "no-such-study"}),
        ("get_decisions", {"study": "no-such-study"}),
        ("search_research", {"query": "decision", "study": "no-such-study"}),
        ("get_skill", {"skill": "no-such-skill"}),
        ("get_operating_guide", {"document": "no-such-document"}),
        ("search_research", {"query": ""}),
        ("search_research", {"query": "   "}),
        ("search_literature", {"query": "x", "library": "no-such-library"}),
        ("search_literature", {"query": "", **lib}),
        ("search_literature", {"query": "   "}),
        ("search_literature", {"query": "x", "source_id": "no-such-source", **lib}),
        ("get_evidence", {"source_id": "no-such-source", **lib}),
        ("get_evidence", {"source_id": "x", "library": "no-such-library"}),
        ("get_evidence", {"source_id": ""}),
    ]


def test_bad_requests_are_refused_in_plain_words_never_with_a_traceback(error_cases):
    for name, args in error_cases:
        with pytest.raises(ws.ToolError) as caught:
            call(name, args)
        message = str(caught.value)
        assert message.startswith(f"Error executing tool {name}: "), (name, args)
        assert "Traceback" not in message and 'File "' not in message, (name, args)
        assert len(message) > 40 and message.rstrip().endswith("."), (name, args, message)


def test_every_refusal_comes_from_the_server_not_from_a_crash(error_cases):
    """The workspace functions raise NotAvailable and nothing else for these requests."""
    root = ws.workspace_root()
    functions = {
        "get_study": lambda a: ws.get_study(root, **a),
        "get_decisions": lambda a: ws.get_decisions(root, **a),
        "search_research": lambda a: ws.search_research(root, **a),
        "get_skill": lambda a: ws.get_skill(root, **a),
        "get_operating_guide": lambda a: ws.operating_guide(root, a["document"]),
        "search_literature": lambda a: ws.search_literature(root, **a),
        "get_evidence": lambda a: ws.get_evidence(root, **a),
    }
    for name, args in error_cases:
        with pytest.raises(ws.NotAvailable):
            functions[name](args)


def test_absurd_limits_are_bounded_not_refused():
    many = payload(call("search_research", {"query": "the", "limit": 10**9}))
    assert 0 < len(many["results"]) <= 50
    assert len(payload(call("search_research", {"query": "the", "limit": -4}))["results"]) == 1
    study = payload(call("list_studies"))[0]["study"]
    doc = payload(call("get_study", {"study": study}))["documents"][0]["document"]
    big = payload(call("get_study", {"study": study, "document": doc, "max_chars": 10**12}))
    assert len(big["text"]) <= ws.MAX_CHARS
    past = payload(call("get_study", {"study": study, "document": doc, "offset": 10**12}))
    assert past["text"] == "" and past["next_offset"] is None
    assert (
        len(payload(call("get_study", {"study": study, "document": doc, "offset": -9}))["text"]) > 0
    )


@needs_index
def test_an_absurd_literature_limit_is_capped_at_25():
    lib = indexed_libraries()[0]
    huge = payload(call("search_literature", {"query": "lobbying", "k": 10**9, "library": lib}))
    assert 0 < len(huge["results"]) <= 25
    assert (
        len(
            payload(call("search_literature", {"query": "lobbying", "k": -3, "library": lib}))[
                "results"
            ]
        )
        == 1
    )


# ---------------------------------------------------------------- reach

SENTINEL = "SENTINEL-participant-record-do-not-serve"


@pytest.fixture
def planted(tmp_path, monkeypatch):
    """A workspace with look-up records and participant data planted outside docs/."""
    (tmp_path / "CLAUDE.md").write_text("# Guide\n")
    (tmp_path / ".claude" / "skills" / "plan").mkdir(parents=True)
    (tmp_path / ".claude" / "skills" / "plan" / "SKILL.md").write_text("---\nname: plan\n---\nx\n")
    docs = tmp_path / "docs" / "demo"
    docs.mkdir(parents=True)
    (docs / "decisions.md").write_text("# Decisions\n\n| Date | Decision | By |\n|---|---|---|\n")
    (docs / "plan.md").write_text("# Plan\n\nA threshold.\n")
    for sub in ("raw", "processed"):
        (tmp_path / "data" / sub).mkdir(parents=True)
        (tmp_path / "data" / sub / "records.json").write_text(f'{{"x": "{SENTINEL}"}}')
        (tmp_path / "data" / sub / "records.md").write_text(SENTINEL)
        (tmp_path / "data" / sub / "records.csv").write_text(f"x\n{SENTINEL}\n")
    (tmp_path / "secret.md").write_text(SENTINEL)
    monkeypatch.setenv("TI_RESEARCH_ROOT", str(tmp_path))
    return tmp_path


TRAVERSAL = [
    "../",
    "..",
    "../..",
    "../../data/raw",
    "data/raw",
    "data/processed",
    "/etc/passwd",
    "docs/demo/../../data/raw/records.md",
    "../secret.md",
    "docs/../data/raw/records.md",
    "..\\..\\data\\raw",
    "%2e%2e/data/raw",
    "demo/../../data",
    "\x00",
]


def _everything_returned(name, args):
    try:
        return call(name, args).content[0].text
    except ws.ToolError as e:
        return str(e)


def test_no_tool_returns_data_raw_or_data_processed_text(planted):
    seen = []
    for bad in TRAVERSAL:
        for name, key in [
            ("get_study", "study"),
            ("get_decisions", "study"),
            ("search_research", "study"),
            ("get_skill", "skill"),
            ("get_operating_guide", "document"),
            ("search_literature", "library"),
            ("get_evidence", "library"),
        ]:
            args = {key: bad}
            if name in ("search_research", "search_literature"):
                args["query"] = "threshold"
            if name == "get_evidence":
                args["source_id"] = "x"
            seen.append(_everything_returned(name, args))
        seen.append(_everything_returned("get_study", {"study": "demo", "document": bad}))
        seen.append(
            _everything_returned(
                "search_literature", {"query": "x", "source_id": bad, "library": "demo"}
            )
        )
        seen.append(_everything_returned("get_evidence", {"source_id": bad, "library": "demo"}))
    for name, args in [
        ("get_study", {"study": "demo"}),
        ("search_research", {"query": "threshold"}),
        ("get_decisions", {"study": "demo", "contains": "participant"}),
        ("search_research", {"query": "participant record"}),
        ("list_studies", {}),
    ]:
        seen.append(_everything_returned(name, args))
    assert seen and not any(SENTINEL in text for text in seen)


def test_a_traversal_in_a_name_is_refused_as_an_unknown_name(planted):
    for bad in TRAVERSAL:
        for name, args in [
            ("get_study", {"study": bad}),
            ("get_decisions", {"study": bad}),
            ("get_skill", {"skill": bad}),
            ("get_operating_guide", {"document": bad}),
            ("get_study", {"study": "demo", "document": bad}),
        ]:
            if bad == "" or (name == "get_study" and "document" in args and bad == "docs/plan.md"):
                continue
            with pytest.raises(ws.ToolError):
                call(name, args)


def test_the_real_workspace_refuses_paths_into_the_data_folder():
    studies = [s["study"] for s in payload(call("list_studies"))]
    for bad in TRAVERSAL + ["data/raw/delegates.csv", "data/processed/one-pass/held_keys.json"]:
        with pytest.raises(ws.ToolError):
            call("get_study", {"study": studies[0], "document": bad})
        with pytest.raises(ws.ToolError):
            call("get_study", {"study": bad})
    served = [
        d["document"]
        for s in studies
        for d in payload(call("get_study", {"study": s}))["documents"]
    ]
    assert served and all(d.startswith("docs/") for d in served)


def test_the_server_code_names_no_data_folder_to_open():
    """The only folders the server code builds paths to: docs/, .claude/, CLAUDE.md, and a
    study's library (through the library tools, under data/literature/)."""
    for path in SERVER_SOURCE.glob("*.py"):
        code = re.sub(r'""".*?"""', "", path.read_text(), flags=re.S)
        code = "\n".join(line.split("#")[0] for line in code.splitlines())
        for forbidden in (
            "data/raw",
            "data/processed",
            '"raw"',
            '"processed"',
            "one-pass",
            "held_keys",
        ):
            assert forbidden not in code, (path.name, forbidden)
        assert not re.search(
            r"""open\([^)]*["'][wax]|write_text|write_bytes|unlink|rmtree|requests|urllib|httpx""",
            code,
        ), path.name
    # Every server file, since workspace.py was split by job (2026-12-23); reading it alone would pass on nothing.
    reads = set()
    for path in SERVER_SOURCE.glob("*.py"):
        reads |= set(re.findall(r'root / "([^"]+)"|root / ([A-Z_]+)', path.read_text()))
    assert reads, (
        "no path built from the workspace root was found: the check is reading the wrong files"
    )
    assert {a or b for a, b in reads} <= {"DOCS", "SKILLS", "docs"}
