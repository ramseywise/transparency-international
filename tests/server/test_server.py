"""The MCP server serves documents and sources, read-only, and never the data folder."""

import asyncio
import json
import re

import pytest

from ti import layout
from ti.server import server
from ti.server import workspace as ws
from ti.tools.library import paths

REPO = layout.STUDY

DECISIONS = """# Decisions

| Date | Decision | Decided by |
|---|---|---|
| 2026-01-05 | The plan is approved. | Lead researcher |
| 2026-01-09 | Threshold for "high" set at 0.9 | with a note. | Lead researcher |

## Document status

| Document | Status | Version or date | Recorded in |
|---|---|---|---|
| `docs/plan.md` | approved | v1 | 2026-01-05 row |

## Open

- The codebook: not yet approved.

## Notes

- Not an open item.
"""


@pytest.fixture(autouse=True)
def made_up_studies(monkeypatch):
    """The made-up studies these tests build in parts are on the written list, as a real one must be."""
    from ti import layout

    monkeypatch.setattr(
        layout,
        "STUDY_PARTS",
        {
            **layout.STUDY_PARTS,
            "other": ("other-partone", "other-parttwo"),
            "s": ("s-delegates", "s-proceedings"),
        },
    )


@pytest.fixture
def root(tmp_path):
    (tmp_path / "CLAUDE.md").write_text("# Guide\nThe rules.\n")
    (tmp_path / ".claude" / "docs").mkdir(parents=True)
    (tmp_path / ".claude" / "docs" / "evidence-standards.md").write_text("# Evidence\n")
    docs = tmp_path / "docs" / "demo"
    docs.mkdir(parents=True)
    (docs / "decisions.md").write_text(DECISIONS)
    (docs / "plan.md").write_text(
        "# Plan\n\nThe sample is drawn by stratum.\n\nThe threshold is decided first.\n"
    )
    (docs / "tables").mkdir()
    (docs / "tables" / "table.csv").write_text("a,b\n1,2\n")
    (docs / "tables" / "delegates_all.csv").write_text("name\nA Person\n")
    (tmp_path / "data" / "raw").mkdir(parents=True)
    (tmp_path / "data" / "raw" / "list.csv").write_text("name\nA Person\n")
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "code.py").write_text("x = 1\n")
    lit = paths.library("demo", tmp_path)
    (lit / "processed" / "records").mkdir(parents=True)
    rows = [
        {
            "id": "read-2020",
            "title": "A read source",
            "year": 2020,
            "status": "in",
            "file": "pdfs/read-2020.pdf",
            "doi_or_url": "https://example.org/a",
        },
        {
            "id": "cand-2021",
            "title": "A candidate",
            "year": 2021,
            "status": "candidate",
            "doi_or_url": "https://example.org/b",
        },
    ]
    (lit / "ledger.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    (lit / "processed" / "records" / "read-2020.json").write_text(
        json.dumps({"id": "read-2020", "findings": [{"claim": "c", "quote": "q", "page": 3}]})
    )
    (tmp_path / "evals").mkdir()
    return tmp_path


def test_a_study_is_a_docs_folder_with_a_decision_log(root):
    (root / "docs" / "nolog").mkdir()  # no decision log: not a study
    (root / "docs" / "other-partone").mkdir()
    (root / "docs" / "other-partone" / "decisions.md").write_text(DECISIONS)
    (root / "docs" / "other-parttwo").mkdir()  # a second part of the same study, no log of its own
    (root / "docs" / ".hidden").mkdir()
    (root / "docs" / ".hidden" / "decisions.md").write_text(DECISIONS)
    (root / "plain").mkdir()
    (root / "plain" / "decisions.md").write_text(DECISIONS)  # not under docs/
    assert [s["study"] for s in ws.list_studies(root)] == ["demo", "other"]
    assert ws.list_studies(root)[1]["parts"] == ["other-partone", "other-parttwo"]


def test_the_workspace_root_is_found_from_the_installed_code(monkeypatch):
    monkeypatch.delenv("TI_RESEARCH_ROOT", raising=False)
    assert ws.workspace_root() == REPO
    assert (ws.workspace_root() / "CLAUDE.md").is_file()


