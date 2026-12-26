"""The run log: one JSON line for each tool call and each model call, all carrying one run id.

A run id is made once, where a run starts: a `ti` command (`ti.cli`) or one request to the server
(`ti.server.server`). Every line written until that run ends carries it, so the calls of one run
can be read together and counted afterwards.

A line holds: time, run id, entry point, kind ("tool" or "model"), name, duration in milliseconds,
outcome ("ok" or "error") and, for an error, the class of the error. It never holds the text of a
page, a query, a prompt or an error message: those can name people. A caller may add short plain
fields (a count, a model name) through `fields`.

Where the lines go: the file named by TI_RUN_LOG, else the place the entry point gave, else the
error stream. `TI_RUN_LOG=off` writes nothing.
"""

from __future__ import annotations

import json
import os
import sys
import threading
import time
import uuid
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import UTC, datetime
from functools import wraps
from pathlib import Path
from typing import Any

ENV = "TI_RUN_LOG"
TOOL, MODEL = "tool", "model"
OK, ERROR = "ok", "error"
FIELDS = ("time", "run_id", "entry", "kind", "name", "duration_ms", "outcome", "error_class")

_lock = threading.Lock()
# Worker threads of one command do not inherit a context, so a command's run is also kept for the
# whole process; a server request sets only its own context.
_process: dict[str, Any] = {}
_context: ContextVar[dict[str, Any] | None] = ContextVar("ti_run", default=None)


def new_id() -> str:
    return uuid.uuid4().hex[:16]


def start(entry: str, to: Path | str | None = None, whole_process: bool = True) -> str:
    """Begin a run at an entry point and return its id. `to` is a file, or None for the error stream."""
    run = {"run_id": new_id(), "entry": entry, "to": to}
    _context.set(run)
    if whole_process:
        _process.clear()
        _process.update(run)
    return str(run["run_id"])


def current() -> dict[str, Any] | None:
    return _context.get() or (_process or None)


def run_id() -> str | None:
    run = current()
    return run["run_id"] if run else None


def _destination(run: dict[str, Any]) -> Path | None | bool:
    """A file, None for the error stream, or False for nowhere."""
    named = os.environ.get(ENV, "").strip()
    if named.lower() == "off":
        return False
    if named:
        return None if named.lower() == "stderr" else Path(named)
    return Path(run["to"]) if run.get("to") else None


def write(
    kind: str, name: str, seconds: float, error: BaseException | str | None = None, **fields
) -> dict:
    """Write one line for a call that has ended, and return it. `error` is the exception raised, or
    the class of a failure the call reported without raising. A call outside any run starts one of
    its own (entry "unnamed"), so no line is ever without a run id."""
    run = current()
    if run is None:
        start("unnamed")
        run = current()
    assert run is not None
    line = {
        "time": datetime.now(UTC).isoformat(timespec="milliseconds"),
        "run_id": run["run_id"],
        "entry": run["entry"],
        "kind": kind,
        "name": name,
        "duration_ms": round(seconds * 1000),
        "outcome": ERROR if error is not None else OK,
    }
    if error is not None:
        line["error_class"] = error if isinstance(error, str) else type(error).__name__
    line.update({k: v for k, v in fields.items() if k not in line})
    where = _destination(run)
    if where is False:
        return line
    text = json.dumps(line, ensure_ascii=False) + "\n"
    with _lock:
        if where is None:
            sys.stderr.write(text)
        else:
            assert isinstance(where, Path)
            where.parent.mkdir(parents=True, exist_ok=True)
            with where.open("a", encoding="utf-8") as f:
                f.write(text)
    return line


@contextmanager
def step(kind: str, name: str, **fields) -> Iterator[dict]:
    """Time one call and write its line when it ends, also when it raises. The dict given back
    takes fields learnt during the call; `error_class` set in it marks a failure that did not raise."""
    began, more = time.monotonic(), dict(fields)
    try:
        yield more
    except BaseException as e:
        write(kind, name, time.monotonic() - began, e, **more)
        raise
    write(kind, name, time.monotonic() - began, more.pop("error_class", None), **more)


def request(entry: str) -> Callable:
    """Wrap one server tool: each request is a run of its own, with one line for the call."""

    def wrap(fn: Callable) -> Callable:
        @wraps(fn)
        def inner(*args, **kwargs):
            start(entry, whole_process=False)
            with step(TOOL, fn.__name__):
                return fn(*args, **kwargs)

        return inner

    return wrap


def read(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
