import pandas as pd

from ti.studies.unfccc_delegates.assemble import delegates_share as S


def row(**kw):
    base = dict.fromkeys(
        [
            "badge_type",
            "Nominated by",
            "Name",
            "Functional title",
            "Department",
            "Home organization",
            "Relation",
            "matched_entity",
            "org_id",
            "identified_by",
            "kind",
            "business_sector",
            "sector_code",
            "energy_category",
            "energy_category_proposed",
            "kind_source_url",
            "sector_source_url",
            "fossil_source_url",
            "tier_source_url",
            "kind_quote",
            "fossil_quote",
            "tier_quote",
            "no_org_reason",
            "basis",
            "expansion_list_company",
        ],
        "",
    )
    return {**base, "counted_once": "True", **kw}


def test_columns_and_people_counted_once():
    out, _ = S.condense(pd.DataFrame([row(Name="A"), row(Name="A", counted_once="False")]))
    assert list(out.columns) == S.COLUMNS
    assert len(out) == 1


def test_evidence_is_grouped_by_url_and_quote_and_local_paths_are_removed():
    out, store = S.condense(
        pd.DataFrame(
            [
                row(
                    org_id="o1",
                    matched_entity="Acme",
                    kind_source_url="https://a.example",
                    kind_quote="q1",
                    fossil_source_url="file:///Users/someone/w/unfccc/literature/x.csv",
                    fossil_quote="q2",
                    tier_source_url="tier_1: https://t.example | tier_2A: https://u.example",
                    tier_quote="tier_1: oil | gas | tier_2A: coal",
                )
            ]
        )
    )
    assert out.evidence_id[0] == "o1"
    assert store["o1"] == {
        "organisation": "Acme",
        "kind": [{"url": "https://a.example", "quote": "q1"}],
        "fossil": [
            {"url": "study file, not a public page: unfccc/literature/x.csv", "quote": "q2"}
        ],
        "tier": [
            {"tier": "tier_1", "url": "https://t.example", "quote": "oil | gas"},
            {"tier": "tier_2A", "url": "https://u.example", "quote": "coal"},
        ],
    }


def test_same_evidence_is_stored_once_and_different_evidence_apart():
    rows = [
        row(org_id="o1", kind_quote="a"),
        row(org_id="o1", kind_quote="a"),
        row(org_id="o1", kind_quote="b"),
        row(org_id="o2"),
    ]
    out, store = S.condense(pd.DataFrame(rows))
    assert list(out.evidence_id) == ["o1", "o1", "o1.2", ""]
    assert list(store) == ["o1", "o1.2"]


def test_sector_not_applicable_and_missing_are_told_apart():
    rows = [
        row(kind="public_sector"),
        row(kind="unknown", sector_code="unknown"),
        row(kind=S.BUSINESS, business_sector="unknown"),
        row(
            kind=S.BUSINESS,
            business_sector="fossil",
            sector_code="B05",
            energy_category_proposed="open: still unknown",
        ),
    ]
    out, _ = S.condense(pd.DataFrame(rows))
    assert list(out.sector_code) == ["NaN", "null", "null", "B05"]
    assert out.sector_name[3] == "05 Coal and lignite mining"
    assert out.energy_category[3] == "open: still unknown"


def test_no_usable_organisation_is_kept_and_list_match_has_a_source():
    out, store = S.condense(
        pd.DataFrame(
            [
                row(no_org_reason="placeholder", identified_by="1 identified by rule"),
                row(basis=S.EXPANSION_BASIS, expansion_list_company="Acme"),
            ]
        )
    )
    assert out.identified_by[0] == "no usable organisation: placeholder; 1 identified by rule"
    assert store[out.evidence_id[1]]["tier"] == [
        {"note": "name match: Acme", "url": S.EXPANSION_URL}
    ]


def test_person_search_page_only_on_rows_labelled_from_it():
    rows = [
        row(Name="A", basis=S.PERSON_BASIS + " (kind of body)", **{"Nominated by": "X"}),
        row(Name="A", basis="other", **{"Nominated by": "X"}),
    ]
    out, store = S.condense(pd.DataFrame(rows), {("A", "X"): ("Acme", "https://e.example")})
    assert store[out.evidence_id[0]]["person"][0]["url"] == "https://e.example"
    assert out.evidence_id[1] == ""
