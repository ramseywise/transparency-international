"""Text from outside, before code matches anything against it.

A zero-width character inside a word, a bidirectional override or full-width letters leave a text
looking the same to a reader while a pattern or a quote no longer matches it. `visible` removes
that layer and nothing else: wording, case, line breaks and spacing stay as they are, so a caller
that needs line starts (the instruction-like patterns) or its own spacing rule (the quote check)
still has them.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass


def visible(text: str) -> str:
    """`text` in Unicode NFKC form (full-width letters and ligatures become plain ones), without
    format characters (zero-width space and joiners, word joiner, byte-order mark, soft hyphen,
    bidirectional marks and overrides, the tag block) and without control characters. Characters
    that are white space (newline, tab, carriage return, form feed) are kept."""
    out = []
    for ch in unicodedata.normalize("NFKC", text or ""):
        cat = unicodedata.category(ch)
        if cat == "Cf" or (cat == "Cc" and not ch.isspace()):
            continue
        out.append(ch)
    return "".join(out)


# ---- where a quote is ----
#
# A quote is compared with a text in a folded form (no case, one kind of space, quote mark and
# dash). The fold keeps, for every character it writes, the place of the character it came from,
# so a match in the folded text is given back as (start, end) in the text as it was read. There
# is one exact comparison and no "close enough": a quote is in the text or it is not.

FOLD = str.maketrans(
    {
        **dict.fromkeys("‘’‚‛′`´", "'"),
        **dict.fromkeys("“”„‟″«»", '"'),
        **dict.fromkeys("‐‑‒–—―−", "-"),
    }
)
BROKEN_WORD = re.compile(r"-[ \t]*\n\s*")  # a word a PDF broke across two lines


@dataclass(frozen=True)
class Folded:
    """A text in its comparison form; `at[i]` is where character i stood in the original."""

    text: str
    at: tuple[int, ...]

    def without(self, pattern: re.Pattern | str) -> Folded:
        """The same with every match of `pattern` taken out; places are kept for the rest."""
        keep = [True] * len(self.text)
        for m in re.finditer(pattern, self.text):
            keep[m.start() : m.end()] = [False] * (m.end() - m.start())
        kept = [i for i, k in enumerate(keep) if k]
        return Folded("".join(self.text[i] for i in kept), tuple(self.at[i] for i in kept))


def fold(text: str, join_broken_words: bool = False) -> Folded:
    """`text` without case, hidden characters or differences of space, quote mark and dash."""
    text = text or ""
    dropped: set[int] = set()
    if join_broken_words:
        for m in BROKEN_WORD.finditer(text):
            dropped.update(range(m.start(), m.end()))
    out: list[str] = []
    at: list[int] = []
    for i, original in enumerate(text):
        if i in dropped:
            continue
        # compatibility form one character at a time, so the place of each is known; decomposed,
        # so an accented letter typed as one character equals the same letter typed as two
        for ch in unicodedata.normalize("NFKD", original).translate(FOLD).lower():
            cat = unicodedata.category(ch)
            if cat == "Cf" or (cat == "Cc" and not ch.isspace()):
                continue
            if ch.isspace():
                if not out or out[-1] == " ":
                    continue
                ch = " "
            out.append(ch)
            at.append(i)
    if out and out[-1] == " ":
        out.pop()
        at.pop()
    return Folded("".join(out), tuple(at))


def _inside_a_word(original: str, left: int, right: int) -> bool:
    """True when the characters at `left` and `right` are letters or digits of one word."""
    return (
        0 <= left < right < len(original) and original[left].isalnum() and original[right].isalnum()
    )


def find(needle: str, hay: Folded, original: str, start: int = 0) -> tuple[int, int] | None:
    """Where the folded `needle` is in `original`, as (start, end) with `original[start:end]` the
    matched text; None when it is not there. A match must begin and end at the edge of a word:
    "Ann" is not found inside "Annual". `start` is a place in the folded text to search from."""
    if not needle:
        return None
    i = hay.text.find(needle, start)
    while i >= 0:
        first, last = hay.at[i], hay.at[i + len(needle) - 1]
        if not _inside_a_word(original, first - 1, first) and not _inside_a_word(
            original, last, last + 1
        ):
            return first, last + 1
        i = hay.text.find(needle, i + 1)
    return None


def find_in_order(needles: list[str], hay: Folded, original: str) -> tuple[int, int] | None:
    """The span from the first piece to the last when every piece is found, each after the end of
    the one before it (a quote with an ellipsis); None otherwise."""
    begin, end, at = None, 0, 0
    for needle in needles:
        # search from the folded place just after the last piece
        while at < len(hay.at) and hay.at[at] < end:
            at += 1
        found = find(needle, hay, original, at)
        if found is None:
            return None
        begin = found[0] if begin is None else begin
        end = found[1]
    return None if begin is None else (begin, end)
