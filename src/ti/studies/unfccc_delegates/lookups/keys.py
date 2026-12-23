"""The key of a look-up, and the organisation behind it. Organisation names only, no people.

A key is the first twelve characters of a hash of the delegation and the normalised organisation
name, so the same organisation in the same delegation always has the same record file.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import pandas as pd

from ti import layout
from ti.studies.unfccc_delegates import tables
from ti.studies.unfccc_delegates.rules import name_rules as N
from ti.tools.web import records as store

ROOT = layout.STUDY
DIR = ROOT / "data" / "processed" / "one-pass"
HELD = DIR / "held_keys.json"


def key(delegation: str, organisation: str) -> str:
    return hashlib.sha1(f"{delegation}|{N.norm(organisation)}".encode()).hexdigest()[:12]


def pairs(working: Path | None = None) -> pd.DataFrame:
    """Each delegation and organisation as written in the final list (columns delegation, organisation):
    what `run` and `save` need to turn a key back into a search. No labels, no people."""
    w = tables.read(
        working or tables.WORKING, blanks=True, usecols=["Nominated by", "Home organization"]
    )
    w = w.rename(columns={"Nominated by": "delegation", "Home organization": "organisation"})
    return w[w["organisation"] != ""].drop_duplicates().reset_index(drop=True)


def find(orgs: pd.DataFrame, k: str) -> dict:
    """The organisation behind a key, from the whole table, so a rebuild never loses it."""
    for d, o in zip(orgs["delegation"], orgs["organisation"], strict=False):
        if key(d, o) == k:
            return {"key": k, "delegation": d, "organisation": o}
    raise SystemExit(f"no organisation with key {k}")


def held_keys(path: Path = HELD) -> set[str]:
    """Keys never sent to a web search until released (held_keys.json)."""
    return store.held_keys(path)
