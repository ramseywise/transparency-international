import pandas as pd

from analysis import final_dataset as F
from analysis import one_pass as OP
from analysis import review_lists as R


def test_a_sector_code_alone_is_not_evidence():
    assert not R.has_evidence({"energy": "tier 1", "fossil_final": "unknown"})
    assert not R.has_evidence({"energy": "tier 3", "fossil_final": F.OP_FOSSIL + "tier_3"})
    assert R.has_evidence({"energy": "tier 1", "tier_met": True})
    assert R.has_evidence({"energy": "tier 2", "fossil_final": F.OP_FOSSIL + "tier_2"})
    assert R.has_evidence({"energy": "renewable word"})


def test_buckets_keep_finance_energy_unknown_and_other_apart():
    assert [R.bucket(*x) for x in (("tier 1", "fossil"), ("tier 3", "finance"), ("undetermined", "electricity"),
                                   ("not searched", "unknown"), ("none found", "services"))] == list("ABCDE")


def test_one_row_per_organisation_across_delegations_with_send_checks():
    t = pd.DataFrame({"organisation": ["Acme Energy Ltd.", "acme energy ltd", "ABC", "ABC",
                                       R.NOT_GIVEN],
                      "delegation": ["Chile", "Peru", "Chile", "Peru", "Chile"],
                      "status": ["a", "b", "a", "a", "a"]})
    u = R.unique(t, {OP.key("Peru", "acme energy ltd")}, set(), {OP.key("Chile", "ABC")}, set())
    acme = u[u["delegations_count"].eq(2)].iloc[0]
    assert (len(u), acme["delegates"], acme["status"]) == (3, 2, "a | b")
    assert (acme["one_pass_lookup"], acme["check_same_body"]) == ("yes", "yes")
    assert sorted(u["send_check"]) == ["", "", "held: needs Ramsey's release"]
    left = R.to_look_up(u)
    assert (len(left), "send_check" in left) == (1, False)


def test_queue_puts_energy_first_and_leaves_out_other_sectors():
    base = {"delegations": "A", "check_same_body": "", "recorded_sector_text": ""}
    row = lambda name, group, code, n: base | {"organisation": name, "group": group, "sector_code": code,
                                               "delegates": n, "lookup_keys": name}
    t3 = pd.DataFrame([row("Acme Petroleum", "D sector unknown: check", "unknown", 1),
                       row("Acme Electric", "C energy sector", "D35.1", 2),
                       row("Acme Holdings", "D sector unknown: check", "unknown", 3),
                       row("Acme Energy Consulting", "E other sector", "70.2", 4),
                       row("Acme Bank", "B finance", "64-66", 5),
                       row("National Oil Corporation", "D sector unknown: check", "unknown", 6),
                       row("Petronas Chemicals Group", "E other sector", "10-33", 7)])
    t2 = pd.DataFrame([base | {"organisation": "Acme Electric", "delegates": 1, "delegations": "B",
                               "lookup_keys": "k2"}])
    known = {"national oil corporation": {"1"}, "petronas": {"1"}}
    q = R.queue(t2, t3, known).set_index("organisation")
    got = {name: p[0] for name, p in q["priority"].items()}
    assert got == {"National Oil Corporation": "0", "Acme Petroleum": "1", "Petronas Chemicals Group": "1",
                   "Acme Electric": "2", "Acme Holdings": "3"}
    assert q.loc["Acme Electric", "delegates"] == 3 and q.loc["Acme Electric", "check_same_body"] == "yes"


def test_an_answered_organisation_leaves_the_queue_under_other_spellings():
    orgs = pd.DataFrame({"organisation": ["Acme Power", "ENOC", "Beta Gas"],
                         "other_spellings": ["", "", ""],
                         "fossil_final": ["one pass: none found", "tier: tier_1",
                                          "outside model: tier_1 (unverified)"]})
    cols = {"priority": "2", "delegations": "A", "check_same_body": "", "what_is_unknown": "kind",
            "sector_code": ""}
    q = pd.DataFrame([cols | {"organisation": n, "delegates": 1, "lookup_keys": n} for n in
                      ("Acme Power Ltd.", "Emirates National Oil Company (ENOC)", "Beta Gas",
                       "Gamma Grid", "Gamma Grid Co., Ltd.", "PT Delta Utility (Persero)")])
    rest, done = R.split_answered(q, R.answers(orgs))
    assert sorted(done["organisation"]) == ["Acme Power Ltd.", "Emirates National Oil Company (ENOC)"]
    assert dict(zip(rest["organisation"], rest["delegates"])) == {
        "Gamma Grid": 2, "Beta Gas": 1, "PT Delta Utility (Persero)": 1}
