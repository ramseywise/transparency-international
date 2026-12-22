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


def named_entry(case, name, nominated_by=("Saudi Arabia",), wave=6):
    return {"case": case, "classified": True, "codebook_version": "0.17", "wave": wave,
            "model": "m",
            "_input": {"org_id": "", "nominated_by": list(nominated_by), "name": name,
                       "other_spellings": []}}


def test_place_name_case_falls_back_to_department_match():
    """Regression for the Saudi Arabia bug (decisions.md, 2026-12-02): a Home organization
    value that is a place name ("Riyadh") must not win over the real organisation named in
    Department ("MEWA") once its case is listed in PLACE_NAME_CASES."""
    e = {"W6-002": named_entry("W6-002", "Riyadh"), "mewa_case": named_entry("mewa_case", "MEWA")}
    by_org, by_key = F.case_index(e)
    by_loose = F.loose_index(by_key)
    row = {"delegation": "Saudi Arabia", "Home organization": "Riyadh", "Department": "MEWA",
           "badge": "Party", "sheet_row": 1}
    org_of = {}

    home_case = (by_key.get((row["delegation"], F.N.norm(row["Home organization"])))
                 or by_loose.get((row["delegation"], F.loose(row["Home organization"]))))
    assert home_case == "W6-002"  # the place name would otherwise win
    if home_case in F.PLACE_NAME_CASES:
        home_case = None
    case = (by_org.get(org_of.get((row["badge"], row["sheet_row"]), ""))
            or home_case
            or by_key.get((row["delegation"], F.N.norm(row["Department"])))
            or by_loose.get((row["delegation"], F.loose(row["Department"]))))
    assert case == "mewa_case"


def test_non_place_name_case_still_wins_on_home_organization():
    e = {"oil_case": named_entry("oil_case", "Oil Co", wave=9)}
    by_org, by_key = F.case_index(e)
    by_loose = F.loose_index(by_key)
    row = {"delegation": "Saudi Arabia", "Home organization": "Oil Co", "Department": "",
           "badge": "Party", "sheet_row": 1}
    org_of = {}

    home_case = (by_key.get((row["delegation"], F.N.norm(row["Home organization"])))
                 or by_loose.get((row["delegation"], F.loose(row["Home organization"]))))
    if home_case in F.PLACE_NAME_CASES:
        home_case = None
    case = (by_org.get(org_of.get((row["badge"], row["sheet_row"]), ""))
            or home_case
            or by_key.get((row["delegation"], F.N.norm(row["Department"])))
            or by_loose.get((row["delegation"], F.loose(row["Department"]))))
    assert case == "oil_case"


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


def test_department_search_fills_kind_only_without_organisation(monkeypatch):
    monkeypatch.setattr(F.RR, "infer", lambda r: pd.DataFrame(
        {c: [""] * len(r) for c in F.ROLE_OUT}, index=r.index))
    monkeypatch.setattr(F.PS, "results", lambda: {})
    monkeypatch.setattr(F, "_ref", lambda: {"persons": {}})
    full = pd.DataFrame({"badge": ["Party"] * 3, "sheet_row": [1, 2, 3],
                         "org_kind": ["", "", "public_sector"],
                         "label_source": ["no organisation given"] * 2 + ["name rule N-MIN"]})
    rows = pd.DataFrame({"Functional title": [""] * 3, "Relation": [""] * 3,
                         "delegation": ["X"] * 3, "Department": ["CONAJEC", "ABC", "CONAJEC"]})
    entries = {"W13-1": {"classified": True, "kind": {"label": "civil_society_and_other_non_state",
                                                      "confidence": "medium"}},
               "W13-2": {"classified": True, "kind": {"label": "unknown"}}}
    by_key = {("X", F.N.norm("CONAJEC")): "W13-1", ("X", F.N.norm("ABC")): "W13-2"}
    out = F.with_roles(full, rows, by_key, entries)
    assert out["kind_counted"].tolist() == ["civil_society_and_other_non_state", "", "public_sector"]
    assert out["kind_counted_from"].tolist() == ["organisation search (department)", "", "name rule"]
    assert out["role_rule"].tolist()[:2] == ["department search W13-1: civil_society_and_other_non_state",
                                             "department search W13-2: kind unknown"]


