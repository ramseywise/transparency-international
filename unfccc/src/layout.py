"""Where things are in this study. The one place a folder is named.

    docs/delegates/      part one (who the COP31 delegates are): codebook, decision log, proposal,
                         the insights report and everything the report pipeline writes for it
    docs/proceedings/    part two (the proceedings): brief, proposal, literature review
    docs/archived/       older versions; nothing here is read by the pipeline except the draft v18
                         tables, for the old-to-new comparison
    data/raw/            never edited
    data/processed/      the working tables (name people; never served, never published)

A module takes its paths from here instead of writing "outputs/..." or "docs/..." itself. That is how the
same file came to exist in three places: forty modules each chose their own folder.
"""
from pathlib import Path

STUDY = Path(__file__).resolve().parents[1]
DATA = STUDY / "data/processed"

DELEGATES_DOCS = STUDY / "docs/delegates"
PROCEEDINGS_DOCS = STUDY / "docs/proceedings"
ARCHIVED = STUDY / "docs/archived"

# The report of part one: one file, overwritten at each revision (the decision log records the versions).
REPORT = DELEGATES_DOCS / "cop31-insights-report.md"
REPORT_TABLES = DELEGATES_DOCS / "tables"      # the table behind every number in the report
REPORT_CHARTS = DELEGATES_DOCS / "charts"
REPORT_NUMBERS = DELEGATES_DOCS / "numbers.md"
REPORT_OLD_TABLES = ARCHIVED / "outputs/report/previous-draft-v18"
# Sections 5.3-5.7 of the report redrawn for one group of delegations (analysis/group_report.py):
# docs/delegates/groups/<group>/{charts,tables,numbers.md}, overwritten at each run.
GROUP_REPORTS = DELEGATES_DOCS / "groups"
# The reference list carried into later years, its matches, review lists and re-checks
# (analysis/carry_forward.py, decision of 2026-12-22). Names organisations; never published.
CARRY_FORWARD = DATA / "carry-forward"


def doc(name: str, root: Path = STUDY, topic: str = "delegates") -> Path:
    """A document of one part of the study: docs/<topic>/<name>, or docs/<name> where a study
    folder (a test's, or an older checkout) keeps its documents flat."""
    in_topic = root / "docs" / topic / name
    return in_topic if in_topic.is_file() else root / "docs" / name
