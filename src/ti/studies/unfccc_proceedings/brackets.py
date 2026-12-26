"""What became of each bracket and each option from one version of a text to the next.

Square brackets mark words that are not agreed; options are alternative paragraphs. ``diff.py``
pairs the units of two versions; this module looks inside each pair and writes one row per bracket
or option of the older version, with its fate in the newer one:

bracket   'still bracketed'       its words are still there, still inside brackets
          'lifted'                all its words are still there, outside brackets
          'lifted and reworded'   at least ``MATCH`` of its words are there, outside brackets
          'deleted'               fewer of its words than that are left, or its unit was removed
option    'still an option'       paired with an option in the newer version
          'kept'                  paired with a unit that is no longer an option
          'deleted'               no unit in the newer version is paired with it

``words`` and ``words_kept`` give the count behind the fate, so the threshold can be checked.
``held_since_version`` is the earliest version, counting back without a gap, in which the same
bracketed words (or the same option text) stand.

Modal verbs and qualifiers are reported as words, in plain columns: which stand in the bracket,
and how often each stands in the unit before and after. There is no strength score and no
"stronger" or "weaker": the reader sees the words (research proposal, section on text changes).

``MODALS`` and ``QUALIFIERS`` are taken from issue #12 as written and were approved by Ramsey on
2026-12-26 (decision log). No codebook holds them yet, and the lead researcher's confirmation is
not on record; the four columns built from them stay provisional until both are.

All of this is code; no model is involved.
"""

from __future__ import annotations

import re
from difflib import SequenceMatcher

MATCH = 0.5  # the same threshold as MATCH (a test holds the two together)

MODALS = ("shall", "should", "may")
QUALIFIERS = ("as appropriate", "national circumstances")
LISTS_STATUS = "approved 2026-12-26 (Ramsey); not yet in a codebook"

TOKEN = re.compile(r"\[|\]|\w+(?:[-'’]\w+)*")
PAIRED = ("unchanged", "modified", "moved", "renumbered")
COLUMNS = [
    "kind",
    "label",
    "to_label",
    "depth",
    "text",
    "fate",
    "words",
    "words_kept",
    "modals",
    "qualifiers",
    "unit_modals_from",
    "unit_modals_to",
    "unit_qualifiers_from",
    "unit_qualifiers_to",
]


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


def _words(text: str) -> tuple[list[str], list[tuple[int, ...]]]:
    """The words of a unit, lower case, and for each the brackets it stands in (numbered in the
    order the brackets open, from 1, as ``segment.py`` numbers them)."""
    opened = sorted(m.start() for m in re.finditer(r"\[", text))
    closed_ok = {b["start"] for b in _pairs(text)}
    number = {pos: k for k, pos in enumerate((p for p in opened if p in closed_ok), start=1)}
    words, inside, stack = [], [], []
    for m in TOKEN.finditer(text):
        tok = m.group()
        if tok == "[":
            stack.append(number.get(m.start(), 0))
        elif tok == "]":
            if stack:
                stack.pop()
        else:
            words.append(tok.lower())
            inside.append(tuple(k for k in stack if k))
    return words, inside


def _pairs(text: str) -> list[dict]:
    """Every [ ... ] pair: where it opens, how deep, its text. Same rule as ``segment.brackets``."""
    out, stack = [], []
    for i, ch in enumerate(text):
        if ch == "[":
            stack.append(i)
        elif ch == "]" and stack:
            start = stack.pop()
            out.append(
                {"start": start, "depth": len(stack) + 1, "text": text[start + 1 : i].strip()}
            )
    return sorted(out, key=lambda b: b["start"])


def counts(text: str, terms: tuple[str, ...]) -> str:
    """'shall 2; may 1': how often each listed term stands in the text, in list order."""
    flat = " ".join(TOKEN.findall(text.lower().replace("[", " ").replace("]", " ")))
    found = [(t, len(re.findall(rf"(?<!\w){re.escape(t)}(?!\w)", flat))) for t in terms]
    return "; ".join(f"{t} {n}" for t, n in found if n)


