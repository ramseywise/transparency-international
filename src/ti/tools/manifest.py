"""An integrity manifest for the report's tables and the files they were built from (rule 6).

    uv run ti run manifest     write data/tables/manifest.json: what the code was, what it read, what it wrote
    uv run ti run verify       hash the tables and the recorded inputs again; exit 1 and say what differs

The manifest holds a checksum, a size and (for csv and parquet) a row count for every file in data/tables/
and for data/numbers.md. It is written by code after a report run; a later `verify` shows in plain words
whether any table, or any input file it recorded, has changed since. Shared tool: it knows no study, the
caller names the input files; a named input that is not there stops the write.

What it is not: a full record of how a result was made. It shows that these files are the same bytes as when
it was written. It records the commit and whether there were uncommitted changes, not what those changes
were, and nothing about models, prompts or the look-ups behind a table (those are in each look-up record and
in data/processed/lookup_runs.jsonl).
"""

import csv
import hashlib
import json
import re
import subprocess
from datetime import UTC, datetime
from pathlib import Path

from ti import layout

SCHEMA = 1
NAME = "manifest.json"
TABLES = layout.REPORT_TABLES
NUMBERS = layout.REPORT_NUMBERS
CODEBOOK = layout.DELEGATES_DOCS / "codebook.md"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def rows(path: Path) -> int | None:
    """Data rows of a csv (header excluded) or parquet file; None for other files."""
    suffix = path.suffix.lower()
    if suffix == ".csv":
        with open(path, newline="", encoding="utf-8", errors="replace") as f:
            n = sum(1 for _ in csv.reader(f))
        return max(n - 1, 0)
    if suffix == ".parquet":
        import pyarrow.parquet as pq

        return pq.ParquetFile(path).metadata.num_rows
    return None


def _entry(path: Path, with_rows: bool = True) -> dict:
    e = {"sha256": sha256(path), "bytes": path.stat().st_size}
    if with_rows and (n := rows(path)) is not None:
        e["rows"] = n
    return e