def test_guide_is_served_and_names_the_other_documents(root):
    out = ws.operating_guide(root)
    assert out["text"].startswith("# Guide")
    assert out["other_documents"] == [".claude/docs/evidence-standards.md"]
    assert ws.operating_guide(root, ".claude/docs/evidence-standards.md")["text"] == "# Evidence\n"
    with pytest.raises(ws.NotAvailable):
        ws.operating_guide(root, "pyproject.toml")


def test_only_folders_with_a_decision_log_are_studies(root):
    assert [s["study"] for s in ws.list_studies(root)] == ["demo"]


def test_study_listing_leaves_out_data_code_and_files_named_for_delegates(root):
    listed = [d["document"] for d in ws.get_study(root, "demo")["documents"]]
    assert listed == ["docs/demo/decisions.md", "docs/demo/plan.md", "docs/demo/tables/table.csv"]


@pytest.mark.parametrize(
    "document",
    [
        "data/raw/list.csv",
        "src/code.py",
        "docs/demo/tables/delegates_all.csv",
        "CLAUDE.md",
        "../CLAUDE.md",
        "docs/demo/../../data/raw/list.csv",
        "docs/demo/missing.md",
    ],
)
def test_documents_outside_the_served_set_are_refused(root, document):
    with pytest.raises(ws.NotAvailable):
        ws.get_study(root, "demo", document)


RAW_LIST = (
    "data/" + "raw/list.csv"
)  # the made-up list the `root` fixture writes; never the real folder
SPELLINGS = [
    "docs/demo/people.csv",  # a link in the study folder to the file under data/
    "docs/demo/tables/people.csv",  # the same, in a served sub-folder
    "docs/demo/linked/list.csv",  # through a linked folder
    "{root}/" + RAW_LIST,  # an absolute path
    "{root}/src/code.py",
    RAW_LIST + "/.",  # a trailing "/."
    "docs/demo/tables/delegates_all.csv/.",
    "docs/demo/tables/DELEGATES_ALL.CSV",  # changed case, name and extension
    RAW_LIST.upper(),
    "docs/demo/tables//delegates_all.csv",  # a doubled slash
    RAW_LIST.replace("/", "//"),
    "docs/demo/./tables/../../../" + RAW_LIST,
    "docs/demo/plan.md\x00",  # a NUL byte after a served name
    RAW_LIST + "\x00.md",
    "docs/demo/outside.md",  # a link to a served-looking file outside the workspace
    "{outside}",  # that file by its absolute path
    "../{outside_name}",  # and by a walk up out of the workspace
]


@pytest.mark.parametrize("spelling", SPELLINGS)
def test_a_file_outside_the_served_list_stays_refused_however_its_path_is_spelt(root, spelling):
    """The rule: get_study returns text only for a path the served list names. The guard resolves the
    path before it compares, so a link, an absolute path, a changed case or a stray character must
    not turn a refused file into a served one. Every file here is made up, under the test's folder."""
    target = root / RAW_LIST
    (root / "docs" / "demo" / "people.csv").symlink_to(target)
    (root / "docs" / "demo" / "tables" / "people.csv").symlink_to(target)
    (root / "docs" / "demo" / "linked").symlink_to(target.parent, target_is_directory=True)
    outside = root.parent / f"{root.name}-outside.md"  # beside the workspace, not in it
    outside.write_text("# Not served\n\nA Person\n")
    (root / "docs" / "demo" / "outside.md").symlink_to(outside)
    listed = [d["document"] for d in ws.get_study(root, "demo")["documents"]]
    assert not any(word in " ".join(listed) for word in ("people", "linked", "outside"))
    try:
        out = ws.get_study(
            root, "demo", spelling.format(root=root, outside=outside, outside_name=outside.name)
        )
    except ws.NotAvailable:
        return
    # a file system that ignores case can open a served file under another spelling of its own
    # name; then the text is that served file's and never a refused one's
    assert out["document"].lower() in {d.lower() for d in listed}, f"{spelling!r} was served"
    assert "A Person" not in out["text"]


