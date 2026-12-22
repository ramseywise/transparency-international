import json

import pandas as pd
import pytest

from analysis import fossil_detail as F


def attr(label="unknown", **kw):
    return {"label": label, "rule": kw.pop("rule", None), "confidence": kw.pop("confidence", None),
            "source_url": kw.pop("source_url", None), "quote": kw.pop("quote", None),
            "unknown_reason": kw.pop("unknown_reason", None), "inferred": kw.pop("inferred", None)}


def record(**over):
    a = {t: attr() for t in F.TIERS}
    a |= {"tier_1_any_activity": attr(), "utility": attr(),
          "fossil_link_kind": attr(unknown_reason="description partial")}
    a |= over
    return a


P1_NO = {"label": "no", "rule": "P1", "basis": "limited_evidence", "confidence": "medium",
         "source_url": "https://reg.example/1", "quote": "activity: software"}


def test_headline_order_and_2bs_version():
    assert F.headline(["tier_2A", "tier_2B_O"]) == "2A"
    assert F.headline(["tier_1", "tier_2A"]) == "1"
    assert F.headline(["tier_2B_S"]) == "outside this order"
    assert F.headline(["tier_2B_S"], "2B-S") == "2B-S"
    assert F.headline([]) == ""


def test_met_uses_strict_label_only():
    a = record(tier_1=attr(inferred={"label": "met", "rule": "P1"}), tier_2A=attr("met"))
    assert F.met(a) == ["tier_2A"]


def test_infer_p1_utility_no_fills_tier_2_beside_unknown():
    a = record(utility=attr(inferred=P1_NO))
    out = F.infer(a, "0.17")
    assert set(out) == set(F.TIER_2)
    v = out["tier_2A"]
    assert v["label"] == "not_met" and v["rule"].startswith("P1") and v["basis"] == "limited_evidence"
    assert v["confidence"] == "medium" and v["source_url"] == P1_NO["source_url"]
    assert "tier_1" not in out
    assert a["tier_2A"]["label"] == "unknown" and a["tier_2A"]["inferred"] is None  # not changed


def test_infer_never_raises_confidence_or_overwrites():
    a = record(utility=attr(inferred=P1_NO | {"confidence": "high"}),
               tier_2B_S=attr(inferred={"label": "met", "rule": "x"}), tier_2B_O=attr("met"))
    out = F.infer(a, "0.17")
    assert set(out) == {"tier_2A"} and out["tier_2A"]["confidence"] == "medium"


def test_infer_strict_no_from_017_but_not_016():
    a = record(utility=attr("no", rule="S1", confidence="high", source_url="u", quote="q"))
    assert F.infer(a, "0.17")["tier_2A"]["basis"] == "established"
    assert F.infer(a, "0.16") == {}
    assert F.infer(record(), "0.17") == {}
    assert F.infer(record(utility=attr("yes")), "0.17") == {}


def test_none_basis_strict_and_p1_scope_and_check():
    ev = {"evidence": [{"source_url": "u", "level": 2, "source_type": "independent"},
                       {"source_url": "r", "level": 1, "source_type": "registry"},
                       {"source_url": "s", "level": 1, "source_type": "self-description"}]}
    strict = record(fossil_link_kind=attr("none_established", rule="N1", source_url="u"),
                    **{t: attr("not_met") for t in ("tier_1",) + F.TIER_2})
    n = F.none_basis(strict, ev)
    assert n["basis"] == "N1 strict" and n["level"] == "B" and n["scope"].startswith("tiers 1")
    assert n["check"] == ""

    neg = {"label": "not_met", "rule": "P1", "basis": "limited_evidence", "source_url": "r"}
    part = record(**{t: attr(inferred=neg) for t in F.TIER_2})
    n = F.none_basis(part, ev)
    assert n["basis"] == "P1 limited_evidence" and n["scope"] == "tier 2 only (tier 1 unknown)"
    assert n["source_type"] == "registry" and n["check"] == ""

    selfd = record(tier_1=attr(inferred=neg | {"source_url": "s"}))
    n = F.none_basis(selfd, ev)
    assert n["scope"] == "1 only" and "self-description" in n["check"]


