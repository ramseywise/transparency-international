import pandas as pd

from ti.studies.unfccc_delegates.lookups import search_lists as S
from ti.studies.unfccc_delegates.rules import not_a_body as NB


def row(n, **kw):
    base = {c: "" for c in S.ORIGINAL} | {
        "badge": "Party",
        "sheet_row": str(n),
        "delegation": "X",
        "counted_once": "True",
        "status": "needs work: 3 searched, still unknown",
        "kind_final": "unknown",
        "next_step": NB.KIND_STEP,
        "review_json": "",
    }
    return base | kw


def test_each_delegate_goes_to_one_list():
    p, o = S.split(
        pd.DataFrame(
            [
                row(1, **{"Home organization": "Kinshasa"}),
                row(2, **{"Home organization": "Example Body"}),
                row(3, status="needs work: 5 needs person search"),
                row(4, next_step=NB.PERSON_STEP),
                row(
                    5,
                    status="needs work: 4 needs organisation search",
                    **{"Home organization": "New Body"},
                ),
                row(
                    6,
                    status="needs work: 4 needs organisation search",
                    next_step=NB.DEPT_STEP,
                    Department="Dept Body",
                    **{"Home organization": "Kinshasa"},
                ),
                row(7, kind_final="business_and_commercial", **{"Home organization": "Firm"}),
                row(9, status="done", kind_final="public_sector", next_step=NB.PERSON_STEP),
                row(8, counted_once="False", status="needs work: 5 needs person search"),
            ]
        )
    )
    assert dict(zip(p.sheet_row, p.group, strict=False)) == {
        "1": S.G_MOVED,
        "3": S.G_NEW,
        "4": S.G_DONE,
        "9": S.G_ROLE,
    }
    assert dict(zip(o.sheet_row, o.organisation_to_search, strict=False)) == {
        "2": "Example Body",
        "6": "Dept Body",
    }


def test_a_chamber_of_commerce_stays_an_organisation():
    assert S.no_body("-") and S.no_body("Dammam") and not S.no_body("Chambre de Commerce")


def test_fossil_queue_is_largest_first_and_leaves_out_banks_and_done():
    names = ["Big Ltd", "Small Ltd", "Some Bank", "Done Ltd", "Gone Ltd", "School"]
    orgs = pd.DataFrame(
        {
            "organisation_id": names,
            "organisation": names,
            "delegates": [3, 1, 9, 2, 2, 5],
            "fossil_renewable_lookup_needed": ["yes"] * 5 + ["no"],
        }
    )
    o = pd.DataFrame(
        [{"organisation_id": n, "delegation": "X", "organisation_to_search": n} for n in names]
        + [{"organisation_id": "Big Ltd", "delegation": "Y", "organisation_to_search": "Big Ltd"}]
    )
    table = pd.DataFrame(
        {"delegation": ["X"] * 4, "organisation": ["Big Ltd", "Small Ltd", "Some Bank", "Done Ltd"]}
    )
    queue, out = S.fossil_queue(orgs, o, table, {S.OP.key("X", "Done Ltd")})
    assert [q["organisation"] for q in queue] == ["Big Ltd", "Small Ltd"]
    assert queue[0]["delegates"] == 2 and len(queue[0]["also_keys"]) == 1
    assert out["bank"] == ["Some Bank"] and out["already looked up"] == ["Done Ltd"]
    assert out["not in the table"] == ["Gone Ltd"] and not out["held"]