def test_unknown_study_is_refused_with_the_known_names(root):
    with pytest.raises(ws.NotAvailable, match="demo"):
        ws.get_study(root, "literature")


def test_long_documents_come_in_pieces(root):
    first = ws.get_study(root, "demo", "docs/demo/plan.md", max_chars=10)
    assert first["text"] == "# Plan\n\nTh" and first["next_offset"] == 10
    rest = ws.get_study(root, "demo", "docs/demo/plan.md", offset=10)
    assert rest["next_offset"] is None
    assert first["text"] + rest["text"] == (root / "docs/demo/plan.md").read_text()


def test_decisions_are_parsed_with_open_items_kept_apart(root):
    out = ws.get_decisions(root, "demo")
    assert [d["date"] for d in out["decisions"]] == ["2026-01-05", "2026-01-09"]
    assert out["decisions"][1]["decision"].endswith("0.9 | with a note.")
    assert out["decisions"][1]["decided_by"] == "Lead researcher"
    assert out["open"] == ["The codebook: not yet approved."]
    only = ws.get_decisions(root, "demo", contains="codebook")
    assert only["decisions"] == [] and len(only["open"]) == 1


def test_the_full_log_is_searched_only_when_a_term_is_given_and_kept_apart(root):
    (root / "docs" / "demo" / "decisions-full-log.md").write_text(
        "# Decisions\n\n| Date | Decision | Decided by |\n|---|---|---|\n"
        "| 2026-01-02 | Older ruling on the widget threshold. | Lead researcher |\n\n"
        "## Open\n\n- The widget year limit is not agreed.\n"
    )
    plain = ws.get_decisions(root, "demo")
    assert "decisions" not in plain["full_log"] and plain["searched"] == ["docs/demo/decisions.md"]
    found = ws.get_decisions(root, "demo", contains="widget")
    assert [d["date"] for d in found["full_log"]["decisions"]] == ["2026-01-02"]
    assert found["full_log"]["open_when_written"] == ["The widget year limit is not agreed."]
    assert "widget" not in json.dumps(found["decisions"]) + json.dumps(found["open"])
    assert found["searched"] == ["docs/demo/decisions.md", "docs/demo/decisions-full-log.md"]


def test_search_finds_paragraphs_with_every_word_and_says_what_it_searched(root):
    out = ws.search_research(root, "threshold decided")
    assert [(r["document"], r["line"]) for r in out["results"]] == [("docs/demo/plan.md", 5)]
    # A table row is matched on its own, not the whole decision log as one paragraph.
    row = ws.search_research(root, "threshold researcher")["results"]
    assert [(r["document"], r["line"]) for r in row] == [("docs/demo/decisions.md", 6)]
    assert row[0]["text"].startswith("| 2026-01-09")
    empty = ws.search_research(root, "zebra")
    assert empty["results"] == [] and "docs/demo/plan.md" in empty["searched"]
    assert "does not show" in empty["note"]


def test_a_source_without_a_record_is_reported_as_not_read(root):
    read = ws.get_evidence(root, "read-2020")
    assert read["reading_record"]["findings"][0]["page"] == 3 and read["held"]
    candidate = ws.get_evidence(root, "cand-2021")
    assert candidate["reading_record"] is None and "not been read" in candidate["note"]
    with pytest.raises(ws.NotAvailable):
        ws.get_evidence(root, "nobody-1999")


def _write_index(root, ids, vectors=None, passages=None, built="2026-01-10"):
    import numpy as np
    import pandas as pd

    folder = paths.library("demo", root) / "processed" / "index"
    chunks = folder.parent / "chunks"
    folder.mkdir(parents=True, exist_ok=True)
    chunks.mkdir(parents=True, exist_ok=True)
    pd.DataFrame({"source_id": ids, "text": ["t"] * len(ids)}).to_parquet(
        chunks / "passages.parquet"
    )
    np.save(folder / "vectors.npy", np.zeros((len(ids) if vectors is None else vectors, 4)))
    (folder / "meta.json").write_text(
        json.dumps(
            {
                "built": built,
                "sources": len(set(ids)),
                "passages": len(ids) if passages is None else passages,
            }
        )
    )


