"""Fill gaps from what is already held (Ramsey, 2026-12-04). PROVISIONAL.

Approved by Ramsey after the results were seen (rule 9); not a lead-researcher-approved codebook
change. Three things, none of which searches anything:

  spellings  spelling variants of one name inside one delegation share the search record and kind.
             Same name = unknown_kinds.same (case, accents, punctuation, a trailing bracket).
             No fuzzy matching. Conflicting known kinds are left as they are.
  kinds      the ti.studies.unfccc_delegates.rules.unknown_kinds proposals are counted for searched organisations.
  sectors    a business with no sector gets one from the one-pass sector wording already held
             (quote found on the page), into sector_final. A bank, insurance or consulting word
             in the name gives an inferred sector, beside it in sector_inferred.

Held kinds and sectors never set a fossil or renewable result. Spellings do carry the shared
record's fossil result to the other spelling.
"""

from __future__ import annotations

import json
import re

import pandas as pd

from ti.studies.unfccc_delegates.rules import name_rules as N
from ti.studies.unfccc_delegates.rules import not_a_body as NB
from ti.studies.unfccc_delegates.rules import outside_kinds as OK
from ti.studies.unfccc_delegates.rules import sector as S
from ti.studies.unfccc_delegates.rules import unknown_kinds as UK
from ti.studies.unfccc_delegates.rules.not_a_body import no_body

BUS = UK.BUS
PREFIX = "held evidence: "
M_SPELL = PREFIX + "spelling variant in the delegation"
M_QUOTE = PREFIX + UK.M_QUOTE
RULE_METHODS = (*(PREFIX + m for m in (UK.M_RULING, UK.M_RULE, UK.M_PATTERN, UK.M_SAME)), M_SPELL)
KIND_COLS = (
    "kind_held",
    "kind_held_method",
    "kind_held_rule",
    "kind_held_confidence",
    "kind_held_url",
    "kind_held_quote",
)
SECTOR_TEXT = "wording of the single look-up's sector (quote found on the page), low"
SECTOR_NAME = "word in the name (inferred, low)"
BANK_WORDS = re.compile(
    r"\b(insurance|insurer|assurances?|seguros|seguradora|versicherung\w*|"
    r"assicurazioni|sigorta)\b"
)
CONSULT_WORDS = re.compile(
    r"\b(consulting|consultancy|consultants?|consultoria|consultora|"
    r"consultores|danismanlik)\b"
)


def key(name) -> str:
    s = UK.same(name)
    return s if len(s) > 4 else N.norm(name)


def _known(kind) -> str:
    k = str(kind or "").strip().lower().replace("-", "_").replace(" ", "_")
    return "" if k == "unknown" else k


def _usable(name) -> bool:
    return bool(key(name)) and not N.is_placeholder(name) and not no_body(name)


def spelling_cases(
    delegations: list, names: list, cases: list, kinds: list, fixed: list, entries: dict, rank
) -> list:
    """cases, with one search record shared by the spellings of a name inside a delegation.
    kinds: each row's own kind. fixed: rows matched by organisation id, never moved. A row with a
    known kind of its own keeps its record; a group with two known kinds is left alone."""
    groups: dict = {}
    for i, (d, name) in enumerate(zip(delegations, names, strict=False)):
        if _usable(name):
            groups.setdefault((d, key(name)), []).append(i)
    out = list(cases)
    for rows in groups.values():
        found = {_known(kinds[i]) for i in rows} - {""}
        if len(found) > 1:
            continue
        donors = [
            cases[i]
            for i in rows
            if cases[i]
            and entries[cases[i]].get("classified")
            and (_known(kinds[i]) in found if found else True)
        ]
        if not donors:
            continue
        best = max(sorted(set(donors)), key=lambda c: rank(entries[c]))
        for i in rows:
            if not fixed[i] and (not cases[i] or (found and not _known(kinds[i]))):
                out[i] = best
    return out


