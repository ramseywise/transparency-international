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
            names = (
                [node.module]
                if node.module != "ti.studies"
                else [STUDIES + a.name for a in node.names]
            )
        elif isinstance(node, ast.Import):
            names = [a.name for a in node.names]
        else:
            continue
        found |= {n[len(STUDIES) :].split(".")[0] for n in names if n.startswith(STUDIES)}
    return found


def test_shared_code_imports_no_study():
    shared = [f for f in PACKAGE.rglob("*.py") if "studies" not in f.relative_to(PACKAGE).parts]
    assert shared
    wrong = {str(f.relative_to(PACKAGE)): sorted(s) for f in shared if (s := study_imports(f))}
    assert not wrong, f"shared code imports a study: {wrong}"


def test_no_study_imports_another():
    wrong = {}
    for study in sorted(
        p for p in (PACKAGE / "studies").iterdir() if p.is_dir() and p.name != "__pycache__"
    ):
        for f in study.rglob("*.py"):
            others = study_imports(f) - {study.name}
            if others:
                wrong[str(f.relative_to(PACKAGE))] = sorted(others)
    assert not wrong, f"a study imports another study: {wrong}"


# The delegates study's folders, lowest first. A folder may import only from folders earlier in this list
# (and from the study-root modules, `tables`), never from a later one. The data runs the same way:
# prepare cleans and builds the organisation table, rules label it by name and role, lookups handle what the
# rules leave open, assemble merges those results into the delegate table, report writes the numbers, tables
# and charts (and the EU look-up queues that feed its over-time charts), validation samples and scores the
# report's tables, proposal reads the organisation table and the validation sample.
DELEGATES_ORDER = ["prepare", "rules", "lookups", "assemble", "report", "validation", "proposal"]
# (importing folder, imported folder): reason. Empty: no exception is left.
DELEGATES_EXCEPTIONS: dict[tuple[str, str], str] = {}
DELEGATES = "ti.studies.unfccc_delegates."


def delegates_folder_imports(path: Path) -> set[str]:
    """The sibling folders of the delegates study a file imports from (inside functions too)."""
    found = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.ImportFrom) and node.module:
            names = (
                [node.module]
                if node.module != DELEGATES[:-1]
                else [DELEGATES + a.name for a in node.names]
            )
        elif isinstance(node, ast.Import):
            names = [a.name for a in node.names]
        else:
            continue
        found |= {n[len(DELEGATES) :].split(".")[0] for n in names if n.startswith(DELEGATES)}
    return found & set(DELEGATES_ORDER)


def test_delegates_folders_exist_in_the_order_list():
    folders = {
        p.name
        for p in (PACKAGE / "studies" / "unfccc_delegates").iterdir()
        if p.is_dir() and p.name != "__pycache__"
    }
    assert folders == set(DELEGATES_ORDER), (
        f"folders and DELEGATES_ORDER differ: {folders ^ set(DELEGATES_ORDER)}"
    )


def test_delegates_folders_import_only_downward():
    root = PACKAGE / "studies" / "unfccc_delegates"
    wrong = {}
    for folder in DELEGATES_ORDER:
        rank = DELEGATES_ORDER.index(folder)
        for f in (root / folder).rglob("*.py"):
            bad = {
                d
                for d in delegates_folder_imports(f)
                if DELEGATES_ORDER.index(d) > rank and (folder, d) not in DELEGATES_EXCEPTIONS
            }
            if bad:
                wrong[str(f.relative_to(PACKAGE))] = sorted(bad)
    assert not wrong, f"a folder imports a later one: {wrong}"


# The proceedings study's rule: no model reads the negotiation record. People assign every label and
# code checks the quotes, so nothing in the study may reach a model client, directly or through the
# shared look-up code that calls one.
MODEL_CLIENTS = ("ti.tools.web.llm", "ti.tools.web.lookup", "anthropic", "openai")


def model_imports(path: Path) -> set[str]:
    """The model clients a file imports (inside functions too)."""
    found = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.ImportFrom) and node.module:
            names = [node.module] + [f"{node.module}.{a.name}" for a in node.names]
        elif isinstance(node, ast.Import):
            names = [a.name for a in node.names]
        else:
            continue
        found |= {m for n in names for m in MODEL_CLIENTS if n == m or n.startswith(m + ".")}
    return found


def test_the_import_check_sees_a_model_client_inside_a_function(tmp_path):
    planted = tmp_path / "planted.py"
    planted.write_text(
        "def label(text):\n    import anthropic\n    from ti.tools.web import llm\n    return text\n",
        encoding="utf-8",
    )
    assert model_imports(planted) == {"anthropic", "ti.tools.web.llm"}


def test_the_proceedings_study_imports_no_model_client():
    files = list((PACKAGE / "studies" / "unfccc_proceedings").rglob("*.py"))
    assert files
    wrong = {str(f.relative_to(PACKAGE)): sorted(m) for f in files if (m := model_imports(f))}
    assert not wrong, f"the proceedings study imports a model client: {wrong}"
