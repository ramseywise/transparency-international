"""Two fixes to saved evidence records, run after evidence_gate and before classification.
Each keeps the finder's original value beside the new one (rule 5). Codebook 0.18.

1. Fossil search not run. A record whose fossil_search has no queries cannot report "no
   mention found" (or nothing): its result becomes "not searched", the original kept in
   fossil_search["result_finder"]. Seen in wave 7 (decisions.md, 2026-11-29).
2. Identity rule of 6.2 (0.18). A "confident" record is kept confident only where the identity
   rests on the body's own site, an encyclopaedia or a register: a kept evidence item of level
   1-3, a self-description, or an encyclopaedia page. Otherwise (a copy site or a news item
   alone) the status becomes "uncertain", reason "match in doubt", and the finder's status is
   kept in status_finder.
3. Rule I7 (0.18): towns, events and "the state". Applied only to the cases listed, with the
   decision for each, in wave<N>/i7-decisions.json ({case: {"status_reason": ...} or
   {"matched_entity": ..., "status": ...}}), so each choice is recorded and repeatable. The
   finder's values are kept in *_finder fields.

Run from the workspace root:
    PYTHONPATH=unfccc/src uv run python -I -m analysis.evidence_fixes <wave> <case> [...]
Prints one line per case. Running it twice changes nothing more.
"""
from __future__ import annotations

import json
import sys
from urllib.parse import urlparse

from analysis.wave_inputs import BASE

ENCYCLOPAEDIAS = ("wikipedia.org", "britannica.com")


def fix_fossil_search(rec: dict) -> bool:
    fs = rec.get("fossil_search")
    if not isinstance(fs, dict) or fs.get("queries") or fs.get("result") == "not searched":
        return False
    fs["result_finder"] = fs.get("result")
    fs["result"] = "not searched"
    return True


def _settles_identity(item: dict) -> bool:
    level = item.get("level")
    if isinstance(level, int) and 1 <= level <= 3:
        return True
    if item.get("source_type") in ("self-description", "registry"):
        return True
    host = urlparse(item.get("source_url") or "").netloc.lower()
    return any(host == e or host.endswith("." + e) for e in ENCYCLOPAEDIAS)


def fix_identity(rec: dict) -> bool:
    if rec.get("status") != "confident":
        return False
    if any(_settles_identity(i) for i in rec.get("evidence") or []):
        return False
    rec["status_finder"] = rec["status"]
    rec["status_reason_finder"] = rec.get("status_reason")
    rec["status"] = "uncertain"
    rec["status_reason"] = "match in doubt"
    return True


def fix_i7(rec: dict, decision: dict | None) -> bool:
    if not decision or rec.get("i7_applied"):
        return False
    for key, value in decision.items():
        rec[f"{key}_finder"] = rec.get(key)
        rec[key] = value
    rec["i7_applied"] = True
    return True


def main() -> None:
    wave, cases = int(sys.argv[1]), sys.argv[2:]
    i7_file = BASE / f"wave{wave}" / "i7-decisions.json"
    i7 = json.loads(i7_file.read_text()) if i7_file.exists() else {}
    for case in cases:
        path = BASE / f"wave{wave}" / "evidence" / f"{case}.json"
        rec = json.loads(path.read_text())
        rule = fix_i7(rec, i7.get(case))
        fossil, ident = fix_fossil_search(rec), fix_identity(rec)
        if fossil or ident or rule:
            rec.setdefault("fixes", []).extend(
                [n for n, done in (("I7_0.18", rule), ("fossil_not_searched", fossil),
                                   ("identity_0.18", ident)) if done])
            path.write_text(json.dumps(rec, ensure_ascii=False, indent=1))
        print(f"{case} i7={rule} fossil_fixed={fossil} identity_downgraded={ident} "
              f"status={rec.get('status')}")


if __name__ == "__main__":
    main()
