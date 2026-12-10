"""A proposed result for every business whose fossil tie is "unknown", beside the strict label.

Ramsey, 2026-12-07 (decisions.md): "evidence of neither" must be kept apart from "nothing
found". Many businesses on the "unknown" line are law firms, consultancies, banks, associations
or firms with no energy activity at all. PROVISIONAL, not approved by the lead researcher.

Reads outputs/final/organisations_PROVISIONAL.csv and changes nothing in it (rule 5: the strict
label stays, the proposal sits beside it). It names no organisation as fossil-linked: "to
confirm" means a second look-up or a decision is needed.

First match wins:
  0 a second look-up whose quote code found on its page (records-second-fossil): a tier is a
    candidate to approve, "none found" is evidence of neither; "unknown" changes nothing
  1 an existing candidate (R-T1, R-2, R-NF) is kept
  2 a fossil sector group in the stored evidence            -> possibly fossil: to confirm
  3 the group of the look-up's own sector text (analysis.sort_fossil_unknown)
  4 the sector group of the stored evidence
  5 nothing described                                       -> stays unknown (rule 4)

Run from the study folder:
    PYTHONPATH=src:../src uv run python -I -m analysis.fossil_unknown_rules
Output: outputs/review-lists/8_fossil_unknown_proposed.csv and ..._summary.csv, and
8_business_fossil_applied.csv: every business delegate by fossil line, strict beside proposed
(Ramsey, 2026-12-07: apply the proposed result; the strict label is kept beside it).
"""
from __future__ import annotations

import csv
import glob
import json
from collections import defaultdict

from analysis import one_pass as P

from analysis import sort_fossil_unknown as S

ORGS = "outputs/final/organisations_PROVISIONAL.csv"
OUT = "outputs/review-lists/8_fossil_unknown_proposed.csv"
SUMMARY = "outputs/review-lists/8_fossil_unknown_proposed_summary.csv"
APPLIED = "outputs/review-lists/8_business_fossil_applied.csv"
SECOND = "data/processed/one-pass/records-second-fossil/*.json"

NEITHER = "neither: activity described, no fossil activity in it"
PROFESSIONAL = "own line: professional services (law, advice, audit, events); not counted as fossil"
FINANCE = "own line: finance; waits for the tier 3 rule"
ASSOC = "own line: cross-sector association; not assessed"
INDUSTRY = "own line: fossil-intensive industry (a fossil user, not a producer)"
RENEWABLE = "renewable; fossil side to check"
CONFIRM = "to confirm: possibly fossil"
POWER = "to confirm: electricity or heat, fuel not stated"
GRID = "to confirm: grid only"
CANDIDATE = "to approve: candidate tier from an earlier rule"
UNKNOWN = "unknown: nothing described"

# the wider line each proposed result belongs to, for the summary
LINE = {NEITHER: "evidence of neither", PROFESSIONAL: "own line, not counted",
        FINANCE: "own line, not counted", ASSOC: "own line, not counted",
        INDUSTRY: "own line, not counted", RENEWABLE: "renewable",
        CONFIRM: "to confirm or approve", POWER: "to confirm or approve",
        GRID: "to confirm or approve", CANDIDATE: "to confirm or approve",
        UNKNOWN: "still unknown"}

FOSSIL_GROUPS = ("B05", "B06", "B09", "C19", "D35.2", "G46.81", "H49.5")

BY_TEXT_GROUP = [  # prefix of the group of sort_fossil_unknown -> proposed result
    ("professional", PROFESSIONAL), ("finance", FINANCE),
    ("association: other", ASSOC), ("association: renewable", RENEWABLE),
    ("association: heavy", INDUSTRY), ("association: fossil", CONFIRM),
    ("heavy industry", INDUSTRY), ("renewable", RENEWABLE),
    ("fossil activity", CONFIRM), ("conglomerate", CONFIRM),
    ("electricity or heat", POWER), ("grid only", GRID),
    ("carbon", NEITHER), ("energy equipment", NEITHER), ("other business", NEITHER),
]

BY_SECTOR = {"69.1": PROFESSIONAL, "70.2": PROFESSIONAL, "69-75": PROFESSIONAL,
             "64-66": FINANCE, "94.1": ASSOC, "holding": CONFIRM,
             "D35.1": POWER, "D35.1F": POWER, "D35.3": POWER, "D35.1R": RENEWABLE,
             "D35.1N": GRID, "07-08": INDUSTRY}


def second_lookups(pattern: str = SECOND) -> dict:
    """Second look-ups by key, only those whose quote code found on the page."""
    recs = (json.load(open(f)) for f in glob.glob(pattern))
    return {r["key"]: r for r in recs if r.get("check") == P.ON_PAGE}


def strict_line(fossil_final: str) -> str:
    """The wider line of a strict label that is not "unknown"."""
    f = fossil_final.strip()
    if "none found" in f:
        return "evidence of neither"
    if "unverified" in f:
        return "tier from an outside model, unverified"
    if "tier" in f:
        return "fossil tier (strict label)"
    return "still unknown"


