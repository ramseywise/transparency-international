"""Hard rules for entries that name no organisation, for look-ups that identified nothing.

Ramsey, 2026-12-07: an entry that is not an organisation (a general word, a role, a place, a
person) belongs with "no organisation declared", not with "organisation searched, not
identified". The lists below were written after seeing the names (rule 9; decisions.md,
2026-12-07). PROVISIONAL, not approved by the lead researcher.

Rules, first match wins. Each gives a reason in the wording of ti.studies.unfccc_delegates.prepare.orgs:
  1 no letters, or a placeholder word                      placeholder
  2 the cleaning rules themselves (ti.studies.unfccc_delegates.prepare.orgs)          generic / country_name / person_or_title
  3 the 2026-12-03 list (ti.studies.unfccc_delegates.rules.not_a_body)              generic
  4 general words and sector descriptions (GENERIC)        generic
  5 a unit of an unnamed body (UNIT)                       generic
  6 a job or role (ROLE)                                   person_or_title
  7 a town, region or address (PLACES)                     place_name
  8 the entry is the delegate's own name, with or without a company form; compared in code
    with the Name column, never searched, never printed    person_or_title

Not a rule, on purpose: abbreviations and names shared by several bodies. They name a body we
could not tell apart and stay "could be several entities" (codebook section 7).

Reads the one-pass records and inputs and the delegate table; changes none of them (rule 5:
the look-up result stays, the reason sits beside it).

Run from the study folder:
    uv run python -I -m ti.studies.unfccc_delegates.rules.not_declared
Output: outputs/review-lists/7_not_declared_by_rule.csv
"""

from __future__ import annotations

import csv
import glob
import json
import re
from collections import Counter, defaultdict

import pandas as pd

from ti.studies.unfccc_delegates import tables
from ti.studies.unfccc_delegates.prepare import orgs as O
from ti.studies.unfccc_delegates.rules import name_rules as N
from ti.studies.unfccc_delegates.rules import not_a_body as B

RECORDS = "data/processed/one-pass/records/*.json"
INPUTS = [
    "data/processed/one-pass/inputs.json",
    "data/processed/one-pass/sector_queue_inputs.json",
    "data/processed/one-pass/never_searched_inputs.json",
]
DELEGATES = tables.CLEANED
OUT = "outputs/review-lists/7_not_declared_by_rule.csv"

PLACEHOLDER = {"tbc", "tbd", "n.a", "n a", "nd", "to be confirmed", "a confirmer"}

GENERIC = {
    N.norm(x)
    for x in """
farmer|community|business|business man|businessman|companie|company|infrastracture|infrastructure
environment|environnement|environnementale|mitigation|sustainability|diaspora|partners|partnership
synergies|private sector|secteur prive|prive|societe civle|sociate civile|societe civile
civil society|regional organisation|regional organization|organisation de cooperation
collecivite territoriale|collectivite territoriale|commune|milieu urbaine|persona natural
acdemic|academic|engeneer|engineer|n.g.o|ngo|cbo|international relations|national committee
independent private sector|independent public policy sector|private sector liason
private sector liaison|works as an expert with organizations|organisation des producteurs
delegacion chilena|estructura regional|wildlife conservation organisation
""".replace("\n", "|").split("|")
    if x.strip()
}

UNIT = re.compile(
    r"^(public relations (department|service)|environment unit"
    r"|community engagement and development)$"
)

ROLE = re.compile(
    r"^(deputy head|senior advis[eo]r|external advis[eo]r|secretary of party|protocol officer"
    r"|special envoy|personal assistant|private secretary)\b"
    r"|\b(youth representative|traditional owner)$"
)

# Towns and regions seen as the whole entry. A country is caught by the cleaning rule.
PLACES = {
    N.norm(x)
    for x in """
banjul|minneapolis|baghdad|beni/ nord kivu|beni / nord kivu|nord kivu|ulaanbaatar|abidjan|dakar
cotonou|ndjamena|n'djamena|lagos|abuja|kampala|bujumbura|tunis|amman|dubai|abu dhabi|doha|riyadh
""".replace("\n", "|").split("|")
    if x.strip()
}

LEGAL = {
    "ltd",
    "limited",
    "llc",
    "inc",
    "co",
    "gmbh",
    "sarl",
    "sa",
    "fop",
    "ip",
    "ooo",
    "pty",
    "plc",
    "company",
    "consulting",
    "consultancy",
    "sustainability",
    "advisory",
    "group",
    "and",
    "the",
}


# A title that goes on to name a body ("Head of X", "Advisor for Y", "(ACRONYM)"): the body may
# still be worth a look-up, so the list marks it for review instead of settling it.
BODY_IN_TITLE = re.compile(r"\b(of|for|por|de|du|at|to)\b.*\w{3}|\(|,")
HONORIFIC = re.compile(r"^(mr|mrs|ms|dr|prof|sir|madam|mme|m)\b\.?\s")


