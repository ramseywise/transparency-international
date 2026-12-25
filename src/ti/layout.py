"""Where things are in this study. The one place a folder is named.

Workspace layout since 2026-12-22 (Ramsey): code in src/, tests in tests/, documents in docs/, data in data/.
    docs/unfccc-delegates/    part one (who the COP31 delegates are): codebook, decision log, proposal,
                              the insights report
    docs/unfccc-proceedings/  part two (the proceedings): brief, proposal, literature review
    data/raw/                 never edited; the four UNFCCC participant lists are published (2026-12-23)
    data/processed/           the working tables (name people; never served, never published)
    data/tables/              the table behind every number in the report
    data/output/              the report's charts, and the group reports (charts, tables, numbers.md)
    data/literature/unfccc-literature/   the study's library

A module takes its paths from here instead of writing "outputs/..." or "docs/..." itself. That is how the
same file came to exist in three places: forty modules each chose their own folder.
"""

from pathlib import Path

# STUDY is the workspace root: the folder that holds data/, docs/, src/ and tests/.
STUDY = Path(__file__).resolve().parents[2]
NAME = "unfccc"
DATA = STUDY / "data/processed"
OUTPUT = STUDY / "data/output"
LITERATURE = STUDY / "data/literature" / f"{NAME}-literature"
LIT_TABLES = LITERATURE / "processed/tables"
# Cleaned copies made to be published (library ledgers and records, look-up records); ignored by git until
# a line in .gitignore releases them after review (decision of 2026-12-23).
PUBLIC = STUDY / "data/public"
# One release record per published report version: what the report was built from, by checksum and id
# (ti.tools.release). Pointers and counts only, no names; kept in git.
RELEASES = STUDY / "data/releases"

DOCS = STUDY / "docs"
# The register of studies: each study and the folders under docs/ that are its parts. The server reads it
# to tell which study a folder belongs to. A folder not listed here is a study of its own, under its
# whole name; a study in more than one folder must be listed, or its parts are read as separate studies.
STUDY_PARTS = {"unfccc": ("unfccc-delegates", "unfccc-proceedings"), "eia": ("eia",)}
DELEGATES_DOCS = DOCS / f"{NAME}-delegates"
PROCEEDINGS_DOCS = DOCS / f"{NAME}-proceedings"
# Older versions are no longer kept in the study (git history holds them); report_final skips the
# old-to-new comparison when this folder is missing.
ARCHIVED = STUDY / "docs/archived"

# The report of part one: one file, overwritten at each revision (the decision log records the versions).
REPORT = DELEGATES_DOCS / "cop31-insights-report.md"
REPORT_TABLES = STUDY / "data/tables"  # the table behind every number in the report
REPORT_CHARTS = OUTPUT / "charts"
REPORT_DIR = STUDY / "data"  # numbers.md, numbers_old_to_new.csv, chart_counts_all_tables.csv
REPORT_NUMBERS = REPORT_DIR / "numbers.md"
REPORT_OLD_TABLES = ARCHIVED / "outputs/report/previous-draft-v18"
# Sections 5.3-5.7 of the report redrawn for one group of delegations (analysis/group_report.py):
# data/output/groups/<group>/{charts,tables,numbers.md}, overwritten at each run.
GROUP_REPORTS = OUTPUT / "groups"
# The reference list carried into later years, its matches, review lists and re-checks
# (analysis/carry_forward.py, decision of 2026-12-22). Names organisations; never published.
CARRY_FORWARD = DATA / "carry-forward"


def doc(name: str, root: Path = STUDY, topic: str = "delegates") -> Path:
    """A document of one part of the study: in the workspace's docs/unfccc-<topic>/ (or, for a study folder,
    ../docs/<study>-<topic>/), else the study's own
    docs/<topic>/<name>, else docs/<name> (a test's folder, or an older checkout that keeps them flat)."""
    for p in (
        root / "docs" / f"{NAME}-{topic}" / name,
        root.parent / "docs" / f"{root.name}-{topic}" / name,
        root / "docs" / topic / name,
    ):
        if p.is_file():
            return p
    return root / "docs" / name
