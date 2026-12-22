import pandas as pd

from analysis import review_export as R
from analysis.review_recount import differences


def test_used_quotes_keeps_only_met_tiers_and_complete_quotes():
    review = {"kind": {"quote": "q", "source_url": "https://a"}, "sector": {"source_url": "https://s"},
              "fossil": {"by_tier": {"tier_1": {"label": "met", "quote": "oil", "source_url": "https://b"},
                                     "tier_3": {"label": "unknown", "quote": "x", "source_url": "https://c"}}}}
    assert set(R.used_quotes(review)) == {"kind", "fossil_tier_1"}


def test_fossil_basis_needs_named_tier_and_quote_found():
    quotes = {"fossil_tier_1": {"url": "u", "quote": "a"}, "fossil_tier_2A": {"url": "u", "quote": "b"}}
    status = lambda q: "found" if q["quote"] == "b" else "not on page"
    assert R.fossil_basis("tier: tier_1 + tier_2A", quotes, status) == ["fossil_tier_2A"]
    assert R.fossil_basis("tier: tier_1", quotes, status) == []
    assert R.fossil_basis("none found", quotes, status) == []


def test_organisation_table_counts_every_delegate_once():
    base = {c: "" for c in ["kind", "kind_route", "kind_method", "sector", "fossil_final", "renewable_final",
                            "case", "model", "run_date", "codebook_version", "kind_url", "kind_quote",
                            "kind_page_check", "fossil_url", "fossil_quote", "fossil_page_check", "evidence_ids"]}
    base.update({c: False for c in R.COUNTS.values()})
    rows = [dict(base, delegation="A", organisation_as_written="X", kind_unknown=True),
            dict(base, delegation="A", organisation_as_written="X", biz_quoted=True),
            dict(base, delegation="B", organisation_as_written=None)]
    out = R.organisation_table(pd.DataFrame(rows))
    assert out.delegates.sum() == 3 and len(out) == 2
    assert out.iloc[0].n_unknown_kind == 1 and out.iloc[0].n_business_quoted == 1


def test_recount_differences_reports_a_changed_cell():
    old = pd.DataFrame({"delegates": [2, 3]}, index=["a", "b"])
    assert differences(old.copy(), old) == (2, 0)
    assert differences(old.assign(delegates=[2, 4]), old) == (2, 1)
    assert differences(old.drop("b"), old) == (2, 1)
