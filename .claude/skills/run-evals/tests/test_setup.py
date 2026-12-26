"""Checks on the Claude setup: agents, skills, the workspace instructions, the raw-file guard.

These need no model. They catch the setup drifting apart: a skill that names an
agent that no longer exists, a model table that disagrees with an agent file, an
instruction that points at a file that has moved.
"""

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
CLAUDE = ROOT / ".claude"
INSTRUCTIONS = (ROOT / "CLAUDE.md").read_text()
AGENTS = sorted((CLAUDE / "agents").glob("*.md"))
SKILLS = sorted(p for p in (CLAUDE / "skills").iterdir() if p.is_dir())
HOOK = CLAUDE / "hooks" / "protect_raw.py"

# Named in the instructions but made by a later stage of the study.
MADE_LATER = {
    "data/processed/lookup_runs.jsonl",
    "data/SOURCES.md",
    "data/output/validation-sample.xlsx",
}


# Named only as the place something used to be.
MOVED_AWAY: set[str] = set()


def frontmatter(path: Path) -> dict:
    head = path.read_text().split("---")[1]
    return dict(re.findall(r"^([a-z_-]+):\s*(.+)$", head, flags=re.M))


@pytest.mark.parametrize("path", AGENTS, ids=lambda p: p.stem)
def test_agent_file_is_complete(path):
    meta = frontmatter(path)
    assert meta["name"] == path.stem
    assert len(meta["description"]) > 20
    assert meta["tools"]
    assert meta["model"] in {"haiku", "sonnet", "opus"}


@pytest.mark.parametrize("path", AGENTS, ids=lambda p: p.stem)
def test_agent_model_matches_the_table_in_the_instructions(path):
    row = re.search(rf"^\|[^\n]*\| `{path.stem}` \| (\w+) \|", INSTRUCTIONS, flags=re.M)
    assert row, f"{path.stem} is missing from the model table in CLAUDE.md"
    assert row.group(1) == frontmatter(path)["model"]


def test_model_table_names_no_agent_without_a_file():
    in_table = set(re.findall(r"^\|[^\n|]*\| `([a-z-]+)` \| \w+ \|", INSTRUCTIONS, flags=re.M))
    assert in_table == {p.stem for p in AGENTS}


@pytest.mark.parametrize("folder", SKILLS, ids=lambda p: p.name)
def test_skill_is_complete(folder):
    meta = frontmatter(folder / "SKILL.md")
    assert meta["name"] == folder.name
    assert len(meta["description"]) > 20


def test_stages_table_and_skill_folders_agree():
    in_table = set(re.findall(r"^\| `/([a-z-]+)` \|", INSTRUCTIONS, flags=re.M))
    assert in_table == {p.name for p in SKILLS}


def test_skills_name_only_agents_and_skills_that_exist():
    agents = {p.stem for p in AGENTS}
    skills = {p.name for p in SKILLS}
    for folder in SKILLS:
        text = (folder / "SKILL.md").read_text()
        roles = "checker|reader|researcher|reviewer|finder|classifier"
        for name in re.findall(rf"`([a-z]+-(?:{roles}))`", text):
            assert name in agents, f"/{folder.name} names the agent {name}, which has no file"
        for name in re.findall(r"`/([a-z]+(?:-[a-z]+)*)`", text):
            assert name in skills, f"/{folder.name} names the skill /{name}, which does not exist"


def paths_named(text: str) -> set[str]:
    tops = r"literature|style|evals|unfccc|eia|src|tests|docs|data|notebooks|\.claude"
    found = re.findall(rf"`((?:{tops})/[^`\s]*)`", text)
    return {p.rstrip(".,;:") for p in found if not re.search(r"[<>*|{}$]|\.\.\.", p)}


def kept_out_of_git(path: str) -> bool:
    """True when git ignores the path: private data, which a public copy does not hold."""
    asked = subprocess.run(["git", "check-ignore", "-q", path], cwd=ROOT, capture_output=True)
    return asked.returncode == 0


def test_paths_named_in_the_setup_exist():
    """Every path the setup names exists. On a copy without the private data (a clean checkout, CI)
    a missing path is excused only if git ignores it, so a tracked path that is named and gone
    still fails there; with the private data present nothing is excused."""
    files = [ROOT / "CLAUDE.md", *AGENTS, *(f / "SKILL.md" for f in SKILLS)]
    public_copy = not (ROOT / "data" / "processed").exists()
    missing = {
        f"{f.relative_to(ROOT)} -> {p}"
        for f in files
        for p in paths_named(f.read_text())
        if p not in MADE_LATER | MOVED_AWAY
        and not (ROOT / p).exists()
        and not (public_copy and kept_out_of_git(p))
    }
    assert not missing, "\n".join(sorted(missing))