def test_unknown_reason_and_settle():
    a = record(fossil_link_kind=attr("own_operations", rule="F1"),
               tier_1=attr(unknown_reason="nothing found"), tier_1_any_activity=attr("met"))
    assert F.unknown_reason(a).startswith("link found (own_operations), tier 1 any activity met")
    assert F.settle(a, {}, None).startswith("decision: tier 1 any activity")
    assert F.settle(record(utility=attr(inferred=P1_NO)), {}, None).startswith("code:")
    rule = record(fossil_link_kind=attr(unknown_reason="not assessed by rule"))
    assert F.settle(rule, {}, None).startswith("decision: not assessed by rule")
    assert F.settle(record(utility=attr("yes")), {}, None).startswith("search: utility")
    assert F.settle(record(), {}, {"sector_group": "C19"}).startswith("search or new rule")
    ev = {"activity": {"code": {"value": "62.01"}}}
    assert F.settle(record(), ev, {"sector_group": "J62"}).startswith("new rule")
    assert F.settle(record(), {"parent": {"name": "P"}}, None).startswith("search: own activity")
    assert F.settle(record(), {}, None) == "search: description partial"


def test_not_assessed_and_renewable():
    assert F.not_assessed({}, True, False) == "evidence stored, not yet classified"
    assert F.not_assessed({"next_step": "person search: employer"}, False, False).startswith("no org")
    assert F.not_assessed({"next_step": "organisation search: sector and fossil"}, False, False) \
        .startswith("never searched")
    assert F.renewable(record(tier_2B_S=attr("met")), None).startswith("2B-S only")
    assert F.renewable(record(), {"sector_group": "D35.1R"}).startswith("sector group D35.1R")
    assert F.renewable(record(), {"fuels_named": "gas, renewables"}) == \
        "renewables named, fossil open"
    assert F.renewable(record(), {"fuels_named": "gas"}) == ""


def test_table_splits_by_version_never_pools(tmp_path):
    w = tmp_path / "wave7"
    (w / "classified").mkdir(parents=True)
    (w / "evidence").mkdir()
    recs = {"W7-001": record(tier_1=attr("met")),
            "W7-002": record(tier_2A=attr("met"), tier_2B_O=attr("met")),
            "W7-003": record(utility=attr(inferred=P1_NO))}
    for c, a in recs.items():
        (w / "classified" / f"{c}.json").write_text(json.dumps({"attributes": a}))
        (w / "evidence" / f"{c}.json").write_text(json.dumps({"evidence": []}))
    orgs = pd.DataFrame([
        {"org_kind": F.BUSINESS, "delegates": "3", "case": "W7-001", "codebook_version": "0.17",
         "org_fossil_result": "tier", "next_step": ""},
        {"org_kind": F.BUSINESS, "delegates": "2", "case": "W7-002", "codebook_version": "0.18",
         "org_fossil_result": "tier", "next_step": ""},
        {"org_kind": F.BUSINESS, "delegates": "4", "case": "W7-003", "codebook_version": "0.17",
         "org_fossil_result": "unknown", "next_step": ""},
        {"org_kind": F.BUSINESS, "delegates": "5", "case": "", "codebook_version": "",
         "org_fossil_result": "", "next_step": "organisation search: sector and fossil"},
        {"org_kind": "public_sector", "delegates": "9", "case": "", "codebook_version": "",
         "org_fossil_result": "", "next_step": ""}])
    t = F.table(orgs, {}, tmp_path)
    res = t[t.section == "result"].set_index(["category", "codebook_version"]).delegates
    assert res[("tier", "0.17")] == 3 and res[("tier", "0.18")] == 2
    assert res[("unknown", "0.17")] == 4 and res[("not yet assessed", "none")] == 5
    assert t.delegates[t.section == "result"].sum() == 14  # public sector left out
    hl = t[t.section == "tier, headline (1, 2A, 2B-O, 3)"].set_index("category").delegates
    assert hl["1"] == 3 and hl["2A"] == 2
    inf = t[t.section == "code can infer beside (rule 5)"]
    assert list(inf.codebook_version) == ["0.17"] and inf.delegates.iloc[0] == 4
    assert {"organisations", "cases"} <= set(t.columns)


