"""The manifest records every table and number file, and verify says in words what changed."""
import pandas as pd
import pytest

from ti.tools import manifest


@pytest.fixture
def ws(tmp_path):
    t = tmp_path / "data/tables"
    t.mkdir(parents=True)
    (t / "a.csv").write_text("x,y\n1,2\n3,4\n5,6\n")
    pd.DataFrame({"v": range(7)}).to_parquet(t / "b.parquet")
    (tmp_path / "data/numbers.md").write_text("n = 1\n")
    (tmp_path / "in.csv").write_text("q\n1\n")
    return tmp_path


def build(ws):
    return manifest.build(ws, [ws / "in.csv"], ws / "data/tables", ws / "data/numbers.md", ws / "no-codebook.md")


def check(ws):
    return manifest.verify(ws, ws / "data/tables", ws / "data/numbers.md")


def test_build_then_verify_is_clean(ws):
    manifest.write(build(ws), ws / "data/tables")
    assert check(ws) == []


def test_row_counts_and_fields(ws):
    m = build(ws)
    assert m["outputs"]["data/tables/a.csv"]["rows"] == 3
    assert m["outputs"]["data/tables/b.parquet"]["rows"] == 7
    assert "rows" not in m["outputs"]["data/numbers.md"]
    assert m["schema_version"] == 1 and m["codebook_version"] is None
    assert list(m["inputs"]) == ["in.csv"]


def test_manifest_file_is_not_an_output(ws):
    manifest.write(build(ws), ws / "data/tables")
    assert "data/tables/manifest.json" not in build(ws)["outputs"]


def test_changed_byte_is_reported(ws):
    manifest.write(build(ws), ws / "data/tables")
    (ws / "data/tables/a.csv").write_text("x,y\n1,2\n3,4\n5,7\n")
    (d,) = check(ws)
    assert "a.csv" in d and "changed" in d


def test_deleted_file_is_reported(ws):
    manifest.write(build(ws), ws / "data/tables")
    (ws / "data/numbers.md").unlink()
    (d,) = check(ws)
    assert "numbers.md" in d and "missing" in d


def test_added_file_is_reported(ws):
    manifest.write(build(ws), ws / "data/tables")
    (ws / "data/tables/c.csv").write_text("z\n1\n")
    (d,) = check(ws)
    assert "c.csv" in d and "new file" in d


def test_no_manifest_is_reported(ws):
    assert "no manifest" in check(ws)[0]


def test_outputs_identical_across_two_builds(ws):
    assert build(ws)["outputs"] == build(ws)["outputs"]
    assert list(build(ws)["outputs"]) == sorted(build(ws)["outputs"])


def test_codebook_version_read_from_labels_block(ws):
    cb = ws / "codebook.md"
    cb.write_text('prose\n```json\n{\n  "version": "0.23",\n  "x": 1}\n```\n')
    assert manifest.codebook_version(cb) == "0.23"