def test_literature_commands_in_the_instructions_exist():
    listed = re.search(r"-m ti.tools.library ([a-z|-]+)`", INSTRUCTIONS).group(1).split("|")
    out = subprocess.run(
        [sys.executable, "-I", "-m", "ti.tools.library", "--help"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    offered = set(re.search(r"\{([a-z,-]+)\}", out).group(1).split(","))
    assert set(listed) == offered


# ---- the guard on raw files ----


def run_hook(
    path: Path, key: str = "file_path", hook: Path = HOOK, **more
) -> subprocess.CompletedProcess:
    payload = json.dumps({"tool_name": "Edit", "tool_input": {key: str(path)}} | more)
    return subprocess.run(
        [sys.executable, str(hook)], input=payload, capture_output=True, text=True
    )


def make(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("x")
    return path


@pytest.mark.parametrize(
    "rel",
    [
        "data/raw/list.xlsx",
        "data/literature/unfccc-literature/raw/pdfs/a.pdf",
        "data/literature/eia-literature/raw/pages/deep/er/a.html",
        "unfccc/data/raw/list.xlsx",
        "unfccc/literature/raw/pdfs/a.pdf",
        "unfccc/literature/raw/pages/a.html",
        "other/literature/raw/pdfs/deep/er/a.pdf",
        "otherstudy/data/raw/deep/er/file.csv",
    ],
)
def test_guard_blocks_changes_to_existing_raw_files(tmp_path, rel):
    result = run_hook(make(tmp_path / rel))
    assert result.returncode == 2
    assert "Blocked" in result.stderr


def test_guard_blocks_notebook_edits_too(tmp_path):
    assert run_hook(make(tmp_path / "unfccc/data/raw/n.ipynb"), "notebook_path").returncode == 2


@pytest.mark.parametrize(
    "rel",
    [
        "data/processed/table.csv",
        "data/literature/unfccc-literature/processed/text/a.json",
        "data/literature/unfccc-literature/ledger.jsonl",
        "docs/unfccc-delegates/raw-notes.md",
        "unfccc/data/processed/table.csv",
        "unfccc/literature/processed/text/a.json",
        "unfccc/literature/processed/index/meta.json",
        "unfccc/docs/archived/search-log.md",
        "unfccc/literature/processed/catalogue.md",
        "unfccc/literature/processed/records/a.json",
        "unfccc/docs/raw-notes.md",
    ],
)
def test_guard_allows_everything_else(tmp_path, rel):
    assert run_hook(make(tmp_path / rel)).returncode == 0


def test_guard_allows_a_new_download(tmp_path):
    assert run_hook(tmp_path / "unfccc/literature/raw/pdfs/not-there-yet.pdf").returncode == 0


def test_guard_is_switched_on_in_the_settings():
    settings = json.loads((CLAUDE / "settings.json").read_text())
    entries = settings["hooks"]["PreToolUse"]
    commands = [h["command"] for e in entries for h in e["hooks"]]
    assert any("protect_raw.py" in c for c in commands)
    matcher = next(
        e["matcher"] for e in entries if any("protect_raw.py" in h["command"] for h in e["hooks"])
    )
    assert {"Edit", "Write", "NotebookEdit"} <= set(matcher.split("|"))
    assert HOOK.exists()


def run_bash_hook(command: str) -> subprocess.CompletedProcess:
    payload = json.dumps({"tool_name": "Bash", "tool_input": {"command": command}})
    return subprocess.run([sys.executable, str(HOOK)], input=payload, capture_output=True, text=True)


@pytest.mark.parametrize(
    "command",
    [
        "echo x > data/raw/cop-delegates/COP31_Onsite_FLOP.xlsx",
        "cat a.csv >> data/raw/proceedings/manifest.csv",
        "rm data/raw/proceedings/manifest.csv",
        "rm -rf data/literature/unfccc-literature/raw/pdfs",
        "mv data/raw/a.xlsx /tmp/a.xlsx",
        "cp /tmp/new.pdf data/literature/eia-literature/raw/pdfs/Q1/a.pdf",
        "sed -i 's/a/b/' data/raw/proceedings/manifest.csv",
        "echo hi | tee data/raw/x.txt",
        "truncate -s 0 data/raw/x.csv",
        "chmod u+w data/raw/cop-delegates/COP28.xlsx",
        "chmod 644 data/literature/unfccc-literature/raw/pdfs/a.pdf",
        "dd if=/dev/zero of=data/raw/x.bin",
        "ls data/raw && rm data/raw/y.csv",
        "git rm data/raw/proceedings/manifest.csv",
        "git rm -r --cached data/raw",
        "git mv data/raw/a.xlsx data/processed/a.xlsx",
        "git checkout -- data/raw/proceedings/manifest.csv",
        "git clean -fdx data/raw",
        "find data/raw -name '*.tmp' -delete",
        "find data/literature/eia-literature/raw -type f -exec rm {} +",
        "python3 -c \"import os; os.remove('data/raw/x.csv')\"",
        "uv run python -I -c \"open('data/raw/x.csv', 'w').write('')\"",
        "uv run python -I -c \"from pathlib import Path; Path('data/raw/x.csv').unlink()\"",
        "bash -c 'rm data/raw/x.csv'",
        "python3 - <<'EOF'\nimport shutil\nshutil.rmtree('data/raw/proceedings')\nEOF",
        "echo 'unclosed quote > data/raw/x.csv",
    ],
)
def test_guard_blocks_shell_writes_to_raw_files(command):
    result = run_bash_hook(command)
    assert result.returncode == 2
    assert "Blocked" in result.stderr


@pytest.mark.parametrize(
    "command",
    [
        "cat data/raw/proceedings/manifest.csv",
        "ls -la data/raw/cop-delegates",
        "shasum -a 256 data/raw/cop-delegates/*.xlsx",
        "git add data/raw/proceedings/manifest.csv",
        "git ls-files data/raw",
        "cp data/raw/proceedings/manifest.csv data/processed/manifest.csv",
        "head -n 5 data/literature/unfccc-literature/raw/pages/a.html > data/processed/head.txt",
        "grep -r climate data/literature/eia-literature/raw/pages | wc -l",
        "uv run python -I -c \"print(open('data/raw/x.csv').read())\"",
        "chmod a-w data/raw/proceedings/manifest.csv",
        "find data/raw -type f -exec chmod a-w {} +",
        "echo done 2>&1 > /dev/null",
        "rm data/processed/old.csv",
        "echo 'data/raw is never edited' > notes.txt",
        "uv run pytest -q tests/test_raw_unchanged.py",
        "git status data/raw",
        "git log --oneline -- data/raw/proceedings/manifest.csv",
        "find data/raw -type f -name '*.xlsx'",
        "uv run python -I -c \"import pandas as pd; print(pd.read_excel('data/raw/a.xlsx').shape)\"",
        "bash -c 'ls data/raw'",
        "echo 'unclosed quote",
    ],
)
def test_guard_lets_shell_reads_through(command):
    assert run_bash_hook(command).returncode == 0


def test_guard_covers_the_shell_in_the_settings():
    entries = json.loads((CLAUDE / "settings.json").read_text())["hooks"]["PreToolUse"]
    assert any(
        "Bash" in e["matcher"].split("|") and any("protect_raw.py" in h["command"] for h in e["hooks"])
        for e in entries
    )


# ---- the guard on the test cases ----

EVALS_HOOK = CLAUDE / "hooks" / "protect_evals.py"
SUBAGENT = {"agent_id": "a1b2c3", "agent_type": "citation-checker"}
OUT_OF_REACH = [
    ".claude/skills/run-evals/cases/citation-checker/document.md",
    ".claude/skills/run-evals/cases/citation-checker/expected.json",
    ".claude/skills/run-evals/cases/org-classifier/evidence/K1.json",
    ".claude/skills/run-evals/cases/a-new-case/hint.md",
    ".claude/skills/run-evals/scripts/fingerprints.json",
    ".claude/skills/run-evals/scripts/fingerprint.py",
    ".claude/skills/run-evals/scripts/score.py",
    ".claude/skills/run-evals/runs/2026-11-24/expected.json",
]


@pytest.mark.parametrize("rel", OUT_OF_REACH)
def test_evals_guard_blocks_an_agent(tmp_path, rel):
    """Existing files and new ones alike: an agent must not add a file to a case either."""
    for path in (make(tmp_path / rel), tmp_path / "not-made" / rel):
        result = run_hook(path, hook=EVALS_HOOK, **SUBAGENT)
        assert result.returncode == 2 and "Blocked" in result.stderr


def test_evals_guard_blocks_an_agent_editing_a_notebook(tmp_path):
    path = make(tmp_path / ".claude/skills/run-evals/cases/x/n.ipynb")
    assert run_hook(path, "notebook_path", hook=EVALS_HOOK, **SUBAGENT).returncode == 2


@pytest.mark.parametrize("rel", OUT_OF_REACH)
def test_evals_guard_allows_the_main_session(tmp_path, rel):
    """No agent_id: the main session, which changes a case on purpose and re-fingerprints."""
    assert run_hook(make(tmp_path / rel), hook=EVALS_HOOK).returncode == 0


@pytest.mark.parametrize(
    "rel",
    [
        ".claude/skills/run-evals/runs/2026-11-24c/citation-checker.json",
        ".claude/skills/run-evals/reference/spec.md",
        ".claude/skills/run-evals/tests/test_score.py",
        "unfccc/data/processed/evidence/org-0001.json",
        "literature/records/a.json",
        "unfccc/docs/cases/score.py",
        ".claude/skills/codebook/cases/example.md",
    ],
)
def test_evals_guard_allows_an_agent_everything_else(tmp_path, rel):
    assert run_hook(make(tmp_path / rel), hook=EVALS_HOOK, **SUBAGENT).returncode == 0


def test_evals_guard_is_switched_on_in_the_settings():
    settings = json.loads((CLAUDE / "settings.json").read_text())
    entries = [
        e
        for e in settings["hooks"]["PreToolUse"]
        if any("protect_evals.py" in h["command"] for h in e["hooks"])
    ]
    assert entries and EVALS_HOOK.exists()
    assert {"Edit", "Write", "NotebookEdit"} <= set(entries[0]["matcher"].split("|"))


def test_no_agent_or_skill_hands_over_the_planted_answers():
    """No agent file names an expected.json. A skill may name one only to say it must
    not be opened, or (run-evals) to take the organisation names from it."""
    for path in AGENTS:
        assert "expected.json" not in path.read_text(), path.name
    for folder in SKILLS:
        for line in (folder / "SKILL.md").read_text().splitlines():
            if "expected.json" in line:
                assert folder.name == "run-evals", folder.name
                assert "must not open" in line or "evidence-finder" in line, line


CAP_HOOK = CLAUDE / "hooks" / "cap_lookups.py"


def dispatch(tmp_path, kind, session="s1", tool="Agent", cap="3", prompt="case: x"):
    payload = json.dumps({"tool_name": tool, "session_id": session,
                          "tool_input": {"subagent_type": kind, "prompt": prompt}})
    env = {"PATH": "/usr/bin:/bin", "LOOKUP_CAP": cap, "LOOKUP_CAP_DIR": str(tmp_path)}
    return subprocess.run([sys.executable, str(CAP_HOOK)], input=payload,
                          capture_output=True, text=True, env=env)


def test_cap_blocks_the_dispatch_after_the_cap_in_one_session(tmp_path):
    codes = [dispatch(tmp_path, k).returncode
             for k in ("org-lookup", "evidence-finder", "org-classifier", "org-lookup")]
    assert codes == [0, 0, 0, 2]
    blocked = dispatch(tmp_path, "org-lookup")
    assert blocked.returncode == 2 and "one_pass run" in blocked.stderr


def test_cap_counts_each_session_apart_and_ignores_other_agents(tmp_path):
    for _ in range(3):
        dispatch(tmp_path, "org-lookup", session="a")
    assert dispatch(tmp_path, "org-lookup", session="b").returncode == 0
    assert dispatch(tmp_path, "source-reader", session="a").returncode == 0
    assert dispatch(tmp_path, "org-lookup", session="a", tool="Edit").returncode == 0
    assert dispatch(tmp_path, "org-lookup", session="a", tool="Task").returncode == 2


def test_cap_neither_counts_nor_blocks_the_eval_cases(tmp_path):
    case = "Codebook: .claude/skills/run-evals/cases/evidence-finder/codebook.md"
    for _ in range(5):
        assert dispatch(tmp_path, "evidence-finder", prompt=case).returncode == 0
    codes = [dispatch(tmp_path, "org-lookup").returncode for _ in range(4)]
    assert codes == [0, 0, 0, 2]                     # the eval cases used none of the cap


def test_cap_default_is_200_when_no_limit_is_set(tmp_path):
    payload = json.dumps({"tool_name": "Agent", "session_id": "d",
                          "tool_input": {"subagent_type": "org-lookup", "prompt": "case: x"}})
    env = {"PATH": "/usr/bin:/bin", "LOOKUP_CAP_DIR": str(tmp_path)}
    codes = []
    for sent in (199, 200):
        (tmp_path / "d.json").write_text(json.dumps({"sent": sent}))
        codes.append(subprocess.run([sys.executable, str(CAP_HOOK)], input=payload,
                                    capture_output=True, text=True, env=env).returncode)
    assert codes == [0, 2]


def test_cap_is_switched_on_in_the_settings():
    settings = json.loads((CLAUDE / "settings.json").read_text())
    entries = [e for e in settings["hooks"]["PreToolUse"]
               if any("cap_lookups.py" in h["command"] for h in e["hooks"])]
    assert entries and CAP_HOOK.exists()
    assert {"Agent", "Task"} <= set(entries[0]["matcher"].split("|"))
