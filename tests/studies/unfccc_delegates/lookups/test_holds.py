"""A record a person has still to review is used nowhere (held_for_review.json), whoever reads it.

Before 2026-12-24 the hold was applied in one place (`records.columns`); the open-business call, the
open look-ups, the final enrichment and the EU earlier years read the folder as stored. Now every reader
of a result goes through `records.reviewed` or `held_for_review`, and the last test here fails when a
new module reads results through the plain loader.
"""

import json
import re
from pathlib import Path

from ti.studies.unfccc_delegates.lookups import one_pass as OP
from ti.studies.unfccc_delegates.lookups import open_call as C
from ti.studies.unfccc_delegates.lookups import open_lookups as L
from ti.studies.unfccc_delegates.lookups import public_records as PR
from ti.studies.unfccc_delegates.lookups import records as REC

STUDY = Path(REC.__file__).resolve().parents[1]


def folder(tmp_path, records, held, name="records"):
    d = tmp_path / name
    d.mkdir(parents=True, exist_ok=True)
    for k, r in records.items():
        (d / f"{k}.json").write_text(json.dumps({"key": k, **r}))
    (tmp_path / "held_for_review.json").write_text(json.dumps(held))
    return d


def rec(fossil="tier_1"):
    return {"kind": L.BIZ, "fossil": fossil, "check": OP.ON_PAGE, "identified": "yes"}


def test_reviewed_drops_a_held_record_and_blanks_a_held_fossil_result(tmp_path):
    d = folder(
        tmp_path,
        {"a": rec(), "b": rec(), "c": rec(), "d": rec()},
        {"a": "all", "b": "fossil", "d": "?"},
    )
    got = REC.reviewed(d)
    assert set(got) == {"b", "c"}  # an unknown hold value is not a release
    assert got["b"]["fossil"] == "unknown" and got["c"]["fossil"] == "tier_1"
    assert set(REC.load(d)) == {"a", "b", "c", "d"}  # the stored records are untouched


def test_a_folder_elsewhere_is_read_with_the_main_hold_file(tmp_path):
    main = folder(tmp_path / "main", {"a": rec()}, {"a": "all"})
    other = folder(tmp_path / "other", {"a": rec()}, {}, name="eu-records")
    assert set(REC.reviewed(other)) == {"a"}
    assert REC.reviewed(other, REC.holds(main)) == {}


def test_the_open_business_call_does_not_see_held_records(tmp_path, monkeypatch):
    d = folder(
        tmp_path, {"a": rec("none_found"), "b": rec("none_found")}, {"a": "all", "b": "fossil"}
    )
    monkeypatch.setattr(C.P, "DIR", tmp_path)
    monkeypatch.setattr(C.P, "RECORDS", d)
    first, second = C.records()
    assert set(first) == {"b"} and first["b"]["fossil"] == "unknown" and second == {}


def test_a_held_record_is_not_in_the_public_copy(tmp_path):
    d = folder(tmp_path, {"a": rec(), "b": rec(), "c": rec()}, {"a": "all", "b": "fossil"})
    for k in "abc":
        r = json.loads((d / f"{k}.json").read_text())
        (d / f"{k}.json").write_text(json.dumps({**r, "organisation": f"Body {k} Ltd"}))
    delegates = tmp_path / "delegates.csv"
    delegates.write_text("Name\n")
    out = tmp_path / "public.jsonl"
    PR.run(d, delegates, tmp_path / "none.json", out, tmp_path / "withheld.csv")
    assert [json.loads(line)["key"] for line in out.read_text().splitlines()] == ["c"]
    assert (tmp_path / "withheld.csv").read_text().count("held for a person") == 2


# file -> how often it may call the plain loader on a record folder, and why that is safe
PLAIN_LOADS = {
    "lookups/records.py": 0,
    "lookups/open_call.py": 3,  # wrapped in held_for_review before it returns (tested above)
    "report/eu_earlier_lookup.py": 4,  # which keys have a record; no result is read
    "report/eu_over_time.py": 1,  # the organisation name searched; no result is read
}
PLAIN = re.compile(r"\b\w+\.load\(\s*(?:\w+\.)?(?:RECORDS|DIR\b)")


def test_no_module_reads_results_through_the_plain_loader():
    found = {}
    for path in sorted(STUDY.rglob("*.py")):
        n = len(PLAIN.findall(path.read_text()))
        name = str(path.relative_to(STUDY))
        if n != PLAIN_LOADS.get(name, 0):
            found[name] = n
    assert not found, (
        f"plain record loads that are not on the list: {found}. Read results with records.reviewed(), "
        "or add the file to PLAIN_LOADS with the reason no result is read."
    )
