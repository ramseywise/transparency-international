import pandas as pd

from analysis import final_dataset as F
from analysis import wave_progress as WP


def attrs(link="unknown", **tiers):
    a = {t: {"label": "unknown"} for t in WP.TIERS}
    for t, v in tiers.items():
        a[t] = v if isinstance(v, dict) else {"label": v}
    a["fossil_link_kind"] = {"label": link}
    a["kind"] = {"label": "business_and_commercial", "rule": "K3", "confidence": "high"}
    return a


def test_fossil_established_names_tiers():
    assert F.fossil(attrs(tier_1="met", tier_2A="met")) == ("tier", "tier_1 + tier_2A",
                                                            "established")


def test_fossil_inferred_keeps_basis():
    a = attrs(tier_2B_O={"label": "unknown", "inferred": {"label": "met", "basis": "proxy"}})
    assert F.fossil(a) == ("tier", "tier_2B_O", "proxy")


def test_fossil_none_and_unknown_kept_apart():
    assert F.fossil(attrs(link="no_link"))[0] == "none found"
    assert F.fossil(attrs())[0] == "unknown"


def test_sheet_rows_counts_overflow_duplicate_once(tmp_path):
    p = tmp_path / "raw.csv"
    pd.DataFrame({"sheet": ["Parties", "Party overflow", "Party overflow"],
                  "Name": ["Ann Lee", "Ann Lee", "Bo Kim"],
                  "Nominated by": ["X", "X", "X"],
                  "Home organization": ["Ministry", "Ministry", "Oil Co"]}).to_csv(p, index=False)
    d = F.sheet_rows(p)
    assert list(d["sheet_row"]) == [1, 1, 2]
    assert list(d["counted_once"]) == [True, False, True]


def entry(case, classified, version, wave, model="m"):
    return {"case": case, "classified": classified, "codebook_version": version, "wave": wave,
            "model": model,
            "_input": {"org_id": "", "nominated_by": ["X"], "name": "Oil Co",
                       "other_spellings": ["Oil Company"]}}


def test_case_index_prefers_classified_then_latest_version():
    e = {"a": entry("a", True, "0.17", 6), "b": entry("b", True, "0.21", 7),
         "c": entry("c", False, "", 9)}
    _, by_key = F.case_index(e)
    assert by_key[("X", F.N.norm("Oil Co"))] == "b"
    assert by_key[("X", F.N.norm("Oil Company"))] == "b"


def test_label_from_record_carries_version_and_model():
    row = {"Home organization": "Oil Co", "Functional title": "", "Nominated by": "X"}
    e = {"case": "W6-1", "classified": True, "codebook_version": "0.21", "model": "sonnet",
         "run_date": "2026-11-29", "business_sector": {"sector_group": "B"},
         "kind": {"label": "business_and_commercial", "confidence": "high", "rule": "K3"},
         "fossil": {"result": "tier", "tiers": "tier_1", "basis": "established"}}
    lab = F.label(row, e)
    assert (lab["org_fossil_tiers"], lab["codebook_version"], lab["model"]) == (
        "tier_1", "0.21", "sonnet")
    assert lab["label_source"] == "organisation search" and lab["next_step"] == ""


def test_label_unknown_for_excluded_kind_is_not_searched():
    row = {"Home organization": "Ministry of Health", "Functional title": "", "Nominated by": "X"}
    e = {"case": "W6-2", "classified": True, "codebook_version": "0.21", "model": "sonnet",
         "run_date": "", "business_sector": {},
         "kind": {"label": "public_sector", "confidence": "high", "rule": "K1"},
         "fossil": {"result": "unknown", "tiers": "", "basis": ""}}
    assert F.label(row, e)["org_fossil_result"] == "not searched"


def test_label_evidence_without_record_says_classify():
    row = {"Home organization": "Oil Co", "Functional title": "", "Nominated by": "X"}
    lab = F.label(row, {"case": "W7-3", "classified": False})
    assert lab["case"] == "W7-3" and lab["next_step"] == "classify from stored evidence"
    assert lab["codebook_version"] == ""


def test_organisations_kind_totals_match_delegates():
    """Delegates of one organisation with different labels stay apart (review N-S3)."""
    base = {c: "" for c in F.ORG_COLS if c not in ("delegation", "organisation", "other_spellings",
                                                  "party", "overflow", "delegates")}
    rows = [dict(base, delegation="X", case="", badge="Party", counted_once=True,
                 **{"Home organization": "Acme Ltd"}, org_kind=k, label_source=s)
            for k, s in (("business_and_commercial", "record"), ("business_and_commercial", "record"),
                         ("public_sector", "name rule"))]
    o = F.organisations(pd.DataFrame(rows))
    by_kind = o.groupby("org_kind")["delegates"].sum().to_dict()
    assert by_kind == {"business_and_commercial": 2, "public_sector": 1}
    assert o["delegates"].sum() == 3


def test_counted_kind_uses_role_only_without_organisation():
    full = pd.DataFrame({
        "org_kind": ["public_sector", "", "", "unknown"],
        "label_source": ["name rule K1", "no organisation given", "no organisation given",
                         "organisation search"],
        "role_kind": ["", "business_and_commercial", "", ""]})
    out = F.counted_kind(full)
    assert out["kind_counted"].tolist() == ["public_sector", "business_and_commercial", "", ""]
    assert out["kind_counted_from"].tolist()[:2] == ["name rule", "role rule (title or department)"]
    assert out["org_kind"].tolist() == full["org_kind"].tolist()


