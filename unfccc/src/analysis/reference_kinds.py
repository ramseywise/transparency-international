"""Kinds taken from the UNFCCC admitted-NGO list, with no search (Ramsey, 2026-11-30).

    PYTHONPATH=src uv run python -I -m analysis.reference_kinds <wave>

Writes `draft-codebook/reference_kinds.json`, read by final_dataset.label and by
register_prepass.next_step:
  - "orgs": an organisation of the wave whose name (as written or another spelling) equals an
    admitted NGO's official name after normalising (name_rules.norm), keyed "delegation||norm".
  - "persons": a delegate with no organisation (name_rules.is_placeholder) whose name equals the
    contact person of exactly one admitted NGO, in the same country as the nominating party,
    keyed "badge||sheet_row". The NGO is recorded as an inferred employer beside the blank
    original (rules 5 and 8); the name is used only for the match and is not stored.

The constituency gives a kind only where it names a non-business NGO constituency (CIVIL below):
civil_society_and_other_non_state, confidence low, no paid search, fossil column "not searched".
Admission says nothing about a fossil link (G2). "Business and Industry" sets no kind (a standards
body or a nonprofit can sit there) but sends the case straight to the full search. Local government,
Farmers and NONE set nothing: the identity search stays. A name rule or search result that already
gives a kind is never overwritten.
"""

from __future__ import annotations

import json
import re
import sys
import unicodedata

import pandas as pd

from analysis import name_rules as N
from analysis.wave_inputs import BASE, NGOS

OUT = BASE / "reference_kinds.json"
CIVIL = {"Environmental", "Environmental CAN", "Environmental DCJ", "Youth",
         "Research and independent", "Women and Gender", "Indigenous peoples", "Trade Unions"}
BUSINESS_CONSTITUENCY = "Business and Industry"
SOURCE = "UNFCCC admitted-NGO list"
_TITLES = {"mr", "mrs", "ms", "miss", "dr", "prof", "professor", "he", "sr", "sra", "mme", "sir",
           "dra"}


def entry(ngo) -> dict:
    c = ngo.constituency
    kind = "civil_society_and_other_non_state" if c in CIVIL else ""
    step = ("no search: admitted NGO, non-business constituency" if kind else
            "full search" if c == BUSINESS_CONSTITUENCY else "")
    return {"kind": kind, "confidence": "low" if kind else "", "constituency": c,
            "ngo": ngo.official_name, "source": f"{SOURCE} (constituency: {c})",
            "next_step": step}


def person_key(s) -> str:
    """Name tokens without titles or accents, sorted; '' when fewer than two."""
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    t = [w for w in re.findall(r"[a-z]+", s) if w not in _TITLES and len(w) > 1]
    return " ".join(sorted(t)) if len(t) >= 2 else ""


def _same_country(a: str, b: str) -> bool:
    a, b = a.lower(), b.lower()
    return bool(a and b) and (a == b or a in b or b in a)


def org_kinds(rows: list[dict], ngos: pd.DataFrame) -> dict:
    by = {}
    for x in ngos.itertuples():
        by.setdefault(N.norm(x.official_name), []).append(x)
    out = {}
    for r in rows:
        hits = {x.official_name: x for s in {r["name"], *r["other_spellings"]}
                for x in by.get(N.norm(s), [])}
        if len(hits) != 1:
            continue
        e = entry(next(iter(hits.values())))
        if r.get("known_kind") and e["kind"] and e["kind"] != r["known_kind"]:
            e = {**e, "kind": "", "confidence": "", "next_step": "",
                 "conflict": f"name rule gives {r['known_kind']}"}
        out[f"{r['country_context']}||{N.norm(r['name'])}"] = {"case": r["case"], **e}
    return out


def person_kinds(sheet: pd.DataFrame, ngos: pd.DataFrame) -> dict:
    by = {}
    for x in ngos.itertuples():
        for part in re.split(r"[;/]| and ", x.contact_person):
            if k := person_key(part):
                by.setdefault(k, []).append(x)
    out = {}
    blank = sheet[sheet["Home organization"].map(N.is_placeholder)]
    for r in blank.itertuples():
        hits = by.get(person_key(r.Name), [])
        if len(hits) == 1 and _same_country(hits[0].country, r.delegation):
            out[f"{r.badge}||{r.sheet_row}"] = entry(hits[0])
    return out


def load() -> dict:
    return json.loads(OUT.read_text()) if OUT.exists() else {"orgs": {}, "persons": {}}


def main() -> None:
    from analysis import final_dataset as F
    wave = int(sys.argv[1])
    ngos = pd.read_csv(NGOS, dtype=str, keep_default_na=False)
    rows = json.loads((BASE / f"wave{wave}" / "inputs.json").read_text())
    ref = load()
    ref["orgs"] |= org_kinds(rows, ngos)
    ref["persons"] = person_kinds(F.sheet_rows(), ngos)
    OUT.write_text(json.dumps(ref, ensure_ascii=False, indent=1))
    from collections import Counter
    print("orgs:", Counter(v["next_step"] or v.get("conflict") or "identity search (unchanged)"
                           for v in ref["orgs"].values()))
    print("persons:", Counter(v["kind"] or "no kind" for v in ref["persons"].values()))


if __name__ == "__main__":
    main()
