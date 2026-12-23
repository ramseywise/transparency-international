"""Sort identified businesses whose fossil tie is "unknown" by the reason it is unknown.

Reads the one-pass records, changes none of them. The group is a provisional
reading of the look-up's own sector description, written beside the original
values (rule 5). It is not a fossil result and names no organisation as linked.

Run from the study folder:
    uv run python -I -m ti.studies.unfccc_delegates.lookups.sort_fossil_unknown
Output: outputs/review-lists/5_fossil_unknown_sorted.csv
"""

import csv
import glob
import json
import re
from collections import defaultdict

RECORDS = "data/processed/one-pass/records/*.json"
QUEUE = "data/processed/one-pass/sector_queue_inputs.json"
LISTS = [
    "outputs/review-lists/3_businesses_no_energy_evidence.csv",
    "outputs/review-lists/4_look_up_queue.csv",
]
OUT = "outputs/review-lists/5_fossil_unknown_sorted.csv"

ASSOC = (
    r"association|federation|chamber|coalition|council|employers|membership|business-led"
    r"|cluster|leaders' group|grouping|alliance|lobby|apex body"
)
ASSOC_SPLIT = [
    (
        "association: fossil or energy sector",
        r"oil and gas|mining|energy and utilities|energy sector|electric power|power producers",
    ),
    (
        "association: renewable or clean energy",
        r"wind|solar|renewable|clean energy|biogas|hydrogen|energy storage",
    ),
    ("association: heavy industry or transport", r"cement|steel|chemical|paint|airline"),
    ("association: other or cross-sector", r"."),
]
# first match wins
RULES = [
    ("grid only", r"state grid"),
    (
        "fossil activity or fossil parent in the description",
        r"oil and gas|oil, gas|crude oil|oil refining|oil-area|oil products|gas trading|gas transport"
        r"|with gas|\blng\b|\blpg\b|petro|coal|\bpeat\b|fuel additive|lubricant|tanker|methanol"
        r"|pipelines|gazprom|pertamina|huadian|other energy|energy services holding"
        r"|energy industries|international energy engineering|dedicated power"
        r"|energy and commodity market",
    ),
    (
        "conglomerate or holding, mixed activities",
        r"conglomerate|diversified|holding group|investment holding",
    ),
    (
        "professional services (advice, law, audit, events)",
        r"consult|law firm|legal|audit|assurance|advisory|professional services"
        r"|professional business|agency|marketing|events|event organi|exhibition|conference"
        r"|trade fair|recruitment|think tank|certification|inspection|business support",
    ),
    (
        "finance",
        r"bank|insur|finance|financial (holding|sector|securities|services)|fintech"
        r"|stock exchange|securities|investment platform|investor|trading exchange",
    ),
    (
        "carbon markets and carbon projects",
        r"carbon|emission|forest restoration|nature-based|landscape restoration",
    ),
    (
        "renewable or low-carbon energy",
        r"solar|wind|hydro(?!ponic)|renewable|biogas|biomethane|bioenergy|biodiesel|nuclear"
        r"|electric vehicle|battery|energy storage|orc turbogenerator|district cooling"
        r"|waste-to-energy|energy recovery",
    ),
    (
        "electricity or heat generator, fuel not stated",
        r"electricity generation|electricity production|heat and electricity"
        r"|electricity and heat|steam supply",
    ),
    (
        "grid only",
        r"transmission|distribution utility|grid utility|electricity grid|electricity retail"
        r"|bulk electricity|single buyer|rural electricity",
    ),
    ("energy equipment and engineering", r"energy|power|electrical|turbine|\bepc\b"),
    (
        "heavy industry, mining and transport",
        r"cement|steel|alumin|smelt|mining|metals|nickel|\btin\b|zinc|phosphate|fertili"
        r"|chemical|automo|motor vehicle|trucks|shipbuilding|bus and coach|machinery"
        r"|shipping|airport|\bport\b|seaport|railway|freight|logistics",
    ),
    ("other business, no energy activity described", r"."),
]

# what would settle each group
NEXT = {
    "association": "rule: does an association take its members' link?",
    "fossil activity": "second look-up of the activity or the parent, then approval",
    "conglomerate": "second look-up of the subsidiaries",
    "professional": "rule: codebook says not assessed; report on its own line",
    "finance": "rule: tier 3 definition",
    "carbon": "rule: may be 'none found' if no energy activity is described",
    "renewable": "second look-up: any fossil activity beside the renewable one?",
    "electricity or heat": "second look-up of the fuel mix",
    "grid only": "rule: grid-only operators",
    "energy equipment": "rule: suppliers to the energy sector",
    "heavy industry": "rule: fossil users are not fossil producers",
    "other business": "rule: may be 'none found' if no energy activity is described",
}


