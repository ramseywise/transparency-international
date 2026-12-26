"""The checks CI runs are written in one file; these tests fail if one of them is taken out."""

import re
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[1]
CI = REPO / ".github" / "workflows" / "ci.yml"
DEPENDABOT = REPO / ".github" / "dependabot.yml"


def steps() -> list[dict]:
    jobs = yaml.safe_load(CI.read_text())["jobs"]
    return [step for job in jobs.values() for step in job["steps"]]


def commands() -> list[str]:
    return [step["run"] for step in steps() if "run" in step]


def test_the_locked_dependencies_are_audited_with_a_pinned_tool():
    audits = [step for step in steps() if "pip-audit" in step.get("run", "")]
    assert len(audits) == 1, "ci.yml has no pip-audit step, or more than one"
    run = audits[0]["run"]
    assert re.search(r"pip-audit==\d+\.\d+\.\d+", run), "pip-audit is not pinned to a version"
    assert "uv export" in run and "--frozen" in run and "--require-hashes" in run
    assert "GITHUB_STEP_SUMMARY" in run, "the result is not written to the job summary"


def test_a_report_only_audit_names_the_date_it_starts_to_block():
    (audit,) = [step for step in steps() if "pip-audit" in step.get("run", "")]
    if audit.get("continue-on-error"):
        assert re.search(r"Report only until \d{4}-\d{2}-\d{2}", CI.read_text())


def test_every_test_runs_and_none_is_left_out():
    tests = [run for run in commands() if "pytest" in run]
    assert tests and not any("--deselect" in run or " -k " in run for run in tests)


def test_a_dependency_release_must_have_an_age_before_it_is_proposed():
    updates = yaml.safe_load(DEPENDABOT.read_text())["updates"]
    assert {u["package-ecosystem"] for u in updates} >= {"uv", "github-actions"}
    assert all(u.get("cooldown", {}).get("default-days", 0) >= 7 for u in updates)
