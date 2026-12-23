"""Two corrections for bodies that were searched and stayed unknown (2026-12-03). PROVISIONAL.

1. Names that are not an organisation (Ramsey, 2026-12-03). Some "Home organization" values are a
   place, an address, a job or a general word ("Geneva", "airplane crew", "guest"). Searching for
   them as organisations cannot work. In order:
     the Department's own searched case is used, where it has one (final_dataset.build, removed 2026-12-23);
     a name rule that reads a kind in the words ("Media") still counts (part 2);
     the Department names a body never searched: an organisation search on that name (DEPT_STEP);
     nothing names a body: a person search for the employer (PERSON_STEP).
   The original value and the search record stay. The lists were written after seeing the names
   (rule 9; decisions.md, 2026-12-03). Left out on purpose: abbreviations, embassies, ministries.

2. Kind from the name rules for a searched body with no kind (Ramsey, 2026-12-02, "Also apply to
   searched-but-unidentified organisations"). Only label_source "organisation search", as decided;
   code-route records are outside it. Beside the stored "unknown", never over it (rule 5): columns
   COLS, and kind_counted. Never from a place name. Sector and fossil link are not touched, and
   an earlier "none found" is not read as a finding for a body that was never identified.
"""

from __future__ import annotations

import re

import pandas as pd

from ti.studies.unfccc_delegates.rules import name_rules as N

COLS = ("kind_inferred", "kind_inferred_rule", "kind_inferred_confidence")
NAME_RULE = "name rule (searched, kind not established)"
KIND_STEP = "organisation search: kind"
DEPT_STEP = "organisation search: name in Department"
PERSON_STEP = "person search: employer"

NAMES = {
    N.norm(x)
    for x in """
-|,|not applicable|kinshasa|kinshasa/gombe|uae|germany|france|nairobi|london|geneva|hanoi city
kenya|ankra|turkye|muscat, sultanate of oman|crew|airplane crew|av crew|musician|geologist|artist
guest|consultant|renewable energy consultant|freelance professional|academic|researcher|researchers
youth representative|monsieur lingenieur|independiente|parlementaire|partenaire|development partner
development partners|le jeune engage|non gouvernemental|bussiness|organisation internationale
organisation regionale|organisation sous regionale|entreprise privee|private company
business enterprise|consulting agency|consultin|university|chambre de commerce|media
independent media|communication|immigration|oil and gas|upstream oil & gas|climate|climate change
climate action|strategy|strategy & sustainability|sustainable development goals|gouvernment
local collectivity|hydrogen company|new technologies|energy, environment and climate change
energy direction|advisory practice|state-owned national minerals company|cop32|cop30|party overflow
""".replace("\n", "|").split("|")
    if x.strip()
}
PATTERN = re.compile(
    r"woods hole road|^villa 563|^secretaire general : 15|^jeune nego"
    r"|paid relationship"
)
# Departments that name a unit, a job or nothing, not a body
NO_BODY_DEPT = {
    N.norm(x)
    for x in """
na|n/a|none|independent principle advisor|administration|energy|bioeconomy|hospitality
special envoy for bioeconomy|hotel manager|environnement/social|finance & administration|finance
influence climat, energie, sport durable|technolgies|secteur prive|imprimante|technicien
global strategy|student|corporate security
""".replace("\n", "|").split("|")
    if x.strip()
}


# Entries seen in the still-unknown group that name a place, a job or nothing (after the fact, rule 9)
MORE = {
    N.norm(x)
    for x in """
kinshasa/ gombe|gbadolite|mbandaka|londres|doba|dammam|damma|riyadh|jeddah|manama|jordan|turkiya
anqarah|angarah|amqarah|anqrah|academic and researcher|academic and researchers|p|parte
""".replace("\n", "|").split("|")
    if x.strip()
}
# on the older list, but it does identify a body once the country is known
KEEP = {N.norm("chambre de commerce")}


def no_body(home: str) -> bool:
    n = N.norm(home)
    return n not in KEEP and (n in MORE or is_not_a_body(home) or not n)


def is_not_a_body(name) -> bool:
    n = N.norm(name)
    return n in NAMES or bool(PATTERN.search(n))


def names_a_body(department, home="") -> bool:
    d = N.norm(department)
    return (
        bool(d)
        and d != N.norm(home)
        and d not in NO_BODY_DEPT
        and not is_not_a_body(d)
        and not N.is_placeholder(department)
    )


def department_case(home, home_case: str | None, dept_case: str | None, entries: dict):
    """The Department's case, where the home name is no body and its own search gave no kind."""
    if not (home_case and dept_case and dept_case != home_case and is_not_a_body(home)):
        return home_case
    e = entries[home_case]
    known = e["classified"] and e["kind"].get("label", "") not in ("", "unknown")
    return home_case if known else dept_case


def infer(full: pd.DataFrame) -> pd.DataFrame:
    """COLS and kind_counted for the decision's rows, one kind per case (its commonest spelling)."""
    full = full.assign(**{c: "" for c in COLS})
    m = (
        (full["label_source"] == "organisation search")
        & (full["next_step"] == KIND_STEP)
        & full["kind_counted"].fillna("").isin(["", "unknown"])
        & (full["case"].fillna("") != "")
        & (full["org_fossil_result"].fillna("") != "tier")
    )
    for (deleg, _), g in full[m].groupby(["delegation", "case"]):
        once = g[g["counted_once"]]
        names = (once if len(once) else g)["Home organization"].fillna("")
        name = names.mode().iloc[0]
        if N.is_placeholder(name) or N.is_place(name, deleg):
            continue
        kind, rid = N.kind(name, deleg)[:2]
        if not kind or kind == "unknown" or rid.startswith("N-PLACE"):
            continue
        full.loc[g.index, list(COLS)] = [kind, rid, N.confidence(rid, name)]
        full.loc[g.index, "kind_counted"] = kind
        full.loc[g.index, "kind_counted_from"] = NAME_RULE
    return full


def route(
    full: pd.DataFrame, rows: pd.DataFrame, by_key: dict, by_loose: dict, loose
) -> pd.DataFrame:
    """next_step for a searched name that is no body. A case reached through the Department is
    the Department's own body, already searched, and is left alone."""
    full = full.copy()
    m = (
        (full["next_step"] == KIND_STEP)
        & (full["case"].fillna("") != "")
        & full["kind_counted"].fillna("").isin(["", "unknown"])
        & (full["org_fossil_result"].fillna("") != "tier")
        & full["Home organization"].map(is_not_a_body)
    )
    for i in full.index[m]:
        d, home = rows.at[i, "delegation"], rows.at[i, "Home organization"]
        dept = rows.at[i, "Department"]
        at = {by_key.get((d, N.norm(home))), by_loose.get((d, loose(home)))}
        if full.at[i, "case"] in at:
            full.at[i, "next_step"] = DEPT_STEP if names_a_body(dept, home) else PERSON_STEP
    return full
