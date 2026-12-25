"""The report's release record: nine inputs, each pointed to or marked not recorded, and four refusals."""

import json
import subprocess

import pytest

from ti.studies.unfccc_delegates.report import release as R
from ti.tools import manifest, release

LOG = """# Decisions

## Document status

| Document | Status | Version or date | Recorded in |
|---|---|---|---|
| `docs/unfccc-delegates/research-proposal.md` | approved | v8, 2026-11-29 | here |
| `docs/unfccc-delegates/cop31-insights-report.md` (+ .pdf) | draft | v26, 2026-12-09 | here |
"""


def git(root, *args):
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.org", *args],
        cwd=root,
        check=True,
        capture_output=True,
    )


def write_manifest(root):
    inputs = [root / "data/raw/cop-delegates/list.xlsx", root / "data/processed/delegates.csv"]
    m = manifest.build(
        root,
        inputs,
        root / "data/tables",
        root / "data/numbers.md",
        root / "docs/unfccc-delegates/codebook.md",
    )
    manifest.write(m, root / "data/tables")


@pytest.fixture
def ws(tmp_path):
    """A workspace shaped like the real one: documents and code in git, data outside it."""
    root = tmp_path / "ws"
    docs = root / "docs/unfccc-delegates"
    docs.mkdir(parents=True)
    (docs / "decisions.md").write_text(LOG)
    (docs / "cop31-insights-report.md").write_text("# Report\n\n**Status:** Draft v27 — today\n")
    (docs / "cop31-insights-report.pdf").write_bytes(b"%PDF")
    (docs / "research-proposal.md").write_text("# Proposal\n\nVersion: 8\n")
    (docs / "codebook.md").write_text(
        '# Codebook\n\nVersion: 0.26\n\n```json\n{\n  "version": "0.23",\n  "x": 1}\n```\n'
    )
    (root / ".claude/agents").mkdir(parents=True)
    (root / ".claude/agents/org-lookup.md").write_text("look it up\n")
    (root / "uv.lock").write_text("version = 1\n")
    (root / ".gitignore").write_text("data/\n")
    git(root, "init", "--quiet")
    git(root, "add", ".")
    git(root, "commit", "--quiet", "-m", "all")
    for rel, text in {
        "data/raw/cop-delegates/list.xlsx": "raw",
        "data/processed/delegates.csv": "org\nA\n",
        "data/processed/delegates_working.csv": "org\nA\n",
        "data/processed/reference/bocc_expansion_companies_2026.csv": "company\nB\n",
        "data/tables/kind.csv": "kind,n\nbusiness,1\n",
        "data/numbers.md": "n = 1\n",
    }.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text)
    records = root / "data/processed/one-pass/records"
    records.mkdir(parents=True)
    for key, model in (("a", "claude-sonnet-5-5"), ("b", "claude-fable-5-2")):
        (records / f"{key}.json").write_text(
            json.dumps(
                {
                    "key": key,
                    "organisation": f"Organisation {key}",
                    "model": model,
                    "client": "Claude Code",
                    "codebook_version": "0.22",
                    "date": "2026-12-03",
                }
            )
        )
    write_manifest(root)
    return root


def test_the_record_holds_all_nine_and_marks_what_is_not_recorded(ws):
    rec = R.make(ws, "v27")
    assert tuple(rec["inputs"]) == R.NINE and len(R.NINE) == 9
    state = {k: v["recorded"] for k, v in rec["inputs"].items()}
    assert state["source_snapshot"] == state["participant_dataset"] == "yes"
    assert state["classification_run"] == "partly"  # the records are there, a run log is not
    assert state["model_and_prompt"] == "partly"  # no record names its prompt version
    assert state["human_validation_sample"] == "no"  # issue 6
    for it in rec["inputs"].values():
        for p in it["where"]:
            assert p.get("sha256") or p.get("commit") or p.get("models") or p["recorded"] is False
            assert p.get("recorded", True) or p["reason"]


def test_the_record_points_to_records_without_copying_a_name(ws):
    text = json.dumps(R.make(ws, "v27"))
    assert "Organisation a" not in text
    assert "data/processed/one-pass/records" in text and "claude-sonnet-5-5 via Claude Code" in text