def test_employer_search_joins_only_cases_opened_from_the_person_search(monkeypatch):
    monkeypatch.setattr(F.RR, "infer", lambda r: pd.DataFrame(
        {c: [""] * len(r) for c in F.ROLE_OUT}, index=r.index))
    monkeypatch.setattr(F, "_ref", lambda: {"persons": {}})
    ps = {"employer_url": "https://e.example", "ps_kind": F.BUSINESS, "ps_kind_basis": "model",
          "sector": "unknown"}
    names = ["Acme Oil", "Beta Ltd", "Gamma Ltd", "Delta Ltd", "Epsilon Ltd"]
    monkeypatch.setattr(F.PS, "results", lambda: {
        ("Party", n + 1): ps | {"employer": e} for n, e in enumerate(names)})
    full = pd.DataFrame({"badge": ["Party"] * 5, "sheet_row": [1, 2, 3, 4, 5],
                         "org_kind": [""] * 5, "label_source": ["no organisation given"] * 5})
    rows = pd.DataFrame({"Functional title": [""] * 5, "Relation": [""] * 5,
                         "delegation": ["X"] * 5, "Department": [""] * 5})
    src = {"source": "person search (external model, unverified)"}

    def entry(kind, sector="", result="unknown", by_tier=None, inp=src, classified=True):
        return {"classified": classified, "kind": {"label": kind}, "_input": inp,
                "business_sector": {"sector_group": sector},
                "fossil": {"result": result, "by_tier": by_tier or {}}}
    entries = {
        "W15-1": entry(F.BUSINESS, "fossil", "tier",
                       {"tier_1": {"quote": "produces oil", "source_url": "https://a.example"}}),
        "W15-2": entry("public_sector"),
        "W15-3": entry("", classified=False),          # lookup failed: nothing carried
        "W9-4": entry("public_sector", inp={"source": "named in the list"}),  # not from a person
        "W15-5": entry(F.BUSINESS, "finance", "none found")}
    by_key = {("X", F.N.norm(n)): c for n, c in zip(names, entries)}
    out = F.with_roles(full, rows, by_key, entries)
    assert out["role_kind"].tolist() == [F.BUSINESS, "public_sector"] + [F.BUSINESS] * 3
    assert out["role_kind_confidence"].tolist() == ["low"] * 5
    assert out["role_rule"].str.startswith("person search: employer").all()
    assert out["role_rule"].str.extract(F.EMPLOYER_SEARCH)[0].fillna("").tolist() == [
        "W15-1", "W15-2", "W15-3", "", "W15-5"]
    assert out["role_rule"][2].endswith("employer search W15-3: kind unknown")
    assert out["ps_sector_group"].tolist() == ["fossil", "", "", "", "finance"]
    assert out["ps_fossil"].tolist() == ["yes", "", "", "", ""]  # none found is not carried
    assert out.at[0, "ps_fossil_url"] == "https://a.example"
    assert (out["kind_counted_from"] == "person search (external model, unverified)").all()
    assert "Home organization" not in out


def test_identified_by_puts_every_delegate_in_one_bucket():
    full = pd.DataFrame({
        "kind_counted_from": ["name rule", "organisation search", "", "", "", "", "",
                              "organisation search (department)"],
        "next_step": ["", "", "excluded from search: role (interpretation)",
                      "organisation search: kind", "organisation search: kind",
                      "person search: employer", "person search: employer", ""],
        "case": ["", "W1-1", "", "W2-3", "", "", "", ""],
        "role_rule": ["", "", "", "", "", "department search W13-2: kind unknown", "", ""]})
    assert F.identified_by(full).str[0].tolist() == ["1", "2", "1", "3", "4", "3", "5", "2"]


