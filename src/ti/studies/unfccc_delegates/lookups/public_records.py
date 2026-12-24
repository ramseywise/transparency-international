"""Write the public copy of the look-up records: the evidence behind each organisation's kind, sector and
fossil tier, without any record that could name or point to a person.

Why (Ramsey, 2026-12-23): someone replicating a number in the report can recompute the tables from
data/tables/, but only the look-up records show why an organisation got its label (page, exact quote, model,
codebook version). The records are at organisation level, but three things keep them from being published
as stored:

1. Organisations in ``held_keys.json`` are never sent anywhere; they are left out.
2. Some "organisations" in the lists of participants are a person ("self-employed", "independent
   consultant", or the delegate's own name). A record whose organisation reads like that is withheld.
3. A quote, note or organisation may contain a delegate's full name. Every text field is compared with
   the names in data/processed/delegates.csv (honorifics removed, accents and case ignored, two words
   or more); a record with a match is withheld.

Withheld records are listed in data/processed/one-pass/public_withheld.csv (private): key, reason and the
fields that matched. The names themselves are never written or printed. A person reviews that list; a
record can be released by fixing it in the source, not here.

The public copy is data/public/lookups/records.jsonl, one record per line in key order. It names
organisations and their fossil tier, so it is published only after the lead researcher approves the
classification (CLAUDE.md rule 7) and a line in .gitignore says so. data/public/ is ignored until then.

    uv run python -I -m ti.studies.unfccc_delegates.lookups.public_records
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import unicodedata
from pathlib import Path

from ti import layout
from ti.studies.unfccc_delegates import tables

RECORDS = layout.DATA / "one-pass/records"
HELD = layout.DATA / "one-pass/held_keys.json"
DELEGATES = tables.DELEGATES
OUT = layout.PUBLIC / "lookups/records.jsonl"
WITHHELD = layout.DATA / "one-pass/public_withheld.csv"

# Fields with no free text written from a person's details; not searched for names.
NOT_SEARCHED = {
    "key",
    "url",
    "model",
    "client",
    "codebook_version",
    "date",
    "expert_checked",
    "check",
    "identified",
    "kind",
    "fossil",
    "renewable",
    "lookup",
}
# An organisation that reads like a person rather than a body.
PERSON_LIKE = re.compile(
    r"self[- ]?employ|\bindependent\b|personal capacity|freelanc|\bindividual\b|"
    r"own account|private (?:consultant|person|individual)|\bsole (?:trader|proprietor)",
    re.I,
)
# Titles that open a name in the lists of participants, compared after normalising (dots removed).
HONORIFICS = {
    "mr",
    "ms",
    "mrs",
    "miss",
    "mx",
    "dr",
    "prof",
    "he",
    "se",
    "m",
    "mme",
    "mlle",
    "sr",
    "sra",
    "srta",
    "sir",
    "dame",
    "hon",
    "rev",
    "lord",
    "lady",
    "sheikh",
    "shaikh",
    "excmo",
    "excma",
    "dna",
    "don",
    "dona",
    "herr",
    "frau",
    "pr",
    "me",
}
MAX_WORDS = 8


def norm(text: str) -> str:
    """Lower case, accents removed, anything not a letter or digit turned into one space."""
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c)).casefold()
    return " ".join(re.sub(r"[^0-9a-z]+", " ", text).split())


def name_forms(raw: str) -> set[str]:
    """The normalised forms of one participant name, honorifics removed; only forms of two words or more.
    'Surname, Given' gives both orders."""
    words = raw.split()
    while words and (
        words[0].replace(".", "").casefold() in HONORIFICS
        or (words[0].endswith(".") and len(words[0]) <= 5)
    ):
        words = words[1:]
    rest = " ".join(words)
    forms = {norm(rest)}
    if rest.count(",") == 1:
        surname, given = rest.split(",")
        forms.add(norm(f"{given} {surname}"))
    return {f for f in forms if len(f.split()) >= 2}


def load_names(path: Path = DELEGATES) -> set[str]:
    names: set[str] = set()
    with path.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            names |= name_forms(row.get("name") or "")
    return names


def texts(record: dict, prefix: str = ""):
    """(field, text) for every searched string in the record, at any depth."""
    for k, v in record.items():
        field = f"{prefix}{k}"
        if k in NOT_SEARCHED:
            continue
        if isinstance(v, str):
            yield field, v
        elif isinstance(v, dict):
            yield from texts(v, f"{field}.")
        elif isinstance(v, list):
            for item in v:
                if isinstance(item, str):
                    yield field, item
                elif isinstance(item, dict):
                    yield from texts(item, f"{field}.")


def contains_name(text: str, names: set[str]) -> bool:
    words = norm(text).split()
    for size in range(2, MAX_WORDS + 1):
        for i in range(len(words) - size + 1):
            if " ".join(words[i : i + size]) in names:
                return True
    return False


def held_keys(path: Path = HELD) -> set[str]:
    if not path.is_file():
        return set()
    data = json.loads(path.read_text(encoding="utf-8"))
    return {h["key"] if isinstance(h, dict) else h for h in data.get("held", [])}


def review(record: dict, names: set[str], held: set[str]) -> tuple[str, list[str]] | None:
    """Why the record is withheld, and which fields matched; None if it may go in the public copy."""
    if record.get("key") in held:
        return "held key: never sent", []
    if PERSON_LIKE.search(record.get("organisation", "")):
        return "organisation reads like a person", ["organisation"]
    fields = sorted({field for field, text in texts(record) if contains_name(text, names)})
    if fields:
        return "a participant's name in the text", fields
    return None


def run(
    records: Path = RECORDS,
    delegates: Path = DELEGATES,
    held: Path = HELD,
    out: Path = OUT,
    withheld: Path = WITHHELD,
) -> dict:
    from ti.studies.unfccc_delegates.lookups import records as REC

    names = load_names(delegates)
    keys = held_keys(held)
    waiting = REC.holds(records)  # held for a person's review: not published until released
    kept, flagged = [], []
    for f in sorted(records.glob("*.json")):
        record = json.loads(f.read_text(encoding="utf-8"))
        # Any hold keeps the whole record out: with only the fossil result held, the page and quote
        # would still say what the held result was.
        if waiting.get(record.get("key", f.stem), ""):
            why: tuple[str, list[str]] | None = ("held for a person's review", [])
        else:
            why = review(record, names, keys)
        if why:
            flagged.append(
                {"key": record.get("key", f.stem), "reason": why[0], "fields": " ".join(why[1])}
            )
        else:
            kept.append(record)
    kept.sort(key=lambda r: r.get("key", ""))

    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8") as dst:
        for r in kept:
            dst.write(json.dumps(r, ensure_ascii=False) + "\n")
    withheld.parent.mkdir(parents=True, exist_ok=True)
    with withheld.open("w", encoding="utf-8", newline="") as dst:
        w = csv.DictWriter(dst, fieldnames=["key", "reason", "fields"])
        w.writeheader()
        w.writerows(flagged)

    reasons: dict[str, int] = {}
    for row in flagged:
        reasons[row["reason"]] = reasons.get(row["reason"], 0) + 1
    return {
        "records": len(kept) + len(flagged),
        "public": len(kept),
        "withheld": len(flagged),
        "withheld_by_reason": reasons,
        "participant_name_forms": len(names),
        "out": str(out),
        "withheld_list": str(withheld),
    }


def main(argv=None) -> None:
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.parse_args(argv)
    print(json.dumps(run(), ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
