"""The cleaning scope is a parameter: "all" (194 delegations) or "eu" (the 28 EU nominators).

Synthetic workbooks only, except the last test, which compares with the real EU output when present.
"""

import pandas as pd
import pytest

from ti.studies.unfccc_delegates.prepare.clean import (
    EU_SCOPE,
    OUT,
    RAW,
    RAW_COLUMNS,
    run_cleaning,
    scope_files,
)
from ti.studies.unfccc_delegates.prepare.orgs import resolve_auto_merges

OTHERS = ["Brazil", "Morocco"]


def _row(nominator, name, org):
    return {
        "Nominated by": nominator,
        "Name": name,
        "Functional title": "Adviser",
        "Department": None,
        "Home organization": org,
        "Relation": None,
    }


def _workbook(path, extra_party=(), extra_overflow=()):
    """One Party row per EU nominator and per OTHERS, plus the extra rows."""
    party = [
        _row(n, f"Person {i}", f"Ministry of Testing {n}") for i, n in enumerate(EU_SCOPE + OTHERS)
    ]
    party += list(extra_party)
    overflow = [_row("Austria", "Person 0", "Ministry of Testing Austria")] + list(
        extra_overflow
    )  # D6 duplicate
    with pd.ExcelWriter(path) as xl:
        pd.DataFrame(party, columns=RAW_COLUMNS).to_excel(xl, sheet_name="Parties", index=False)
        pd.DataFrame(overflow, columns=RAW_COLUMNS).to_excel(
            xl, sheet_name="Party overflow", index=False
        )
    return path


def test_scope_files_names():
    assert scope_files("all")["delegates"] == "delegates.parquet"
    assert scope_files("all")["organisations"] == "organisations.parquet"
    assert scope_files("all")["stats"] == "cleaning_stats.json"
    assert scope_files("eu")["delegates"] == "delegates_eu.parquet"
    assert scope_files("eu")["merges"] == "proposed_merges_eu.csv"
    with pytest.raises(ValueError):
        scope_files("world")


def test_all_scope_keeps_every_row_badge_and_sheet_row(tmp_path):
    raw = _workbook(tmp_path / "raw.xlsx")
    stats = run_cleaning("all", out=tmp_path / "o", raw=raw)
    d = pd.read_parquet(tmp_path / "o" / "delegates.parquet")
    assert len(d) == stats["rows_in"] == len(EU_SCOPE) + len(OTHERS) + 1
    assert stats["rows_out_of_scope"] == 0
    assert set(OTHERS) <= set(d["nominated_by_clean"])
    # the overflow row keeps badge and sheet_row as in the raw sheet, and is flagged as a D6 duplicate
    ov = d[d["badge_type"] == "Party overflow"]
    assert list(ov["sheet_row"]) == [1] and bool(ov["dup_on_party_badge"].iloc[0])
    assert (
        d.groupby("badge_type")["sheet_row"]
        .apply(lambda s: list(s) == list(range(1, len(s) + 1)))
        .all()
    )
    assert (tmp_path / "o" / "organisations.parquet").exists() and (
        tmp_path / "o" / "cleaning_stats.json"
    ).exists()


def test_eu_scope_drops_other_delegations_and_uses_eu_names(tmp_path):
    raw = _workbook(tmp_path / "raw.xlsx")
    stats = run_cleaning("eu", out=tmp_path / "o", raw=raw)
    d = pd.read_parquet(tmp_path / "o" / "delegates_eu.parquet")
    assert set(d["nominated_by_clean"]) <= set(EU_SCOPE)
    assert stats["rows_out_of_scope"] == len(OTHERS)
    assert (tmp_path / "o" / "cleaning_stats_eu.json").exists()
    assert not (tmp_path / "o" / "delegates.parquet").exists()


def test_eu_org_ids_do_not_change_when_scope_widens(tmp_path):
    # A typo pair in Brazil would join two organisations that both have EU delegates (Portugal, Italy).
    a, b = "United Nations Development Program", "United Nations Development Programme"
    raw = _workbook(
        tmp_path / "raw.xlsx",
        extra_party=[
            _row("Portugal", "P1", a),
            _row("Italy", "P2", b),
            _row("Italy", "P3", b),
            _row("Brazil", "P4", a),
            _row("Brazil", "P5", b),
            # a non-EU typo pair, to show that merges outside the EU still happen
            _row("Morocco", "P6", "Climate Research Instituut Rabat"),
            _row("Morocco", "P7", "Climate Research Instituut Rabat"),
            _row("Brazil", "P8", "Climate Research Instituut Rabat"),
        ],
    )
    run_cleaning("eu", out=tmp_path / "eu", raw=raw)
    stats = run_cleaning("all", out=tmp_path / "all", raw=raw)
    e = pd.read_parquet(tmp_path / "eu" / "delegates_eu.parquet")
    al = pd.read_parquet(tmp_path / "all" / "delegates.parquet")
    m = e.merge(al, on=["badge_type", "sheet_row"], suffixes=("_eu", "_all"))
    assert len(m) == len(e)
    assert (m["row_id_eu"] == m["row_id_all"]).all()
    assert (m["org_id_eu"].fillna("") == m["org_id_all"].fillna("")).all()
    assert stats["auto_held_two_eu_orgs"] == 1  # the Brazil pair is held, not merged
    held = pd.read_csv(tmp_path / "all" / "merge_review_pending.csv")
    assert (held["decision"] == "proposed_not_merged").any()
    orgs_eu = pd.read_parquet(tmp_path / "eu" / "organisations_eu.parquet")
    assert set(orgs_eu["org_id"]) <= set(
        pd.read_parquet(tmp_path / "all" / "organisations.parquet")["org_id"]
    )


def test_priority_keeps_the_eu_organisation_as_survivor():
    pairs = pd.DataFrame(
        [{"country": "Brazil", "org_id_a": "a", "org_id_b": "b", "decision": "auto", "note": ""}]
    )
    sizes = {"a": 1, "b": 10}
    assert resolve_auto_merges(pairs.copy(), sizes) == {"a": "b"}
    assert resolve_auto_merges(pairs.copy(), sizes, {"a": 1}) == {"b": "a"}


@pytest.mark.skipif(
    not RAW.exists() or not (OUT / "delegates_eu.parquet").exists(), reason="real data not present"
)
def test_real_data_eu_org_ids_match_the_eu_wave_files(tmp_path):
    run_cleaning("all", out=tmp_path, raw=RAW)
    e = pd.read_parquet(OUT / "delegates_eu.parquet")  # the ids waves 1-5 refer to
    al = pd.read_parquet(tmp_path / "delegates.parquet")
    assert len(al) == 34809 and al["nominated_by_clean"].nunique() == 194
    m = e.merge(al, on=["badge_type", "sheet_row"], suffixes=("_eu", "_all"))
    assert len(m) == len(e) == 3821
    assert (m["org_id_eu"].fillna("") == m["org_id_all"].fillna("")).all()
    orgs_eu = pd.read_parquet(OUT / "organisations_eu.parquet")
    assert set(orgs_eu["org_id"]) <= set(
        pd.read_parquet(tmp_path / "organisations.parquet")["org_id"]
    )
