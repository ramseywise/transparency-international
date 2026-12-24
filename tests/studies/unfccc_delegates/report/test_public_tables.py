"""The public tables of the delegates study (report/public_tables.py): what they hold and what they leave out."""

import pandas as pd

from ti.studies.unfccc_delegates.lookups import one_pass as OP
from ti.studies.unfccc_delegates.report import carry_forward as CF
from ti.studies.unfccc_delegates.report import earlier_years as E
from ti.studies.unfccc_delegates.report import public_tables as P

BASE = {
    "kind": "",
    "fossil": "",
    "fossil_tier": "",
    "kind_method": "",
    "fossil_link": "",
    "quotes": "[]",
}
BUSINESS = "business_and_commercial"
REF = pd.DataFrame(
    [
        {**BASE, **r}
        for r in [
            {
                "ref_id": "r1",
                "org_id": "o1",
                "keys": CF.org_key("Petro Energy Company", ""),
                "kind": BUSINESS,
                "fossil": "tier: tier_1",
                "fossil_tier": "tier 1",
            },
            {
                "ref_id": "r2",
                "org_id": "o2",
                "keys": CF.org_key("Wind People", ""),
                "kind": "civil_society_and_other_non_state",
            },
            {
                "ref_id": "r3",
                "org_id": "o3",
                "keys": CF.org_key("Maybe Gas Limited", ""),
                "kind": BUSINESS,
            },
        ]
    ]
)
M = E.Matcher(REF, {"o1": {"Norway"}, "o2": {"Norway"}, "o3": {"Norway"}})
EMPTY_COUNTS = pd.DataFrame(columns=["org_id", "cop", "side", "delegates"])


def working_rows(rows):
    base = {
        "org_id": "",
        "counted_once": "True",
        "badge_type": "Party",
        "sheet_row": "2",
        "Nominated by": "Norway",
        "Name": "",
        "Functional title": "",
        "Department": "",
        "Home organization": "",
        "Relation": "",
        "no_org_reason": "",
        "kind": BUSINESS,
        "kind_method": "organisation search",
        "kind_confidence": "high",
        "business_sector": "fossil",
        "sector_code": "06",
        "sector_basis": "register code",
        "energy_category_proposed": "",
        "fossil_confidence": "",
    }
    return pd.DataFrame([{**base, **r} for r in rows])


WORKING = working_rows(
    [
        {
            "org_id": "o1",
            "Name": "Ana Ruiz",
            "Home organization": "Petro Energy Company",
            "energy_category_proposed": "fossil link, tier 1",
            "fossil_confidence": "high",
        },
        {
            "org_id": "o3",
            "Name": "Luis Paz",
            "Home organization": "Maybe Gas Limited",
            "sheet_row": "3",
            "energy_category_proposed": "fossil link, tier 2",
            "fossil_confidence": "medium",
        },
        {
            "org_id": "o4",
            "Name": "Kari Berg",
            "Home organization": "Sun Farm",
            "sheet_row": "4",
            "business_sector": "electricity",
            "sector_code": "35",
            "energy_category_proposed": "renewables named only",
            "fossil_confidence": "not_applicable",
        },
        {
            "org_id": "o4",
            "Name": "Kari Berg",
            "Home organization": "Sun Farm",
            "badge_type": "Party overflow",
            "counted_once": "False",
            "business_sector": "electricity",
            "sector_code": "35",
            "energy_category_proposed": "renewables named only",
            "fossil_confidence": "not_applicable",
        },
    ]
)


FACTS = P.org_facts(WORKING, approved=True)  # as the tables read once a version is approved


def test_a_fossil_link_is_shown_only_at_high_confidence():
    assert P.shown_energy("fossil link, tier 1", "high", approved=True) == "fossil link, tier 1"
    for category, confidence in [
        ("fossil link, tier 1", "medium"),
        ("fossil link, tier 2", ""),
        ("fossil link, draft tier 3", "high"),
        ("open: still unknown", ""),
        ("open: look-up points to a fossil link, to confirm", "high"),
    ]:
        assert P.shown_energy(category, confidence, approved=True) == P.OPEN
    assert (
        P.shown_energy("renewables named only", "") == "renewables named only"
        and P.shown_energy("", "") == ""
    )


def test_one_row_at_lower_confidence_closes_the_whole_organisation():
    w = working_rows(
        [
            {
                "org_id": "x",
                "energy_category_proposed": "fossil link, tier 1",
                "fossil_confidence": "high",
            },
            {
                "org_id": "x",
                "energy_category_proposed": "fossil link, tier 1",
                "fossil_confidence": "low",
            },
        ]
    )
    assert P.org_facts(w, approved=True)["x"]["energy_shown"] == P.OPEN
    f = FACTS
    assert (f["o1"]["energy_shown"], f["o3"]["energy_shown"], f["o4"]["energy_shown"]) == (
        "fossil link, tier 1",
        P.OPEN,
        None,
    )


