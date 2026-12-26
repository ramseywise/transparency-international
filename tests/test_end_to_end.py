"""One made-up run from a participant list to a checked look-up record and its run line.

Nothing here is real: the workbook, the organisations, the model's replies and the web page are written in
this file. No connection is opened (every socket is refused) and no paid service is called. What it holds
together is the order of the steps and what each hands to the next: clean -> the organisation pairs ->
the plan of a run -> ask, check, save -> the typed record -> the columns beside the organisation table ->
the run line. It does not show that the real data gives the report's numbers; `ti run verify` does that.
"""

import json
import socket

import pandas as pd
import pytest

from ti.studies.unfccc_delegates.lookups import one_pass as OP
from ti.studies.unfccc_delegates.prepare.clean import EU_SCOPE, RAW_COLUMNS, run_cleaning
from ti.tools.web import llm, pages, runs

PAGE = {
    "https://gasco.example/about": "Gas Co produces oil and gas in three countries.",
    "https://windco.example/": "Wind Co builds offshore wind farms.",
}


def _row(nominator, name, org):
    return {
        "Nominated by": nominator,
        "Name": name,
        "Functional title": "Adviser",
        "Department": None,
        "Home organization": org,
        "Relation": None,
    }


class _Api:
    """Answers by organisation; counts what it was sent."""

    def __init__(self, answers):
        self.answers, self.sent, self.messages = answers, [], self

    def create(self, **params):
        text = params["messages"][0]["content"]
        self.sent.append(text)
        org = text.split("organisation: ")[1].split("\n")[0]
        reply = self.answers[org]
        return type(
            "M",
            (),
            {
                "content": [type("B", (), {"type": "text", "text": json.dumps(reply)})()],
                "stop_reason": "refusal" if reply is None else "end_turn",
                "usage": None,
            },
        )()