def _found(query, root, k, source):
    return [
        {
            "source_id": "read-2020",
            "loc": "p.3",
            "section": None,
            "text": "q",
            "keyword": 1.0,
            "meaning": 0.5,
        }
    ]


def test_literature_search_adds_titles_and_says_how_fresh_the_index_is(root, monkeypatch):
    from ti.tools.library.search import index

    _write_index(root, ["read-2020", "read-2020"])
    monkeypatch.setattr(index, "search", _found)
    out = ws.search_literature(root, "anything")
    hit = out["results"][0]
    assert hit["title"] == "A read source" and hit["has_reading_record"]
    assert out["index"] == {"built": "2026-01-10", "sources": 1, "passages": 2}
    assert out["records_not_indexed"] == [] and "not in the index" not in out["note"]
    assert ws.get_evidence(root, "read-2020")["in_search_index"] is True


def test_a_read_source_missing_from_the_index_is_named(root, monkeypatch):
    from ti.tools.library.search import index

    _write_index(root, ["other-2019"])
    monkeypatch.setattr(index, "search", _found)
    out = ws.search_literature(root, "anything")
    assert out["records_not_indexed"] == ["read-2020"]
    assert "not in the index" in out["note"]
    with pytest.raises(ws.NotAvailable, match="reading record but its text is not in"):
        ws.search_literature(root, "anything", source_id="read-2020")
    with pytest.raises(ws.NotAvailable, match="not held or not indexed"):
        ws.search_literature(root, "anything", source_id="cand-2021")
    with pytest.raises(ws.NotAvailable, match="No source with id"):
        ws.search_literature(root, "anything", source_id="nobody-1999")
    assert ws.get_evidence(root, "read-2020")["in_search_index"] is False


@pytest.mark.parametrize("setup", ["missing", "vectors", "meta", "unreadable", "raises"])
def test_a_missing_or_half_built_index_gives_a_plain_message(root, monkeypatch, setup):
    from ti.tools.library.search import index

    if setup == "vectors":
        _write_index(root, ["read-2020", "read-2020"], vectors=1)
    elif setup == "meta":
        _write_index(root, ["read-2020"], passages=5)
    elif setup == "unreadable":
        _write_index(root, ["read-2020"])
        (paths.library("demo", root) / "processed" / "chunks" / "passages.parquet").write_text(
            "half written"
        )
    elif setup == "raises":
        _write_index(root, ["read-2020"])

        def broken(query, root, k, source):
            raise ValueError("shapes (3,4) and (5,) not aligned")

        monkeypatch.setattr(index, "search", broken)
    with pytest.raises(ws.NotAvailable, match="missing, incomplete or being rebuilt") as e:
        ws.search_literature(root, "anything")
    assert "other tools still work" in str(e.value)
    # The other tools are not affected.
    assert ws.get_evidence(root, "read-2020")["reading_record"] is not None


def test_each_document_carries_its_status_from_the_decision_log(root):
    listed = {d["document"]: d["status"] for d in ws.get_study(root, "demo")["documents"]}
    assert listed == {
        "docs/demo/decisions.md": "record",
        "docs/demo/plan.md": "approved",
        "docs/demo/tables/table.csv": "not recorded",
    }
    plan = ws.get_study(root, "demo", "docs/demo/plan.md")["status"]
    assert plan == {"status": "approved", "version": "v1", "recorded": "2026-01-05 row"}
    table = ws.get_study(root, "demo", "docs/demo/tables/table.csv")["status"]
    assert table["status"] == "not recorded" and "draft" in table["meaning"]
    hit = ws.search_research(root, "threshold decided")["results"][0]
    assert hit["document"] == "docs/demo/plan.md" and hit["status"] == "approved"


def test_a_status_table_is_not_read_as_decisions_or_open_items(root):
    out = ws.get_decisions(root, "demo")
    assert len(out["decisions"]) == 2
    assert out["open"] == ["The codebook: not yet approved."]
    assert set(out["document_status"]) == {"docs/demo/plan.md"}