def _git(root: Path, *args: str) -> str | None:
    try:
        r = subprocess.run(
            ["git", "-C", str(root), *args], capture_output=True, text=True, timeout=20
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def code_state(root: Path) -> dict:
    """Short hash of HEAD and whether the working tree has uncommitted changes; nulls without git."""
    head = _git(root, "rev-parse", "--short", "HEAD")
    status = _git(root, "status", "--porcelain")
    return {"hash": head, "dirty": None if status is None else bool(status)}


def codebook_version(path: Path = CODEBOOK) -> str | None:
    """The version in the codebook's labels block (the one the classification code reads); None if absent."""
    try:
        m = re.search(r'^\s*"version"\s*:\s*"([^"]+)"', path.read_text(encoding="utf-8"), re.M)
    except OSError:
        return None
    return m.group(1) if m else None


def output_files(tables: Path = TABLES, numbers: Path = NUMBERS) -> list[Path]:
    files = (
        [p for p in tables.glob("*") if p.is_file() and p.name != NAME] if tables.is_dir() else []
    )
    if numbers.is_file():
        files.append(numbers)
    return sorted(files, key=lambda p: (p.parent.name, p.name))


def outputs(root: Path, tables: Path = TABLES, numbers: Path = NUMBERS) -> dict:
    return {
        p.relative_to(root).as_posix(): _entry(p) for p in sorted(output_files(tables, numbers))
    }


def build(
    root: Path = layout.STUDY,
    inputs: tuple[Path, ...] | list[Path] = (),
    tables: Path = TABLES,
    numbers: Path = NUMBERS,
    codebook: Path = CODEBOOK,
) -> dict:
    inputs = sorted(Path(x) for x in inputs)
    if gone := [p for p in inputs if not p.is_file()]:
        raise FileNotFoundError(
            "declared input not found, manifest not written: "
            + ", ".join(_name(root, p) for p in gone)
        )
    ins = {_name(root, p): _entry(p, with_rows=False) for p in inputs}
    return {
        "schema_version": SCHEMA,
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "code_commit": code_state(root),
        "codebook_version": codebook_version(codebook),
        "inputs": ins,
        "outputs": outputs(root, tables, numbers),
    }


def _name(root: Path, p: Path) -> str:
    return p.relative_to(root).as_posix() if p.is_relative_to(root) else p.as_posix()


def path_of(tables: Path = TABLES) -> Path:
    return tables / NAME


def write(manifest: dict, tables: Path = TABLES) -> Path:
    p = path_of(tables)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return p


def verify(root: Path = layout.STUDY, tables: Path = TABLES, numbers: Path = NUMBERS) -> list[str]:
    """Plain-language differences between the stored manifest and the files now; empty means identical."""
    p = path_of(tables)
    if not p.is_file():
        return [
            f"there is no manifest at {p.relative_to(root).as_posix() if p.is_relative_to(root) else p}"
        ]
    whole = json.loads(p.read_text(encoding="utf-8"))
    stored = whole.get("outputs", {})
    now = outputs(root, tables, numbers)
    out = []
    # The inputs: each file the manifest recorded must still be there with the same bytes. A new file in
    # an input folder is not seen here; the next `manifest` records it.
    for name, was in sorted(whole.get("inputs", {}).items()):
        f = root / name
        if not f.is_file():
            out.append(f"input {name}: missing (the manifest lists it, the file is gone)")
        elif (b := f.stat().st_size) != was["bytes"] or sha256(f) != was["sha256"]:
            out.append(
                f"input {name}: changed since the tables were built (bytes {was['bytes']} -> {b})"
            )
    for name in sorted(stored.keys() | now.keys()):
        if name not in now:
            out.append(f"{name}: missing (the manifest lists it, the file is gone)")
        elif name not in stored:
            out.append(f"{name}: new file, not in the manifest")
        elif stored[name]["sha256"] != now[name]["sha256"]:
            a, b = stored[name], now[name]
            note = (
                f"rows {a.get('rows')} -> {b.get('rows')}, " if "rows" in a or "rows" in b else ""
            )
            out.append(f"{name}: changed ({note}bytes {a['bytes']} -> {b['bytes']})")
    return out


def _expand(root: Path, names: list[str]) -> list[Path]:
    out = []
    for n in names:
        p = root / n
        out += (
            sorted(f for f in p.rglob("*") if f.is_file()) if p.is_dir() else [p]
        )  # a missing name stays: build refuses it
    return out


def main(argv: list[str], root: Path = layout.STUDY) -> int:
    import argparse

    ap = argparse.ArgumentParser(prog="ti.tools.manifest")
    ap.add_argument("command", choices=("write", "verify"))
    ap.add_argument(
        "--input",
        action="append",
        default=[],
        help="a file or folder the report reads, from the workspace root",
    )
    a = ap.parse_args(argv)
    if a.command == "write":
        try:
            m = build(root, _expand(root, a.input))
        except FileNotFoundError as e:
            print(e)
            return 1
        p = write(m)
        print(
            f"manifest written: {p.relative_to(root).as_posix()} ({len(m['outputs'])} files, "
            f"{len(m['inputs'])} inputs, commit {m['code_commit']['hash']}"
            f"{' dirty' if m['code_commit']['dirty'] else ''}, codebook {m['codebook_version']})"
        )
        return 0
    if diffs := verify(root):
        print(f"{len(diffs)} difference(s) from the manifest:")
        print("\n".join(f"  {d}" for d in diffs))
        return 1
    m = json.loads(path_of().read_text(encoding="utf-8"))
    print(
        f"{len(m['outputs'])} files and {len(m.get('inputs', {}))} inputs, identical to the manifest written {m['generated_at']} "
        f"at commit {m['code_commit']['hash']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(__import__("sys").argv[1:]))
