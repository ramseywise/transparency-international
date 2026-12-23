"""Earlier COPs by hard rules (analysis/earlier_years.py) and the Bagozzi spellings in the reference."""

import pandas as pd

from ti.studies.unfccc_delegates.report import carry_forward as CF
from ti.studies.unfccc_delegates.report import earlier_years as E


def ref_frame(rows):
    base = {
        "kind": "",
        "fossil": "",
        "fossil_tier": "",
        "kind_method": "",
        "fossil_link": "",
        "quotes": "[]",
    }
    df = pd.DataFrame([{**base, **r} for r in rows])
    return df


REF = ref_frame(
    [
        {
            "ref_id": "r1",
            "org_id": "o1",
            "keys": CF.org_key("Petro Energy Company", ""),
            "kind": "business_and_commercial",
            "fossil": "tier: tier_1",
            "fossil_tier": "tier 1",
        },
        {
            "ref_id": "r2",
            "org_id": "o2",
            "keys": "ministry of environment|Spain",
            "kind": "public_sector",
        },
        {
            "ref_id": "r3",
            "org_id": "o3",
            "keys": "national agency for green growth|Kenya",
            "kind": "public_sector",
        },
        {
            "ref_id": "r4",
            "org_id": "o4",
            "keys": "wind people|*",
            "kind": "civil_society_and_other_non_state",
            "fossil": "none found",
        },
    ]
)
PARTIES = {"o1": {"Norway"}, "o2": {"Spain"}, "o3": {"Kenya"}, "o4": {"Norway"}}


def test_party_aliases():
    assert (
        E.party("Netherlands (Kingdom of the)")
        == E.party("Netherlands ( Kingdom of the)")
        == "Netherlands"
    )
    assert E.party("Nauru") == "Naoero"


def test_prepare_drops_overflow_duplicate_and_names():
    d = pd.DataFrame(
        {
            "badge": ["Party", "Party overflow", "Party overflow"],
            "Nominated by": ["Chile"] * 3,
            "Name": ["Ana Ruiz", "Ruiz, Ana", "Luis Paz"],
            "Home organization": ["x", "x", "y"],
        }
    )
    out = E.prepare(d)
    assert len(out) == 2 and "Name" not in out.columns and out.person_key.notna().all()


def test_translation_pairs_both_directions():
    pairs = CF.translation_pairs(
        ["Ministerio de Ambiente", "Same"], ["Ministry of Environment", "Same"]
    )
    assert "ministry of environment" in pairs["ministerio de ambiente"]
    assert "ministerio de ambiente" in pairs["ministry of environment"]
    assert "same" not in pairs


def test_add_translated_keeps_scope_and_marks_source():
    pairs = {
        "ministry of environment": {"ministerio de ambiente"},
        "wind people": {"gente del viento"},
    }
    out = CF.add_translated(REF, pairs)
    r2 = out.set_index("ref_id").loc["r2"]
    assert (
        r2.keys_translated == "ministerio de ambiente|Spain"
        and "machine translation" in r2.keys_translated_source
    )
    assert out.set_index("ref_id").loc["r4"].keys_translated == "gente del viento|*"
    assert out.set_index("ref_id").loc["r1"].keys_translated == ""


def matcher(pairs=None):
    ref = CF.add_translated(REF, pairs or {})
    return E.Matcher(ref, PARTIES)


def test_match_methods():
    m = matcher({"ministry of environment": {"ministerio de ambiente"}})
    assert m.find("Petro Energy Company", "Chile") == (["r1"], "exact key")
    assert m.find("Energy Petro Company", "Chile") == (["r1"], "word order")
    assert m.find("Ministerio de Ambiente", "Spain") == (["r2"], "machine translation")
    assert m.find("Ministerio de Ambiente", "Peru") == ([], "")  # a ministry never crosses Parties
    assert m.find("Wind People (WP)", "Chile") == (["r4"], "part of the name")
    assert m.find("NAGG", "Kenya") == (["r3"], "acronym")
    assert m.find("NAGG", "Ghana") == ([], "")  # acronym only within the Party


