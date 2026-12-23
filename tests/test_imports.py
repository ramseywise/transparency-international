"""The two boundaries drawn in .claude/docs/architecture.md, checked against the code itself.

Shared code (`ti.tools`, `ti.server`, and the top-level modules) knows no study, and no study uses
another study's code (CLAUDE.md rules 13 and 14). Imports inside a function count too.
"""

import ast
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[1] / "src" / "ti"
STUDIES = "ti.studies."


def study_imports(path: Path) -> set[str]:
    """The studies a file imports from, by folder name."""
    found = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.ImportFrom) and node.module:
            names = [node.module] if node.module != "ti.studies" else [STUDIES + a.name for a in node.names]
        elif isinstance(node, ast.Import):
            names = [a.name for a in node.names]
        else:
            continue
        found |= {n[len(STUDIES):].split(".")[0] for n in names if n.startswith(STUDIES)}
    return found


def test_shared_code_imports_no_study():
    shared = [f for f in PACKAGE.rglob("*.py") if "studies" not in f.relative_to(PACKAGE).parts]
    assert shared
    wrong = {str(f.relative_to(PACKAGE)): sorted(s) for f in shared if (s := study_imports(f))}
    assert not wrong, f"shared code imports a study: {wrong}"


def test_no_study_imports_another():
    wrong = {}
    for study in sorted(p for p in (PACKAGE / "studies").iterdir() if p.is_dir() and p.name != "__pycache__"):
        for f in study.rglob("*.py"):
            others = study_imports(f) - {study.name}
            if others:
                wrong[str(f.relative_to(PACKAGE))] = sorted(others)
    assert not wrong, f"a study imports another study: {wrong}"