def test_an_unknown_status_word_is_not_taken_as_a_status(root):
    log = root / "docs" / "demo" / "decisions.md"
    log.write_text(log.read_text().replace("| approved |", "| nearly approved |"))
    assert ws.get_study(root, "demo", "docs/demo/plan.md")["status"]["status"] == "not recorded"


def test_nothing_in_the_module_writes(root):
    before = sorted((p, p.stat().st_mtime_ns) for p in root.rglob("*"))
    ws.operating_guide(root)
    ws.get_study(root, "demo")
    ws.get_study(root, "demo", "docs/demo/plan.md")
    ws.get_decisions(root, "demo")
    ws.search_research(root, "sample")
    ws.get_evidence(root, "read-2020")
    assert sorted((p, p.stat().st_mtime_ns) for p in root.rglob("*")) == before


# ---- the server as a client sees it


def test_every_tool_is_marked_read_only_and_described():
    tools = asyncio.run(server.mcp.list_tools())
    assert {t.name for t in tools} == {
        "get_operating_guide",
        "list_studies",
        "get_study",
        "get_decisions",
        "search_research",
        "search_literature",
        "get_evidence",
        "list_skills",
        "get_skill",
    }
    for t in tools:
        assert t.annotations.read_only_hint is True, t.name
        assert t.annotations.destructive_hint is False, t.name
        assert t.description and len(t.description) > 40, t.name


def test_a_refusal_reaches_the_client_as_a_readable_message(root, monkeypatch):
    monkeypatch.setenv("TI_RESEARCH_ROOT", str(root))
    with pytest.raises(ws.ToolError, match="not a served document"):
        asyncio.run(
            server.mcp.call_tool("get_study", {"study": "demo", "document": "data/raw/list.csv"})
        )
    ok = asyncio.run(server.mcp.call_tool("list_studies", {}))
    assert ok.is_error is False and "demo" in str(ok.content)


# ---- against this workspace


def test_this_workspace_serves_its_guide_and_no_data_file():
    assert ws.operating_guide(REPO)["text"].startswith("# ")
    for study in ws.list_studies(REPO):
        for doc in ws.get_study(REPO, study["study"])["documents"]:
            first = doc["document"].split("/")[0]
            assert first == ws.DOCS, doc
            assert not doc["document"].endswith(".parquet"), doc


def test_a_table_of_people_is_not_served_whatever_its_file_is_called(tmp_path):
    docs = tmp_path / "docs" / "s"
    docs.mkdir(parents=True)
    (docs / "decisions.md").write_text("# Decisions\n")
    (docs / "1_review_list.csv").write_text(
        "delegation,Name,functional title\nX,A Person,Adviser\n"
    )
    (docs / "counts.csv").write_text("organisation,delegates\nX,3\n")
    names = [d["document"] for d in ws.get_study(tmp_path, "s")["documents"]]
    assert "docs/s/counts.csv" in names
    assert "docs/s/1_review_list.csv" not in names


def test_a_document_only_the_older_log_lists_takes_its_status_from_there(tmp_path):
    docs = tmp_path / "docs" / "s"
    docs.mkdir(parents=True)
    head = (
        "\n## Document status\n\n| Document | Status | Version | Recorded in |\n|---|---|---|---|\n"
    )
    (docs / "decisions.md").write_text(
        "# Decisions\n" + head + "| `docs/a.md` | draft | v2 | here |\n"
    )
    (docs / "decisions-full-log.md").write_text(
        "# Decisions\n"
        + head
        + "| `docs/a.md` | approved | v1 | then |\n| `docs/old.md` | superseded | v1 | then |\n"
    )
    got = ws.document_status(tmp_path, "s")
    assert got["docs/a.md"]["status"] == "draft" and "log" not in got["docs/a.md"]
    assert got["docs/old.md"] == {
        "status": "superseded",
        "version": "v1",
        "recorded": "then",
        "log": "docs/s/decisions-full-log.md",
    }


