"""The hybrid-pipeline pilot (Ramsey's choice, 2026-11-29): 20 wave-5 organisations run again
through code-gather + reader, compared with the agent pipeline's results.

    PYTHONPATH=src uv run python -I -m analysis.hybrid_pilot setup
    PYTHONPATH=src uv run python -I -m analysis.hybrid_pilot compare [wave]
    PYTHONPATH=src uv run python -I -m analysis.hybrid_pilot rerun

`rerun` (after the pilot, decisions.md 2026-11-29) sets up wave 91: the 9 pilot cases whose fossil
outcome differed, gathered again with the added document search. The wave-90 caches are copied,
so only the new search spends a credit.

The pilot lives in `wave90/` (PILOT_WAVE), which all_progress leaves out, so it never enters the
progress or review tables. Cases keep their wave-5 codes, so each pairs with its agent record.
The sample is drawn by code with a fixed seed, by stratum, before any hybrid result is seen
(rule 9).
"""

from __future__ import annotations

import json
import random
import re
import shutil
import sys

from analysis import wave_progress as W
from analysis.wave_inputs import BASE

PILOT_WAVE, SOURCE_WAVE, SEED = 90, 5, 20261129
RERUN_WAVE = 91
CACHES = ("pages", "registers", "searches")
# (kind, fossil outcome) -> how many cases
STRATA = {
    ("business_and_commercial", "tier:established"): 3,
    ("business_and_commercial", "none:limited_evidence"): 2,
    ("business_and_commercial", "unknown"): 3,
    ("public_sector", "none:proxy"): 2,
    ("public_sector", "unknown"): 2,
    ("public_sector", "none:limited_evidence"): 2,
    ("civil_society_and_other_non_state", "unknown"): 2,
    ("civil_society_and_other_non_state", "none:limited_evidence"): 2,
    ("not_identified", "unknown"): 2,
}


def pick() -> list[str]:
    rows = W.rows(SOURCE_WAVE)
    rng, out = random.Random(SEED), []
    for (kind, fossil), n in STRATA.items():
        pool = sorted(r["case"] for r in rows if r["kind"] == kind and r["fossil"] == fossil)
        out += rng.sample(pool, min(n, len(pool)))
    return out


def setup() -> list[str]:
    cases = pick()
    src = {r["case"]: r for r in json.loads((BASE / f"wave{SOURCE_WAVE}" / "inputs.json").read_text())}
    folder = BASE / f"wave{PILOT_WAVE}"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "inputs.json").write_text(
        json.dumps([src[c] for c in cases], ensure_ascii=False, indent=1))
    return cases


def rerun() -> list[str]:
    """Wave 91: the pilot cases whose fossil outcome differed from the agent run."""
    cases = [r["case"] for r in compare()["rows"] if not r["same_fossil"]]
    src, dst = BASE / f"wave{PILOT_WAVE}", BASE / f"wave{RERUN_WAVE}"
    rows = [r for r in json.loads((src / "inputs.json").read_text()) if r["case"] in cases]
    for sub in CACHES:
        if (src / sub).exists():
            shutil.copytree(src / sub, dst / sub, dirs_exist_ok=True)
    (dst / "inputs").mkdir(parents=True, exist_ok=True)
    for c in cases:
        f = src / "inputs" / f"{c}.json"
        if f.exists():
            shutil.copy2(f, dst / "inputs" / f.name)
    (dst / "inputs.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1))
    return cases


def compare(wave: int = PILOT_WAVE) -> dict:
    """Kind, fossil outcome and matched identity: agent (wave 5) against hybrid (`wave`)."""
    agent = {r["case"]: r for r in W.rows(SOURCE_WAVE)}
    hybrid = {r["case"]: r for r in W.rows(wave)}
    out = []
    for c, h in hybrid.items():
        a = agent[c]
        ea, eh = (_entity(w, c) for w in (SOURCE_WAVE, wave))
        out.append({"case": c, "kind_agent": a["kind"], "kind_hybrid": h["kind"],
                    "fossil_agent": a["fossil"], "fossil_hybrid": h["fossil"],
                    "same_kind": a["kind"] == h["kind"], "same_fossil": a["fossil"] == h["fossil"],
                    "same_entity": same_body(ea, eh)})
    n = len(out)
    return {"cases": n, **{k: sum(bool(r[k]) for r in out) for k in
                           ("same_kind", "same_fossil", "same_entity")}, "rows": out}


def _entity(wave: int, case: str) -> str | None:
    p = BASE / f"wave{wave}" / "evidence" / f"{case}.json"
    if not p.exists():
        return None
    m = json.loads(p.read_text()).get("matched_entity")
    name = (m or {}).get("name") if isinstance(m, dict) else m
    return " ".join(str(name).lower().split()) if name else None


# words that say nothing about which body it is: legal forms, place words, fillers
_NOISE = {"the", "of", "and", "for", "in", "at", "its", "a", "an", "og", "de", "du", "la", "le",
          "et", "van", "het", "för", "och", "ead", "ad", "ab", "as", "a/s", "bv", "b.v.", "nv",
          "sa", "ag", "gmbh", "plc", "ltd", "inc", "ua", "u.a.", "a.ş.", "aş", "holding"}


def _words(name: str) -> set[str]:
    out = set()
    for w in re.split(r"[\s,;:()\"'“”«»/]+", name.lower()):
        w = w.strip(".-–")
        if len(w) > 1 and w not in _NOISE and w not in _ID_WORDS and not re.search(r"\d", w):
            out.add(w)
    return out


_ID_WORDS = {"lei", "cvr", "uic", "wikidata", "siren", "kvk", "enterprise", "number", "website",
             "site", "official"}


def _head(name: str) -> set[str]:
    """Words of the name before the first bracket or comma: the name, without its description."""
    return _words(re.split(r"[(,;]", name, maxsplit=1)[0])


def same_body(a: str | None, b: str | None) -> bool | None:
    """Whether two matched-entity texts name the same body: at least half of the words of the
    shorter one (legal forms and fillers left out) occur in the other. The evidence records write
    the name with a description, other spellings and a place, so an exact match never holds. A
    screen for the pilot score only, never used to merge organisations; the by-hand judgement
    (decisions.md, 2026-11-29 pilot row) is the reference."""
    if not (a and b):
        return None
    ha, hb = _head(a), _head(b)
    if ha and hb and (ha <= hb or hb <= ha):
        return True
    wa, wb = _words(a), _words(b)
    if not (wa and wb):
        return None
    return len(wa & wb) / min(len(wa), len(wb)) >= 0.5


if __name__ == "__main__":
    step = sys.argv[1]
    if step == "setup":
        print(json.dumps(setup()))
    elif step == "rerun":
        print(json.dumps(rerun()))
    else:
        r = compare(int(sys.argv[2]) if len(sys.argv) > 2 else PILOT_WAVE)
        print(json.dumps({k: v for k, v in r.items() if k != "rows"}, indent=1))
