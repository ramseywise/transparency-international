"""A release record: one file that points to everything behind a published result (rule 11).

The manifest (ti.tools.manifest) shows that the tables are the same bytes as when they were written. It does
not say how they were made. A release record does: for one version of one report it names the inputs behind
it, each by a checksum or an id, so that an outside party who challenges a number can be shown what it was
built from, and the tables can be built again from the record.

The record links; it does not copy. Each input is a list of pointers (a path with its sha256, a commit, a
version stated in a document), and where something is not recorded anywhere today the record says so, with the
reason, in place of a pointer. "Not recorded" is an answer, not a gap to be filled with a guess (rule 3).

Shared tool: it knows no study. The study names its inputs (for the delegates study:
ti.studies.unfccc_delegates.report.release) and this module supplies the parts every study needs:

  clean_commit   the commit of a tree with nothing uncommitted; anything else is refused
  file, folder   a pointer to a file, or to a folder as one checksum over its files
  write, read    the record, one JSON file per report version
  show           the record in plain words
  verify         hash every pointer again and say what differs
  rebuild        a fresh clone at the recorded commit, the recorded inputs copied in and checked, the tables
                 built again and compared with the recorded checksums
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
from collections.abc import Callable, Iterable
from datetime import UTC, datetime
from pathlib import Path

from ti.tools import manifest

SCHEMA = 1
VERSION = re.compile(r"[Vv]ersion\W{0,6}(\d+(?:\.\d+)?)|\b[Vv](\d+(?:\.\d+)?)\b")


class Refused(RuntimeError):
    """The record was not written, or the rebuild not started. The message says why."""


def clean_commit(root: Path) -> str:
    """The full hash of HEAD. Refused when there is no git history or anything is uncommitted: a record
    written from a changed tree would name a commit that is not the code that ran."""
    head = manifest._git(root, "rev-parse", "HEAD")
    status = manifest._git(root, "status", "--porcelain")
    if head is None or status is None:
        raise Refused("this folder has no git history, so no commit can be named: nothing written")
    if status:
        n = len(status.splitlines())
        raise Refused(
            f"{n} uncommitted change(s) in the working tree: commit them first, then write the "
            "release record. Nothing written."
        )
    return head


def name(root: Path, path: Path) -> str:
    return path.relative_to(root).as_posix() if path.is_relative_to(root) else path.as_posix()


def file(root: Path, path: Path, **more) -> dict:
    """A pointer to one file. A file that is not there is a pointer that says so."""
    if not path.is_file():
        return {
            "path": name(root, path),
            "recorded": False,
            "reason": "the file is not here",
            **more,
        }
    return {
        "path": name(root, path),
        "sha256": manifest.sha256(path),
        "bytes": path.stat().st_size,
        **more,
    }


def folder_digest(files: Iterable[tuple[str, str]]) -> str:
    """One checksum for a set of files: over each name and checksum, in name order."""
    h = hashlib.sha256()
    for n, digest in sorted(files):
        h.update(f"{n}\0{digest}\n".encode())
    return h.hexdigest()


def folder(root: Path, path: Path, pattern: str = "*.json", **more) -> dict:
    """A pointer to a folder as one checksum over the files matching `pattern` (names and contents)."""
    if not path.is_dir():
        return {
            "path": name(root, path),
            "recorded": False,
            "reason": "the folder is not here",
            **more,
        }
    files = sorted(p for p in path.glob(pattern) if p.is_file())
    return {
        "path": name(root, path),
        "pattern": pattern,
        "files": len(files),
        "sha256": folder_digest((p.name, manifest.sha256(p)) for p in files),
        **more,
    }


def not_recorded(reason: str, **more) -> dict:
    return {"recorded": False, "reason": reason, **more}


def stated_version(path: Path, lines: int = 8) -> str | None:
    """The version a document states in its first lines ("Version: 0.26", "Draft v27"); None if it states
    none. The status or version line wins, else the first version named."""
    try:
        head = path.read_text(encoding="utf-8").splitlines()[:lines]
    except OSError:
        return None

    def first(text):
        m = VERSION.search(text)
        return (m.group(1) or m.group(2)) if m else None

    for line in head:
        if line.lstrip("*_# ").lower().startswith(("status", "version", "draft")) and first(line):
            return first(line)
    return first("\n".join(head))


def item(pointers: list[dict], note: str = "") -> dict:
    """One input of the record. `recorded` is "yes" when every pointer points at something, "no" when none
    does, "partly" otherwise."""
    here = [p.get("recorded", True) is not False for p in pointers]
    state = "yes" if here and all(here) else "partly" if any(here) else "no"
    out: dict = {"recorded": state, "where": pointers}
    if note:
        out["note"] = note
    return out


def build(study: str, version: str, commit: str, inputs: dict[str, dict], rebuild: dict) -> dict:
    return {
        "schema_version": SCHEMA,
        "study": study,
        "report_version": version,
        "written_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "written_at_commit": commit,
        "inputs": inputs,
        "rebuild": rebuild,
        "rebuilds": [],
    }


def path_of(folder_: Path, version: str) -> Path:
    if not re.fullmatch(r"[A-Za-z0-9._-]+", version):
        raise Refused(
            f"{version!r} is not a version name (letters, digits, dot, dash): nothing written"
        )
    return folder_ / f"{version}.json"


def write(record: dict, folder_: Path) -> Path:
    p = path_of(folder_, record["report_version"])
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return p


def read(folder_: Path, version: str) -> dict:
    p = path_of(folder_, version)
    if not p.is_file():
        have = sorted(f.stem for f in folder_.glob("*.json")) if folder_.is_dir() else []
        raise Refused(
            f"there is no release record for {version}"
            + (f"; on file: {', '.join(have)}" if have else "; none has been written yet")
        )
    return json.loads(p.read_text(encoding="utf-8"))


def _pointer_line(p: dict) -> str:
    if p.get("recorded") is False:
        where = f"{p['path']}: " if p.get("path") else ""
        return f"NOT RECORDED  {where}{p['reason']}"
    head = p.get("path") or p.get("id") or ""
    bits = [f"sha256 {p['sha256'][:12]}"] if p.get("sha256") else []
    bits += [
        f"{k.replace('_', ' ')} {v}"
        for k, v in p.items()
        if k not in ("path", "id", "sha256", "bytes", "pattern", "recorded") and v not in (None, "")
    ]
    return f"{head}  ({'; '.join(bits)})" if bits else head


def show(record: dict) -> str:
    """The record in plain words: each input, where it is recorded, and what is not recorded."""
    lines = [
        f"Release record: {record['study']} report {record['report_version']}",
        f"written {record['written_at']} at commit {record['written_at_commit'][:12]}",
        "",
    ]
    for n, (key, it) in enumerate(record["inputs"].items(), start=1):
        lines.append(f"{n}. {key.replace('_', ' ')}  [recorded: {it['recorded']}]")
        lines += [f"     {_pointer_line(p)}" for p in it["where"]]
        if it.get("note"):
            lines.append(f"     note: {it['note']}")
    gaps = [k.replace("_", " ") for k, it in record["inputs"].items() if it["recorded"] != "yes"]
    lines += ["", "Not fully recorded: " + (", ".join(gaps) if gaps else "nothing")]
    for r in record.get("rebuilds", []):
        lines.append(
            f"Rebuilt {r['date']} at commit {r['commit'][:12]}: {r['identical']} of {r['compared']} "
            f"table file(s) identical"
            + (f"; differing: {', '.join(r['differing'])}" if r.get("differing") else "")
        )
    if not record.get("rebuilds"):
        lines.append("Not yet rebuilt from this record.")
    return "\n".join(lines)


def pointers(record: dict) -> list[dict]:
    return [p for it in record["inputs"].values() for p in it["where"]]


def verify(root: Path, record: dict) -> list[str]:
    """Hash every file and folder the record points to again; plain-language differences, empty if none."""
    out = []
    for p in pointers(record):
        if not p.get("sha256") or not p.get("path"):
            continue
        now = (
            folder(root, root / p["path"], p["pattern"])
            if "pattern" in p
            else file(root, root / p["path"])
        )
        if now.get("recorded") is False:
            out.append(f"{p['path']}: missing (the record points to it)")
        elif now["sha256"] != p["sha256"]:
            out.append(f"{p['path']}: changed since the record was written")
    return out


def _run(args: list[str], cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True)


def rebuild(
    root: Path,
    record: dict,
    workdir: Path,
    only: tuple[str, ...] = (),
    run: Callable[[list[str], Path], subprocess.CompletedProcess] = _run,
) -> dict:
    """Build the tables again from the record, away from the working folder, and compare.

    A fresh clone is checked out at the commit the tables were built at. Each input the record lists for the
    rebuild is copied in only if its bytes still match the record. The recorded commands are run in the clone, in order.
    The files it writes are then compared, by checksum, with the manifest the record points to. Nothing in
    the working folder is touched. `only` limits the comparison to the named table files.
    """
    plan = record["rebuild"]
    if diffs := verify(root, record):
        raise Refused("the record no longer matches the files here:\n  " + "\n  ".join(diffs))
    expected = json.loads((root / plan["manifest"]).read_text(encoding="utf-8"))["outputs"]
    if only:
        unknown = [t for t in only if not any(Path(k).name == t for k in expected)]
        if unknown:
            raise Refused(f"not a table of this release: {', '.join(unknown)}")
        expected = {k: v for k, v in expected.items() if Path(k).name in only}
    workdir.mkdir(parents=True, exist_ok=True)
    clone = workdir / "clone"
    for args in (
        ["git", "clone", "--quiet", "--no-hardlinks", str(root), str(clone)],
        ["git", "-C", str(clone), "checkout", "--quiet", "--detach", plan["commit"]],
    ):
        done = run(args, workdir)
        if done.returncode:
            raise Refused(f"could not make the clean clone: {(done.stderr or '').strip()[-400:]}")
    by_path = {p["path"]: p for p in pointers(record) if p.get("path")}
    for rel in plan["inputs"]:
        src, dst = root / rel, clone / rel
        want = by_path.get(rel, {}).get("sha256")
        if want is None:
            raise Refused(
                f"{rel}: the rebuild needs this file and the record has no checksum for it"
            )
        if dst.is_file() and manifest.sha256(dst) == want:
            continue  # already in the clone from git, the same bytes
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        if manifest.sha256(dst) != want:
            raise Refused(f"{rel}: the copy does not match the record")
    commands = plan.get("commands") or [plan["command"]]
    for command in commands:
        done = run(command, clone)
        if done.returncode:
            raise Refused(
                f"the recorded command `{' '.join(command)}` failed in the clean clone (an input the "
                "record does not list?):\n" + (done.stderr or done.stdout or "").strip()[-1200:]
            )
    identical, differing, missing = [], [], []
    for rel, was in sorted(expected.items()):
        f = clone / rel
        if not f.is_file():
            missing.append(rel)
        elif manifest.sha256(f) == was["sha256"]:
            identical.append(rel)
        else:
            differing.append(rel)
    return {
        "date": datetime.now(UTC).date().isoformat(),
        "commit": plan["commit"],
        "commands": [" ".join(c) for c in commands],
        "compared": len(expected),
        "identical": len(identical),
        "differing": differing,
        "missing": missing,
    }
