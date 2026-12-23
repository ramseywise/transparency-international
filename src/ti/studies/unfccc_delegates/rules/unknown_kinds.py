"""Kinds for searched organisations still without one (Ramsey, 2026-12-03). PROVISIONAL.

Five steps, in order; the first that answers is used, beside the stored "unknown" (rule 5):

  0 ruling             an organisation Ramsey's ruling covers (READINGS "ruled"), even if held open
  1 name rule            ti.studies.unfccc_delegates.rules.name_rules, on every route (before: only the organisation search)
  2 stored quote         a quote the earlier search had already stored, read for the kind by the
                         assistant (READINGS); code checks the quote is in the delegate's record
  3 name pattern         PATTERNS, written after seeing the names (rule 9). Kind only.
  4 same name elsewhere  the same name has exactly one known kind in another delegation, or in
                         another spelling

Fossil and renewable links are never set from a name, a sector or another delegation. One
renewable link is read from a stored quote; anything else is a candidate in its own column.
READINGS also lists what stays open on purpose ("held", "open", "read_unknown", "not_a_body").
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pandas as pd

from ti import layout
from ti.studies.unfccc_delegates.rules import name_rules as N

ROOT = layout.STUDY
READINGS = ROOT / "data" / "processed" / "unknown-kinds" / "readings.json"
BUS, PUB, CIV = "business_and_commercial", "public_sector", "civil_society_and_other_non_state"
PATTERNS = tuple(
    (rid, k, re.compile(p))
    for rid, k, p in (
        (
            "U-BUS",
            BUS,
            r"limited sirketi|ltd\.? ?sti\b|\bsac$|\bcompany( -.*)?$|\bco\.?$|\bgroup of companies\b"
            r"|\bentreprise$|\bgroupe$|^group\b|\bsolutions\b|\bservices$|\bcapital$|\btravel agency\b"
            r"|\bphoto & video agency\b|\brestaurant\b|\bentertainment\b|\bhospitality$|\badvocates$"
            r"|\barac kiralama\b",
        ),
        ("U-PUB", PUB, r"^assemblee? nationale?$|^commune\b|\bmunicipal chamber\b"),
        ("U-CIV", CIV, r"\borgani[sz]ation( \([^)]*\))?$|\bdernegi\b"),
    )
)
COLS = ["kind", "kind_method", "kind_rule", "kind_confidence", "quote", "source_url"]
M_RULING = "0 ruling on a codebook question"
M_RULE, M_QUOTE, M_PATTERN, M_SAME = (
    "1 name rule",
    "2 stored quote, read by the assistant",
    "3 name pattern (new)",
    "4 same name has one known kind",
)
LAW = re.compile(r"\b(consult\w*|advisory|advocates|law|legal|attorneys|avocats?|abogados)\b")


def same(name) -> str:
    """Name without punctuation, or a bracketed acronym after a longer name."""
    s = N.norm(name)
    t = re.sub(r"\([^)]*\)\s*$", "", s)
    s = t if len(re.sub(r"\W", "", t)) > 4 else s
    return re.sub(r"[\W_]+", " ", s).strip()


def load(path: Path = READINGS) -> dict:
    return json.loads(path.read_text()) if path.exists() else {}


def quotes(review: str) -> set:
    d = json.loads(review) if review else {}
    return {
        (e.get("quote"), e.get("source_url"))
        for e in d.get("evidence") or []
        if isinstance(e, dict)
    }


def classify(o: pd.DataFrame, final: pd.DataFrame, rd: dict | None = None) -> pd.DataFrame:
    """COLS for each delegate row of o (organisation_to_search, delegation, review_json)."""
    rd = load() if rd is None else rd
    held = {k for g in ("held", "open", "read_unknown", "not_a_body") for k in rd.get(g, [])}
    reads, ruled, out = rd.get("kinds", {}), rd.get("ruled", {}), []
    stored: dict = {}
    keys = (o["delegation"] + "|" + o["organisation_to_search"].map(N.norm)).tolist()
    for k, r in zip(keys, o["review_json"], strict=False):
        stored.setdefault(k, set()).update(quotes(r))
    for k, name, dl in zip(keys, o["organisation_to_search"], o["delegation"], strict=False):
        e = ("",) * 6
        kind, rid = N.kind(name, dl)[:2]
        x = reads.get(k)
        hit = next((p for p in PATTERNS if p[2].search(N.norm(name))), None)
        if k in ruled:
            e = (ruled[k]["kind"], M_RULING, ruled[k]["rule"], "low", "", ruled[k].get("url", ""))
        elif k in held:
            pass
        elif kind and rid != "N-PLACE":
            e = (kind, M_RULE, rid, N.confidence(rid, name), "", "")
        elif x and (x["quote"], x["url"]) in stored[k]:
            e = (x["kind"], M_QUOTE, "", "low" if x["weak"] else "medium", x["quote"], x["url"])
        elif hit:
            e = (hit[1], M_PATTERN, hit[0], "low", "", "")
        out.append(e)
    res = pd.DataFrame(out, index=o.index, columns=COLS)
    known: dict = {}
    for name, kind in [
        *zip(final["Home organization"], final["kind_final"], strict=False),
        *zip(o["organisation_to_search"], res["kind"], strict=False),
    ]:
        if kind and kind != "unknown":
            known.setdefault(same(name), set()).add(kind)
    never = set(rd.get("never_same_name", []))
    for i, k, name in zip(o.index, keys, o["organisation_to_search"], strict=False):
        s = same(name)
        if (
            not res.at[i, "kind"]
            and k not in held
            and len(s) > 4
            and s not in never
            and len(known.get(s, ())) == 1
        ):
            res.loc[i, COLS[:4]] = [next(iter(known[s])), M_SAME, "", "low"]
    return res


def links(o: pd.DataFrame, final: pd.DataFrame, rd: dict | None = None) -> pd.DataFrame:
    """Fossil and renewable status from held evidence only, and candidates to check (never set)."""
    rd = load() if rd is None else rd
    ren, cand = rd.get("renewable", {}), rd.get("candidates", {})
    other: dict = {}
    for name, f, r in zip(
        final["Home organization"], final["fossil_final"], final["renewable_final"], strict=False
    ):
        for label, v, ok in (
            ("fossil", f, f not in ("", "unknown")),
            ("renewable", r, r.startswith("renewables named")),
        ):
            if ok and len(same(name)) > 4:
                other.setdefault(same(name), set()).add(f"{label}: {v}")
    rows = []
    for name, dl, kind in zip(
        o["organisation_to_search"], o["delegation"], o["kind"], strict=False
    ):
        k, x = f"{dl}|{N.norm(name)}", ren.get(f"{dl}|{N.norm(name)}")
        c = [cand[k]] if k in cand else []
        c += [
            f"same name elsewhere in the final table, {v}"
            for v in sorted(other.get(same(name), ()))
        ]
        if kind == BUS:
            law = bool(LAW.search(N.norm(name)))
            f = (
                "not assessed by rule (consultancy or law firm)"
                if law
                else "unknown, look-up needed"
            )
            r = "renewables named (stored quote)" if x else f
            need = "no" if law else "yes"
        elif kind:
            f, r = ("unknown (not a business)",) * 2
            need = "yes, energy or bank word in the name" if N.energy_remit(name) else "no"
        else:
            f = r = "unknown"
            need = "yes, after the kind"
        rows.append((f, r, x["quote"] if x else "", x["url"] if x else "", " ; ".join(c), need))
    return pd.DataFrame(
        rows,
        index=o.index,
        columns=[
            "fossil",
            "renewable",
            "renewable_quote",
            "renewable_url",
            "link_candidate_to_check",
            "fossil_renewable_lookup_needed",
        ],
    )
