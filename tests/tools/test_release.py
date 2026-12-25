"""A release record points to what a result was built from, refuses a changed tree, and can be rebuilt."""

import json
import subprocess
import sys

import pytest

from ti.tools import manifest, release

MAKE = (
    "from pathlib import Path\n"
    "rows = Path('in.csv').read_text().splitlines()[1:]\n"
    "Path('data/tables').mkdir(parents=True, exist_ok=True)\n"
    "Path('data/tables/sum.csv').write_text(f'total\\n{sum(map(int, rows))}\\n')\n"
    "Path('data/tables/count.csv').write_text(f'n\\n{len(rows)}\\n')\n"
)


def git(root, *args):
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.org", *args],
        cwd=root,
        check=True,
        capture_output=True,
    )


@pytest.fixture
def repo(tmp_path):
    """A tiny study: code in git, the input and the tables outside it, as in the real workspace."""
    root = tmp_path / "ws"
    root.mkdir()
    (root / "make.py").write_text(MAKE)
    (root / ".gitignore").write_text("data/\nin.csv\n")
    git(root, "init", "--quiet")
    git(root, "add", ".")
    git(root, "commit", "--quiet", "-m", "code")
    (root / "in.csv").write_text("v\n1\n2\n3\n")
    subprocess.run([sys.executable, "make.py"], cwd=root, check=True)
    manifest.write(
        manifest.build(root, [root / "in.csv"], root / "data/tables", root / "data/numbers.md"),
        root / "data/tables",
    )
    return root


def record_of(root):
    commit = release.clean_commit(root)
    inputs = {
        "data": release.item([release.file(root, root / "in.csv")]),
        "tables": release.item([release.file(root, root / "data/tables/manifest.json")]),
    }
    plan = {
        "commit": commit,
        "commands": [[sys.executable, "make.py"]],
        "manifest": "data/tables/manifest.json",
        "inputs": ["in.csv"],
    }
    return release.build("tiny", "v1", commit, inputs, plan)


def test_clean_commit_names_head(repo):
    assert len(release.clean_commit(repo)) == 40


def test_an_uncommitted_change_is_refused(repo):
    (repo / "make.py").write_text(MAKE + "# edited\n")
    with pytest.raises(release.Refused, match="1 uncommitted change"):
        release.clean_commit(repo)


def test_an_untracked_file_is_refused(repo):
    (repo / "new.py").write_text("x = 1\n")
    with pytest.raises(release.Refused, match="uncommitted"):
        release.clean_commit(repo)


def test_a_folder_without_git_is_refused(tmp_path):
    with pytest.raises(release.Refused, match="no git history"):
        release.clean_commit(tmp_path)


def test_file_pointer_and_missing_file(repo):
    p = release.file(repo, repo / "in.csv", role="input")
    assert p["path"] == "in.csv" and len(p["sha256"]) == 64 and p["role"] == "input"
    gone = release.file(repo, repo / "gone.csv")
    assert gone["recorded"] is False and "sha256" not in gone


def test_folder_pointer_changes_with_content_and_with_names(tmp_path):
    d = tmp_path / "records"
    d.mkdir()
    (d / "a.json").write_text("{}")
    one = release.folder(tmp_path, d)
    assert one["files"] == 1 and one["path"] == "records"
    (d / "a.json").rename(d / "b.json")
    renamed = release.folder(tmp_path, d)
    (d / "b.json").write_text('{"x": 1}')
    edited = release.folder(tmp_path, d)
    assert len({one["sha256"], renamed["sha256"], edited["sha256"]}) == 3
    assert release.folder(tmp_path, tmp_path / "none")["recorded"] is False


def test_item_says_yes_partly_or_no():
    here, gone = {"path": "a", "sha256": "0" * 64}, release.not_recorded("never kept")
    assert release.item([here])["recorded"] == "yes"
    assert release.item([here, gone])["recorded"] == "partly"
    assert release.item([gone])["recorded"] == "no"
    assert release.item([])["recorded"] == "no"


@pytest.mark.parametrize(
    "text, version",
    [
        ("# Report\n\n**Status:** Draft v27 — 22 December 2026\n", "27"),
        ("# Codebook\n\nVersion: 0.26\n", "0.26"),
        ("# Proposal\nsee v3 of the plan\n**Version:** 8 (draft)\n", "8"),
        ("# Notes\n\nnothing stated\n", None),
    ],
)
def test_stated_version(tmp_path, text, version):
    p = tmp_path / "doc.md"
    p.write_text(text)
    assert release.stated_version(p) == version


