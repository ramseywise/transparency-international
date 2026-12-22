"""Pack the Claude Desktop skills in desktop-skills/ into ZIP files a researcher can upload.

Claude Desktop takes one ZIP per skill, holding the skill's folder with its SKILL.md. This
writes dist/desktop-skills/<skill>.zip for each, and one ti-desktop-skills.zip holding them
all for sending. It refuses a skill whose SKILL.md has no name matching its folder, or no
description, since Desktop would reject it.

    uv run python -I .claude/scripts/build_desktop_skills.py
"""

from __future__ import annotations

import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "desktop-skills"
TARGET = ROOT / "dist" / "desktop-skills"
FIXED_TIME = (2026, 1, 1, 0, 0, 0)  # same bytes on every build


def head(text: str) -> dict:
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    if not m:
        return {}
    return dict(re.findall(r"^(\w+):\s*(.+)$", m.group(1), re.M))


def problems(folder: Path) -> list[str]:
    skill = folder / "SKILL.md"
    if not skill.is_file():
        return [f"{folder.name}: no SKILL.md"]
    h = head(skill.read_text(encoding="utf-8"))
    out = []
    if h.get("name") != folder.name:
        out.append(f"{folder.name}: name in SKILL.md is {h.get('name')!r}, not the folder name")
    if not h.get("description"):
        out.append(f"{folder.name}: no description")
    elif len(h["description"]) > 1024:
        out.append(f"{folder.name}: description is over 1,024 characters")
    return out


def _add(z: zipfile.ZipFile, path: Path, name: str) -> None:
    info = zipfile.ZipInfo(name, FIXED_TIME)
    info.compress_type = zipfile.ZIP_DEFLATED
    info.external_attr = 0o644 << 16
    z.writestr(info, path.read_bytes())


def build(source: Path = SOURCE, target: Path = TARGET) -> list[Path]:
    folders = sorted(p for p in source.iterdir() if p.is_dir())
    found = [p for f in folders for p in problems(f)]
    if found:
        raise SystemExit("\n".join(found))
    target.mkdir(parents=True, exist_ok=True)
    made = []
    for folder in folders:
        out = target / f"{folder.name}.zip"
        with zipfile.ZipFile(out, "w") as z:
            for f in sorted(p for p in folder.rglob("*") if p.is_file()):
                _add(z, f, f"{folder.name}/{f.relative_to(folder).as_posix()}")
        made.append(out)
    bundle = target / "ti-desktop-skills.zip"
    with zipfile.ZipFile(bundle, "w") as z:
        for out in made:
            _add(z, out, out.name)
    return made + [bundle]


if __name__ == "__main__":
    for p in build():
        print(p.relative_to(ROOT))
    sys.exit(0)
