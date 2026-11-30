"""Abstained evidence records classified by code. Invented data only."""
import json

from analysis import code_classify as cc


def _ev(status="abstained", reason="nothing found", case="W9-001"):
    return {"case": case, "status": status, "status_reason": reason, "name_as_written": "Org X",
            "country": "Nowhere", "matched_entity": None, "table_org_id": "org_x"}


def test_nothing_found_is_evidence_insufficient():
    r = cc.classify(_ev())
    a = r["attributes"]
    assert all(a[k]["label"] == "unknown" and a[k]["rule"] == "U1"
               and a[k]["unknown_reason"] == "nothing found" for k in cc.ATTRIBUTES)
    assert a["unknown_class"]["label"] == "evidence_insufficient"
    assert all(a[c]["label"] == "not_applicable" for c in cc.CONFIDENCE)
    assert r["model"] == "code" and r["status"] == "abstained"


def test_several_entities_is_identity_unresolved():
    a = cc.classify(_ev(reason="could be several entities"))["attributes"]
    assert a["unknown_class"]["label"] == "identity_unresolved"


def test_attribute_set_matches_codebook_labels():
    labels = set(json.loads(cc.BASE.parents[2].joinpath("docs", "codebook.md").read_text()
                            .split("## 10.")[1].split("```json")[1].split("```")[0])["fields"])
    assert set(cc.ATTRIBUTES) | {"unknown_class"} | set(cc.CONFIDENCE) == labels


def test_not_abstained_or_odd_reason_goes_to_the_classifier():
    assert cc.classify(_ev(status="uncertain", reason="match in doubt")) is None
    assert cc.classify(_ev(reason="the site was slow")) is None


def test_run_never_overwrites_and_lists_the_rest(tmp_path, monkeypatch):
    monkeypatch.setattr(cc, "BASE", tmp_path)
    ev = tmp_path / "wave9" / "evidence"
    ev.mkdir(parents=True)
    for e in (_ev(case="W9-001"), _ev(case="W9-002"), _ev("confident", None, "W9-003")):
        (ev / f"{e['case']}.json").write_text(json.dumps(e))
    (tmp_path / "wave9" / "classified").mkdir()
    (tmp_path / "wave9" / "classified" / "W9-002.json").write_text("{}")
    written, left = cc.run(9)
    assert written == ["W9-001"] and left == ["W9-003"]
    assert (tmp_path / "wave9" / "classified" / "W9-002.json").read_text() == "{}"