def held_kinds(
    full: pd.DataFrame, rows: pd.DataFrame, entries: dict, rd: dict | None = None
) -> pd.DataFrame:
    """KIND_COLS, and kind_counted / kind_counted_from / next_step, for searched organisations
    still without a kind. org_kind is not touched (rule 5). Held rulings stay unknown."""
    rd = UK.load() if rd is None else rd
    full = full.assign(**{c: "" for c in (*KIND_COLS, "kind_held_taken_from")})
    kind = full["kind_counted"].fillna("")
    step = full["next_step"].fillna("")
    open_ = (
        kind.isin(["", "unknown"])
        & ~step.str.startswith("excluded from search")
        & (full["org_fossil_result"].fillna("") != "tier")
    )
    dept = step.eq(NB.DEPT_STEP)
    home = rows.loc[full.index, "Home organization"]
    todo = open_ & (dept | (step.isin([NB.KIND_STEP, OK.NOT_FOUND_STEP]) & ~home.map(no_body)))
    if todo.any():
        i = full.index[todo]
        review = [
            json.dumps({"evidence": (entries.get(c) or {}).get("evidence") or []}) if not d else ""
            for c, d in zip(full.loc[i, "case"], dept[i], strict=False)
        ]
        o = pd.DataFrame(
            {
                "delegation": rows.loc[i, "delegation"],
                "organisation_to_search": home[i].where(~dept[i], rows.loc[i, "Department"]),
                "review_json": review,
            },
            index=i,
        )
        final = pd.DataFrame({"Home organization": home, "kind_final": kind})
        res = UK.classify(o, final, rd)
        got = res[res["kind"] != ""]
        _set(
            full,
            got.index,
            got["kind"],
            PREFIX + got["kind_method"],
            got["kind_rule"],
            got["kind_confidence"],
            got["source_url"],
            got["quote"],
        )
        full.loc[got.index[dept[got.index]], "kind_held_taken_from"] = "Department"
    _spread(full, rows, rd)
    return full


def _set(full, index, kind, method, rule="", confidence="low", url="", quote="") -> None:
    for col, v in zip(KIND_COLS, (kind, method, rule, confidence, url, quote), strict=False):
        full.loc[index, col] = v
    full.loc[index, "kind_counted"] = kind
    full.loc[index, "kind_counted_from"] = method
    full.loc[index, "next_step"] = full.loc[index, "kind_held"].map(
        lambda k: OK.FOUND_STEP if k == BUS else ""
    )


def _spread(full: pd.DataFrame, rows: pd.DataFrame, rd: dict) -> None:
    """A kind known for one spelling, copied to the other spellings in the delegation."""
    held = {k for g in ("held", "open", "read_unknown", "not_a_body") for k in rd.get(g, [])}
    never = set(rd.get("never_same_name", []))
    groups: dict = {}
    for i in full.index:
        d, name = rows.at[i, "delegation"], rows.at[i, "Home organization"]
        if _usable(name) and key(name) not in never:
            groups.setdefault((d, key(name)), []).append(i)
    for (d, _), idx in groups.items():
        found = {_known(full.at[i, "kind_counted"]) for i in idx} - {""}
        if len(found) != 1:
            continue
        to = [
            i
            for i in idx
            if not _known(full.at[i, "kind_counted"])
            and not str(full.at[i, "next_step"] or "").startswith("excluded from search")
            and full.at[i, "org_fossil_result"] != "tier"
            and f"{d}|{N.norm(rows.at[i, 'Home organization'])}" not in held
        ]
        if to:
            _set(full, to, next(iter(found)), M_SPELL)


def name_sector(name) -> str:
    """64-66 for a commercial bank or insurer, 70.2 for a consultancy, else blank."""
    n = N.norm(name)
    hits = set()
    bank = N.BANK.search(n) and not (
        N.NOT_COMMERCIAL_BANK.search(n) or N.CENTRAL_BANK.search(n) or re.search(N.PUBLIC_BANK, n)
    )
    if bank or BANK_WORDS.search(n):
        hits.add("64-66")
    if CONSULT_WORDS.search(n):
        hits.add("70.2")
    return hits.pop() if len(hits) == 1 else ""


def sectors(t: pd.DataFrame) -> pd.DataFrame:
    """Fill sector_final from held look-up wording, then sector_inferred from the name, for
    businesses with no sector. sector_final_from and sector_inferred_from say which."""
    if not {"kind_final", "sector_final"} <= set(t.columns):
        return t
    t = t.copy()
    t["sector_final_from"] = ""
    t["sector_inferred_from"] = ""
    name = t["organisation"] if "organisation" in t else t["Home organization"]
    gap = t["kind_final"].eq(BUS) & t["sector_final"].eq("unknown")
    for i in t.index[gap]:
        text = str(t.at[i, "org_onepass_sector"] or "") if "org_onepass_sector" in t else ""
        hit = (
            S.from_text([(text, t.at[i, "org_onepass_url"])])
            if text not in ("", "nan", "unknown")
            else None
        )
        if hit and hit["group"] != "unknown":
            t.at[i, "sector_final"] = hit["group"]
            t.at[i, "sector_final_from"] = SECTOR_TEXT
            t.at[i, "sector_inferred"] = pd.NA
            continue
        empty = (
            "sector_inferred" not in t
            or pd.isna(t.at[i, "sector_inferred"])
            or t.at[i, "sector_inferred"] == ""
        )
        code = name_sector(name[i]) if empty else ""
        if code:
            t.at[i, "sector_inferred"] = code
            t.at[i, "sector_inferred_from"] = SECTOR_NAME
    return t
