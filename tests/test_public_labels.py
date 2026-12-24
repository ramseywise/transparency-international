"""Rule 7 as a check on what is published: no file under data/public/ names an organisation or a person
as fossil-linked unless the decision log records that version of the tables as approved.

`report/public_tables.py` writes a link only when `links_approved()` is true. This test reads the files
as they sit in the folder, so a file built by an older version of the code, edited by hand, or built with
the gate switched off is refused before it is committed (pre-commit runs the tests; so does GitHub, where
these files are tracked). It reads what the log says; it does not judge whether an approval is real.
"""

import csv
import json
import re

import pytest

from ti.studies.unfccc_delegates.report import public_tables as P

FILES = sorted(P.OUT.glob("*.csv"))
# "proposed neither, pending the tier 3 rule: finance" is not a link, so the word tier alone is not searched.
NAMES_A_LINK = re.compile(r"fossil[ _-]?link|\blink(ed)?,? tier", re.I)
# Only the label column is searched. Free text the lists and the web pages wrote (names, titles, the kind
# quote) is not a label of this study.

pytestmark = pytest.mark.skipif(not FILES, reason="no public tables in this copy")


def rows(path):
    with open(path, newline="", encoding="utf-8") as f:
        yield from csv.DictReader(f)


def test_no_fossil_link_is_published_without_an_approved_version():
    if P.links_approved():
        pytest.skip("the decision log records this version of the public tables as approved")
    found = {}
    for path in FILES:
        n = sum(
            1
            for r in rows(path)
            if NAMES_A_LINK.search(r.get("energy_category", ""))
            or (r.get("energy_category") == P.OPEN and any(r.get(c) for c in P.HIDDEN_WHEN_OPEN))
        )
        if n:
            found[path.name] = n
    assert not found, (
        f"rows that name or give away a fossil link, with no approved version in the decision log: {found}. "
        "Rebuild with report/public_tables.py, or record the approval under '## Document status'."
    )


def test_an_open_row_carries_no_sector_confidence_or_fossil_evidence():
    for path in FILES:
        for r in rows(path):
            if r.get("energy_category") != P.OPEN:
                continue
            assert r.get("energy_confidence", "") == "", path.name
            assert all(r.get(c, "") == "" for c in P.HIDDEN_WHEN_OPEN), path.name
            assert r.get("sector_code", P.OPEN) == P.OPEN, path.name


def test_run_record_states_the_version_and_whether_links_are_approved():
    run = json.loads((P.OUT / "run.json").read_text())
    assert run["version"] == P.VERSION
    assert run["fossil_links_approved"] == P.links_approved()
    assert run["provisional"] is not run["fossil_links_approved"]
    if not run["fossil_links_approved"]:
        assert run["organisations_with_a_fossil_link_shown"] == 0