@pytest.mark.skipif(not F.ORGS.exists(), reason="organisation table not built")
def test_real_totals_match_organisation_table():
    orgs = pd.read_csv(F.ORGS, dtype=str, keep_default_na=False)
    t = F.table(orgs, {})
    b = F.business(orgs)
    b["res"] = b["org_fossil_result"].replace("", "not yet assessed")
    want = b.groupby(["res", "codebook_version"]).delegates.sum()
    got = t[t.section == "result"].set_index(["category", "codebook_version"]).delegates
    assert got.sort_index().to_dict() == want.sort_index().to_dict()
    for sec in ("unknown: reason", "unknown: what could settle it"):
        s = t[t.section == sec].groupby("codebook_version").delegates.sum()
        assert s.to_dict() == want.loc["unknown"].to_dict()


# ---------- renewable words, proposed rules, queue (added 2026-11-30, PROVISIONAL) ----------

def test_renewable_words_found_in_quote_and_other_languages():
    assert F.renewable_words({"evidence": [{"quote": "Developer of offshore wind parks"}]})[0] \
        .lower() == "offshore wind"
    assert F.renewable_words({"activity": {"text": "Erneuerbare Energien"}})[0].lower() \
        == "erneuerbar"
    assert F.renewable_words({"evidence": [{"quote": "software consulting"}]}) == ("", "")
    assert F.renewable_words(None) == ("", "")


def test_renewable_falls_back_to_words_low_confidence():
    ev = {"evidence": [{"quote": "solar park operator"}]}
    assert F.renewable(record(), {}, ev).startswith("renewable word in evidence (solar), fossil open")
    assert F.renewable(record(tier_2A=attr("met")), {}, ev).endswith("also a tier met; low, to check")
    assert F.renewable(record(), {}, {}) == ""


def test_propose_rnf_needs_register_code_and_settle_by_code():
    s = {"sector_group": "61-63", "sector_basis": "register code", "sector_code": "62.01"}
    p = F.propose(record(), s, "code: rule 5.2 with P1")
    assert p["rule"] == "R-NF" and p["result"] == "none found" and p["confidence"] == "low"
    assert F.propose(record(), s | {"sector_basis": "word"}, "code: x") == {}
    assert F.propose(record(), s, "search: x") == {}
    assert F.propose(record(tier_1=attr("met")), s, "code: x") == {}


def test_propose_t1_and_2_candidates():
    t1 = F.propose(record(), {"sector_group": "B06", "sector_basis": "evidence code"}, "search: x")
    assert t1["rule"] == "R-T1" and "candidate" in t1["result"]
    a = F.propose(record(), {"sector_group": "D35.1", "fuels_named": "gas; renewables"}, "search: x")
    assert a["result"] == "tier: tier_2A (candidate)"
    s = F.propose(record(), {"sector_group": "D35.1", "fuels_named": "renewables"}, "search: x")
    assert s["result"] == "tier: tier_2B_S (candidate)"
    assert F.propose(record(), {"sector_group": "D35.1"}, "search: x") == {}


def test_queue_routes_researcher_versus_open():
    assert F.queue("search: x", {"rule": "R-NF"}) == "researcher: approve rule R-NF"
    assert F.queue("decision: 5.3 core business", {}) == "researcher: decision: 5.3 core business"
    assert F.queue("search or new rule: D35.1", {}) == "researcher: rule or search: D35.1"
    assert F.queue("search: no activity text", {}) == "open: needs a new search (no activity text)"


@pytest.mark.parametrize("code,want", [("H49.5", "tier_1"), ("G46.81", "tier_1"),
                                       ("D35.1F", "tier_2A"), ("D35.2", "tier_2A")])
def test_propose_extended_code_groups(code, want):
    p = F.propose(record(), {"sector_group": code, "sector_basis": "register code"}, "search: x")
    assert want in p["result"] and p["confidence"] == "low"