def test_link_status_follows_codebook_6_3_not_the_copied_evidence_status():
    def rec(label, status="confident", reason=None, **conf):
        a = {"fossil_link_kind": {"label": label, "confidence": conf.get("link"),
                                  "unknown_reason": reason}}
        for k in ("identity", "activity", "rule"):
            a[f"{k}_confidence"] = {"label": conf.get(k, "high"), "confidence": conf.get(k, "high")}
        return {"status": status, "attributes": a}
    assert F.link_status(rec("unknown", reason="description partial")) == "abstained"
    assert F.link_status(rec("unknown", reason="lookup failed")) == "failed"
    assert F.link_status(rec("unknown", status="failed")) == "failed"
    assert F.link_status(rec("none_established", link="low")) == "confirmed negative"
    assert F.link_status(rec("own_operations", link="high")) == "confident"
    assert F.link_status(rec("own_operations", link="high", activity="medium")) == "uncertain"


def test_label_kind_from_register_when_no_other_source(monkeypatch):
    """Wikidata kind (register_prepass) fills only a kind left open; low, labelled as a register."""
    row = {"Home organization": "Some Unnamed Body", "Functional title": "", "Nominated by": "X",
           "delegation": "X"}
    key = f"X||{F.N.norm('Some Unnamed Body')}"
    monkeypatch.setattr(F, "_REF", {"orgs": {}, "persons": {}})
    monkeypatch.setattr(F, "_REG", {key: {"key": key, "kind": "public_sector",
                                          "url": "https://www.wikidata.org/wiki/Q1"}})
    lab = F.label(row, None)
    assert lab["label_source"].startswith("register: Wikidata")
    assert (lab["org_kind"], lab["org_kind_confidence"], lab["next_step"]) == (
        "public_sector", "low", "")
    biz = {key: {"key": key, "kind": "business_and_commercial", "url": "u"}}
    monkeypatch.setattr(F, "_REG", biz)
    assert F.label(row, None)["next_step"] == "organisation search: fossil"


def test_loose_key_ignores_order_brackets_and_legal_words():
    assert F.loose("Ministry of Environment (MoE)") == F.loose("environment ministry of")
    assert F.loose("The Example Co. Ltd") == F.loose("example")


def test_loose_index_drops_ambiguous_keys():
    exact = {("X", "acme ltd"): "A", ("X", "acme"): "A", ("X", "beta ltd"): "B",
             ("X", "the beta"): "C"}
    idx = F.loose_index(exact)
    assert idx[("X", "acme")] == "A"
    assert ("X", "beta") not in idx


def test_status_columns_unknown_versus_not_applicable():
    t = pd.DataFrame({
        "kind_counted": ["business_and_commercial", "business_and_commercial", "public_sector",
                         "", "business_and_commercial"],
        "org_business_sector": ["energy", "", "", "", "finance"],
        "org_fossil_result": ["tier", "unknown", "", "", "none found"],
        "org_fossil_tiers": ["tier_1", "", "", "", ""]})
    s = F.with_status(t)
    assert list(s["kind_final"]) == ["business_and_commercial"] * 2 + ["public_sector", "unknown",
                                                                       "business_and_commercial"]
    assert s["sector_final"].tolist()[:2] == ["energy", "unknown"]
    assert pd.isna(s["sector_final"][2]) and s["sector_final"][3] == "unknown"
    assert s["fossil_final"].tolist()[0] == "tier: tier_1"
    assert s["fossil_final"][1] == "unknown" and pd.isna(s["fossil_final"][2])
    assert s["fossil_final"][3] == "unknown" and s["fossil_final"][4] == "none found"


def test_record_column_is_search_entry_or_label_note():
    import json
    orgs = pd.DataFrame({
        "case": ["W1-001", None], "label_source": ["organisation search", "name rule N-BUS"],
        "org_kind": ["business_and_commercial", "business_and_commercial"],
        "org_kind_rule": ["2.1", "N-BUS"], "org_kind_confidence": ["high", "low"],
        "next_step": ["", "organisation search: fossil"]})
    entries = {"W1-001": {"case": "W1-001", "evidence": [{"source_url": "u", "quote": "q"}],
                          "_input": {"name": "x"}}}
    rec = [json.loads(s) for s in F.with_records(orgs, entries)["record"]]
    assert rec[0]["searched"] and rec[0]["evidence"][0]["quote"] == "q"
    assert "_input" not in rec[0]
    assert rec[1] == {"searched": False, "label_source": "name rule N-BUS",
                      "kind": {"label": "business_and_commercial", "rule": "N-BUS",
                               "confidence": "low"},
                      "next_step": "organisation search: fossil"}


def test_with_queue_researcher_or_open_only_for_unknown():
    o = pd.DataFrame({
        "fossil_final": ["unknown", "unknown", "unknown", "unknown", "none found"],
        "kind_final": [F.BUSINESS, F.BUSINESS, F.BUSINESS, "unknown", F.BUSINESS],
        "case": ["W1-1", "W1-2", "", "", "W1-3"],
        "next_step": ["", "classify from stored evidence", "", "", ""],
        "org_queue": ["researcher: approve rule R-NF", "", "", "", "researcher: x"],
    })
    q = F.with_queue(o)["researcher_queue"].tolist()
    assert q == ["researcher: approve rule R-NF", "open: classify from stored evidence (agent run)",
                 "open: never searched (kind by name rule only)",
                 "open: kind unknown, needs a search", ""]
