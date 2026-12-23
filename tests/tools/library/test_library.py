"""Each real library holds together: every file has a home, every stored path exists, and the
search index holds exactly the sources screened in.

These read the libraries themselves (``data/literature/<study>-literature/``), not a fixture. ``data/`` is kept
out of git, so on a fresh copy of the repository the checks that need it are skipped.
"""

import json
from pathlib import Path

import pytest

from ti import layout
from ti.tools.library import paths
from ti.tools.library.catalogue.ledger import Ledger

WORKSPACE = layout.STUDY
LIBRARIES = paths.libraries(WORKSPACE)


@pytest.fixture(params=LIBRARIES)
def ROOT(request) -> Path:
    """One library's folder; every test below runs once per library."""
    return paths.library(request.param, WORKSPACE)


@pytest.fixture
def needs_data(ROOT):
    if not (ROOT / paths.RAW).is_dir():
        pytest.skip("data/ is not in this copy")


def _rows(root):
    return Ledger(root).rows


def test_there_is_a_library_and_nothing_loose_beside_the_tools():
    if not (WORKSPACE / paths.HOME).exists():
        pytest.skip("the libraries are private data and are not here")
    assert LIBRARIES, "no library under data/literature/<study>-literature/"
    loose = [
        n
        for n in (
            "ledger.jsonl",
            "fetch-log.jsonl",
            "raw",
            "processed",
            "records",
            "reports",
            "literature",
        )
        if (WORKSPACE / n).exists()
    ]
    assert loose == [], (
        "library files at the workspace root: they belong in data/literature/<study>-literature/"
    )


def test_the_tools_refuse_to_use_literature_itself_as_a_library():
    with pytest.raises(ValueError):
        Ledger(paths.BASE)


def test_every_stored_path_is_inside_its_own_library(ROOT):
    """Stored paths keep the form of their day: ``<study>/literature/...`` before the move of
    2026-12-22, ``data/literature/<study>-literature/...`` after it."""
    study = ROOT.name.removesuffix(paths.SUFFIX)
    prefixes = (f"{study}/literature/", f"{paths.HOME.as_posix()}/{ROOT.name}/")
    stray = [
        (r["id"], r[k])
        for r in _rows(ROOT)
        for k in ("file", "original", "text")
        if r.get(k) and not r[k].startswith(prefixes)
    ]
    assert stray == []


def _rows(ROOT):
    return Ledger(ROOT).rows


def _raw_files(root):
    return [
        p
        for d in (paths.PDFS, paths.PAGES)
        if (root / d).is_dir()
        for p in (root / d).rglob("*")
        if p.is_file() and not p.name.startswith(".")
    ]


@pytest.mark.usefixtures("needs_data")
def test_every_raw_file_has_a_ledger_row(ROOT):
    homes = {Path(r[k]).name for r in _rows(ROOT) for k in ("file", "original") if r.get(k)}
    raw = {p.name for p in _raw_files(ROOT)}
    assert sorted(raw - homes) == []


@pytest.mark.usefixtures("needs_data")
def test_every_raw_file_sits_in_the_folder_of_its_topic(ROOT):
    """`rag export` sorts them; a file elsewhere means the export has not been run since."""
    from ti.tools.library.catalogue import views

    want = {name: folder for (_, name), folder in views.file_folders(_rows(ROOT)).items()}
    wrong = [str(p) for p in _raw_files(ROOT) if p.name in want and p.parent.name != want[p.name]]
    assert wrong == []


@pytest.mark.usefixtures("needs_data")
def test_no_raw_file_is_held_twice(ROOT):
    names = [(p.relative_to(ROOT / paths.RAW).parts[0], p.name) for p in _raw_files(ROOT)]
    assert sorted({n for n in names if names.count(n) > 1}) == []


@pytest.mark.usefixtures("needs_data")
def test_every_path_in_the_ledger_exists(ROOT):
    missing = [
        (r["id"], k, r[k])
        for r in _rows(ROOT)
        for k in ("file", "original", "text")
        if r.get(k) and not paths.on_disk(WORKSPACE / r[k], ROOT).exists()
    ]
    assert missing == []


@pytest.mark.usefixtures("needs_data")
def test_every_download_still_on_disk_unless_marked_removed(ROOT):
    # A library built only from local files (``add``) has downloaded nothing, so has no log.
    text = (ROOT / paths.FETCH_LOG).read_text() if (ROOT / paths.FETCH_LOG).exists() else ""
    log = [json.loads(l) for l in text.splitlines() if l.strip()]
    missing = [
        e["id"]
        for e in log
        if e.get("path")
        and not e.get("removed")
        and not paths.on_disk(WORKSPACE / e["path"], ROOT).exists()
    ]
    assert missing == []


def test_every_reading_record_belongs_to_a_source_screened_in(ROOT):
    status = {r["id"]: r.get("status") for r in _rows(ROOT)}
    stray = [
        p.stem
        for p in (ROOT / paths.RECORDS).glob("*.json")
        if status.get(p.stem) not in ("in", "read")
    ]
    assert stray == []


def test_index_holds_exactly_the_sources_screened_in_with_text(ROOT):
    import pandas as pd

    if not (ROOT / paths.PASSAGES).exists():
        pytest.skip("no index in this copy")
    indexed = set(pd.read_parquet(ROOT / paths.PASSAGES, columns=["source_id"])["source_id"])
    wanted = {r["id"] for r in _rows(ROOT) if r.get("status") in ("in", "read") and r.get("text")}
    meta = json.loads((ROOT / paths.INDEX_META).read_text())
    assert sorted(indexed - wanted) == [], "screened out or unknown sources in the index"
    # a gap is allowed only when the index names it: text with no passage in it
    assert sorted(wanted - indexed) == meta.get("screened_in_without_passages")


def test_a_library_is_a_study_folder_with_a_ledger_and_code_folder_names_are_refused(tmp_path):
    home = tmp_path / paths.HOME
    (home / "a-literature").mkdir(parents=True)
    (home / "a-literature" / "ledger.jsonl").write_text("")
    (home / "b-literature").mkdir(parents=True)  # no ledger: not yet a library
    (home / "loose").mkdir(parents=True)  # not named as a library
    (home / "loose" / "ledger.jsonl").write_text("")
    assert paths.libraries(tmp_path) == ["a"]
    assert paths.library("a", tmp_path) == home / "a-literature"
    for bad in ("a-literature", ".hidden", "a/b", "../a"):
        with pytest.raises(ValueError):
            paths.library(bad, tmp_path)