def test_propose_generation_needs_named_fuel():
    s = {"sector_group": "D35.3", "sector_basis": "register code"}
    assert F.propose(record(), s, "search: x") == {}
    assert "tier_2A" in F.propose(record(), s | {"fuels_named": "gas"}, "search: x")["result"]


# ---------- wave folder gone: the signal from the consolidated search file (2026-12-03) ----------

def _snap(tmp_path, **entry):
    import json
    base = {"case": "W3-0001", "wave": 3, "classified": True,
            "evidence": [{"quote": "Advises on renewable energy policy", "source_url": "https://x"}],
            "business_sector": {"sector_group": "41-43", "sector_basis": "word match"},
            "fossil": {"by_tier": {}}}
    p = tmp_path / "searches.json"
    p.write_text(json.dumps({"organisations": [base | entry]}))
    return p


def test_snapshot_renewable_reads_stored_evidence(tmp_path):
    got = F.snapshot_renewable("W3-0001", _snap(tmp_path))
    assert got.startswith("renewable word in evidence (renewabl), fossil open")
    assert F.snapshot_renewable("W3-9999", _snap(tmp_path)) == ""


def test_snapshot_renewable_keeps_tier_met_and_sector_group(tmp_path):
    p = _snap(tmp_path, fossil={"by_tier": {"tier_1": {"label": "met"}}})
    assert "also a tier met" in F.snapshot_renewable("W3-0001", p)
    (tmp_path / "b").mkdir()
    q = _snap(tmp_path / "b", business_sector={"sector_group": "D35.1R"})
    assert F.snapshot_renewable("W3-0001", q).startswith("sector group D35.1R")


def test_snapshot_renewable_blank_without_words_or_classification(tmp_path):
    p = _snap(tmp_path, evidence=[{"quote": "A law firm in Paris", "source_url": "https://x"}])
    assert F.snapshot_renewable("W3-0001", p) == ""
    (tmp_path / "b").mkdir()
    q = _snap(tmp_path / "b", classified=False)
    assert F.snapshot_renewable("W3-0001", q) == ""


def test_columns_from_snapshot_no_word_fuel_for_business_type_sector():
    from analysis import sector as S
    ev = [{"quote": "It finances gas-fired power plants.", "source_url": "https://x"}]
    fin = S.columns_from_snapshot({"evidence": ev, "business_sector": {
        "sector_group": "64-66", "sector_basis": "business type (C4)"}})
    own = S.columns_from_snapshot({"evidence": ev, "business_sector": {
        "sector_group": "D35.1", "sector_basis": "word match"}})
    assert fin["fuels_named"] == "" and own["fuels_named"] == "gas"
    assert S.columns_from_snapshot({})["sector_group"] == ""


def test_snapshot_load_keeps_link_kind_tiers_and_what_code_inferred(tmp_path):
    p = _snap(tmp_path, fossil={
        "by_tier": {"tier_1": {"label": "not_met"}},
        "link_kind": {"label": "unknown", "unknown_reason": "evidence_insufficient"},
        "inferred_beside_strict": {"result": "tier_2A", "confidence": "low"}})
    attrs, ev, _ = F.snapshot_load("W3-0001", p)
    assert attrs["tier_1"]["label"] == "not_met" and attrs["tier_2A"]["label"] == "unknown"
    assert attrs["fossil_link_kind"]["unknown_reason"] == "evidence_insufficient"
    assert attrs["utility"] == {"label": "unknown"}   # not kept in the file: unknown, never guessed
    assert attrs["kept_inferred"]["result"] == "tier_2A" and len(ev["evidence"]) == 1


def test_snapshot_load_nothing_for_a_missing_or_unclassified_case(tmp_path):
    assert F.snapshot_load("W3-9999", _snap(tmp_path))[0] is None      # also: no tiers stored
    (tmp_path / "b").mkdir()
    p = _snap(tmp_path / "b", classified=False, fossil={"by_tier": {"tier_1": {"label": "met"}}})
    assert F.snapshot_load("W3-0001", p) == (None, {}, {})