def test_acronym_must_be_unique():
    ref = pd.concat(
        [
            REF,
            ref_frame(
                [
                    {
                        "ref_id": "r5",
                        "org_id": "o5",
                        "keys": "nairobi green growth|Kenya",
                        "kind": "public_sector",
                    }
                ]
            ),
        ],
        ignore_index=True,
    )
    m = E.Matcher(CF.add_translated(ref, {}), {**PARTIES, "o5": {"Kenya"}})
    assert m.find("NGG", "Kenya") == (["r5"], "acronym")  # initials of o5 only
    ref2 = pd.concat(
        [
            ref,
            ref_frame(
                [
                    {
                        "ref_id": "r6",
                        "org_id": "o6",
                        "keys": "nairobi gas group|Kenya",
                        "kind": "business_and_commercial",
                    }
                ]
            ),
        ],
        ignore_index=True,
    )
    m2 = E.Matcher(CF.add_translated(ref2, {}), {**PARTIES, "o5": {"Kenya"}, "o6": {"Kenya"}})
    assert m2.find("NGG", "Kenya") == ([], "")


def test_one_groups_and_fossil_columns():
    m = matcher()
    bocc = E.bocc_index(
        pd.DataFrame(
            {
                "issuer_name": ["Big Gas Ltd"],
                "name_no_bracket": ["Big Gas"],
                "proposed_tier": ["tier 1"],
            }
        )
    )
    ck = {"chile"}
    assert E.one("", "Chile", m, bocc, ck)["group"] == E.A
    assert E.one("Chile", "Chile", m, bocc, ck)["no_org_reason"] == "country_name"
    r = E.one("Petro Energy Company", "Chile", m, bocc, ck)
    assert (
        r["group"] == E.B
        and r["ours_fossil"] == "linked: tier 1"
        and r["kind_how"] == "reference: exact key"
    )
    r = E.one("Big Gas", "Chile", m, bocc, ck)
    assert r["bocc_tier"] == "tier 1" and r["ours_fossil"] == ""
    assert E.one("Wind People", "Chile", m, bocc, ck)["ours_fossil"] == "no link found"
    assert E.one("Zqxv Holdings Blorb", "Chile", m, bocc, ck)["group"] in (E.B, E.C)


def test_draft_tier_not_counted():
    ref = ref_frame(
        [
            {
                "ref_id": "r9",
                "org_id": "o9",
                "keys": "draft oil|*",
                "kind": "business_and_commercial",
                "fossil": "tier: tier_2",
                "fossil_tier": "tier 2, draft supplier reading",
            }
        ]
    )
    m = E.Matcher(CF.add_translated(ref, {}), {})
    assert E.one("Draft Oil", "Chile", m, {}, set())["ours_fossil"] == ""


def test_bocc_shared_key_left_out():
    b = E.bocc_index(
        pd.DataFrame(
            {
                "issuer_name": ["Alpha Oil", "Alpha Oil Corp"],
                "name_no_bracket": ["X", "X"],
                "proposed_tier": ["tier 1", "tier 2"],
            }
        )
    )
    assert "x" not in b


def test_summarise_counts_people_by_opaque_key_only():
    rows = []
    for cop in ("COP28", "COP29"):
        rows.append(
            {
                "cop": cop,
                "badge": "Party",
                "party": "Chile",
                "person_key": "k1",
                "group": E.B,
                "kind": "business_and_commercial",
                "kind_how": "reference: exact key",
                "entity": "o1",
                "ours_fossil": "linked: tier 1",
                "bocc_tier": "",
                "bocc_issuer": "",
                "conflict": False,
                "no_org_reason": "",
                "Home organization": "Petro",
            }
        )
    rows.append(
        {
            **rows[0],
            "cop": "COP29",
            "person_key": "k2",
            "group": E.A,
            "kind": "",
            "kind_how": "",
            "entity": "",
            "ours_fossil": "",
            "no_org_reason": "blank",
        }
    )
    t = E.summarise(pd.DataFrame(rows))
    allrow = t["fossil_person_repeaters"].set_index("cop").loc["all"]
    assert allrow.fossil_linked_at_another_cop == 1 and allrow.same_entity_at_two_or_more_cops == 1
    assert t["fossil_entity_repeaters"].set_index("n_cops").loc[2, "entities"] == 1
    for df in t.values():
        assert "Name" not in df.columns


def test_sheet_groups_cover_all_years_spellings():
    g = E.sheet_group
    assert g("Parties") == g("Party overflow") == "Party"
    assert g("Observer States overflow") == "observer state"
    assert (
        g("UN Secr. units and bodies overf")
        == g("Special. agencies & rel. org.")
        == "UN and agencies"
    )
    assert g("Intergovernmental orgs.") == "IGO" and g("Non-governmental organizations") == "NGO"
    assert g("Global climate action") == "global climate action" and g("Media") == "media"
    assert g("Host country guests") == g("Temporary passes") == "other"