def test_person_search_adds_leads_to_a_rule_placed_business_delegate_and_keeps_the_kind(
        monkeypatch):
    monkeypatch.setattr(F.RR, "infer", lambda r: pd.DataFrame(
        {"role_kind": [F.BUSINESS] * len(r), "role_kind_confidence": ["medium"] * len(r),
         "role_rule": ["R-TITLE-BUS-CORP"] * len(r)}
        | {c: [""] * len(r) for c in F.ROLE_OUT
           if c not in ("role_kind", "role_kind_confidence", "role_rule")}, index=r.index))
    monkeypatch.setattr(F, "_ref", lambda: {"persons": {}})
    ps = {"employer_url": "https://e.example", "ps_kind_basis": "model",
          "sector": "electricity generation", "renewable_link": "yes",
          "renewable_quote": "wind farms", "renewable_url": "https://r.example"}
    monkeypatch.setattr(F.PS, "results", lambda: {
        ("Party", 1): ps | {"employer": "Acme Power", "ps_kind": F.BUSINESS},
        ("Party", 2): ps | {"employer": "Ministry X", "ps_kind": "public_sector"}})
    full = pd.DataFrame({"badge": ["Party"] * 3, "sheet_row": [1, 2, 3], "org_kind": [""] * 3,
                         "label_source": ["no organisation given"] * 3})
    rows = pd.DataFrame({"Functional title": [""] * 3, "Relation": [""] * 3,
                         "delegation": ["X"] * 3, "Department": [""] * 3})
    out = F.with_roles(full, rows)
    assert out["role_kind"].tolist() == [F.BUSINESS] * 3
    assert out["role_kind_confidence"].tolist() == ["medium"] * 3
    assert out["role_rule"].str.startswith("R-TITLE-BUS-CORP").all()
    assert "; person search: employer Acme Power" in out["role_rule"][0]
    assert "says public_sector, kind not changed" in out["role_rule"][1]
    assert out["role_rule"][2] == "R-TITLE-BUS-CORP"
    assert out["ps_sector_group"].tolist() == ["D35.1", "", ""]
    assert out["ps_renewable"].tolist() == ["yes", "", ""]


def test_a_person_search_with_no_employer_counts_as_searched_still_unknown(monkeypatch):
    # answered with no employer -> 3; never answered, or cut by the search limit -> 5
    monkeypatch.setattr(F.PS, "searched", lambda: {("B1", 1)})
    full = pd.DataFrame({"badge": ["B1", "B2"], "sheet_row": [1, 2], "kind_counted_from": ["", ""],
                         "next_step": ["person search: employer"] * 2, "case": ["", ""],
                         "role_rule": ["", ""]})
    assert F.identified_by(full).str[0].tolist() == ["3", "5"]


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
    # a non-business kind from the register is left out like one from a name rule
    assert (lab["org_kind"], lab["org_kind_confidence"], lab["next_step"]) == (
        "public_sector", "low", "excluded from search: non-business kind")
    assert lab["org_fossil_result"] == "not searched"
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


def test_delegate_table_joins_case_detail_without_adding_rows():
    full = pd.DataFrame({
        "kind_counted_from": ["organisation search", "organisation search", ""],
        "next_step": ["", "", "person search: employer"],
        "case": ["W1-1", "W1-1", ""],
        "role_rule": ["", "", ""],
        "kind_final": [F.BUSINESS, F.BUSINESS, "unknown"],
        "label_source": ["organisation search W1-1", "organisation search W1-1",
                         "no organisation given"]})
    orgs = pd.DataFrame({"case": ["W1-1", "W1-1", None],
                         **{c: ["x", "x", "y"] for c in F.CASE_COLS}})
    d = F.delegate_table(full, orgs)
    assert len(d) == 3
    assert d["researcher_queue"].tolist()[:2] == ["x", "x"]
    assert pd.isna(d["researcher_queue"].iloc[2])  # no case: blank, never borrowed
    assert d["no_org_given"].tolist() == [False, False, True]