def test_latest_table_keeps_the_list_columns_and_hides_what_is_not_settled():
    out = P.latest_table(WORKING, FACTS, approved=True)
    assert len(out) == 3 and out.Name.tolist() == [
        "Ana Ruiz",
        "Luis Paz",
        "Kari Berg",
    ]  # each person once
    a, b, c = (out.iloc[i] for i in range(3))
    assert (a.energy_category, a.energy_confidence, a.sector_code, a.sheet) == (
        "fossil link, tier 1",
        "high",
        "06",
        "Parties",
    )
    assert (
        b.energy_category,
        b.energy_confidence,
        b.business_sector,
        b.sector_code,
        b.sector_name,
    ) == (P.OPEN, "", P.OPEN, P.OPEN, P.OPEN)
    assert c.energy_category == "renewables named only" and c.sector_how == "register code"
    assert "tier 2" not in out.to_csv() and "medium" not in out.to_csv()


def earlier(approved=True):
    d = pd.DataFrame(
        {
            "badge": ["Party", "Party overflow", "Party", "Party"],
            "sheet": ["Parties", "Party overflow", "Parties", "Parties"],
            "sheet_row": [2, 2, 3, 4],
            "Nominated by": ["Norway"] * 4,
            "Name": ["Ana Ruiz", "Luis Paz", "Kari Berg", "Ola Lie"],
            "Functional title": ["Director", "", "", ""],
            "Department": [""] * 4,
            "Home organization": [
                "Petro Energy Company",
                "Maybe Gas Limited",
                "Mail kari@example.org",
                "",
            ],
            "Relation": ["Guest"] * 4,
        }
    )
    kept = E.prepare(d.assign(_row=range(4)))
    kept = kept.assign(Name=d["Name"].loc[kept["_row"]].to_numpy()).drop(columns=["_row"])
    return P.earlier_table(E.classify(kept, M, {}, set()), "COP28", P.org_facts(WORKING, approved))


def test_earlier_table_carries_kind_sector_and_energy_from_the_cop31_organisation():
    out = earlier()
    assert list(out.columns) == [c for c in P.DELEGATE_COLUMNS if c != "entity"]
    a, b, c, d = (out.iloc[i] for i in range(4))
    assert (a.Name, a["Functional title"], a.Relation, a.org_id) == (
        "Ana Ruiz",
        "Director",
        "Guest",
        "o1",
    )
    assert (
        a.kind == BUSINESS and a.kind_confidence == "high" and "organisation search" in a.kind_how
    )
    assert (a.energy_category, a.energy_confidence, a.sector_code) == (
        "fossil link, tier 1",
        "high",
        "06",
    )
    assert a.sector_how == "carried from COP31: register code" and a.match_how.startswith(
        "name match"
    )
    assert (b.org_id, b.energy_category, b.sector_code, b.energy_confidence) == (
        "o3",
        P.OPEN,
        P.OPEN,
        "",
    )
    assert (
        c["Home organization"] == f"Mail {P.EMAIL_MARK}"
        and c.org_id == ""
        and c.energy_category == ""
    )
    assert d.no_org_reason != "" and d.kind == ""


def test_clean_entity():
    web = P.clean_entity("Fastned B.V. (Amsterdam), operator of charging stations", [], True)
    assert web == ("Fastned B.V.", "description after the name cut")
    assert (
        P.clean_entity("Bandwagon Creatives Pte. Ltd., UEN 2020, Singapore", [], True)[0]
        == "Bandwagon Creatives Pte. Ltd."
    )
    assert (
        P.clean_entity("Beijing Assets Co., Ltd. (BSAM)", [], True)[0] == "Beijing Assets Co., Ltd."
    )
    assert (
        P.clean_entity("Ministry of X (Chile)", [], False)[0] == "Ministry of X (Chile)"
    )  # cut only web text
    assert P.clean_entity("ООО «Блум Групп»", [], False)[0] == "ООО Блум Групп"
    assert P.clean_entity("Utz Che'", [], False)[0] == "Utz Che'"
    assert P.clean_entity(
        "MINISTRY OF DEFENCE", ["Ministry of Defence", "MINISTRY OF DEFENCE"], False
    ) == ("Ministry of Defence", "case from a spelling on file")
    assert P.clean_entity("PREFEITURA MUNICIPAL DE BREVES", [], False) == (
        "Prefeitura Municipal de Breves",
        "re-cased by rule",
    )
    assert P.clean_entity("BNP PARIBAS", [], False)[0] == "BNP Paribas"
    assert P.clean_entity("EAC", ["EAC", "East African Community"], False) == (
        "East African Community (EAC)",
        "acronym spelled out from a spelling on file",
    )
    assert P.clean_entity("GIZ", ["GIZ", "Other Body"], False) == (
        "GIZ",
        "acronym: no longer spelling on file",
    )
    assert P.clean_entity("Climate Neutral Tanzania Ltd", [], True) == (
        "Climate Neutral Tanzania Ltd",
        "as identified",
    )


