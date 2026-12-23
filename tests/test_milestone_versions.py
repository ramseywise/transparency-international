"""Rule 7 as a check: the version a milestone document states has a row in its study's decision log.

A plan, proposal or codebook says its version in its first lines. The log's table under
"## Document status" is where a version is recorded with its status (draft, sent, approved).
A document whose stated version has no row there has changed without a record: approval of an
older version would seem to cover it. The check reads what is written; it does not judge whether
an approval is real. A report file states no version in its text, so it is not covered here.
"""

import re
from pathlib import Path

import pytest

from ti import layout
from ti.server import status

ROOT = Path(__file__).resolve().parents[1]
MILESTONES = ("research-proposal.md", "codebook.md", "*plan*.md")
VERSION = re.compile(r"[Vv]ersion\W{0,6}(\d+(?:\.\d+)?)")

# An open decision for the lead researcher, on the design page as D4: the codebook's heading says
# 0.26 and the log records 0.22 and 0.23. The test is expected to fail until that is settled, and
# fails loudly (strict) the day it passes, so this line is then removed.
KNOWN_OPEN = {"docs/unfccc-delegates/codebook.md": "codebook version: heading 0.26, log 0.22/0.23"}


def stated_version(text: str) -> str | None:
    """The version in a document's first lines: the status or version line wins, else the first named."""
    head = text.splitlines()[:8]
    for line in head:
        if line.lstrip("*_ ").lower().startswith(("status", "version")):
            found = VERSION.search(line)
            if found:
                return found.group(1)
    found = VERSION.search("\n".join(head))
    return found.group(1) if found else None


def recorded(version: str, cell: str) -> bool:
    """Whether a log's 'Version or date' cell names this version, as v8 or version 8."""
    return bool(re.search(rf"(?<![\d.])(?:v|version )?{re.escape(version)}(?![\d.])", cell, re.I))


def milestones() -> list[tuple[str, str]]:
    out = []
    for study, parts in layout.STUDY_PARTS.items():
        for part in parts:
            for pattern in MILESTONES:
                for doc in sorted((ROOT / "docs" / part).glob(pattern)):
                    out.append((study, str(doc.relative_to(ROOT))))
    return out


def test_the_version_is_read_from_the_status_line_first():
    text = (
        "# Proposal\n\nDrafted (version 4); extended (version 5)\n\n*Status: draft, version 6.*\n"
    )
    assert stated_version(text) == "6"
    assert stated_version("# Codebook\n\n**Version:** 0.26 (lines). **Version 0.25**\n") == "0.26"
    assert stated_version("# Brief\n\nNo number here.\n") is None


def test_a_row_for_another_version_does_not_count():
    assert recorded("8", "v8, 2026-11-29; not sent. v7 was approved")
    assert recorded("6", "version 6, 2026-12-23")
    assert not recorded("9", "v8, 2026-11-29; v7 was approved on 2026-11-25")
    assert not recorded("0.26", "below 1.0; 0.22 in the text, 0.23 in records")
    assert not recorded("2", "v12, 2026-12-07")


@pytest.mark.parametrize(
    "study,document",
    [
        pytest.param(s, d, marks=pytest.mark.xfail(reason=KNOWN_OPEN[d], strict=True))
        if d in KNOWN_OPEN
        else (s, d)
        for s, d in milestones()
    ],
)
def test_each_milestone_version_has_a_row_in_the_decision_log(study, document):
    version = stated_version((ROOT / document).read_text())
    if version is None:
        pytest.skip("the document states no version in its first lines")
    row = status.document_status(ROOT, study).get(document)
    assert row, f"{document} (version {version}) has no row under '## Document status' in the log"
    assert recorded(version, row["version"]), (
        f"{document} says version {version}; the log records: {row['version'][:80]}"
    )


def test_there_are_milestones_to_check():
    assert len(milestones()) >= 4
