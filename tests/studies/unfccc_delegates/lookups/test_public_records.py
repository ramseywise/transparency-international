"""The public copy of the look-up records: held keys, person-like organisations and records that contain a
participant's name are withheld; the withheld list never carries the name. All names here are made up."""

import csv
import json

from ti.studies.unfccc_delegates.lookups import public_records as pr


def _record(
    key, organisation="Acme Energy Ltd", quote="Acme Energy is an oil company.", note="", **extra
):
    return {
        "key": key,
        "delegation": "Testland",
        "organisation": organisation,
        "identified": "yes",
        "kind": "business_and_commercial",
        "sector": "oil",
        "fossil": "tier_1",
        "renewable": "no",
        "url": "https://acme.example/about",
        "quote": quote,
        "note": note,
        "check": "found",
        "model": "m",
        "client": "c",
        "codebook_version": "0.22",
        "date": "2026-12-03",
        "expert_checked": "no",
        **extra,
    }


def _setup(tmp_path):
    records = tmp_path / "records"
    records.mkdir()
    rows = [
        _record("k1"),
        _record("k2", organisation="Self-employed"),
        _record("k3", quote="Zorbana Quillfeather-Ostrava, CEO of Acme, said"),
        _record("k4", note="match rests on Dr. Ilse Mårtenström's profile"),
        _record("k5"),
        _record("k6", first_lookup={"note": "the page names Quint Varnell"}),
        _record("k7", organisation="Varnell Holdings"),  # one word of a name is not a match
    ]
    for r in rows:
        (records / f"{r['key']}.json").write_text(json.dumps(r))
    delegates = tmp_path / "delegates.csv"
    with delegates.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["badge", "name", "organization"])
        w.writerow(["Party", "Ms. Zorbana Quillfeather-Ostrava", "Acme"])
        w.writerow(["Party", "H.E. Mr. Ilse Martenstrom", "Ministry"])
        w.writerow(["Party", "Varnell, Quint", "Ministry"])
    held = tmp_path / "held.json"
    held.write_text(
        json.dumps(
            {"date": "x", "note": "x", "held": [{"key": "k5", "reason": "r", "release": "never"}]}
        )
    )
    return records, delegates, held


def test_name_forms_strip_honorifics_and_keep_two_words():
    assert pr.name_forms("H.E. Mr. Ilse Mårtenström") == {"ilse martenstrom"}
    assert pr.name_forms("Varnell, Quint") == {"varnell quint", "quint varnell"}
    assert pr.name_forms("Mr. Cher") == set()


def test_run_withholds_and_writes_no_names(tmp_path):
    records, delegates, held = _setup(tmp_path)
    out, withheld = tmp_path / "public" / "records.jsonl", tmp_path / "withheld.csv"
    counts = pr.run(records, delegates, held, out, withheld)

    public = [json.loads(line) for line in out.read_text().splitlines()]
    assert [r["key"] for r in public] == ["k1", "k7"]
    rows = {r["key"]: r for r in csv.DictReader(withheld.open())}
    assert rows["k2"]["reason"] == "organisation reads like a person"
    assert rows["k3"]["fields"] == "quote"
    assert rows["k4"]["fields"] == "note"
    assert rows["k5"]["reason"] == "held key: never sent"
    assert rows["k6"]["fields"] == "first_lookup.note"
    text = withheld.read_text().casefold()
    assert "quillfeather" not in text and "varnell" not in text and "martenstrom" not in text
    assert counts == {**counts, "records": 7, "public": 2, "withheld": 5}