def test_presence_rows_roles_and_no_org():
    d = pd.DataFrame(
        {
            "Nominated by": ["Chile", "Green Watch", "Chile"],
            "Home organization": ["Petro Energy", "Green Watch", "Chile"],
            E.DECLARED: ["", "NGO", ""],
            "sheet_group": ["Party", "NGO", "Party"],
        }
    )
    r = E.presence_rows(d, "COP30", {"chile"})
    assert len(r) == 3  # country name skipped; observer gives two roles
    assert set(r.role) == {"home organisation", "nominating body"}
    assert r.loc[r.sheet_group == "NGO", "declared_type"].tolist() == ["NGO", ""]


def test_triangulate_finds_leads_on_other_sheets():
    all_ = pd.DataFrame(
        {"cop": ["COP30"], "party": ["Chile"], "Home organization": ["Andes Fund"], "group": [E.C]}
    )
    pid = E.sorted_key(CF.org_key("Andes Fund", "Chile"))
    pres = pd.DataFrame(
        {
            "pid": [pid, pid, pid],
            "cop": ["COP30", "COP29", "COP29"],
            "sheet_group": ["Party", "Party", "NGO"],
            "role": ["home organisation"] * 3,
            "declared_type": ["", "", "Foundation"],
        }
    )
    names, leads = E.triangulate(all_, pres)
    r = names.iloc[0]
    assert (
        r.party_cops == 2
        and r.observer_sheets == "NGO"
        and r.declared_type.startswith("Foundation")
    )
    assert leads.iloc[0].names_with_any_lead == 1


def test_patterns_and_flows():
    f = pd.DataFrame(
        {
            "cop": [
                "COP28",
                "COP29",
                "COP30",
                "COP31",
                "COP28",
                "COP29",
                "COP30",
                "COP31",
                "COP29",
                "COP28",
                "COP30",
            ],
            "badge": ["Party"] * 4
            + ["Party overflow", "Party", "NGO", "Party", "Party", "Party", "Party"],
            "bocc": ["a"] * 4 + ["b", "b", "c", "c", "d", "e", "e"],
        }
    )
    p = E.patterns(f, "bocc").set_index("entity")
    assert p.loc["a", "pattern"] == "all four" and p.loc["b", "pattern"] == "leaving"
    assert p.loc["c", "pattern"] == "entering" and p.loc["c", "badges"] == "Party + observer"
    assert p.loc["d", "pattern"] == "came and went" and p.loc["e", "pattern"] == "intermittent"
    fl = E.flows(p.reset_index()).set_index("cop")
    assert fl.loc["COP30", "first_seen_here"] == 1 and fl.loc["COP29", "not_seen_later"] == 2


def test_person_paths_counts_only():
    base = {
        "badge": "Party",
        "party": "Chile",
        "kind": "",
        "kind_how": "",
        "bocc_tier": "",
        "bocc_issuer": "",
        "conflict": False,
        "no_org_reason": "",
        "Home organization": "x",
        "ours_fossil": "",
        "entity": "",
    }
    rows = [
        {
            **base,
            "cop": "COP29",
            "person_key": "k",
            "group": E.B,
            "entity": "o1",
            "ours_fossil": "linked: tier 1",
        },
        {**base, "cop": "COP30", "person_key": "k", "group": E.A},
        {**base, "cop": "COP28", "person_key": "k", "group": E.C},
    ]
    paths, mix = E.person_paths(pd.DataFrame(rows))
    got = {(r.direction, r.seen_as): r.persons for r in paths.itertuples()}
    assert got == {("later COP", "no organisation given"): 1, ("earlier COP", "kind unknown"): 1}
    assert mix.empty and "person_key" not in paths.columns


def test_search_queue_puts_leads_first_and_never_holds_a_held_key():
    from ti.studies.unfccc_delegates.lookups import one_pass as OP

    rec = pd.DataFrame(
        {
            "party": ["Chad", "Peru"],
            "Home organization": ["Alpha Group", "Beta SA"],
            "why": "recurring unknown",
            "delegates": [5, 3],
        }
    )
    leads = pd.DataFrame(
        {
            "party": ["Peru", "Chad"],
            "Home organization": ["Beta SA", "Gamma Ltd"],
            "why": "lead",
            "delegates": [1, 2],
        }
    )
    q = E.search_queue(rec, leads, held={OP.key("Chad", "Gamma Ltd")})
    assert [e["organisation"] for e in q] == ["Beta SA", "Alpha Group"]
    assert q[0]["why"] == "lead" and q[0]["key"] == OP.key("Peru", "Beta SA")