def body_in_title(entry, got) -> bool:
    return (
        got[0] == O.REASON_PERSON_TITLE
        and not got[1].startswith("8")
        and bool(BODY_IN_TITLE.search(N.norm(entry)))
    )


def tokens(s) -> list[str]:
    return [t for t in re.findall(r"[^\W\d_]+", N.norm(s)) if len(t) > 1]


def own_name(entry, person) -> bool:
    """The entry is the delegate's own name: every word of the entry, company forms aside, is a
    word of the name, and at least two words match."""
    e = [t for t in tokens(entry) if t not in LEGAL]
    p = set(tokens(person))
    return len(e) >= 2 and len(p) >= 2 and all(t in p for t in e)


def reason(entry, countries=frozenset(), people=()) -> tuple[str, str] | None:
    """(reason, rule) if the entry names no organisation, else None."""
    n = N.norm(entry).strip(" .,;:")
    if not re.search(r"[^\W\d_]", n) or n in PLACEHOLDER or N.is_placeholder(entry):
        return O.REASON_PLACEHOLDER, "1 no letters or a placeholder"
    r = O.no_org_reason(str(entry).strip(), entry, countries)
    if r:
        return r, "2 cleaning rule"
    if B.is_not_a_body(entry):
        return O.REASON_GENERIC, "3 list of 2026-12-03"
    if n in GENERIC:
        return O.REASON_GENERIC, "4 general word or sector description"
    if UNIT.search(n):
        return O.REASON_GENERIC, "5 unit of an unnamed body"
    if ROLE.search(n):
        return O.REASON_PERSON_TITLE, "6 job or role"
    if n in PLACES:
        return "place_name", "7 town, region or address"
    if any(own_name(entry, p) for p in people):
        return O.REASON_PERSON_TITLE, "8 the delegate's own name"
    return None


def main() -> None:
    d = pd.read_parquet(DELEGATES, columns=["Nominated by", "Name", "Home organization"])
    countries = frozenset(
        O.normalise_org_name(re.sub(r"\s*\(.*\)$", "", x), strip_legal=False)
        for x in d["Nominated by"].dropna().unique()
    )
    people = defaultdict(set)
    for deleg, name, home in d.itertuples(index=False):
        people[(deleg, N.norm(home))].add(name)

    entries = {}
    for path in INPUTS:
        with open(path) as fh:
            queued = json.load(fh)
        for e in queued:
            entries.setdefault(
                e["key"],
                {
                    "key": e["key"],
                    "delegation": e["delegation"],
                    "organisation": e["organisation"],
                    "delegates": e.get("delegates", ""),
                    "lookup": "not looked up",
                },
            )
    asked = {}  # the look-up may return a corrected name; the rule reads the name as entered
    for k, e in entries.items():
        asked[k] = e["organisation"]
    for f in glob.glob(RECORDS):
        with open(f) as fh:
            r = json.load(fh)
        e = entries.setdefault(
            r["key"],
            {
                "key": r["key"],
                "delegation": r.get("delegation"),
                "organisation": r.get("organisation"),
                "delegates": "",
            },
        )
        e["lookup"] = "identified" if r.get("identified") == "yes" else "not identified"
        asked.setdefault(r["key"], r.get("organisation"))

    rows, tally, n = [], Counter(), Counter()
    for k, e in sorted(entries.items()):
        n[e["lookup"]] += 1
        if e["lookup"] == "identified":
            continue
        name = asked[k]
        got = reason(name, countries, people.get((e["delegation"], N.norm(name)), ()))
        if not got:
            continue
        own = got[1].startswith("8") or bool(HONORIFIC.search(N.norm(name)))
        rows.append(
            {
                "key": k,
                "delegation": e["delegation"],
                "entry": "(withheld: a person's name)" if own else name,
                "delegates": e["delegates"],
                "lookup_result": e["lookup"],
                "no_org_reason_proposed": got[0],
                "rule": got[1],
                "title_may_name_a_body": "yes: review" if body_in_title(name, got) else "",
                "method": "hard rule on the entry's text; provisional",
            }
        )
        tally[(got[1], e["lookup"])] += 1
    rows.sort(key=lambda r: (r["rule"], r["delegation"] or "", r["entry"] or ""))
    with open(OUT, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(dict(n))
    print(
        len(rows),
        "entries name no organisation by rule;",
        sum(int(r["delegates"] or 0) for r in rows),
        "delegates where a count is known",
    )
    print(sum(1 for r in rows if r["title_may_name_a_body"]), "titles that may name a body")
    for (rule, look), c in sorted(tally.items()):
        print(f"{c:4d}  {rule}  ({look})")


if __name__ == "__main__":
    main()
