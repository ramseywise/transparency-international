#!/usr/bin/env python3
"""Block edits to raw data and downloaded sources.

Runs before Edit, Write, NotebookEdit and Bash. A file is protected when it already
exists and sits under a raw folder: data/raw/, or a study's literature library raw/
(data/literature/<study>-literature/raw/pdfs/ and pages/; the older <study>/literature/raw/ too).
New files and anything outside those folders are allowed.

For Bash the check is best effort: a command is blocked only when it names a raw path
and looks like a write to it (redirect into it, rm, mv, cp or install into it, sed -i,
tee, truncate, dd of=, chmod that gives write permission, git rm / mv / clean / restore /
checkout, find with -delete or a removing -exec, and code handed to an interpreter
(python -c, sh -c, a here-document) that names a raw path and writes or deletes). Reads
pass. A command that cannot be parsed and names a raw path is blocked: it cannot be shown
to be a read. A shell command can still get round this; tests/test_raw_unchanged.py catches
a changed file afterwards.
"""
import json
import os
import re
import shlex
import sys

BLOCKED = (
    "Blocked: {path} is a raw file and must not be changed. "
    "Write what is made from it to the processed folder beside it instead "
    "(data/processed/, a library's processed/)."
)
RAW_PATH = re.compile(r"(?:^|[/=])(?:data/raw|data/literature/[^/]+/raw|[^/]+-literature/raw|literature/raw)(?:/|$)")
REDIRECTS = ("&>>", ">>", ">|", "&>", ">")  # longest first
SEPARATORS = set(";&|()")
REMOVERS = {"rm", "rmdir", "unlink", "truncate", "shred", "tee", "mv"}
COPIERS = {"cp", "install", "rsync", "ln"}
GIT_WRITERS = {"rm", "mv", "clean", "restore", "checkout", "stash"}
SHELLS = {"sh", "bash", "zsh", "dash"}
INTERPRETERS = {"python", "node", "ruby", "perl", "php"}
ANYWHERE = re.compile(r"(?:data/raw|data/literature/[^/\s]+/raw|[^/\s]+-literature/raw|literature/raw)(?:/|\b)")
# what code that changes a file looks like; open(..., "r") and read_csv are not here
CODE_WRITES = re.compile(
    r"unlink|\bremove\(|rmtree|\brename\(|\breplace\(|\.write|write_text|write_bytes|truncate|"
    r"\bto_(?:csv|parquet|excel|json|pickle)\b|open\([^)]*,\s*['\"][wax+]|['\"][rwa]b?\+|shutil\.|"
    r"os\.system|subprocess|\bchmod\b|writeFile|appendFile|rmSync|File\.(?:write|delete)"
)
UNREADABLE = "a raw path, in a command that could not be read,"


def is_raw(token: str) -> bool:
    return bool(RAW_PATH.search(token.strip("'\"")))


