"""How many open business organisations still need a look-up, and why. PROVISIONAL.

Ramsey, 2026-12-09: "finish codebook decisions then see how many left we have to look up".
It reads the unknowns review sheet (business, fossil question open) and the look-up records
on file, and sorts every organisation onto one route. It changes no label and names no
organisation as fossil-linked: a route says what would settle the case, not what the answer is.

The sector groups and their proposed results are the ones of ti.studies.unfccc_delegates.lookups.sort_fossil_unknown
(Ramsey's instruction of 2026-12-07, not approved by the lead researcher). A description
counts only when the look-up identified the organisation and code found its quote on the page.

First match wins:
  held                    the key is in held_keys.json: never sent
  looked up twice         a second look-up is on file: settled if its quote is on the page and
                          it gives a tier or "none found"; otherwise a person decides
  first result to approve the first look-up was one of the "look-up owed" batch of 2026-12-09
                          (records-owed; where a first record was already on file the same
                          look-up counts as the second one), its quote is on the page, and it gives a tier, "none
                          found" or a kind that is not business: a proposal, not a label
  no record               no look-up record matches the organisation: first look-up owed
  not identified          the first look-up could not find the organisation
  description, by rule    the described sector settles it under the 2026-12-07 rules
  description, look-up    the described sector needs a second look-up under those rules
  description unverified  a sector is described but its quote is not confirmed on the page
  nothing described       identified, no sector described

Report lines (codebook 0.26, section 5.8; Ramsey, 2026-12-09: "1b, 2a, 3a"; PROVISIONAL, not
approved by the lead researcher). Every line stays inside "fossil link not known": none is a
tier and none is "no link". First match wins:
  held, never searched
  second look-up result to approve
  first look-up result to approve (look-ups of 2026-12-09 only; earlier first results are
                                  already in the sheet)
  electricity, fuel not known     sector code D35.1, D35.1N or D35.3 on file, or a description
                                  with its quote on the page that is electricity, heat or grid
  not identifiable by web search  the first look-up, or the second where there is one, could not
                                  identify the organisation: no further look-up
  looked up twice, still open
  a line by described sector      professional services; finance; fossil-intensive industry;
                                  cross-sector association; renewable association; and for the
                                  rest "no fossil activity in the description"
  look-up owed

Run from the study folder:
    uv run python -I -m ti.studies.unfccc_delegates.lookups.open_business_remaining
Output: outputs/review/open_business_remaining.csv (counts by route),
outputs/review/open_business_lines.csv (counts by report line) and
data/processed/open_business_remaining_orgs.csv (one row per organisation; study team only).
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from ti.studies.unfccc_delegates.lookups import one_pass as P
from ti.studies.unfccc_delegates.lookups import sort_fossil_unknown as S

SHEET = Path("data/processed/review_unknowns.csv")
COUNTS = Path("outputs/review/open_business_remaining.csv")
ORGS = Path("data/processed/open_business_remaining_orgs.csv")
OWED = "records-owed"
SECOND = ("records-second-department", "records-second-fossil", "records-second-open")

HELD = "held: never sent"
TWICE_SETTLED = "looked up twice: result to approve"
TWICE_OPEN = "looked up twice, still open: a person decides"
FIRST_SETTLED = "first look-up of 2026-12-09: result to approve"
NO_RECORD = "no look-up record: first look-up owed"
NOT_IDENTIFIED = "first look-up could not identify the organisation"
BY_RULE = "described sector settles it by rule: no look-up"
LOOKUP = "described sector needs a second look-up"
UNVERIFIED = "sector described, quote not confirmed: second look-up"
NOTHING = "identified, nothing described: second look-up"
NEEDS_LOOKUP = (NO_RECORD, LOOKUP, UNVERIFIED, NOTHING)

LINES = Path("outputs/review/open_business_lines.csv")
L_HELD = "held, never searched"
L_APPROVE = "second look-up result to approve"
L_APPROVE_FIRST = "first look-up result to approve"
L_POWER = "electricity, fuel not known (includes grid only)"
L_NOT_ID = "business by name, not identifiable by web search"
L_TWICE = "looked up twice, still open"
L_PROF = "professional services: not assessed by rule"
L_FINANCE = "finance: waits for the tier 3 rule"
L_INDUSTRY = "fossil-intensive industry: a fossil user, not a producer"
L_ASSOC = "cross-sector association: not assessed by rule"
L_RENEW = "renewable or clean energy association"
L_NO_ACTIVITY = "no fossil activity in the description"
L_OWED = "look-up owed"
POWER_CODES = ("D35.1", "D35.1N", "D35.3")
POWER_GROUPS = ("electricity or heat", "grid only")
BY_GROUP = [
    ("professional", L_PROF),
    ("finance", L_FINANCE),
    ("heavy industry", L_INDUSTRY),
    ("association: heavy", L_INDUSTRY),
    ("association: other", L_ASSOC),
    ("association: renewable", L_RENEW),
]


def line(route_: str, group: str, sector_code: str = "", second_identified: str = "") -> str:
    """The report line of one open business organisation. Never a tier, never "no link"."""
    if route_ == HELD:
        return L_HELD
    if route_ == TWICE_SETTLED:
        return L_APPROVE
    if route_ == FIRST_SETTLED:
        return L_APPROVE_FIRST
    verified = group if route_ in (BY_RULE, LOOKUP) else ""
    if sector_code in POWER_CODES or verified.startswith(POWER_GROUPS):
        return L_POWER
    if route_ == NOT_IDENTIFIED or (route_ == TWICE_OPEN and second_identified != "yes"):
        return L_NOT_ID
    if route_ == TWICE_OPEN:
        return L_TWICE
    if route_ == BY_RULE:
        return next((v for k, v in BY_GROUP if group.startswith(k)), L_NO_ACTIVITY)
    return L_OWED


def route(first: dict | None, second: dict | None, held: bool) -> tuple[str, str]:
    """(route, sector group) for one open business organisation."""
    if held:
        return HELD, ""
    if second:
        fossil = (second.get("fossil") or "").strip()
        settled = second.get("check") == P.ON_PAGE and (
            fossil.startswith("tier") or fossil == "none_found"
        )
        return (TWICE_SETTLED if settled else TWICE_OPEN), ""
    if not first:
        return NO_RECORD, ""
    if (first.get("identified") or "").strip() != "yes":
        return NOT_IDENTIFIED, ""
    if first.get("owed") and first.get("check") == P.ON_PAGE:
        fossil, kind = ((first.get(c) or "").strip() for c in ("fossil", "kind"))
        if (
            fossil.startswith("tier")
            or fossil == "none_found"
            or kind not in ("", "unknown", "business_and_commercial")
        ):
            return FIRST_SETTLED, ""
    group = S.group(first.get("sector") or "")
    if group == "sector not described":
        return NOTHING, ""
    if first.get("check") != P.ON_PAGE:
        return UNVERIFIED, group
    return (LOOKUP if S.proposed(group)[1] == "yes" else BY_RULE), group


def load(folder: Path) -> dict:
    return {r["key"]: r for r in (json.loads(f.read_text()) for f in folder.glob("*.json"))}


def organisations(sheet: pd.DataFrame, first: dict, second: dict, held: set[str]) -> pd.DataFrame:
    """One row per open business organisation with its route."""
    b = sheet[sheet.counted_in_v24.eq("open")].copy()
    b["key"] = [P.key(s, str(o)) for s, o in zip(b.state, b.organization, strict=False)]
    # A delegate with no organisation id is grouped by the look-up key of its own spelling.
    b["unit"] = b.org_id.where(b.org_id.notna(), "no id: " + b.key)
    rows = []
    for oid, g in b.groupby("unit"):
        keys = list(dict.fromkeys(g.key))
        f = next((first[k] for k in keys if k in first), None)
        s = next((second[k] for k in keys if k in second), None)
        r, group = route(f, s, any(k in held for k in keys))
        code = next((str(c) for c in g.sector_code.dropna()), "") if "sector_code" in g else ""
        ln = line(r, group, code, ((s or {}).get("identified") or "").strip())
        rows.append(
            {
                "org_id": oid,
                "has_org_id": "no" if str(oid).startswith("no id: ") else "yes",
                "delegates": len(g),
                "review_group": g.review_group.iloc[0],
                "route": r,
                "sector_group": group,
                "sector_code": code,
                "report_line": ln,
                "further_lookup": "yes" if ln == L_OWED else "no",
                "proposed_by_rule": S.proposed(group)[0] if r == BY_RULE else "",
                "needs_lookup": "yes" if r in NEEDS_LOOKUP else "no",
                "key": keys[0],
            }
        )
    return pd.DataFrame(rows)


def counts(orgs: pd.DataFrame) -> pd.DataFrame:
    t = orgs.groupby(["needs_lookup", "route", "sector_group"], as_index=False).agg(
        organisations=("org_id", "size"), delegates=("delegates", "sum")
    )
    return t.sort_values(["needs_lookup", "route", "organisations"], ascending=[True, True, False])


def main() -> None:
    sheet = pd.read_csv(SHEET, low_memory=False)
    second = {}
    for folder in SECOND:
        second.update(load(P.DIR / folder))
    first = load(P.RECORDS)
    # A 2026-12-09 look-up is a second look-up where a first record is on file, a first one where not.
    for k, r in load(P.DIR / OWED).items():
        if k in first:
            second[k] = r
        else:
            first[k] = {**r, "owed": True}
    orgs = organisations(sheet, first, second, P.held_keys())
    ORGS.parent.mkdir(parents=True, exist_ok=True)
    COUNTS.parent.mkdir(parents=True, exist_ok=True)
    orgs.to_csv(ORGS, index=False)
    t = counts(orgs)
    t.to_csv(COUNTS, index=False)
    by_line = (
        orgs.groupby(["report_line", "further_lookup"], as_index=False)
        .agg(organisations=("org_id", "size"), delegates=("delegates", "sum"))
        .sort_values("delegates", ascending=False)
    )
    by_line["status"] = "provisional, codebook 0.26, not approved by the lead researcher"
    by_line.to_csv(LINES, index=False)
    print(by_line.drop(columns="status").to_string(index=False))
    no_id = int((sheet.counted_in_v24.eq("open") & sheet.org_id.isna()).sum())
    print(t.to_string(index=False))
    print(
        orgs.groupby("route")
        .agg(organisations=("org_id", "size"), delegates=("delegates", "sum"))
        .to_string()
    )
    print(
        orgs.groupby("needs_lookup")
        .agg(organisations=("org_id", "size"), delegates=("delegates", "sum"))
        .to_string()
    )
    print(
        orgs.groupby(["has_org_id", "needs_lookup"])
        .agg(organisations=("org_id", "size"), delegates=("delegates", "sum"))
        .to_string()
    )
    print(
        f"open business delegates with no organisation id (in these counts, grouped by spelling): {no_id}"
    )


if __name__ == "__main__":
    main()
