"""Raw files are never edited (workspace rule 1). These tests notice when one has been.

The hook .claude/hooks/protect_raw.py stops most edits as they happen; a shell command can
still get round it. Here the files are compared with a checksum taken earlier.

- Files in git under data/raw/: compared with tests/fixtures/raw-checksums.json. A new raw file in
  git has no stored checksum and fails until the fixture is updated on purpose.
- Library raw files (not in git): compared with the checksum in the library's fetch-log.jsonl,
  every file, when the library is on this machine. Some logged downloads carry no checksum
  (failed downloads, files supplied by hand); they are counted in the output, not failed.
- Library raw files the log does not cover: compared with processed/raw-checksums.json in the library,
  written once by ti.tools.library.catalogue.raw_checksums. A raw file with neither fails.
"""

import hashlib
import json
import subprocess
from pathlib import Path

import pytest

from ti.tools.library import paths
from ti.tools.library.catalogue import raw_checksums

ROOT = Path(__file__).resolve().parent.parent
FIXTURE = Path(__file__).parent / "fixtures" / "raw-checksums.json"
SAY = "Raw files are never edited (workspace rule 1). Restore it from the original download."


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def tracked_raw_files() -> list[str]:
    out = subprocess.run(
        ["git", "ls-files", "data/raw"], cwd=ROOT, capture_output=True, text=True, check=False
    )
    return [f for f in out.stdout.splitlines() if f]


def test_tracked_raw_files_are_unchanged():
    stored = json.loads(FIXTURE.read_text())
    tracked = tracked_raw_files()
    if not tracked:
        pytest.skip("not a git checkout")
    unlisted = [f for f in tracked if f not in stored]
    assert not unlisted, (
        f"{len(unlisted)} raw file(s) in git have no stored checksum: {unlisted}. "
        "If a new raw file was added on purpose, add its sha256 to tests/fixtures/raw-checksums.json."
    )
    changed = [f for f in tracked if (ROOT / f).exists() and sha256(ROOT / f) != stored[f]]
    assert not changed, f"The raw file(s) {changed} have changed since they were downloaded. {SAY}"


def logged_checksums(library: Path) -> tuple[dict[Path, str], int]:
    """Latest logged checksum for each file now on disk, and how many log lines have none."""
    held: dict[Path, str] = {}
    without = 0
    for line in (library / paths.FETCH_LOG).read_text().splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        if not rec.get("path") or rec.get("duplicate_of"):
            continue  # a failed download, or a second id for bytes held under the first
        if not rec.get("sha256"):
            without += 1
            continue
        path = paths.on_disk(rec["path"], library)
        if path.exists():
            held[path] = rec["sha256"]
    return held, without


LIBRARIES = (
    sorted(p for p in (ROOT / "data" / "literature").glob("*-literature") if (p / "raw").is_dir())
    if (ROOT / "data" / "literature").is_dir()
    else []
)


@pytest.mark.parametrize(
    "library", LIBRARIES or [None], ids=lambda p: p.name if p else "no-library"
)
def test_library_raw_files_match_the_fetch_log(library, record_property):
    """Every logged file still on disk is read in full and compared with its logged checksum."""
    if library is None or not (library / paths.FETCH_LOG).exists():
        pytest.skip("this library is not on this machine")
    held, without = logged_checksums(library)
    record_property("logged_without_checksum", without)
    print(
        f"{library.name}: {len(held)} files checked, {without} log lines carry no checksum (not checked)"
    )
    changed = sorted(str(p.relative_to(library)) for p, want in held.items() if sha256(p) != want)
    assert not changed, (
        f"{len(changed)} raw file(s) in {library.name} no longer match the checksum logged when they "
        f"were downloaded: {changed}. {SAY}"
    )


@pytest.mark.parametrize(
    "library", LIBRARIES or [None], ids=lambda p: p.name if p else "no-library"
)
def test_library_raw_files_outside_the_log_match_their_baseline(library):
    if library is None:
        pytest.skip("this library is not on this machine")
    changed = raw_checksums.changed(library)
    assert not changed, (
        f"{len(changed)} raw file(s) in {library.name} no longer match their baseline: {changed}. {SAY}"
    )
    loose = [str(p.relative_to(library)) for p in raw_checksums.uncovered(library)]
    assert not loose, (
        f"{len(loose)} raw file(s) in {library.name} have no checksum anywhere, e.g. {loose[:3]}. If they were "
        "added on purpose, run: uv run python -I -m ti.tools.library.catalogue.raw_checksums"
    )


def test_a_baseline_entry_is_never_overwritten(tmp_path):
    raw = tmp_path / "raw" / "pdfs"
    raw.mkdir(parents=True)
    (raw / "a.pdf").write_bytes(b"one")
    (raw / "b.pdf").write_bytes(b"logged")
    (tmp_path / "fetch-log.jsonl").write_text(
        json.dumps({"path": "raw/pdfs/b.pdf", "sha256": sha256(raw / "b.pdf")}) + "\n"
    )
    assert [p.name for p in raw_checksums.uncovered(tmp_path)] == [
        "a.pdf"
    ]  # b is covered by the log
    assert raw_checksums.baseline(tmp_path, "2026-12-23") == 1 and not raw_checksums.uncovered(
        tmp_path
    )
    (raw / "a.pdf").write_bytes(b"two")
    assert raw_checksums.baseline(tmp_path, "2026-12-24") == 0  # no new checksum for a changed file
    assert raw_checksums.changed(tmp_path) == ["raw/pdfs/a.pdf"]