def segments(command: str) -> list[list[str]]:
    lexer = shlex.shlex(command.replace("\n", " ; "), posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    out, current = [], []
    for token in lexer:
        if token and set(token) <= SEPARATORS:
            out.append(current)
            current = []
        else:
            current.append(token)
    out.append(current)
    return [s for s in out if s]


def gives_write(mode: str) -> bool:
    if mode.isdigit():
        return any(int(d) & 2 for d in mode)
    for clause in mode.split(","):
        m = re.fullmatch(r"[ugoa]*[+=]([rwxXstugo]*)", clause)
        if m and "w" in m.group(1):
            return True
    return False


def writes_raw(words: list[str]) -> str | None:
    """The raw path this one command writes to, or None."""
    for i, tok in enumerate(words):  # redirects: > path, >>path
        for r in REDIRECTS:
            if tok == r or (tok.startswith(r) and tok[len(r):] and not tok.startswith(">&")):
                target = words[i + 1] if tok == r and i + 1 < len(words) else tok[len(r):]
                if is_raw(target):
                    return target
                break
    i = 0
    while i < len(words) and re.match(r"[A-Za-z_][A-Za-z0-9_]*=", words[i]):
        i += 1
    if i < len(words) and os.path.basename(words[i]) in {"sudo", "command", "env", "nohup", "time"}:
        i += 1
    if i >= len(words):
        return None
    cmd, args = os.path.basename(words[i]), words[i + 1:]
    if cmd == "uv" and args[:1] == ["run"]:  # uv run [options] python -c ...
        rest = [a for a in args[1:] if not a.startswith("-")]
        if rest:
            at = args.index(rest[0])
            cmd, args = os.path.basename(rest[0]), args[at + 1:]
    cmd = re.sub(r"^(python|pypy)[\d.]*$", "python", cmd)
    # code given to a shell is checked as a command of its own; code given to another
    # interpreter is blocked when it names a raw path and looks like a write
    for flag, code in zip(args, args[1:], strict=False):
        if cmd in SHELLS and re.fullmatch(r"-[a-z]*c", flag):
            return check_bash(code)
        if cmd in INTERPRETERS and flag in ("-c", "-e"):
            found = ANYWHERE.search(code)
            if found and CODE_WRITES.search(code):
                return found.group(0)
    raw = [a for a in args if is_raw(a)]
    if not raw:
        return None
    if cmd == "git":
        sub = next((a for a in args if not a.startswith("-")), "")
        return raw[0] if sub in GIT_WRITERS else None
    if cmd == "find":
        removes = "-delete" in args or any(
            a in ("-exec", "-execdir", "-ok") and os.path.basename(b) in REMOVERS | {"sed", "perl"}
            for a, b in zip(args, args[1:], strict=False)
        )
        return raw[0] if removes else None
    plain = [a for a in args if not a.startswith("-")]
    if cmd in REMOVERS:
        return raw[0]
    if cmd in COPIERS:
        target_flag = any(a == "-t" or a.startswith("--target-directory") for a in args)
        if target_flag or (plain and is_raw(plain[-1])):
            return raw[0]
    if cmd in {"sed", "perl", "gsed"} and any(re.fullmatch(r"-[A-Za-z]*i[A-Za-z]*|-i.*|--in-place.*", a) for a in args):
        return raw[0]
    if cmd == "dd" and any(a.startswith("of=") and is_raw(a) for a in args):
        return raw[0]
    if cmd in {"chmod", "chflags"}:
        modes = [a for a in args if not is_raw(a)]
        if cmd == "chflags" and any("nouchg" in a or "noschg" in a for a in modes):
            return raw[0]
        if cmd == "chmod" and any(gives_write(a) for a in modes):
            return raw[0]
    return None


def check_bash(command: str) -> str | None:
    # code fed to an interpreter on standard input (python - <<EOF ... EOF)
    if re.search(r"<<-?\s*['\"]?\w+", command) and CODE_WRITES.search(command):
        found = ANYWHERE.search(command)
        if found:
            return found.group(0)
    try:
        parts = segments(command)
    except ValueError:
        # not parseable, so not shown to be a read: blocked if it names a raw path at all
        return UNREADABLE if ANYWHERE.search(command) else None
    for words in parts:
        hit = writes_raw(words)
        if hit:
            return hit
    return None


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except ValueError:
        return 0
    tool_input = payload.get("tool_input") or {}

    command = tool_input.get("command")
    if isinstance(command, str):
        hit = check_bash(command)
        if hit:
            print(BLOCKED.format(path=hit), file=sys.stderr)
            return 2
        return 0

    path = tool_input.get("file_path") or tool_input.get("notebook_path") or ""
    if not path or not os.path.exists(path):
        return 0
    parts = os.path.abspath(path).split(os.sep)
    study_raw = ("data", "raw") in zip(parts, parts[1:], strict=False)
    library_raw = any(
        b == "raw" and (a == "literature" or a.endswith("-literature"))
        for a, b in zip(parts, parts[1:], strict=False)
    )
    if study_raw or library_raw:
        print(BLOCKED.format(path=path), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
