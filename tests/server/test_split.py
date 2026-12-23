"""The server's code is split by job; `ti.server.workspace` stays as the one door to it."""

import ast
import re
from pathlib import Path

from ti.server import server, workspace

SERVER_DIR = Path(server.__file__).parent
MAX_LINES = 400


def test_every_name_server_py_takes_from_workspace_still_resolves():
    used = set(re.findall(r"\bws\.(\w+)", (SERVER_DIR / "server.py").read_text()))
    assert used
    assert [n for n in sorted(used) if not hasattr(workspace, n)] == []


def test_no_server_module_is_longer_than_400_lines():
    long = {
        p.name: n
        for p in SERVER_DIR.glob("*.py")
        if (n := len(p.read_text().splitlines())) > MAX_LINES
    }
    assert not long


def test_the_policy_module_imports_no_other_server_module():
    tree = ast.parse((SERVER_DIR / "policy.py").read_text())
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            names.add(node.module or "")
            names |= {f"{node.module}.{a.name}" for a in node.names}
        elif isinstance(node, ast.Import):
            names |= {a.name for a in node.names}
    assert not [n for n in names if n.startswith("ti.server")]
