"""Wording shifts: which changes between two versions may have made a unit weaker, stronger, later
or earlier, and whether the unit is about energy. Candidates for a person to mark, not findings.

Input: ``changes.parquet`` (``diff.py``). For every unit that stands in both versions with other
words ('modified', 'moved'), the listed words are counted before and after:

ladder     a list of words in order of force (``DIRECTIVES``, ``MODALS``, ``NOUNS``). When a listed
           word went out and another of the same list came in, the shift is 'weaker' if the one
           that came in stands lower, 'stronger' if higher. "commitment" to "call" is weaker.
qualifier  a softening phrase (``QUALIFIERS``). One that comes in is 'weaker'; one that goes out is
           'stronger'.
timing     the years, and the numbered sessions of one body ("CMA 8"), that went out and came in.
           'later' when the latest that came in is after the latest that went out, 'earlier' when
           before.
topic      'renewables', 'fossil', both or neither, from ``RENEWABLES`` and ``FOSSIL``, read in the
           older and the newer wording. Units that were removed or added are kept when they have a
           topic, so that a dropped energy paragraph is on the sheet.

``candidate`` is 'weaker', 'stronger', 'mixed' or ''. It says which way listed words moved. It does
not say whether the change is for or against energy measures: a weaker paragraph can weaken a
measure or weaken a hurdle to one. That is the reader's mark, in the two empty columns.

The lists were fixed and logged on 2027-01-02 before this ran (decision log); they are not in a
codebook, so every count from here is provisional. All of this is code; no model is involved.
"""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

from ti.tools import readercopy

LISTS_STATUS = "logged 2027-01-02 (Ramsey asked); not yet in a codebook"

# Strongest first. Terms on one line have the same force.
DIRECTIVES = (
    ("decides", "decided"),
    ("requests", "requested"),
    ("urges", "urged"),
    ("calls upon", "calls on", "called upon", "called on"),
    ("encourages", "encouraged"),
    ("invites", "invited"),
)
MODALS = (("shall",), ("should",), ("may",))
NOUNS = (
    ("commitment", "commitments", "obligation", "obligations"),
    ("pledge", "pledges"),
    ("call", "calls"),
    ("invitation", "invitations"),
)
LADDERS = {"directive": DIRECTIVES, "modal": MODALS, "noun": NOUNS}
QUALIFIERS = (
    "as appropriate",
    "national circumstances",
    "as applicable",
    "where appropriate",
    "where possible",
    "voluntary",
    "voluntarily",
)
RENEWABLES = (
    "renewable",
    "renewables",
    "clean energy",
    "energy efficiency",
    "energy transition",
    "energy transitions",
    "energy storage",
    "solar",
    "wind",
)  # "tripling" was on this list until 2027-01-02 and was taken off: it matched tripling adaptation
# finance. A text on tripling renewable capacity still matches by "renewable" (decision log).
FOSSIL = (
    "fossil fuel",
    "fossil fuels",
    "transition away from",
    "transitioning away from",
    "phase out",
    "phase-out",
    "phasing out",
    "phase down",
    "phase-down",
    "phasing down",
    "unabated",
    "subsidy",
    "subsidies",
    "coal",
    "oil",
    "natural gas",
    "hydrocarbon",
    "hydrocarbons",
    "economic diversification",
)
SESSION = re.compile(r"\b(COP|CMA|CMP|SBSTA|SBI|SB)\s?(\d{1,3})\b")
YEAR = re.compile(r"\b(20\d\d)\b")
PAIRED = ("modified", "moved")
MARKS = ("for / against / neither (energy measures)", "note")


def _flat(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("[", " ").replace("]", " ")).lower()


def count(text: str, term: str) -> int:
    """How often ``term`` stands in ``text`` as whole words. The noun "call" is not counted where
    it is the verb of "calls upon" or "calls on"."""
    tail = r"(?!\s+(?:up)?on\b)" if term in ("call", "calls") else ""
    return len(re.findall(rf"(?<![\w-]){re.escape(term)}(?![\w-]){tail}", _flat(text)))


def _moves(old: str, new: str, terms: tuple[str, ...]) -> tuple[list[str], list[str]]:
    """(terms that stand less often in the new text, terms that stand more often)."""
    out, came = [], []
    for t in terms:
        a, b = count(old, t), count(new, t)
        if b < a:
            out.append(t)
        elif b > a:
            came.append(t)
    return out, came


def ladder_shift(old: str, new: str, ladder: tuple[tuple[str, ...], ...]) -> tuple[str, str]:
    """('weaker' | 'stronger' | '', 'commitment -> call'). A shift needs a listed word going out
    and another coming in; a word that only goes out or only comes in is shown, not judged."""
    level = {t: k for k, rung in enumerate(ladder) for t in rung}  # 0 is the strongest
    out, came = _moves(old, new, tuple(level))
    if not out and not came:
        return "", ""
    shown = f"{', '.join(out) or '(none)'} -> {', '.join(came) or '(none)'}"
    if not out or not came:
        return "", shown
    top_out, top_in = min(level[t] for t in out), min(level[t] for t in came)
    return ("weaker" if top_in > top_out else "stronger" if top_in < top_out else ""), shown


