import pandas as pd

from ti.studies.unfccc_delegates.report.organisations_sheet import LABELS, sheet


def row(org_id, state, badge="Party", evidence_id="", energy="", entity="Acme Energy"):
    r = dict.fromkeys(["name", "title", "department", "relation", *LABELS], "")
    return r | {
        "org_id": org_id,
        "state": state,
        "badge": badge,
        "matched_entity": entity,
        "organization": entity.upper(),
        "kind": "business_and_commercial",
        "evidence_id": evidence_id,
        "energy_category": energy,
    }


EVIDENCE = {
    "org_a": {
        "organisation": "Acme Energy",
        "kind": [{"url": "https://a.example/about", "quote": "a company"}],
        "tier": [{"tier": "tier_1", "url": "https://a.example/oil", "quote": "produces oil"}],
    }
}


def test_one_row_per_organisation_with_counts_and_evidence():
    d = pd.DataFrame(
        [
            row("org_a", "X", "Party", "org_a", "fossil link, tier 1"),
            row("org_a", "Y", "Party overflow", "org_a", "fossil link, tier 1"),
            row("org_b", "X", entity="Beta Bank"),
        ]
    )
    o = sheet(d, EVIDENCE).set_index("org_id")
    a = o.loc["org_a"]
    assert (a.delegates, a.party, a.overflow, a.delegations, a.states) == (2, 1, 1, 2, "X; Y")
    assert (a.kind_url, a.evidence_tier, a.tier_quote, a.sources_on_file) == (
        "https://a.example/about",
        "tier_1",
        "produces oil",
        2,
    )
    assert (
        o.loc["org_b"].evidence_id,
        o.loc["org_b"].kind_url,
        o.loc["org_b"].sources_on_file,
    ) == ("", "", 0)


def test_different_labels_under_one_org_id_stay_apart_and_delegates_add_up():
    d = pd.DataFrame(
        [
            row("org_a", "X", evidence_id="org_a", energy="fossil link, tier 1"),
            row("org_a", "Y", energy="open: still unknown"),
            row("", "Z"),
        ]
    )
    o = sheet(d, EVIDENCE)
    assert len(o) == 2 and set(o.rows_for_this_org_id) == {2}
    assert o.delegates.sum() == 2  # the delegate with no org_id is left out


def test_no_person_columns_in_the_sheet():
    o = sheet(pd.DataFrame([row("org_a", "X")]), EVIDENCE)
    assert not {"name", "title", "department"} & set(o.columns)


def test_every_spelling_as_written_is_kept_most_used_first():
    rows = [row("org_a", "X"), row("org_a", "Y"), row("org_a", "Z")]
    rows[0]["organization"] = rows[1]["organization"] = "Acme Energy Ltd"
    rows[2]["organization"] = "ACME ENERGY"
    o = sheet(pd.DataFrame(rows), EVIDENCE)
    assert o.spellings.tolist() == ["Acme Energy Ltd | ACME ENERGY"]