def test_observer_row_counts_for_home_organisation_then_nominating_body():
    d = pd.DataFrame(
        {
            "Nominated by": ["Wind People", "Wind People", "Some Paper", "Norway"],
            "Home organization": [
                "Petro Energy Company",
                "",
                "Wind People",
                "Petro Energy Company",
            ],
            "sheet_group": ["NGO", "NGO", "media", "Party"],
        }
    )
    counts, seen = P.sheet_counts(d, "COP29", M)
    got = {(r.org_id, r.side): r.delegates for r in counts.itertuples()}
    assert got == {("o1", "observer"): 1, ("o2", "observer"): 1, ("o2", "other_sheets"): 1}
    assert seen == {"o1": {"Petro Energy Company"}, "o2": {"Wind People"}}


def orgs_frame(rows):
    base = dict.fromkeys(
        [
            "org_id",
            "organisation",
            "spellings",
            "states",
            "kind",
            "identified_by",
            *P.EVIDENCE_COLUMNS,
        ],
        "",
    )
    return pd.DataFrame([{**base, **r} for r in rows])


def test_one_row_per_organisation_with_all_spellings_and_evidence():
    orgs = orgs_frame(
        [
            {
                "org_id": "o1",
                "organisation": "PETRO ENERGY COMPANY",
                "spellings": "PETRO ENERGY COMPANY | Petro Energy Co",
                "states": "Norway",
                "kind_quote": "an oil company",
                "fossil_quote": "produces oil",
                "fossil_url": "https://a.example",
            },
            {
                "org_id": "o1",
                "organisation": "Petro Energy Company",
                "spellings": "Petro Energy Company",
                "states": "Chile",
                "kind_quote": "sells fuel",
            },
            {
                "org_id": "o3",
                "organisation": "Maybe Gas Limited",
                "spellings": "Maybe Gas Limited",
                "states": "Norway",
                "kind_quote": "a firm",
                "fossil_quote": "may sell gas",
                "tier_url": "https://b.example",
                "sector_url": "https://c.example",
                "sources_on_file": "3",
            },
            {
                "org_id": "o9",
                "organisation": "Unsearched Body",
                "spellings": "Unsearched Body",
                "states": "Chile",
            },
        ]
    )
    counts = pd.DataFrame(
        [
            ("o1", "COP28", "party", 3),
            ("o1", "COP30", "observer", 2),
            ("o1", "COP31", "party", 1),
            ("o9", "COP28", "party", 5),
            ("o9", "COP31", "overflow", 4),
        ],
        columns=["org_id", "cop", "side", "delegates"],
    )
    out, left_out = P.organisations_table(
        orgs, FACTS, counts, {"o1": {"Petro Energy"}}, {"o1", "o3"}, set(), set()
    )
    assert (
        not left_out
        and out.org_id.tolist() == ["o1", "o3", "o9"]
        and list(out.columns)[: len(P.ORG_COLUMNS)] == P.ORG_COLUMNS
    )
    a, b, c = (out.iloc[i] for i in range(3))
    assert (
        a.entity == "Petro Energy Company"
        and a.n_spellings == 4
        and "Petro Energy | " in a.spellings
    )
    assert a.kind_quote == "an oil company | sells fuel" and a.states == "Norway; Chile"
    assert (a.energy_category, a.fossil_quote, a.sector_code) == (
        "fossil link, tier 1",
        "produces oil",
        "06",
    )
    assert (a.cop28_party, a.cop28_overflow, a.cop30_observer, a.cop31_party) == (
        "3",
        "0",
        "2",
        "1",
    )
    assert (b.energy_category, b.sector_code, b.fossil_quote, b.tier_url, b.sector_url) == (
        P.OPEN,
        P.OPEN,
        "",
        "",
        "",
    )
    assert b.kind_quote == "a firm"  # the kind evidence stays
    assert b.sources_on_file == ""  # the count includes the fossil pages, so it is hidden too
    assert (
        c.matched_across_years == P.NOT_CARRIED and c.cop28_party == "" and c.cop31_overflow == "4"
    )