def qualifier_shift(old: str, new: str) -> tuple[str, str]:
    out, came = _moves(old, new, QUALIFIERS)
    shown = "; ".join(
        p
        for p in (f"in: {', '.join(came)}" if came else "", f"out: {', '.join(out)}" if out else "")
        if p
    )
    return ("mixed" if out and came else "weaker" if came else "stronger" if out else ""), shown


def _dates(text: str) -> tuple[set[int], dict[str, set[int]]]:
    years = {int(y) for y in YEAR.findall(text)}
    sessions: dict[str, set[int]] = {}
    for body, n in SESSION.findall(text):
        sessions.setdefault(body, set()).add(int(n))
    return years, sessions


def timing_shift(old: str, new: str) -> tuple[str, str]:
    """('later' | 'earlier' | 'mixed' | '', what went out and came in)."""
    (y0, s0), (y1, s1) = _dates(old), _dates(new)
    found, shown = set(), []

    def compare(name: str, a: set[int], b: set[int]) -> None:
        out, came = a - b, b - a
        if not out or not came:
            return
        shown.append(f"{name} {sorted(out)} -> {sorted(came)}".replace("[", "").replace("]", ""))
        if max(came) > max(out):
            found.add("later")
        elif max(came) < max(out):
            found.add("earlier")

    compare("year", y0, y1)
    for body in sorted(set(s0) & set(s1)):
        compare(body, s0[body], s1[body])
    return ("mixed" if len(found) > 1 else next(iter(found), "")), "; ".join(shown)


def topic(text: str) -> str:
    found = [
        name
        for name, terms in (("renewables", RENEWABLES), ("fossil", FOSSIL))
        if any(count(text, t) for t in terms)
    ]
    return "; ".join(found)


def shifts(changes: pd.DataFrame) -> pd.DataFrame:
    """One row per unit that changed wording, and per removed or added unit with a topic."""
    rows = []
    for r in changes.to_dict("records"):
        old, new = r["from_text"] or "", r["to_text"] or ""
        top = topic(f"{old} {new}")
        if r["change"] in PAIRED:
            parts = {name: ladder_shift(old, new, lad) for name, lad in LADDERS.items()}
            parts["qualifier"] = qualifier_shift(old, new)
            timing, timing_shown = timing_shift(old, new)
        elif r["change"] in ("removed", "added") and top:
            parts = {name: ("", "") for name in (*LADDERS, "qualifier")}
            timing, timing_shown = "", ""
        else:
            continue
        ways = {w for w, _ in parts.values() if w}
        candidate = "mixed" if "mixed" in ways or len(ways) > 1 else next(iter(ways), "")
        if r["change"] in PAIRED and not (candidate or timing or top):
            continue
        rows.append(
            {
                **{k: r[k] for k in _KEEP},
                "topic": top,
                "candidate": candidate,
                "timing": timing,
                **{f"{name}_shift": shown for name, (_, shown) in parts.items()},
                "timing_shift": timing_shown,
                "from_text": old,
                "to_text": new,
            }
        )
    out = pd.DataFrame(rows, columns=COLUMNS)
    out["word_lists"] = LISTS_STATUS
    return out


_KEEP = (
    "chain",
    "from_id",
    "to_id",
    "from_symbol",
    "to_symbol",
    "change",
    "similarity",
    "from_label",
    "to_label",
)
COLUMNS = [
    *_KEEP,
    "topic",
    "candidate",
    "timing",
    "directive_shift",
    "modal_shift",
    "noun_shift",
    "qualifier_shift",
    "timing_shift",
    "from_text",
    "to_text",
]


def run(study: Path) -> dict:
    out_root = study / "data" / "processed" / "proceedings"
    changes = pd.read_parquet(out_root / "changes.parquet")
    table = shifts(changes)
    table.to_parquet(out_root / "wording-shifts.parquet", index=False)
    sheet = table.copy()
    for c in MARKS:
        sheet[c] = ""
    copy = readercopy.write(sheet, out_root / "wording-shifts.xlsx")
    paired = table[table["change"].isin(PAIRED)]
    energy = table[table["topic"] != ""]
    return {
        "units_compared": int(changes["change"].isin(PAIRED).sum()),
        "rows": len(table),
        "candidates": {k: int(v) for k, v in paired["candidate"].value_counts().items() if k},
        "timing": {k: int(v) for k, v in paired["timing"].value_counts().items() if k},
        "energy_units": len(energy),
        "energy_by_topic_and_change": {
            f"{t} / {c}": int(n) for (t, c), n in energy.groupby(["topic", "change"]).size().items()
        },
        "energy_candidates": {
            f"{t} / {c}": int(n)
            for (t, c), n in energy[energy["candidate"] != ""]
            .groupby(["topic", "candidate"])
            .size()
            .items()
        },
        "energy_timing": {
            f"{t} / {c}": int(n)
            for (t, c), n in energy[energy["timing"] != ""]
            .groupby(["topic", "timing"])
            .size()
            .items()
        },
        "file": str(out_root / "wording-shifts.xlsx"),
        "cells_cut": copy["cells_cut"],
        "status": "provisional: candidates by word list, not marked by a person",
    }
