"""What a look-up record holds, and a typed reading of it.

`clean` cuts a reply to the fields and values the codebook allows. A record on file is a flat JSON
object (unchanged since 2026-12-03, so every old record still reads). `Lookup` reads one as five
separate things, which the flat form runs together:

  ran        how the result was made: model, client, date, codebook version (rule 11)
  check      what the code found when it re-opened the page: on the page, not on it, not opened, or
             blank when there was nothing to check
  proposed   what the model proposed: identity, kind, sector, fossil tier, renewables, page, quote
  decided    what a person has decided about it: checked by an expert or not, held for review or not
  publish    whether it may be published: not a property of the record alone, so it is stated by
             whoever screens it (lookups.public_records) and is NOT_DECIDED until then

`used()` is what the tables may take from a record: nothing unless the quote is on its page, nothing
if a person holds the record, and no fossil result if a person holds that. It is the rule of
`records.columns`, stated once on the typed form; a test holds the two together.
"""

from __future__ import annotations

from dataclasses import dataclass, fields

from ti.tools.web.pages import NOT_ON_PAGE, NOT_OPENED, ON_PAGE

FOSSIL = ("tier_1", "tier_2", "tier_3", "none_found", "unknown")
RENEWABLE = ("yes", "no", "unknown")
CHECKS = (ON_PAGE, NOT_ON_PAGE, NOT_OPENED, "")
COLS = (
    "org_onepass_kind",
    "org_onepass_sector",
    "org_onepass_fossil",
    "org_onepass_renewable",
    "org_onepass_url",
    "org_onepass_quote",
    "org_onepass_check",
)
HOLD_ALL, HOLD_FOSSIL = "all", "fossil"
NOT_DECIDED = "not decided"
_TEXT = {"type": "string"}
# A look-up record as stored (ti.tools.schemas checks it before it is written, and a test checks every
# record on file). The labels are the codebook's; `kind` and `sector` stay open text because the codebook's
# lists are not frozen. The fields after `expert_checked` are optional: the last five were written by the
# second look-ups of December 2026 and are kept so that those records still read.
RECORD = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "title": "One look-up record",
    "type": "object",
    "required": [
        "key",
        "delegation",
        "organisation",
        "identified",
        "kind",
        "sector",
        "fossil",
        "renewable",
        "url",
        "quote",
        "note",
        "check",
        "model",
        "client",
        "codebook_version",
        "date",
        "expert_checked",
    ],
    "properties": {
        "key": {"type": "string", "minLength": 1},
        "delegation": _TEXT,
        "organisation": _TEXT,
        "identified": {"enum": ["yes", "no"]},
        "kind": _TEXT,
        "sector": _TEXT,
        "fossil": {"enum": list(FOSSIL)},
        "renewable": {"enum": list(RENEWABLE)},
        "url": _TEXT,
        "quote": _TEXT,
        "note": _TEXT,
        "check": {"enum": list(CHECKS)},
        "model": {"type": "string", "minLength": 1},
        "client": {"type": "string", "minLength": 1},
        "codebook_version": {"type": "string", "minLength": 1},
        "date": {"type": "string", "pattern": r"^\d{4}-\d{2}-\d{2}$"},
        "expert_checked": _TEXT,
        # how the call was made, for a result that came through the API (ti.tools.web.llm)
        "trace": _TEXT,
        "prompt_sha256": {"type": "string", "pattern": "^[0-9a-f]{64}$"},
        # what on the cited page reads as an instruction to a model (ti.tools.web.untrusted)
        "page_flags": {"type": "array", "items": _TEXT, "minItems": 1},
        # where the quote is in the text of the cited page as saved: [start, end]
        "quote_span": {
            "type": "array",
            "items": {"type": "integer", "minimum": 0},
            "minItems": 2,
            "maxItems": 2,
        },
        "department_sent": _TEXT,
        "first_lookup": {"type": "object"},
        "first_sector_sent": _TEXT,
        "group_sent": _TEXT,
        "lookup": _TEXT,
    },
    "additionalProperties": False,
}


def clean(reply: dict) -> dict:
    """The helper's reply with only the known fields and values; anything else is unknown."""

    def g(k):
        return str(reply.get(k) or "").strip()

    fossil = g("fossil") if g("fossil") in FOSSIL else "unknown"
    renewable = g("renewable") if g("renewable") in RENEWABLE else "unknown"
    if g("identified") != "yes" or not g("quote") or not g("url"):  # no quote, no claim
        fossil, renewable = "unknown", "unknown"
    return {
        "identified": "yes" if g("identified") == "yes" else "no",
        "kind": g("kind"),
        "sector": g("sector"),
        "fossil": fossil,
        "renewable": renewable,
        "url": g("url"),
        "quote": g("quote"),
        "note": g("note"),
    }


@dataclass(frozen=True)
class Ran:
    model: str = ""
    client: str = ""
    date: str = ""
    codebook_version: str = ""


@dataclass(frozen=True)
class Proposed:
    identified: str = "no"
    kind: str = ""
    sector: str = ""
    fossil: str = "unknown"
    renewable: str = "unknown"
    url: str = ""
    quote: str = ""
    note: str = ""


@dataclass(frozen=True)
class Decided:
    expert_checked: str = "no"
    held: str = ""  # "", HOLD_ALL or HOLD_FOSSIL (held_for_review.json)


@dataclass(frozen=True)
class Lookup:
    key: str
    delegation: str
    organisation: str
    ran: Ran
    check: str
    proposed: Proposed
    decided: Decided
    publish: str = NOT_DECIDED
    other: tuple[tuple[str, str], ...] = ()  # fields of an older record that have no place above

    @classmethod
    def read(cls, record: dict, held: str = "", publish: str = NOT_DECIDED) -> Lookup:
        """A record as stored, old or new. A field that is missing reads as its blank or "unknown"
        default, never as a finding; a check value this code does not know is refused."""

        def text(k, default=""):
            return default if record.get(k) is None else str(record[k])

        def part(kind):
            return kind(
                **{f.name: text(f.name, f.default) for f in fields(kind) if f.name in record}
            )

        check = text("check")
        if check not in CHECKS:
            raise ValueError(f"record {record.get('key')}: unknown check value {check!r}")
        if held not in ("", HOLD_ALL, HOLD_FOSSIL):
            raise ValueError(f"record {record.get('key')}: unknown hold {held!r}")
        known = {"key", "delegation", "organisation", "check"} | {
            f.name for kind in (Ran, Proposed, Decided) for f in fields(kind)
        }
        return cls(
            key=text("key"),
            delegation=text("delegation"),
            organisation=text("organisation"),
            ran=part(Ran),
            check=check,
            proposed=part(Proposed),
            decided=Decided(expert_checked=text("expert_checked", "no"), held=held),
            publish=publish,
            other=tuple(sorted((k, str(v)) for k, v in record.items() if k not in known)),
        )

    def used(self) -> dict | None:
        """What a table may take from this record, as COLS; None when it may take nothing."""
        if self.check != ON_PAGE or self.decided.held == HOLD_ALL:
            return None
        p = self.proposed
        fossil = "unknown" if self.decided.held == HOLD_FOSSIL else p.fossil
        return dict(
            zip(
                COLS,
                (p.kind, p.sector, fossil, p.renewable, p.url, p.quote, self.check),
                strict=True,
            )
        )