def bracket_fates(old_text: str, new_text: str | None) -> list[dict]:
    """One dict per bracket of the old unit: number, depth, text, fate, words, words_kept.
    ``new_text`` is None when no unit of the newer version is paired with the old one."""
    old_words, old_in = _words(old_text)
    out = []
    kept_at: dict[int, int] = {}
    new_in: list[tuple[int, ...]] = []
    if new_text is not None:
        new_words, new_in = _words(new_text)
        for blk in SequenceMatcher(
            None, old_words, new_words, autojunk=False
        ).get_matching_blocks():
            for k in range(blk.size):
                kept_at[blk.a + k] = blk.b + k
    for number, b in enumerate(_pairs(old_text), start=1):
        mine = [i for i, inside in enumerate(old_in) if number in inside]
        if not mine:
            continue
        kept = [i for i in mine if i in kept_at]
        bracketed = [i for i in kept if new_in[kept_at[i]]]
        share = len(kept) / len(mine)
        if share < MATCH:
            fate = "deleted"
        elif 2 * len(bracketed) >= len(kept):
            fate = "still bracketed"
        elif share == 1.0 and not bracketed:
            fate = "lifted"
        else:
            fate = "lifted and reworded"
        out.append(
            {
                "number": number,
                "depth": b["depth"],
                "text": b["text"],
                "fate": fate,
                "words": len(mine),
                "words_kept": len(kept),
            }
        )
    return out


def fates(old: list[dict], new: list[dict], changes: list[dict]) -> list[dict]:
    """Rows (``COLUMNS``) for one version pair. ``old`` and ``new`` are the units given to
    ``diff.align`` (with 'kind'); ``changes`` is what it returned for them."""
    new_kind = {u["seg"]: u["kind"] for u in new}
    partner = {c["from_seg"]: c for c in changes if c["change"] in PAIRED}
    rows = []
    for u in old:
        c = partner.get(u["seg"])
        to_text = c["to_text"] if c else None
        unit = {
            "to_label": c["to_label"] if c else "",
            "unit_modals_from": counts(u["text"], MODALS),
            "unit_modals_to": counts(to_text or "", MODALS),
            "unit_qualifiers_from": counts(u["text"], QUALIFIERS),
            "unit_qualifiers_to": counts(to_text or "", QUALIFIERS),
        }
        if u["kind"] == "option":
            if c is None:
                fate = "deleted"
            elif new_kind.get(c["to_seg"]) == "option":
                fate = "still an option"
            else:
                fate = "kept"
            mine = _words(u["text"])[0]
            n, kept = len(mine), 0
            if c:
                theirs = _words(c["to_text"])[0]
                kept = sum(
                    blk.size
                    for blk in SequenceMatcher(
                        None, mine, theirs, autojunk=False
                    ).get_matching_blocks()
                )
            rows.append(
                {
                    "kind": "option",
                    "label": u["label"],
                    "depth": 0,
                    "text": u["text"],
                    "fate": fate,
                    "words": n,
                    "words_kept": kept,
                    "modals": counts(u["text"], MODALS),
                    "qualifiers": counts(u["text"], QUALIFIERS),
                    **unit,
                }
            )
        for b in bracket_fates(u["text"], to_text):
            rows.append(
                {
                    "kind": "bracket",
                    "label": f"{u['label']} / [{b['number']}]".strip(" /"),
                    "depth": b["depth"],
                    "text": b["text"],
                    "fate": b["fate"],
                    "words": b["words"],
                    "words_kept": b["words_kept"],
                    "modals": counts(b["text"], MODALS),
                    "qualifiers": counts(b["text"], QUALIFIERS),
                    **unit,
                }
            )
    return rows


def held(units: list[dict]) -> set[tuple[str, str]]:
    """What one version holds open: ('bracket', words) and ('option', text), normalised."""
    out = set()
    for u in units:
        if u["kind"] == "option":
            out.add(("option", _norm(u["text"])))
        out |= {("bracket", _norm(b["text"])) for b in _pairs(u["text"]) if b["text"]}
    return out
