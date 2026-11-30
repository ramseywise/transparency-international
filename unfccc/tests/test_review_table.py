import json

from analysis import review_table as R

BASE = {c: "" for c in R.COLS} | {"case": "X1", "identity_status": "identified"}


def test_evidence_level_prefers_the_exact_quote_then_the_strongest_item():
    ev = {"evidence": [{"source_url": "u", "quote": "a", "level": 3, "source_type": "news"},
                       {"source_url": "u", "quote": "b", "level": 1, "source_type": "own site"}]}
    assert R.evidence_level(ev, "u", "a") == ("3", "news")
    assert R.evidence_level(ev, "u", "other") == ("1", "own site")
    assert R.evidence_level(ev, "elsewhere", "a") == ("", "")
    assert R.evidence_level(ev, None, None) == ("", "")


def test_identity_reads_both_record_formats():
    assert R.identity({"status": "identified", "status_note": "n"}) == ("identified", "n")
    old = {"status_by_source": {"web": "found", "registry": "none"}, "notes": "0.13"}
    assert R.identity(old) == ("web: found; registry: none", "0.13")
    assert R.identity({}) == ("", "")


def test_schema_check_distinguishes_unchecked_from_no_check_file():
    verify = {"records": {"X1": {"classified": ["rule K9 not in codebook"]}, "X2": {}}}
    assert R.schema_issues(verify, "X1") == "classified: rule K9 not in codebook"
    assert R.schema_issues(verify, "X3") == "not checked"
    assert R.schema_issues({}, "X1") == ""


def test_attribute_rows_keep_inferred_value_beside_label_and_compare_run_two():
    rec = {"attributes": {
        "kind": {"label": "business", "rule": "K2", "confidence": "high", "source_url": "u",
                 "quote": "a", "inferred": {}},
        "utility": {"label": "unknown", "unknown_reason": "no page", "inferred": {
            "label": "no", "basis": "proxy", "rule": "U1", "confidence": "low",
            "from_attribute": "sector"}}}}
    ev = {"evidence": [{"source_url": "u", "quote": "a", "level": 2, "source_type": "registry"}]}
    second = {"attributes": {"kind": "business", "utility": {"label": "yes"}}}  # Germany: plain str
    cites = {("X1", "kind"): "supports: ok"}
    rows = {r["attribute"]: r for r in R.attribute_rows(BASE, rec, ev, second, cites, None)}
    k, u = rows["kind"], rows["utility"]
    assert (k["label"], k["evidence_level"], k["runs_agree"], k["citation_check"]) == \
        ("business", "2", "yes", "supports: ok")
    assert u["label"] == "unknown" and u["inferred_label"] == "no"      # never over the original
    assert (u["inferred_basis"], u["inferred_from"], u["runs_agree"]) == ("proxy", "sector", "no")


def test_unclassified_case_still_gets_its_identity_row():
    ev = {"searches": [{"query": "q1"}, "q2"],
          "evidence": [{"source_url": "u", "page": "p", "quote": "a", "level": 4, "date": "d"}]}
    rows = R.evidence_rows(BASE, ev, classified=False)
    assert rows[0]["attribute"] == "identity (web search)"
    assert rows[0]["unknown_reason"] == "not sent to the classifier"
    assert rows[0]["quote"] == "2 searches: q1; q2"
    assert rows[1]["attribute"] == "evidence item" and rows[1]["evidence_level"] == "4"
    assert set(rows[0]) == set(R.COLS)


def test_person_lookups_carry_employer_and_source_but_no_names(tmp_path):
    d = tmp_path / "person-lookup"
    d.mkdir()
    (d / "PL1.json").write_text(json.dumps({
        "case": "PL1", "person": "Jane Example", "same_person_basis": "Jane Example works at",
        "employer_found": "Acme", "source_url": "u", "quote": "Acme staff", "status": "found"}))
    (d / "verify.json").write_text(json.dumps({"records": {}}))
    rows = R.lookup_rows(tmp_path, "run", "", lambda r: "Luxembourg")
    assert len(rows) == 1 and rows[0]["label"] == "Acme"
    assert "Jane Example" not in json.dumps(rows)


def test_admitted_match_is_a_registration_row_only():
    ref = {"admitted_match": "name", "admitted_constituency": "Environmental",
           "admitted_official_name": "Example Fund", "admitted_rows_with_this_name": "2",
           "admitted_matched_spelling": "Example Fund", "admitted_country": "Luxembourg"}
    (row,) = R.admitted_rows(BASE, ref)
    assert row["made_by"] == "code (name match: name)" and row["label"] == "Environmental"
    assert row["inferred_label"] == "" and "G2" in row["rule"]
    assert row["unknown_reason"] == "2 list rows share this name"
    assert R.admitted_rows(BASE, None) == []