# Proposed result for each group (Ramsey's instruction of 2026-12-07; not approved by
# the lead researcher). (result, needs a second look-up)
PROPOSED = {
    "professional": ("neither", "no"),
    "other business": ("neither", "no"),
    "carbon": ("neither", "no"),
    "energy equipment": ("neither", "no"),
    "association: other": ("neither (cross-sector association, own line)", "no"),
    "association: renewable": ("renewable", "no"),
    "association: heavy": ("fossil-intensive industry (own line)", "no"),
    "association: fossil": ("fossil or energy sector association: to confirm", "yes"),
    "heavy industry": ("fossil-intensive industry (own line)", "no"),
    "renewable": ("renewable; fossil side to check", "yes"),
    "fossil activity": ("possibly fossil: to confirm", "yes"),
    "conglomerate": ("possibly fossil or renewable: to confirm", "yes"),
    "electricity or heat": ("fossil, renewable or both: to confirm", "yes"),
    "grid only": ("grid only: tier 2 if it supplies electricity, to confirm", "no"),
    "finance": ("waits for the tier 3 rule", "no"),
}


def proposed(g: str):
    return next((v for k, v in PROPOSED.items() if g.startswith(k)), ("unknown", "yes"))


def group(sector: str) -> str:
    s = (sector or "").lower()
    if not s.strip() or s.strip() == "unknown":
        return "sector not described"
    if re.search(ASSOC, s):
        return next(g for g, rx in ASSOC_SPLIT if re.search(rx, s))
    return next(g for g, rx in RULES if re.search(rx, s))


def next_step(g: str) -> str:
    return next((v for k, v in NEXT.items() if g.startswith(k)), "look-up again")


def main() -> None:
    delegates, main_of = {}, {}
    with open(QUEUE) as fh:
        queue = json.load(fh)
    for e in queue:
        delegates[e["key"]] = e["delegates"]
        for a in e.get("also") or []:
            main_of[a] = e["key"]
    for path in LISTS:  # delegate counts for keys outside the queue
        with open(path, encoding="utf-8-sig") as fh:
            listed = list(csv.DictReader(fh))
        for r in listed:
            ks = re.findall(r"[0-9a-f]{12}", r.get("lookup_keys") or "")
            for i, k in enumerate(ks):
                if k in delegates or k in main_of:
                    continue
                if i == 0:
                    delegates[k] = int(r["delegates"] or 0)
                else:
                    main_of[k] = ks[0]
    rows = []
    for f in sorted(glob.glob(RECORDS)):
        with open(f) as fh:
            d = json.load(fh)
        if not (
            d.get("identified") == "yes"
            and d.get("kind") == "business_and_commercial"
            and d.get("fossil") == "unknown"
        ):
            continue
        g = group(d.get("sector"))
        k = d["key"]
        rows.append(
            {
                "key": k,
                "organisation": d.get("organisation"),
                "delegation": d.get("delegation"),
                "sector": d.get("sector"),
                "fossil": d.get("fossil"),
                "renewable": d.get("renewable"),
                "check": d.get("check"),
                "url": d.get("url"),
                "delegates": "" if k in main_of else delegates.get(k, ""),
                "same_as": main_of.get(k, ""),
                "group_provisional": g,
                "what_would_settle_it": next_step(g),
                "proposed_result": proposed(g)[0],
                "second_lookup": proposed(g)[1],
                "method": "keyword sort of the look-up's sector text; provisional",
            }
        )
    rows.sort(key=lambda r: (r["group_provisional"], r["sector"] or ""))
    with open(OUT, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    tally = defaultdict(lambda: [0, 0, 0])
    for r in rows:
        if r["same_as"]:
            continue
        t = tally[r["group_provisional"]]
        t[0] += 1
        t[1] += int(r["delegates"] or 0)
        t[2] += r["check"] == "quote on page"
    print(f"{len(rows)} records, {sum(t[0] for t in tally.values())} organisations")
    for g, t in sorted(tally.items(), key=lambda x: -x[1][0]):
        print(f"{t[0]:4d} orgs {t[1]:5d} delegates {t[2]:4d} quote on page  {g}")
    res = defaultdict(lambda: [0, 0])
    for r in rows:
        if not r["same_as"]:
            res[r["proposed_result"]][0] += 1
            res[r["proposed_result"]][1] += int(r["delegates"] or 0)
    print()
    for g, t in sorted(res.items(), key=lambda x: -x[1][0]):
        print(f"{t[0]:4d} orgs {t[1]:5d} delegates  {g}")
    print(
        sum(1 for r in rows if not r["same_as"] and r["delegates"] == ""),
        "organisations with no delegate count found",
    )
    print(
        sum(1 for r in rows if not r["same_as"] and r["second_lookup"] == "yes"),
        "for a second look-up",
    )


if __name__ == "__main__":
    main()