def _topic_study(tmp_path):
    """A study in two parts: each part's documents in docs/<study>-<part>/, the log with the first."""
    docs = tmp_path / "docs"
    (docs / "s-delegates").mkdir(parents=True)
    (docs / "s-proceedings").mkdir()
    (docs / "archived").mkdir()
    head = (
        "\n## Document status\n\n| Document | Status | Version | Recorded in |\n|---|---|---|---|\n"
    )
    (docs / "s-delegates" / "decisions.md").write_text(
        "# Decisions\n\n| Date | Decision | By |\n|---|---|---|\n| 2026-12-01 | Tier rule kept | lead |\n"
        + head
        + "| `docs/codebook.md` | approved | v1 | here |\n"
        + "| `docs/proceedings/brief.md` | sent | v1 | here |\n"
        + "\n## Open\n\n- Threshold for part two\n"
    )
    (docs / "s-delegates" / "codebook.md").write_text("Rules.\n")
    (docs / "s-proceedings" / "brief.md").write_text("Brief.\n")
    (docs / "s-delegates" / "brief.md").write_text("The other brief.\n")
    (docs / "archived" / "decisions.md").write_text("# Decisions\n\n| 2020-01-01 | Old | x |\n")
    return tmp_path


def test_a_study_in_parts_keeps_its_log_in_one_part(tmp_path):
    root = _topic_study(tmp_path)
    assert [s["study"] for s in ws.list_studies(root)] == ["s"]
    got = ws.get_decisions(root, "s")
    assert got["searched"] == ["docs/s-delegates/decisions.md"]
    assert got["decisions"] == [
        {
            "date": "2026-12-01",
            "decision": "Tier rule kept",
            "decided_by": "lead",
            "log": "docs/s-delegates/decisions.md",
        }
    ]
    assert got["open"] == ["Threshold for part two"]


def test_a_log_row_written_before_the_move_finds_the_document_beside_the_log(tmp_path):
    root = _topic_study(tmp_path)
    listed = {d["document"]: d["status"] for d in ws.get_study(root, "s")["documents"]}
    assert listed["docs/s-delegates/codebook.md"] == "approved"
    assert listed["docs/s-proceedings/brief.md"] == "sent"
    assert listed["docs/s-delegates/brief.md"] == "not recorded"
    assert listed["docs/s-delegates/decisions.md"] == "record"
    assert ws.get_study(root, "s", "docs/s-delegates/codebook.md")["status"]["status"] == "approved"


def test_an_archived_folder_with_a_log_does_not_make_a_study(tmp_path):
    docs = tmp_path / "docs" / "archived"
    docs.mkdir(parents=True)
    (docs / "decisions.md").write_text("# Decisions\n")
    assert ws.list_studies(tmp_path) == []


def test_a_registered_folder_belongs_to_its_study_whatever_its_name(tmp_path, monkeypatch):
    from ti import layout

    monkeypatch.setattr(
        layout, "STUDY_PARTS", {"eu-lobbying": ("eu-lobbying", "eu-lobbying-register")}
    )
    for part in ("eu-lobbying", "eu-lobbying-register", "other-part"):
        (tmp_path / "docs" / part).mkdir(parents=True)
        (tmp_path / "docs" / part / "decisions.md").write_text("# Decisions\n")
    got = {s["study"]: s["parts"] for s in ws.list_studies(tmp_path)}
    assert got == {
        "eu-lobbying": ["eu-lobbying", "eu-lobbying-register"],
        "other-part": ["other-part"],  # not on the list: a study of its own, not a part of "other"
    }


def test_an_unlisted_folder_is_never_joined_to_another_study_by_its_name(tmp_path):
    for part in ("unfccc-delegates", "unfccc-sidework"):
        (tmp_path / "docs" / part).mkdir(parents=True)
        (tmp_path / "docs" / part / "decisions.md").write_text("# Decisions\n")
    got = {s["study"]: s["parts"] for s in ws.list_studies(tmp_path)}
    assert got == {"unfccc": ["unfccc-delegates"], "unfccc-sidework": ["unfccc-sidework"]}


