"""Which organisations to look up. Both rules were written against a table that is no longer made.

  queue           business, fossil result still unknown, largest delegate count first, down to
                  MIN_DELEGATES (the rest is too small to matter)
  never_searched  named bodies of unknown kind that no search has covered

The functions are kept and tested; the two commands that ran them stop with NO_QUEUE_TABLE.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from ti.studies.unfccc_delegates import tables
from ti.studies.unfccc_delegates.lookups.keys import key
from ti.studies.unfccc_delegates.rules import name_rules as N

# `queue` and `never-searched` were written against outputs/final/organisations_PROVISIONAL.csv: one row per
# organisation within a delegation, with kind_final, fossil_final, sector_final, case and next_step. The step
# that wrote it was removed and no current table has those columns, so the two commands stop with this
# message instead of guessing a mapping: which organisations are queued is a sample definition (rule 9).
NO_QUEUE_TABLE = (
    "The '{0}' command cannot run: it reads the organisation-within-delegation table of the earlier "
    "pipeline (outputs/final/organisations_PROVISIONAL.csv: kind_final, fossil_final, case, next_step), "
    "which is no longer written. The saved queues in data/processed/one-pass/ (inputs.json, "
    "never_searched_inputs.json) still work with 'run'. To build a new queue, its rule has to be restated "
    "on data/processed/delegates_working.csv and logged in decisions.md first."
)
BUSINESS = "business_and_commercial"
MIN_DELEGATES = 2
# A search cannot change these: banks are set from the bank table, with no paid search
# (decisions 2026-11-30); consultancies are "not assessed by rule" (2026-12-02).
SKIP_SECTORS = ("64-66", "70.2")


def queue(orgs: pd.DataFrame, min_delegates: int = MIN_DELEGATES) -> pd.DataFrame:
    """Business organisations whose fossil result is unknown, largest first."""
    n = pd.to_numeric(orgs["delegates"], errors="coerce").fillna(0).astype(int)
    skip = (
        orgs["sector_final"].isin(SKIP_SECTORS)
        if "sector_final" in orgs
        else pd.Series(False, index=orgs.index)
    )
    # business by name only, after a search that did not identify the body (ti.studies.unfccc_delegates.rules.not_a_body)
    named = (
        orgs["kind_inferred"].fillna("") != ""
        if "kind_inferred" in orgs
        else pd.Series(False, index=orgs.index)
    )
    q = orgs[
        (orgs["kind_final"] == BUSINESS)
        & (orgs["fossil_final"] == "unknown")
        & (n >= min_delegates)
        & ~skip
        & ~named
    ].assign(delegates=n)
    q = q.sort_values(["delegates", "delegation", "organisation"], ascending=[False, True, True])
    q = q.assign(key=[key(d, o) for d, o in zip(q["delegation"], q["organisation"], strict=False)])
    return q[["key", "delegation", "organisation", "delegates"]].drop_duplicates("key")


def never_searched(orgs: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(queue, left out): named bodies of unknown kind that no search has covered, largest first,
    down to one delegate. Left out: placeholders and country names, which suit a person search."""
    o = orgs.fillna("")
    q = o[
        (o["kind_final"] == "unknown")
        & (o["case"] == "")
        & (o["next_step"] == "organisation search: kind")
    ]
    q = q.assign(
        delegates=pd.to_numeric(q["delegates"], errors="coerce").fillna(0).astype(int),
        key=[key(d, n) for d, n in zip(q["delegation"], q["organisation"], strict=False)],
    )
    q = q.sort_values(["delegates", "delegation", "organisation"], ascending=[False, True, True])
    q = q.drop_duplicates("key")[["key", "delegation", "organisation", "delegates"]]
    countries = {N.norm(d) for d in o["delegation"]}
    place = pd.Series(
        [
            bool(N.is_placeholder(n) or N.is_place(n, d) or N.norm(n) in countries)
            for d, n in zip(q["delegation"], q["organisation"], strict=False)
        ],
        index=q.index,
        dtype=bool,
    )
    return q[~place], q[place]


def todo(q: pd.DataFrame, records: Path = tables.ONE_PASS_RECORDS) -> pd.DataFrame:
    return q[[not (records / f"{k}.json").exists() for k in q["key"]]]