def test_stated_version_of_a_missing_file_is_none(tmp_path):
    assert release.stated_version(tmp_path / "gone.md") is None


def test_write_read_show(repo, tmp_path):
    rec = record_of(repo)
    rec["inputs"]["expert"] = release.item([release.not_recorded("no review round yet")])
    p = release.write(rec, tmp_path / "releases")
    assert p.name == "v1.json" and release.read(tmp_path / "releases", "v1") == rec
    text = release.show(rec)
    assert "1. data  [recorded: yes]" in text and "NOT RECORDED  no review round yet" in text
    assert "Not fully recorded: expert" in text and "Not yet rebuilt" in text


def test_the_record_points_and_does_not_copy(repo):
    text = json.dumps(record_of(repo))
    assert "total" not in text and "v\\n1" not in text  # no table or input content, only checksums


def test_reading_a_version_that_was_never_written_says_what_is_on_file(repo, tmp_path):
    release.write(record_of(repo), tmp_path)
    with pytest.raises(release.Refused, match="no release record for v9; on file: v1"):
        release.read(tmp_path, "v9")
    with pytest.raises(release.Refused, match="not a version name"):
        release.read(tmp_path, "../v1")


def test_verify_reports_a_changed_and_a_missing_file(repo):
    rec = record_of(repo)
    assert release.verify(repo, rec) == []
    (repo / "in.csv").write_text("v\n1\n2\n4\n")
    assert release.verify(repo, rec) == ["in.csv: changed since the record was written"]
    (repo / "in.csv").unlink()
    assert release.verify(repo, rec) == ["in.csv: missing (the record points to it)"]


def test_rebuild_on_a_clean_clone_matches(repo, tmp_path):
    result = release.rebuild(repo, record_of(repo), tmp_path / "work")
    assert result["compared"] == 2 and result["identical"] == 2
    assert result["differing"] == [] and result["missing"] == []
    assert not (repo / "clone").exists()


def test_rebuild_of_one_table(repo, tmp_path):
    (tmp_path / "work").mkdir()
    result = release.rebuild(repo, record_of(repo), tmp_path / "work", only=("sum.csv",))
    assert result["compared"] == 1 and result["identical"] == 1
    with pytest.raises(release.Refused, match="not a table of this release: other.csv"):
        release.rebuild(repo, record_of(repo), tmp_path / "work2", only=("other.csv",))


def test_rebuild_uses_the_recorded_commit_not_the_code_on_disk(repo, tmp_path):
    """Code changed and committed after the release: the rebuild still runs the released code."""
    rec = record_of(repo)
    (repo / "make.py").write_text(MAKE.replace("sum(map(int, rows))", "0"))
    git(repo, "commit", "--quiet", "-am", "later change")
    (tmp_path / "work").mkdir()
    assert release.rebuild(repo, rec, tmp_path / "work")["identical"] == 2


def test_rebuild_reports_a_table_that_differs(repo, tmp_path):
    """The table on file was not made by the recorded code: the rebuild says which one."""
    (repo / "data/tables/sum.csv").write_text("total\n7\n")
    manifest.write(
        manifest.build(repo, [repo / "in.csv"], repo / "data/tables", repo / "data/numbers.md"),
        repo / "data/tables",
    )
    (tmp_path / "work").mkdir()
    result = release.rebuild(repo, record_of(repo), tmp_path / "work")
    assert result["identical"] == 1 and result["differing"] == ["data/tables/sum.csv"]


def test_rebuild_is_refused_when_an_input_changed_since_the_record(repo, tmp_path):
    rec = record_of(repo)
    (repo / "in.csv").write_text("v\n9\n")
    with pytest.raises(release.Refused, match="no longer matches"):
        release.rebuild(repo, rec, tmp_path / "work")


def test_rebuild_says_when_the_command_fails(repo, tmp_path):
    rec = record_of(repo)
    rec["rebuild"]["inputs"] = []  # the record forgot an input: the clone has no in.csv
    (tmp_path / "work").mkdir()
    with pytest.raises(release.Refused, match="failed in the clean clone"):
        release.rebuild(repo, rec, tmp_path / "work")
