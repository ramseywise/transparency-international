"""The study's main tables: where each one is, which step writes it, and one way to read it.

Each table has one writer. A step reads the tables above it and writes only its own.

    table              file (data/processed/)          written by                     holds
    RAW                data/raw/cop-delegates/*.xlsx   UNFCCC, as downloaded          the lists of participants
    CLEANED            delegates.parquet               prepare.clean                  one row per list row, cleaned
    ORGS_CLEANED       organisations.parquet           prepare.clean                  one row per organisation (org_id)
    ADMITTED           admitted_ngos.csv               prepare.admitted_ngos          UNFCCC admitted observers
    WITH_REFERENCES    delegates_with_references.csv   prepare.badges                 CLEANED plus reference-list matches
    WORKING            delegates_working.csv           assemble.final_list, then       every matching, rule and evidence
                                                       assemble.final_enrich           column; rules/ and lookups/ add to it
    EVIDENCE           evidence.json                   assemble.delegates_share        stored pages and quotes per organisation
    DELEGATES          delegates.csv                   assemble.delegates_share        the condensed table every report
                                                                                      number is built from
    ORGANISATIONS      organisations.csv               report.organisations_sheet     one row per organisation and label set,
                                                                                      with every spelling as written

WORKING, DELEGATES, CLEANED and WITH_REFERENCES name people. ORGANISATIONS does not.

A module names a table as `tables.WORKING`, never as "data/processed/...". Read one with `tables.read`,
which keeps every value as text (an org_id or a sector code must not turn into a number).
"""

from pathlib import Path

import pandas as pd

from ti import layout

RAW = layout.STUDY / "data/raw/cop-delegates"
CLEANED = layout.DATA / "delegates.parquet"
ORGS_CLEANED = layout.DATA / "organisations.parquet"
ADMITTED = layout.DATA / "admitted_ngos.csv"
WITH_REFERENCES = layout.DATA / "delegates_with_references.csv"
WORKING = layout.DATA / "delegates_working.csv"
EVIDENCE = layout.DATA / "evidence.json"
DELEGATES = layout.DATA / "delegates.csv"
ORGANISATIONS = layout.DATA / "organisations.csv"
ONE_PASS_RECORDS = (
    layout.STUDY / "data" / "processed" / "one-pass" / "records"
)  # lookups.one_pass writes; rules.outside_kinds reads

NAMES_PEOPLE = (CLEANED, WITH_REFERENCES, WORKING, DELEGATES)


def read(path: Path, blanks: bool = False, **more) -> pd.DataFrame:
    """A CSV table as text. blanks=True turns missing values into "" (what most steps want)."""
    d = pd.read_csv(path, dtype=str, encoding="utf-8-sig", low_memory=False, **more)
    return d.fillna("") if blanks else d