def test_every_folder_under_docs_is_in_the_register():
    from ti import layout

    listed = {p for parts in layout.STUDY_PARTS.values() for p in parts}
    on_disk = {
        p.name for p in (REPO / "docs").iterdir() if p.is_dir() and (p / "decisions.md").is_file()
    }
    assert on_disk <= listed, f"add {sorted(on_disk - listed)} to layout.STUDY_PARTS"


def test_this_workspace_serves_both_studies():
    assert {"eia", "unfccc"} <= {s["study"] for s in ws.list_studies(REPO)}


def test_every_proposal_and_report_in_this_workspace_has_a_recorded_status():
    for study in ws.list_studies(REPO):
        for doc in ws.get_study(REPO, study["study"])["documents"]:
            name = doc["document"]
            if re.fullmatch(r"docs/[^/]+/research-proposal\.md", name):
                assert doc["status"] != "not recorded", (study["study"], doc["document"])


def test_every_guide_document_named_by_the_server_exists():
    for name in ws.GUIDE_FILES:
        assert (REPO / name).is_file(), name


WORKFLOWS = REPO / ".claude" / "docs" / "research-workflows.md"


def test_the_server_points_the_client_to_the_workflow_guide():
    assert ".claude/docs/research-workflows.md" in ws.GUIDE_FILES
    assert "research-workflows.md" in server.INSTRUCTIONS
    assert "research-workflows.md" in ws.operating_guide(REPO)["note"]


def test_the_workflow_guide_covers_every_skill_and_names_only_real_ones():
    import re

    text = WORKFLOWS.read_text()
    skills = {p.name for p in (REPO / ".claude" / "skills").iterdir() if (p / "SKILL.md").is_file()}
    agents = {p.stem for p in (REPO / ".claude" / "agents").glob("*.md")}
    named_skills = set(re.findall(r"`/([a-z][a-z-]+)`", text))
    assert skills <= named_skills, sorted(skills - named_skills)
    assert named_skills <= skills, sorted(named_skills - skills)
    for name in set(re.findall(r"`([a-z]+(?:-[a-z]+)+)`", text)):
        if name.endswith(("-reviewer", "-checker", "-reader", "-finder", "-classifier", "-triage")):
            assert name in agents, name


# ---- skills, and serving at a web address


def test_skills_are_listed_and_served_with_the_limit_stated(root):
    folder = root / ".claude" / "skills" / "plan-study"
    folder.mkdir(parents=True)
    (folder / "SKILL.md").write_text(
        "---\nname: plan-study\ndescription: Turn a brief into a plan.\n---\n\n# Plan\n"
    )
    listed = ws.list_skills(root)
    assert listed["skills"] == [{"skill": "plan-study", "description": "Turn a brief into a plan."}]
    got = ws.get_skill(root, "/plan-study")
    assert got["text"].endswith("# Plan\n") and "runs no" in got["note"]


def test_an_unknown_skill_is_refused_with_the_known_names(root):
    (root / ".claude" / "skills" / "codebook").mkdir(parents=True)
    (root / ".claude" / "skills" / "codebook" / "SKILL.md").write_text("# Codebook\n")
    with pytest.raises(ws.NotAvailable, match="codebook"):
        ws.get_skill(root, "../../CLAUDE")


def test_this_workspace_lists_every_skill_folder():
    names = {s["skill"] for s in ws.list_skills(REPO)["skills"]}
    assert names == {p.parent.name for p in (REPO / ".claude/skills").glob("*/SKILL.md")}
    assert all(s["description"] for s in ws.list_skills(REPO)["skills"])


def test_the_server_runs_on_this_computer_unless_told_to_serve_the_web():
    assert server.transport_settings({}) == ("stdio", {})
    transport, settings = server.transport_settings(
        {"TI_RESEARCH_TRANSPORT": "http", "TI_RESEARCH_HOST": "0.0.0.0", "TI_RESEARCH_PORT": "8080"}
    )
    assert transport == "streamable-http"
    assert settings["host"] == "0.0.0.0" and settings["port"] == 8080
    with pytest.raises(ValueError, match="stdio"):
        server.transport_settings({"TI_RESEARCH_TRANSPORT": "ftp"})