def test_a_made_up_run_from_list_to_checked_record(tmp_path, monkeypatch):
    monkeypatch.setattr(
        socket, "socket", lambda *a, **k: pytest.fail("the made-up run opened a connection")
    )
    # a model must have a price before anything is sent (issue 17): the made-up one is given one
    monkeypatch.setitem(llm.PRICES, "made-up-model", (1.0, 1.0, 1.0, 1.0))
    monkeypatch.setattr(
        pages,
        "fetch",
        lambda url, client, cache=None: {"ok": url in PAGE, "text": PAGE.get(url, "")},
    )

    # 1. clean a made-up list
    people = [
        _row("Chile", "Person 1", "Gas Co"),
        _row("Chile", "Person 2", "Gas Co"),
        _row("Chile", "Person 3", "Wind Co"),
        _row("Peru", "Person 4", "Quiet Holdings"),
        _row("Peru", "Person 5", "Mute Partners"),
        _row("Peru", "Person 6", "Held Body"),
        _row("Peru", "Person 7", None),
    ]
    # the cleaning step checks that every EU nominator is in the file; each gets one row with no organisation
    people += [_row(n, f"Person E{i}", None) for i, n in enumerate(EU_SCOPE)]
    raw = tmp_path / "list.xlsx"
    with pd.ExcelWriter(raw) as xl:
        pd.DataFrame(people, columns=RAW_COLUMNS).to_excel(xl, sheet_name="Parties", index=False)
        pd.DataFrame([_row("Chile", "Person 1", "Gas Co")], columns=RAW_COLUMNS).to_excel(
            xl, sheet_name="Party overflow", index=False
        )
    stats = run_cleaning("all", out=tmp_path / "processed", raw=raw)
    cleaned = pd.read_parquet(tmp_path / "processed" / "delegates.parquet")
    assert stats["scope"] == "all" and len(cleaned) == 8 + len(
        EU_SCOPE
    )  # the overflow copy is still a row here

    # 2. the pairs a look-up starts from: organisations only, no people
    working = tmp_path / "delegates_working.csv"
    cleaned.to_csv(working, index=False)
    orgs = OP.pairs(working)
    assert sorted(orgs["organisation"]) == [
        "Gas Co",
        "Held Body",
        "Mute Partners",
        "Quiet Holdings",
        "Wind Co",
    ]
    assert list(orgs.columns) == ["delegation", "organisation"]
    key = {o: OP.key(d, o) for d, o in zip(orgs["delegation"], orgs["organisation"], strict=True)}

    # 3. the plan: a held key is never sent, an unknown key is named
    records = tmp_path / "records"
    plan = OP.plan([*key.values(), "nokey0000000"], orgs, records, held={key["Held Body"]})
    assert (
        len(plan["todo"]) == 4
        and plan["held"] == [key["Held Body"]]
        and plan["missing"] == ["nokey0000000"]
    )

    # 4. ask, check, save: one of each ending
    api = _Api(
        {
            "Gas Co": {
                "identified": "yes",
                "kind": "business_and_commercial",
                "sector": "oil and gas",
                "fossil": "tier_1",
                "renewable": "no",
                "url": "https://gasco.example/about",
                "quote": "produces oil and gas",
            },
            "Wind Co": {
                "identified": "yes",
                "kind": "business_and_commercial",
                "sector": "wind",
                "fossil": "tier_1",
                "renewable": "yes",
                "url": "https://windco.example/",
                "quote": "operates coal mines",
            },  # a quote that is not on the page
            "Quiet Holdings": {"identified": "no"},
            "Mute Partners": None,
        }
    )  # a refusal
    usage = llm.Usage()
    results = OP.run(
        plan["todo"],
        api,
        None,
        usage,
        "made-up-model",
        "0.00",
        records,
        None,
        held={key["Held Body"]},
        workers=1,
    )
    assert len(api.sent) == 4 and not any("Held Body" in s or "Person" in s for s in api.sent)
    assert {r["key"]: runs.outcome(r) for r in results} == {
        key["Gas Co"]: "completed",
        key["Wind Co"]: "quote_not_on_page",
        key["Quiet Holdings"]: "nothing_to_check",
        key["Mute Partners"]: "no_answer",
    }

    # 5. the records: three saved whole, none for the refusal or the held key; how each was made is on it
    saved = OP.typed(records)
    assert set(saved) == {key["Gas Co"], key["Wind Co"], key["Quiet Holdings"]}
    assert (
        saved[key["Gas Co"]].ran.model == "made-up-model"
        and saved[key["Gas Co"]].ran.codebook_version == "0.00"
    )
    assert not list(records.glob("*.tmp")) and not list(records.glob(".*"))

    # 6. only the checked result reaches the table; the others stay blank, not "none found"
    table = OP.columns(orgs, records).set_index("organisation")
    assert table.loc["Gas Co", "org_onepass_fossil"] == "tier_1"
    assert table.loc["Gas Co", "org_onepass_quote"] == "produces oil and gas"
    for other in ("Wind Co", "Quiet Holdings", "Mute Partners", "Held Body"):
        assert table.loc[other, list(OP.COLS)].tolist() == [""] * len(OP.COLS)
    assert OP.resting_on("https://gasco.example/about", records) == [key["Gas Co"]]

    # 7. the run line; and a second run sends only what has no record
    line = runs.manifest(
        "made-up run",
        "made-up-model",
        "0.00",
        plan,
        results,
        usage.as_dict(),
        "2026-12-23",
        tmp_path,
    )
    assert line["outcomes"] == {
        "completed": 1,
        "held": 1,
        "no_answer": 1,
        "not_in_table": 1,
        "nothing_to_check": 1,
        "quote_not_on_page": 1,
    }
    api.sent.clear()
    again = OP.plan(list(key.values()), orgs, records, held={key["Held Body"]})
    assert [r["organisation"] for r in again["todo"]] == ["Mute Partners"] and len(
        again["saved"]
    ) == 3
