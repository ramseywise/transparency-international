"""The Desktop skills can be packed, and each says the things a researcher's client must hear."""

import importlib.util
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "build_desktop_skills", REPO / ".claude" / "scripts" / "build_desktop_skills.py"
)
builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(builder)

SKILLS = sorted(p for p in (REPO / "desktop-skills").iterdir() if p.is_dir())


def test_every_skill_has_a_name_and_description():
    assert len(SKILLS) == 5
    assert [p for f in SKILLS for p in builder.problems(f)] == []


def test_a_skill_without_a_matching_name_is_refused(tmp_path):
    (tmp_path / "ti-x").mkdir()
    (tmp_path / "ti-x" / "SKILL.md").write_text("---\nname: other\ndescription: d\n---\n")
    assert builder.problems(tmp_path / "ti-x")


def test_zips_hold_the_skill_folder(tmp_path):
    made = builder.build(target=tmp_path)
    assert len(made) == 6
    with zipfile.ZipFile(tmp_path / "ti-report.zip") as z:
        assert z.namelist() == ["ti-report/SKILL.md"]


def test_every_skill_says_its_output_is_unchecked():
    for folder in SKILLS:
        text = (folder / "SKILL.md").read_text(encoding="utf-8")
        assert "Unchecked draft" in text, folder.name


def test_report_skill_forbids_computing_figures():
    text = (REPO / "desktop-skills" / "ti-report" / "SKILL.md").read_text(encoding="utf-8")
    assert "Never calculate a new figure" in text