def test_codebook_and_code_are_named_by_version_and_commit(ws):
    rec = R.make(ws, "v27")
    (cb,) = rec["inputs"]["codebook_version"]["where"]
    assert (cb["states_version"], cb["labels_block_version"]) == ("0.26", "0.23")
    assert cb["versions_in_records"] == "0.22 (2)"
    built, written, _lock = rec["inputs"]["analysis_code"]["where"]
    assert built["tree_clean"] is True and written["commit"] == release.clean_commit(ws)
    assert rec["rebuild"]["commit"] == built["commit"]
    assert rec["rebuild"]["inputs"] == [
        "data/processed/delegates.csv",
        "data/processed/delegates_working.csv",
        "data/processed/reference/bocc_expansion_companies_2026.csv",
        "data/raw/cop-delegates/list.xlsx",
    ]


def test_approval_is_read_from_the_log_for_the_version_the_file_states(ws):
    rec = R.make(ws, "v27")
    (prop,) = rec["inputs"]["approved_proposal"]["where"]
    assert prop["log_status"] == "approved" and prop["log_names_this_version"] is True
    assert "note" not in rec["inputs"]["approved_proposal"]
    report = rec["inputs"]["report_version"]["where"][0]
    assert report["log_status"] == "draft" and report["log_names_this_version"] is False


def test_an_approval_of_an_earlier_version_does_not_carry_over(ws):
    p = ws / "docs/unfccc-delegates/research-proposal.md"
    p.write_text("# Proposal\n\nVersion: 9\n")
    git(ws, "commit", "--quiet", "-am", "v9")
    write_manifest(ws)
    assert "not record this version as approved" in R.make(ws, "v27")["inputs"][
        "approved_proposal"
    ].get("note", "")


def test_a_changed_tree_is_refused_and_nothing_is_written(ws, capsys):
    (ws / "uv.lock").write_text("version = 2\n")
    with pytest.raises(release.Refused, match="uncommitted"):
        R.make(ws, "v27")
    assert R.main(["write", "v27"], ws) == 1
    assert "uncommitted" in capsys.readouterr().out
    assert not (ws / "data/releases").exists()


def test_another_version_than_the_report_states_is_refused(ws):
    with pytest.raises(release.Refused, match="states version 27, not 28"):
        R.make(ws, "v28")


def test_tables_that_no_longer_match_their_manifest_are_refused(ws):
    (ws / "data/tables/kind.csv").write_text("kind,n\nbusiness,2\n")
    with pytest.raises(release.Refused, match="no longer match their manifest"):
        R.make(ws, "v27")


def test_tables_built_from_a_changed_tree_are_refused(ws):
    p = ws / "data/tables/manifest.json"
    m = json.loads(p.read_text())
    m["code_commit"]["dirty"] = True
    p.write_text(json.dumps(m))
    with pytest.raises(release.Refused, match="built from a tree with uncommitted changes"):
        R.make(ws, "v27")


def test_write_show_verify_from_the_command_line(ws, capsys):
    assert R.main(["write", "v27"], ws) == 0
    assert (ws / "data/releases/unfccc-delegates/v27.json").is_file()
    assert R.main(["show", "v27"], ws) == 0
    out = capsys.readouterr().out
    assert "9. report version" in out and "NOT RECORDED" in out
    assert R.main(["verify", "v27"], ws) == 0
    (ws / "data/processed/one-pass/records/a.json").write_text("{}")
    assert R.main(["verify", "v27"], ws) == 1
    assert "one-pass/records: changed" in capsys.readouterr().out
    assert R.main(["show", "v3"], ws) == 1


def test_rebuild_writes_its_result_into_the_record(ws, monkeypatch, capsys):
    assert R.main(["write", "v27"], ws) == 0
    seen = {}

    def fake(root, record, workdir, only):
        seen["only"] = only
        return {
            "date": "2026-12-25",
            "commit": record["rebuild"]["commit"],
            "commands": ["x"],
            "compared": 1,
            "identical": 1,
            "differing": [],
            "missing": [],
        }

    monkeypatch.setattr(release, "rebuild", fake)
    assert R.main(["rebuild", "v27", "--table", "kind.csv"], ws) == 0
    assert seen["only"] == ("kind.csv",)
    (done,) = release.read(ws / "data/releases/unfccc-delegates", "v27")["rebuilds"]
    assert done["identical"] == 1
    assert "1 of 1 table file(s) identical" in capsys.readouterr().out


def test_audit_needs_no_clean_tree_and_writes_nothing(ws):
    (ws / "uv.lock").write_text("version = 2\n")
    text = R.audit(ws)
    assert "audit, not a release" in text and "7. human validation sample  [recorded: no]" in text
    assert not (ws / "data/releases").exists()