def propose(row: dict, second: dict | None = None) -> tuple[str, str]:
    """(proposed result, rule) for one business with the strict label "unknown"."""
    fossil = ((second or {}).get("fossil") or "").strip()
    if fossil.startswith("tier"):
        return CANDIDATE, "0 second look-up: " + fossil
    if fossil == "none_found":
        return NEITHER, "0 second look-up: none found"
    cand = (row.get("org_fossil_proposed") or "").strip()
    if cand == "none found":
        return NEITHER, "1 earlier rule R-NF"
    if cand:
        return CANDIDATE, "1 earlier rule " + (row.get("org_fossil_proposed_rule") or "").strip()
    sector = (row.get("sector_final") or "").strip()
    if sector.startswith(FOSSIL_GROUPS):
        return CONFIRM, "2 fossil sector group in the evidence"
    text = (row.get("org_onepass_sector") or "").strip()
    if text and text.lower() != "unknown":
        g = S.group(text)
        hit = next((v for k, v in BY_TEXT_GROUP if g.startswith(k)), None)
        if hit:
            return hit, "3 look-up text: " + g
    if sector in BY_SECTOR:
        return BY_SECTOR[sector], "4 sector group " + sector
    if sector and sector != "unknown":
        return NEITHER, "4 sector group " + sector
    return UNKNOWN, "5 nothing described"


def activity_group(row: dict) -> str:
    """Group of the look-up's sector text, for a business whose sector group is unknown."""
    text = (row.get("org_onepass_sector") or "").strip()
    if (row.get("sector_final") or "").strip() not in ("", "unknown"):
        return ""
    if not text or text.lower() == "unknown":
        return ""
    return S.group(text)


def unknown_businesses(rows):
    return [r for r in rows if r.get("kind_final") == "business_and_commercial"
            and r.get("fossil_final") == "unknown"]


def main() -> None:
    every = list(csv.DictReader(open(ORGS, encoding="utf-8-sig")))
    rows = unknown_businesses(every)
    seconds = second_lookups()
    out, tally, lines, coded = [], defaultdict(lambda: [0, 0]), defaultdict(lambda: [0, 0]), [0, 0]
    for r in rows:
        sec = seconds.get(P.key(r["delegation"], r["organisation"]))
        result, rule = propose(r, sec)
        n = int(r.get("delegates") or 0)
        ag = activity_group(r)
        if ag:
            coded[0] += 1
            coded[1] += n
        out.append({
            "delegation": r["delegation"], "organisation": r["organisation"], "delegates": n,
            "fossil_strict": r["fossil_final"], "sector_final": r["sector_final"],
            "lookup_sector_text": r.get("org_onepass_sector", ""),
            "lookup_check": r.get("org_onepass_check", ""),
            "activity_group_from_lookup_text": ag,
            "second_lookup_fossil": (sec or {}).get("fossil", ""),
            "second_lookup_renewable": (sec or {}).get("renewable", ""),
            "second_lookup_url": (sec or {}).get("url", ""),
            "proposed_result": result, "line": LINE[result], "rule": rule,
            "confidence": "low", "researcher_queue": r.get("researcher_queue", ""),
            "method": "rule on stored sector and look-up text; provisional, not approved",
        })
        for t in (tally[(LINE[result], result)], lines[LINE[result]]):
            t[0] += 1
            t[1] += n
    out.sort(key=lambda r: (r["line"], r["proposed_result"], -r["delegates"]))
    with open(OUT, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    total = sum(r["delegates"] for r in out)
    with open(SUMMARY, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["line", "proposed_result", "organisations", "delegates", "share_of_delegates"])
        for (line, result), (o, n) in sorted(tally.items()):
            w.writerow([line, result, o, n, round(n / total, 3)])
        for line, (o, n) in sorted(lines.items()):
            w.writerow([line, "ALL", o, n, round(n / total, 3)])
        w.writerow(["ALL", "ALL", len(out), total, 1.0])
        w.writerow(["sector unknown, activity group read from the look-up text", "", *coded, ""])
    applied = defaultdict(lambda: [0, 0, 0, 0])  # line -> strict orgs, delegates; proposed
    for r in every:
        if r.get("kind_final") != "business_and_commercial" or r.get("fossil_final") == "unknown":
            continue
        a = applied[strict_line(r["fossil_final"])]
        n = int(r.get("delegates") or 0)
        for i in (0, 2):
            a[i] += 1
            a[i + 1] += n
    for r in out:
        applied["still unknown"][0] += 1
        applied["still unknown"][1] += r["delegates"]
        applied[r["line"]][2] += 1
        applied[r["line"]][3] += r["delegates"]
    all_n = sum(a[1] for a in applied.values())
    with open(APPLIED, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["line", "organisations_strict", "delegates_strict", "organisations_proposed",
                    "delegates_proposed", "share_of_delegates_proposed", "status"])
        for line, a in sorted(applied.items(), key=lambda x: -x[1][3]):
            w.writerow([line, *a, round(a[3] / all_n, 3), "provisional, not approved"])
        w.writerow(["ALL", sum(a[0] for a in applied.values()), all_n,
                    sum(a[2] for a in applied.values()), sum(a[3] for a in applied.values()), 1.0, ""])
    print(len(out), "businesses with fossil 'unknown';", total, "delegates")
    for line, (o, n) in sorted(lines.items(), key=lambda x: -x[1][1]):
        print(f"{o:5d} orgs {n:5d} delegates {n / total:5.1%}  {line}")
    print()
    for (line, result), (o, n) in sorted(tally.items(), key=lambda x: -x[1][1]):
        print(f"{o:5d} orgs {n:5d} delegates  {result}")
    print(coded, "sector unknown, activity group read from the look-up text")


if __name__ == "__main__":
    main()
