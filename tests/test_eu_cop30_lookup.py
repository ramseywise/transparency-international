"""The EU COP30 look-up: how a saved record changes a COP30 row (decisions.md, look-up of the EU COP30 unknowns)."""
import pandas as pd

from analysis import eu_over_time as E, one_pass as OP, report_final as R


def rec(**kw):
    return {"check": "quote on page", "kind": R.BIZ_KIND, "fossil": "unknown", "renewable": "unknown", **kw}


def test_unchecked_or_unknown_records_add_nothing():
    assert E.lookup_fields(None) == {}
    assert E.lookup_fields(rec(check="quote not on page")) == {}
    assert E.lookup_fields(rec(check="")) == {}
    assert E.lookup_fields(rec(kind="unknown")) == {}


def test_a_tier_stays_open_until_confirmed():
    assert E.lookup_fields(rec(fossil="tier_1"))["energy_category"] == E.LOOKUP_TIER
    assert E.LOOKUP_TIER.startswith("open")


def test_none_found_and_renewables():
    assert E.lookup_fields(rec(fossil="none_found"))["energy_category"].startswith("proposed neither")
    assert E.lookup_fields(rec(renewable="yes"))["energy_category"] == R.REN_L
    assert E.lookup_fields(rec())["energy_category"] is None


def test_non_business_gets_kind_only():
    out = E.lookup_fields(rec(kind="research_and_academia"))
    assert out == {"kind": "research_and_academia", "identified_by": E.LOOKUP_BY}


def test_carried_cop31_labels_are_never_replaced():
    t = pd.DataFrame({"Home organization": ["Acme", "Acme"], "party": ["France", "France"],
                      "carried": ["exact", ""], "kind": ["government", None],
                      "identified_by": ["carried", "not searched at COP30"],
                      "sector_name": [None, None], "energy_category": [None, None]})
    out = E.apply_lookup(t, {OP.key("France", "Acme"): rec(fossil="none_found")})
    assert out.kind.tolist() == ["government", R.BIZ_KIND]
    assert out.identified_by.tolist() == ["carried", E.LOOKUP_BY]


def test_a_confirmed_tier_is_applied():
    assert E.lookup_fields(rec(fossil="tier_1"), {"tier": "tier_1"})["energy_category"] == R.F1
    assert E.lookup_fields(rec(fossil="tier_3"), {"tier": "tier_3"})["energy_category"] == R.F3


def test_a_confirmation_never_applies_without_a_checked_quote():
    assert E.lookup_fields(rec(fossil="tier_1", check="quote not on page"), {"tier": "tier_1"}) == {}


def test_open_confirmation_keeps_the_tier_open():
    assert E.lookup_fields(rec(fossil="tier_2"), {"tier": "open"})["energy_category"] == E.LOOKUP_TIER