def test_renewable_final_keeps_no_signal_apart_from_unknown_and_blank():
    d = pd.DataFrame({
        "kind_final": [F.BUSINESS, F.BUSINESS, F.BUSINESS, F.BUSINESS, "public_sector", "unknown"],
        "case": ["W1-1", "W1-2", "W1-3", "", "W1-4", ""],
        "org_renewable_signal": ["2B-S only (solar)", "renewable word in evidence (wind); low",
                                 "", "", "", ""]})
    r = F.renewable_final(d).tolist()
    assert r[:4] == ["renewables named", "renewable word in evidence",
                     "no signal in stored evidence", "unknown"]
    assert pd.isna(r[4]) and r[5] == "unknown"


def test_unknown_kind_with_a_fossil_tier_becomes_business_beside_org_kind():
    t = pd.DataFrame({
        "org_kind": ["unknown", "unknown", "unknown"],
        "kind_counted": ["", "", ""], "kind_counted_from": ["", "", ""],
        "org_business_sector": ["", "", ""],
        "org_fossil_result": ["tier", "none found", "unknown"],
        "org_fossil_tiers": ["tier_2A", "", ""]})
    s = F.with_status(t)
    assert s["kind_final"].tolist() == [F.BUSINESS, "unknown", "unknown"]
    assert s["kind_counted_from"][0] == F.FROM_TIER and s["org_kind"][0] == "unknown"
    assert s["fossil_final"].tolist() == ["tier: tier_2A", "unknown", "unknown"]
    assert s["sector_final"].tolist() == ["unknown"] * 3


def test_person_search_leads_fill_only_open_business_cells():
    t = pd.DataFrame({
        "kind_counted": [F.BUSINESS, F.BUSINESS, "public_sector"],
        "org_business_sector": ["", "", ""], "org_fossil_result": ["", "", ""],
        "org_fossil_tiers": ["", "", ""],
        "ps_sector_group": ["D35.1", "", "D35.1"], "ps_fossil": ["yes", "", "yes"]})
    s = F.with_status(t)
    assert s["sector_final"].tolist()[:2] == ["D35.1", "unknown"] and pd.isna(s["sector_final"][2])
    assert s["fossil_final"].tolist()[:2] == [F.PS_FOSSIL, "unknown"] and pd.isna(s["fossil_final"][2])


def test_ps_leads_needs_a_quote_and_a_page_for_yes():
    r = {"sector": "electricity generation", "employer_url": "u", "fossil_link": "yes",
         "fossil_quote": "", "fossil_url": "f", "renewable_link": "Yes",
         "renewable_quote": "wind farms", "renewable_url": "r"}
    out = dict(zip(F.PS_OUT, F.ps_leads(r)))
    assert out["ps_sector_group"] == "D35.1" and out["ps_fossil"] == ""
    assert out["ps_renewable"] == "yes" and out["ps_renewable_url"] == "r"
    assert dict(zip(F.PS_OUT, F.ps_leads({"sector": "consulting"})))["ps_sector_group"] == ""


def test_renewable_signal_never_shown_for_unknown_kind():
    d = pd.DataFrame({"kind_final": ["unknown", F.BUSINESS], "case": ["W1-1", ""],
                      "org_renewable_signal": ["2B-S only (solar)", ""],
                      "ps_renewable": ["", "yes"]})
    assert F.renewable_final(d).tolist() == ["unknown", F.PS_RENEWABLE]


