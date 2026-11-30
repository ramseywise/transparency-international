"""Write the classified record for an abstained evidence record by code, with no AI call.

When the evidence finder abstained ("could be several entities" or "nothing found"), there is
nothing for the classifier to weigh: in waves 2 and 3 all 32 such records came back with every
attribute unknown under U1, the reason copied from the evidence, and the confidence fields not
applicable (decisions.md, 2026-11-26). Code gives the same answer every time and costs nothing.
Uncertain and confident records still go to org-classifier.

Run from the workspace root:
    PYTHONPATH=unfccc/src uv run python -I -m analysis.code_classify <wave> [<case> ...]
With no case, every abstained evidence record of the wave that has no classified record yet.
Prints one line per case written, and the cases left for org-classifier. Never overwrites.
"""
from __future__ import annotations

import datetime as dt
import json
import sys

from analysis.wave_inputs import BASE

CODEBOOK_VERSION = "0.22"
ATTRIBUTES = ("kind", "commercial_activity", "represents_commercial_interests", "hard_case",
              "business_status", "business_type", "utility", "sector", "state_ownership",
              "fossil_link_kind", "tier_1", "tier_1_any_activity", "tier_1_fuel", "tier_2A",
              "tier_2B_O", "tier_2B_S", "tier_3", "public_body_fossil_role")
CONFIDENCE = ("identity_confidence", "activity_confidence", "rule_confidence")
UNKNOWN_CLASS = {"could be several entities": "identity_unresolved",
                 "nothing found": "evidence_insufficient",
                 "not an organisation": "identity_unresolved"}  # I7, codebook 0.18


def _attr(label: str, rule: str, reason: str | None = None) -> dict:
    return {"label": label, "rule": rule, "confidence": None, "source_url": None, "quote": None,
            "unknown_reason": reason, "inferred": None}


def classify(ev: dict) -> dict | None:
    """The classified record for an abstained evidence record, or None if the record is not
    abstained or its reason is not one of the two fixed ones (then org-classifier decides)."""
    reason = ev.get("status_reason")
    if ev.get("status") != "abstained" or reason not in UNKNOWN_CLASS:
        return None
    attrs = {a: _attr("unknown", "U1", reason) for a in ATTRIBUTES}
    attrs["unknown_class"] = _attr(UNKNOWN_CLASS[reason], "U1")
    attrs |= {c: _attr("not_applicable", "Q1") for c in CONFIDENCE}
    return {"org_id": ev["case"], "case": ev["case"], "name": ev.get("name_as_written"),
            "country_context": ev.get("country"), "matched_entity": ev.get("matched_entity"),
            "acting_for": None, "attributes": attrs, "status": "abstained",
            "reasoning": f"Evidence abstained ({reason}); every attribute unknown under U1. "
                         "Written by code, no model (analysis.code_classify).",
            "codebook_version": CODEBOOK_VERSION, "save_checks": [],
            "table_org_id": ev.get("table_org_id"), "model": "code", "client": "Claude Code",
            "run_date": dt.date.today().isoformat(), "tokens_used": None,
            "classified_by": "code"}


def run(wave: int, cases: list[str] | None = None) -> tuple[list[str], list[str]]:
    folder = BASE / f"wave{wave}"
    files = ([folder / "evidence" / f"{c}.json" for c in cases] if cases
             else sorted((folder / "evidence").glob("*.json")))
    written, left = [], []
    for f in files:
        out = folder / "classified" / f.name
        if out.exists():
            continue
        rec = classify(json.loads(f.read_text()))
        if rec is None:
            left.append(f.stem)
            continue
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(rec, ensure_ascii=False, indent=1))
        written.append(f.stem)
    return written, left


def main() -> None:
    written, left = run(int(sys.argv[1]), sys.argv[2:] or None)
    print(f"written by code: {len(written)} {' '.join(written)}")
    print(f"for org-classifier: {len(left)} {' '.join(left)}")


if __name__ == "__main__":
    main()
