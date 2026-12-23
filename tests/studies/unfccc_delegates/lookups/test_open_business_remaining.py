"""The routes of ti.studies.unfccc_delegates.lookups.open_business_remaining: what would settle an open business."""

import pandas as pd

from ti.studies.unfccc_delegates.lookups import one_pass as P
from ti.studies.unfccc_delegates.lookups import open_business_remaining as R

ON = {"identified": "yes", "check": P.ON_PAGE}


def test_held_key_is_never_a_look_up():
    assert R.route({**ON, "sector": "law firm"}, None, True)[0] == R.HELD


def test_second_look_up_settles_only_with_a_quote_on_the_page():
    assert R.route(None, {"fossil": "tier_2", "check": P.ON_PAGE}, False)[0] == R.TWICE_SETTLED
    assert R.route(None, {"fossil": "none_found", "check": P.ON_PAGE}, False)[0] == R.TWICE_SETTLED
    assert R.route(None, {"fossil": "tier_2", "check": P.NOT_ON_PAGE}, False)[0] == R.TWICE_OPEN
    assert R.route(None, {"fossil": "unknown", "check": P.ON_PAGE}, False)[0] == R.TWICE_OPEN


def test_no_record_and_not_identified_are_kept_apart():
    assert R.route(None, None, False)[0] == R.NO_RECORD
    assert R.route({"identified": "no", "sector": "unknown"}, None, False)[0] == R.NOT_IDENTIFIED


def test_described_sector_settles_by_rule_or_asks_for_a_look_up():
    assert R.route({**ON, "sector": "law firm"}, None, False) == (
        R.BY_RULE,
        "professional services (advice, law, audit, events)",
    )
    assert R.route({**ON, "sector": "oil and gas exploration"}, None, False)[0] == R.LOOKUP
    assert R.route({**ON, "sector": "electricity generation"}, None, False)[0] == R.LOOKUP


def test_unverified_or_missing_description_needs_a_look_up():
    assert (
        R.route({"identified": "yes", "check": P.NOT_ON_PAGE, "sector": "law firm"}, None, False)[0]
        == R.UNVERIFIED
    )
    assert R.route({**ON, "sector": "unknown"}, None, False)[0] == R.NOTHING


def test_organisations_counts_each_org_once_and_groups_rows_without_an_id_by_spelling():
    sheet = pd.DataFrame(
        {
            "counted_in_v24": ["open", "open", "open", "open", "kind not identified"],
            "org_id": ["org_a", "org_a", None, None, "org_b"],
            "state": ["X", "X", "X", "X", "X"],
            "organization": ["Acme", "Acme", "Other", "Other", "B"],
            "review_group": ["g"] * 5,
        }
    )
    first = {P.key("X", "Acme"): {**ON, "sector": "law firm"}}
    orgs = R.organisations(sheet, first, {}, set()).set_index("has_org_id")
    assert orgs.loc["yes", "org_id"] == "org_a" and orgs.loc["yes", "delegates"] == 2
    assert orgs.loc["yes", "needs_lookup"] == "no"
    assert orgs.loc["no", "delegates"] == 2 and orgs.loc["no", "route"] == R.NO_RECORD
    assert R.counts(orgs.reset_index()).organisations.sum() == 2


def test_report_line_is_never_a_tier_and_electricity_comes_before_the_sector_lines():
    assert R.line(R.HELD, "", "D35.1") == R.L_HELD
    assert R.line(R.TWICE_SETTLED, "") == R.L_APPROVE
    assert R.line(R.BY_RULE, "heavy industry, mining and transport", "D35.1") == R.L_POWER
    assert R.line(R.BY_RULE, "grid only") == R.L_POWER
    assert R.line(R.UNVERIFIED, "grid only") == R.L_OWED  # quote not confirmed: not used
    assert R.line(R.NOT_IDENTIFIED, "") == R.L_NOT_ID
    assert R.line(R.TWICE_OPEN, "", "", "no") == R.L_NOT_ID
    assert R.line(R.TWICE_OPEN, "", "", "yes") == R.L_TWICE
    assert R.line(R.BY_RULE, "professional services (advice, law, audit, events)") == R.L_PROF
    assert R.line(R.BY_RULE, "finance") == R.L_FINANCE
    assert R.line(R.BY_RULE, "association: other or cross-sector") == R.L_ASSOC
    assert R.line(R.BY_RULE, "other business, no energy activity described") == R.L_NO_ACTIVITY
    assert R.line(R.LOOKUP, "renewable or low-carbon energy") == R.L_OWED
    every = [getattr(R, n) for n in dir(R) if n.startswith("L_")]
    assert not any("tier" in v.split(":")[0] or "no link" in v or "none found" in v for v in every)


def test_owed_first_look_up_is_a_result_to_approve_only_with_a_quote_on_the_page():
    rec = {
        "identified": "yes",
        "sector": "wind turbines",
        "fossil": "none_found",
        "kind": "business_and_commercial",
        "check": P.ON_PAGE,
        "owed": True,
    }
    assert R.route(rec, None, False)[0] == R.FIRST_SETTLED
    assert R.line(R.FIRST_SETTLED, "") == R.L_APPROVE_FIRST
    assert R.route({**rec, "check": P.NOT_ON_PAGE}, None, False)[0] != R.FIRST_SETTLED
    assert R.route({**rec, "owed": False}, None, False)[0] != R.FIRST_SETTLED
    assert R.route({**rec, "fossil": "unknown"}, None, False)[0] != R.FIRST_SETTLED
    assert (
        R.route({**rec, "fossil": "unknown", "kind": "public_sector"}, None, False)[0]
        == R.FIRST_SETTLED
    )