def test_review_record_carries_rule_search_evidence_and_confidence():
    import json
    e = {"case": "W1-1", "wave": 1, "classified": True, "codebook_version": "0.22",
         "model": "m", "reasoning": "why", "search_status": "identified",
         "evidence": [{"source_url": "https://x", "quote": "q", "level": "E1"}],
         "kind": {"label": F.BUSINESS, "rule": "K2", "confidence": "high", "quote": "kq",
                  "source_url": "https://k"},
         "business_sector": {"sector_group": "B06", "sector_confidence": "high"},
         "fossil": {"result": "fits a tier", "by_tier": {"tier_1": "yes"}}}
    row = {"case": "W1-1", "kind_final": F.BUSINESS, "sector_final": "B06",
           "fossil_final": "tier_1", "renewable_final": "no signal in stored evidence",
           "kind_counted_from": "organisation search", "org_kind_rule": "K2",
           "org_kind_confidence": "high", "org_fossil_result": "fits a tier",
           "org_fossil_tiers": "tier_1", "next_step": "", "role_rule": "",
           "no_org_given": False}
    rec = F.review_record(row, {"W1-1": e})
    assert rec["expert_checked"] == "no"
    assert rec["kind"]["rule"] == "K2" and rec["kind"]["quote"] == "kq"
    assert rec["sector"]["group"] == "B06" and rec["sector"]["confidence"] == "high"
    assert rec["fossil"]["by_tier"] == {"tier_1": "yes"} and "codebook 0.22" in rec["fossil"]["method"]
    assert rec["search"]["case"] == "W1-1" and rec["reasoning"] == "why"
    assert rec["evidence"][0]["quote"] == "q"
    assert "role" not in rec
    json.dumps(rec)
    # a delegate with no organisation: the role rule, and no search borrowed
    rec = F.review_record({"case": "", "kind_final": "public_sector", "no_org_given": True,
                           "kind_counted_from": "role rule (title or department)",
                           "role_rule": "R-MIN title", "role_kind": "public_sector",
                           "role_kind_confidence": "low", "sector_final": None}, {"W1-1": e})
    assert rec["kind"]["rule"] == "R-MIN title" and rec["kind"]["confidence"] == "low"
    assert rec["role"]["rule"] == "R-MIN title" and "search" not in rec
    assert rec["sector"]["method"].startswith("not applicable")


# ---------- findings of an outside model (2026-12-03) ----------

def test_with_external_fills_only_business_or_unknown_without_our_own_tier():
    t = pd.DataFrame({
        "org_fossil_external": ["fossil link: tier_1", "fossil link: tier_1",
                                "fossil link: tier_2A", "fossil link: tier not assigned", ""],
        "fossil_final": ["none found", "tier: tier_2A", pd.NA, "unknown", "unknown"],
        "kind_final": [F.BUSINESS, F.BUSINESS, "public_sector", "unknown", F.BUSINESS],
        "org_fossil_result": ["none found", "tier", "", "", ""]})
    s = F.with_external(t)
    assert s["fossil_final"].tolist()[:2] == ["outside model: tier_1 (unverified)", "tier: tier_2A"]
    assert pd.isna(s["fossil_final"][2])               # a ministry: no fossil question
    assert s["fossil_final"][3] == "outside model: tier not assigned (unverified)"
    assert s["fossil_final"][4] == "unknown"
    assert s["org_fossil_result"].tolist() == t["org_fossil_result"].tolist()   # rule 5
    assert F.with_external(t.drop(columns="org_fossil_external")).equals(
        t.drop(columns="org_fossil_external"))


def test_renewable_final_outside_finding_never_replaces_our_own():
    d = pd.DataFrame({
        "kind_final": [F.BUSINESS, F.BUSINESS, "public_sector"], "case": ["W1-1", "", ""],
        "org_renewable_signal": ["2B-S only (solar)", "", ""],
        "org_renewable_external": ["renewables named"] * 3})
    r = F.renewable_final(d).tolist()
    assert r[:2] == ["renewables named", F.X_RENEWABLE] and pd.isna(r[2])


def test_external_cols_joins_by_case_or_by_delegation_and_name():
    from analysis import external_findings as X
    orgs = pd.DataFrame({"delegation": ["A", "A", "B"], "organisation": ["Gas Co", "Wind Co", "Gas Co"],
                         "case": ["W1-1", "", ""]} | {c: ["", "", ""] for c in X.COLS})
    orgs.loc[0, "org_fossil_external"] = "fossil link: tier_1"
    orgs.loc[1, "org_renewable_external"] = "renewables named"
    d = pd.DataFrame({"delegation": ["A", "A", "B", "A"], "case": ["W1-1", "", "", ""],
                      "Home organization": ["Gas Company", "Wind Co", "Gas Co", "Other"]})
    out = F.external_cols(d, orgs)
    assert out["org_fossil_external"].tolist() == ["fossil link: tier_1", "", "", ""]
    assert out["org_renewable_external"].tolist() == ["", "renewables named", "", ""]
    assert len(out) == len(d)