def test_organisations_left_out_for_held_key_person_like_and_delegate_name():
    orgs = orgs_frame(
        [
            {
                "org_id": "a",
                "organisation": "Held Body",
                "spellings": "Held Body | HB",
                "states": "Chile; Peru",
            },
            {
                "org_id": "b",
                "organisation": "Self-employed consultant",
                "spellings": "self employed",
                "states": "Chile",
            },
            {
                "org_id": "c",
                "organisation": "A Firm",
                "spellings": "A Firm",
                "states": "Chile",
                "kind_quote": "founded by Ana Ruiz in 2001",
            },
            {
                "org_id": "e",
                "organisation": "Another Firm",
                "spellings": "Another Firm",
                "states": "Chile",
                "fossil_quote": "its chair Ana Ruiz said it drills",
            },
            {
                "org_id": "f",
                "organisation": "Third Firm",
                "spellings": "Third Firm",
                "states": "Chile",
                "tier_quote": "Ana Ruiz, owner",
            },
            {
                "org_id": "d",
                "organisation": "Kept Body",
                "spellings": "Kept Body",
                "states": "Chile",
                "kind_quote": "write to info@kept.org",
            },
        ]
    )
    out, left_out = P.organisations_table(
        orgs, {}, EMPTY_COUNTS, {}, set(), P.PR.name_forms("Ana Ruiz"), {OP.key("Peru", "HB")}
    )
    assert out.org_id.tolist() == ["d"] and out.kind_quote[0] == f"write to {P.EMAIL_MARK}"
    assert left_out == {"contains a delegate's name": 3, "held key": 1, "reads like a person": 1}


def test_readme_says_what_is_shown_and_what_is_not():
    o, w = P.organisations_table(
        orgs_frame([{"org_id": "o1", "organisation": "X", "states": "Chile"}]),
        FACTS,
        EMPTY_COUNTS,
        {},
        set(),
        set(),
        set(),
    )
    text = P.readme({"COP28": earlier()}, o, w, "2026-12-23")
    assert "PROVISIONAL" in text and "only at confidence high" in text and "not matched" in text
    assert "1 organisations carry a fossil link" in text
    assert "no fossil link is shown" in text and "model: not stated" in text
    approved = P.readme({"COP28": earlier()}, o, w, "2026-12-23", approved=True, model="m-1")
    assert "PROVISIONAL" not in approved and "no fossil link is shown" not in approved


# --- rule 7: no link is named in public until the decision log records this version as approved ----------
def test_without_an_approved_version_every_fossil_link_reads_open():
    assert P.shown_energy("fossil link, tier 1", "high") == P.OPEN
    f = P.org_facts(WORKING)
    assert (f["o1"]["energy_shown"], f["o3"]["energy_shown"], f["o4"]["energy_shown"]) == (
        P.OPEN,
        P.OPEN,
        None,
    )
    latest = P.latest_table(WORKING, f)
    text = latest.to_csv() + earlier(approved=False).to_csv()
    assert "fossil link" not in text and ",06," not in text
    assert latest.energy_category.tolist() == [P.OPEN, P.OPEN, "renewables named only"]
    orgs = orgs_frame(
        [
            {
                "org_id": "o1",
                "organisation": "Petro Energy Company",
                "states": "Norway",
                "fossil_quote": "produces oil",
                "fossil_url": "https://a.example",
                "sources_on_file": "2",
            }
        ]
    )
    out, _ = P.organisations_table(orgs, f, EMPTY_COUNTS, {}, set(), set(), set())
    row = out.iloc[0]
    assert (row.energy_category, row.fossil_quote, row.fossil_url, row.sources_on_file) == (
        P.OPEN,
        "",
        "",
        "",
    )


def log_with(tmp_path, row):
    docs = tmp_path / "docs" / "unfccc-delegates"
    docs.mkdir(parents=True)
    head = "# Decisions\n\n## Document status\n\n| Document | Status | Version or date | Recorded in |\n|---|---|---|---|\n"
    (docs / "decisions.md").write_text(head + row + "\n")
    return tmp_path


def test_approval_is_read_from_the_decision_log_for_this_version_only(tmp_path):
    name = f"`{P.PUBLIC_NAME}`"
    v = P.VERSION
    assert not P.links_approved(log_with(tmp_path / "a", ""))
    assert not P.links_approved(
        log_with(tmp_path / "b", f"| {name} | draft | v{v}, not approved | x |")
    )
    assert not P.links_approved(
        log_with(tmp_path / "c", f"| {name} | approved | v{v - 1}, 2026-12-23 | x |")
    )
    assert not P.links_approved(
        log_with(tmp_path / "d", f"| {name} | approved | v{v}1, 2026-12-23 | x |")
    )
    assert P.links_approved(
        log_with(tmp_path / "e", f"| {name} | approved | v{v}, 2027-01-05 | x |")
    )
