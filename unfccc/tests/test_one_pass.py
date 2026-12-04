import json

import pandas as pd

from analysis import final_charts as FC
from analysis import final_dataset as F
from analysis import one_pass as OP


def orgs():
    return pd.DataFrame({
        "delegation": ["A", "A", "B", "B", "B"],
        "organisation": ["Gas Co", "Small Co", "Ministry", "Wind Co", "Known Co"],
        "delegates": ["5", "1", "9", "3", "7"],
        "kind_final": [F.BUSINESS, F.BUSINESS, "public_sector", F.BUSINESS, F.BUSINESS],
        "fossil_final": ["unknown", "unknown", "", "unknown", "tier: tier_1"]})


def test_queue_is_business_unknown_largest_first_above_the_cut():
    q = OP.queue(orgs())
    assert q["organisation"].tolist() == ["Gas Co", "Wind Co"]      # no ministry, none settled
    assert OP.queue(orgs(), 1)["organisation"].tolist() == ["Gas Co", "Wind Co", "Small Co"]
    assert q["key"].is_unique and q["key"][0] == OP.key("A", "gas  co")


def test_queue_leaves_out_banks_and_consultancies_that_a_search_cannot_settle():
    o = orgs().assign(sector_final=["64-66", "", "", "D35.1", ""])
    assert OP.queue(o)["organisation"].tolist() == ["Wind Co"]


def test_clean_gives_no_claim_without_a_quote_or_an_identity():
    full = {"identified": "yes", "fossil": "tier_1", "renewable": "yes", "url": "https://x.org",
            "quote": "produces oil", "kind": F.BUSINESS, "sector": "oil"}
    assert OP.clean(full)["fossil"] == "tier_1"
    assert OP.clean(full | {"quote": ""})["fossil"] == "unknown"
    assert OP.clean(full | {"identified": "no"})["renewable"] == "unknown"
    assert OP.clean(full | {"fossil": "tier_9"})["fossil"] == "unknown"


def test_save_checks_the_quote_on_the_page(tmp_path, monkeypatch):
    from web import pages
    monkeypatch.setattr(pages, "fetch", lambda url, client, cache=None: {
        "ok": url != "https://down.org", "text": "We produce oil and gas in three countries."})
    row = {"key": "k1", "delegation": "A", "organisation": "Gas Co"}
    reply = {"identified": "yes", "fossil": "tier_1", "renewable": "no", "url": "https://x.org",
             "quote": "produce oil and gas", "kind": F.BUSINESS, "sector": "oil and gas"}
    out = OP.save(row, reply, "sonnet", "0.22", None, tmp_path, None, "2026-12-03")
    assert out["check"] == OP.ON_PAGE and out["model"] == "sonnet"
    assert json.loads((tmp_path / "k1.json").read_text())["codebook_version"] == "0.22"
    assert OP.save(row, reply | {"quote": "sells solar panels"}, "sonnet", "0.22", None,
                   tmp_path, None, "2026-12-03")["check"] == OP.NOT_ON_PAGE
    assert OP.save(row, reply | {"url": "https://down.org"}, "sonnet", "0.22", None, tmp_path,
                   None, "2026-12-03")["check"] == OP.NOT_OPENED


def test_columns_and_fill_use_only_checked_records_and_only_gaps(tmp_path):
    o = orgs()
    for name, dlg, check, fossil in (("Gas Co", "A", OP.ON_PAGE, "tier_1"),
                                     ("Wind Co", "B", OP.NOT_ON_PAGE, "tier_2"),
                                     ("Known Co", "B", OP.ON_PAGE, "none_found")):
        k = OP.key(dlg, name)
        (tmp_path / f"{k}.json").write_text(json.dumps({
            "kind": F.BUSINESS, "sector": "x", "fossil": fossil, "renewable": "yes",
            "url": "https://x.org", "quote": "q", "check": check}))
    t = F.with_one_pass(OP.columns(o, tmp_path))
    assert t["fossil_final"].tolist() == ["one pass: tier_1", "unknown", "", "unknown",
                                          "tier: tier_1"]        # ours stays; unchecked unused
    assert t["org_onepass_fossil"].tolist() == ["tier_1", "", "", "", "none_found"]
    assert OP.columns(o, tmp_path / "none")["org_onepass_check"].eq("").all()


def test_renewable_and_chart_category_from_one_pass():
    d = pd.DataFrame({"kind_final": [F.BUSINESS] * 2, "case": ["", "W1-1"],
                      "org_renewable_signal": ["", "2B-S only (solar)"],
                      "org_onepass_renewable": ["yes", "yes"]})
    assert F.renewable_final(d).tolist() == [F.OP_RENEWABLE, "renewables named"]
    assert FC.outside_cat("evidence not enough", "one pass: tier_2") == "tier 2"
    assert FC.outside_cat("evidence not enough", "one pass: none found") == "none found"
    assert FC.outside_cat("tier 1", "one pass: none found") == "tier 1"
