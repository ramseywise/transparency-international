from analysis import review_table as R
from analysis import review_workbook as W


def _row(attribute, **kw):
    return {c: "" for c in R.COLS} | {"case": "V1", "org_id": "o1", "attribute": attribute,
                                      "identity_status": "confident", "schema_check": "passed",
                                      "made_by": "classifier"} | kw


def test_level_names_the_letter():
    assert W.level("5") == "5 (E)" and W.level("1") == "1 (A)" and W.level("") == ""


def test_validation_statuses():
    assert W.validation([_row("identity (web search)")])[0] == "not_classified"
    bad = [_row("kind", label="business", schema_check="a | b")]
    assert W.validation(bad) == ("invalid",
                                 "format problem: a (+1 more) (see record_json, schema_check)")
    unchecked = [_row("kind", label="public_sector", evidence_level="1",
                      schema_check="could not check")]
    assert W.validation(unchecked) == ("valid_with_warnings", "format not checked")
    assert W.validation([_row("kind", label="public_sector", evidence_level="1")]) == ("valid", "")
    status, note = W.validation([_row("kind", label="business", evidence_level="5"),
                                 _row("state_ownership", label="unknown", evidence_level="5")])
    assert status == "valid_with_warnings" and note == "rests on level E only: kind"


def test_evidence_links_item_to_citing_attributes_and_keeps_inferred_beside_label():
    rows = [_row("evidence item", made_by="code", source_url="u", quote="q", evidence_level="5"),
            _row("kind", label="business", source_url="u", quote="q", confidence="low"),
            _row("tier_1", label="unknown", inferred_label="not_met", inferred_basis="proxy",
                 inferred_from="kind", inferred_rule="P2", inferred_confidence="low")]
    item, inf = W.evidence(rows)
    assert item["dimension"] == "kind" and item["evidence_level"] == "5 (E)"
    assert item["human_review_required"] == "yes"          # level E backs a label
    assert "the label itself stays unknown" in inf["claim"]
    assert inf["inference_type"] == "proxy from kind (rule P2)"


def test_identity_status_takes_the_last_search():
    assert W.identity_status("confident") == "confident"
    assert W.identity_status("G06 first lookup: uncertain; top-up G06.json: abstained") \
        == "abstained"
    assert W.identity_status("") == "not recorded"


def test_fossil_label_for_activity_without_tier():
    by = {"fossil_summary": {"label": "unknown"}, "tier_1_any_activity": {"label": "met"}}
    assert W.fossil(by)[0] == "unknown (fossil activity found, tier not settled)"


def test_delegates_link_to_their_organisation(tmp_path):
    from openpyxl import load_workbook
    org = {"org_id": "o1", "org_canonical_name": "A", "needs_review": "no"}
    d = [{"org_id": "o1", "Name": "x"}, {"org_id": "", "Name": "y"}]
    W.write(tmp_path / "w.xlsx", d, [org])
    wb = load_workbook(tmp_path / "w.xlsx")
    assert wb.sheetnames == ["Delegates", "Organisations"]
    link = wb["Delegates"].cell(2, W.DELEGATE_COLS.index("org_id") + 1).hyperlink
    assert link.location == "Organisations!A2" or link.target.endswith("Organisations!A2")
    assert wb["Delegates"].cell(3, W.DELEGATE_COLS.index("org_id") + 1).hyperlink is None


def test_sector_only_for_business_and_fossil_names_met_tiers():
    biz = {"kind": {"label": "business_and_commercial"},
           "sector_group": {"label": "49-53", "rule": "50.20", "confidence": "medium"}}
    label, conf, meta = W.sector(biz)
    assert label.endswith("(NACE 50.20)") and conf == "medium" and meta["nace_code"] == "50.20"
    assert W.sector({"kind": {"label": "public_sector"}})[:2] == ("nan", "nan")
    assert W.sector({"kind": {"label": "unknown"}})[:2] == ("null", "null")
    assert W.sector({"kind": {"label": "business_and_commercial"}})[:2] == ("null", "null")
    label, _ = W.fossil({"fossil_summary": {"label": "tier:established"},
                         "tier_1": {"label": "met"}, "tier_3": {"label": "not_met"}})
    assert label == "fits a tier: definitive evidence (tier_1)"
    assert W.fossil({})[0] == "unknown"


def test_json_nests_delegates_under_their_organisation(tmp_path):
    import json
    org = {c: "" for c in W.ORG_COLS} | {"org_id": "o1", "kind_json": '{"label": "x"}'}
    row = {c: "" for c in W.DELEGATE_COLS}
    d = [row | {"org_id": "o1", "Name": "a"}, row | {"org_id": "o2", "needs_review": "no result yet"}]
    W.write_json(tmp_path / "w.json", d, [org])
    out = json.loads((tmp_path / "w.json").read_text())
    assert out["organisations"][0]["kind_json"] == {"label": "x"}
    assert [p["Name"] for p in out["organisations"][0]["delegates_in_list"]] == ["a"]
    assert out["delegates_without_result"][0]["why"] == "no result yet"
