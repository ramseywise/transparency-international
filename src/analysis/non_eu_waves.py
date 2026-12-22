"""The non-EU waves A to F (go-ahead for A-C 2026-11-27, for D-F 2026-11-29; decisions.md).

    PYTHONPATH=src uv run python -I -m analysis.non_eu_waves counts
    PYTHONPATH=src uv run python -I -m analysis.non_eu_waves inputs D

Built from the Organisations table of `analysis.parties_workbook.build()`, non-EU rows only
(`Nominated by` not in `cleaning.clean.EU_SCOPE`). Two queues, from `next_step`:

- KIND: "organisation search: kind" (no kind from a record or a name rule);
- SECTOR: "organisation search: sector and fossil" (kind known, sector and fossil not searched).

Each queue is ranked by delegates (largest first), then delegation and name, so the order is
fixed before any search (rule 9).

- A (wave 6):  KIND 1-100,   SECTOR 1-50   (SECTOR = kind business_and_commercial only)
- B (wave 7):  KIND 101-250, SECTOR 51-100
- C (wave 8):  KIND 251-500
- D (wave 9):  the rest of SECTOR with kind business_and_commercial, and the rest of KIND with
               2 or more delegates
- E (wave 10): the rest of KIND with 1 delegate and relevance group 1 or 2 (`relevance`):
               a fossil, energy or commercial signal in the name or in the delegate's functional
               title or department. Group 1 first, then by delegation and name.
- F (wave 11): the rest of KIND with 1 delegate and group 3 (no such signal). Not run by
               default (Ramsey, 2026-11-29); a sample may be run to test the grouping. Group 3
               is a search order, never a label: unsearched rows stay "not searched".

Left out by Ramsey's choice (2026-11-29): every SECTOR row typed public sector, civil society or
media (queued only for an energy or commercial word in the name), including those that ranked
in A and B before that choice, and every typed non-business body. Their fossil column stays "not searched", which is not a finding.
Wave 90 is the hybrid pilot; it is not a wave here.
"""

from __future__ import annotations

import json
import math
import re
import sys

import pandas as pd

from analysis import list_context as lc
from analysis import name_rules as N
from analysis import parties_workbook as P
from analysis.wave_inputs import BASE
from cleaning.clean import EU_SCOPE

WAVE_NUMBER = {"A": 6, "B": 7, "C": 8, "D": 9, "E": 10, "F": 11}
KIND = "organisation search: kind"
SECTOR = "organisation search: sector and fossil"
BUSINESS = "business_and_commercial"
BATCH = 10
# (letter, queue, first, last) in queue rank, 0-based, last exclusive
SLICES = (("A", KIND, 0, 100), ("A", SECTOR, 0, 50),
          ("B", KIND, 100, 250), ("B", SECTOR, 50, 100),
          ("C", KIND, 250, 500))
# Fossil or energy words only (narrower than name_rules.ENERGY, which adds commercial words)
FOSSIL_WORD = re.compile(r"\b(energ\w*|oil|gas|petrol\w*|petroleo|petrolier\w*|coal|carbon|"
                         r"mining|mines?|mineral\w*|hydrocarbon\w*|electric\w*|power|fuel\w*|"
                         r"utilit\w*|nuclear|atomic|refin\w*|pipeline\w*|lng|lpg)\b")
# Relevance groups for the single-delegate rest (E and F), fixed before any search (rule 9).
# Group 1: a fossil, mining or heavy-industry word (or a national oil company acronym, which is
# a search-priority signal only, never a label), or an energy word with a commercial word.
# Group 2: a commercial word, or an energy word alone. Group 3: neither.
REL_FOSSIL = re.compile(
    r"\b(oil|gas|petrol\w*|coal|hydrocarbon\w*|lng|refin\w*|upstream|downstream|nnpc|pemex|"
    r"petrobras|sonatrach|aramco|adnoc|ecopetrol|pertamina|sonangol|gnpc|qatarenergy|kpc|snpc|"
    r"fossil|mining|mines?|mineral\w*|carbon|cement|steel|aluminium|fertili[sz]er\w*)\b")
REL_ENERGY = re.compile(r"\b(energ\w*|electric\w*|power|fuel\w*|utility|utilities|grid|nuclear|"
                        r"hydrogen)\b")
REL_COMMERCIAL = re.compile(
    r"\b(company|co|corp\w*|consortium|ltd|limited|inc|sarl|sa|plc|llc|gmbh|pty|enterprise\w*|"
    r"industr\w*|trading|investment\w*|capital|bank|finance|financial|holding\w*|group|"
    r"business|chamber|port|shipping|airline\w*|aviation|logistics|consult\w*|engineering|"
    r"construction|manufactur\w*|chemical\w*|commerce|commercial|private sector|employers)\b")


def workbook_orgs() -> pd.DataFrame:
    return P.build(P.W.R.W.ROOT / "data" / "raw" / "unfcc-full-2026.csv")[1]


def non_eu(orgs: pd.DataFrame) -> pd.DataFrame:
    return orgs[~orgs["Nominated by"].isin(EU_SCOPE)]


def ranked(orgs: pd.DataFrame, step: str) -> pd.DataFrame:
    q = orgs[orgs["next_step"] == step]
    return q.sort_values(["n_delegates", "Nominated by", "home_organization"],
                         ascending=[False, True, True], kind="stable")


def fossil_word(name) -> bool:
    return bool(FOSSIL_WORD.search(N.norm(name)))


def parties_raw() -> pd.DataFrame:
    return pd.read_csv(P.W.R.W.ROOT / "data" / "raw" / "unfcc-full-2026.csv", dtype=str,
                       keep_default_na=False, low_memory=False)


def relevance(name, title_dept="") -> int:
    """1, 2 or 3: the search-priority group of one organisation (see REL_FOSSIL)."""
    n, t = N.norm(name), N.norm(title_dept)
    if REL_FOSSIL.search(n) or REL_FOSSIL.search(t) or (
            REL_ENERGY.search(n) and REL_COMMERCIAL.search(n)):
        return 1
    if any(r.search(x) for r in (REL_ENERGY, REL_COMMERCIAL) for x in (n, t)):
        return 2
    return 3


def _title_dept(raw: pd.DataFrame) -> dict:
    """(Nominated by, normalised name) -> the Parties rows' functional titles and departments."""
    p = raw[raw["sheet"] == "Parties"]
    out: dict = {}
    for d, h, t, dep in zip(p["Nominated by"], p["Home organization"],
                            *(p[c] if c in p else pd.Series("", index=p.index)
                              for c in ("Functional title", "Department"))):
        out.setdefault((d, N.norm(h)), []).append(f"{_text(t)} | {_text(dep)}")
    return {k: " || ".join(v) for k, v in out.items()}


def groups(orgs: pd.DataFrame, raw: pd.DataFrame | None = None) -> pd.Series:
    """Relevance group of each organisation, indexed like `orgs`."""
    td = _title_dept(parties_raw() if raw is None else raw)
    return pd.Series([relevance(h, td.get((d, N.norm(h)), "")) for d, h in
                      zip(orgs["Nominated by"], orgs["home_organization"])], index=orgs.index)


def assign(orgs: pd.DataFrame, raw: pd.DataFrame | None = None) -> pd.Series:
    """The wave letter of each non-EU organisation ("" = in no wave), indexed like `orgs`.
    `raw` is the published file (for titles and departments); read from disk when None."""
    n = non_eu(orgs)
    wave = pd.Series("", index=n.index, dtype=object)
    # SECTOR holds businesses only: typed non-business bodies are in no wave (Ramsey, 2026-11-29)
    kind, sector = ranked(n, KIND), ranked(n[n["org_kind"] == BUSINESS], SECTOR)
    for letter, step, a, b in SLICES:
        wave[(kind if step == KIND else sector).index[a:b]] = letter
    rk, rs = kind[wave[kind.index] == ""], sector[wave[sector.index] == ""]
    wave[rs.index] = "D"
    wave[rk.index[rk["n_delegates"] >= 2]] = "D"
    single = rk[rk["n_delegates"] == 1]
    g = groups(single, raw)
    wave[single.index[g <= 2]] = "E"
    wave[single.index[g == 3]] = "F"
    return wave


def ordered(orgs: pd.DataFrame, letter: str, raw: pd.DataFrame | None = None) -> pd.DataFrame:
    """One wave's organisations in case order: A-D by delegates, E-F by group, delegation, name."""
    n = non_eu(orgs)
    raw = parties_raw() if raw is None and letter in "EF" else raw
    w = assign(orgs, raw)
    part = n[w == letter]
    if letter in "EF":
        return part.assign(_g=groups(part, raw)).sort_values(
            ["_g", "Nominated by", "home_organization"], kind="stable").drop(columns="_g")
    return part.sort_values(["n_delegates", "Nominated by", "home_organization"],
                            ascending=[False, True, True], kind="stable")


def counts(orgs: pd.DataFrame, raw: pd.DataFrame | None = None) -> dict:
    n = non_eu(orgs)
    raw = parties_raw() if raw is None else raw
    w = assign(orgs, raw)
    out = {"non_eu": len(n)}
    for letter in WAVE_NUMBER:
        part = n[w == letter]
        out[letter] = {"total": len(part), "kind_queue": int((part["next_step"] == KIND).sum()),
                       "sector_queue": int((part["next_step"] == SECTOR).sum())}
    out["D"]["business"] = int(((w == "D") & (n["next_step"] == SECTOR)).sum())
    out["D"]["kind_2plus"] = int(((w == "D") & (n["next_step"] == KIND)).sum())
    ef = n[w.isin(["E", "F"])]
    out["E"]["fossil_word"] = int(ef[w[ef.index] == "E"]["home_organization"].map(fossil_word).sum())
    out["F"]["fossil_word"] = int(ef[w[ef.index] == "F"]["home_organization"].map(fossil_word).sum())
    g = groups(ef, raw)
    out["E"]["group_1"] = int((g == 1).sum())
    out["E"]["group_2"] = int((g == 2).sum())
    out["after_A_to_C"] = int((~w.isin(["A", "B", "C"])).sum())
    rest = n[w == ""]
    out["not_in_a_wave"] = {
        "typed non-business, sector queue": int((rest["next_step"] == SECTOR).sum()),
        **rest.loc[rest["next_step"] != SECTOR, "next_step"]
        .map(lambda s: s.split(" (")[0]).value_counts().to_dict()}
    return out


def _text(v) -> str:
    return v if isinstance(v, str) else ""


def inputs(orgs: pd.DataFrame, raw: pd.DataFrame, letter: str) -> list[dict]:
    """The wave's inputs.json rows, in the shape lookup.gather reads (case, name, nominated_by,
    country_context, list_context). Case codes W<number>-<nnn>.

    `raw` is the published file as read (all columns, "sheet" among them). list_context counts
    all of `list_context.COLUMNS` over the entry's Parties rows, as in wave 5: a column missing
    from the rows would read "(blank)", which says something the list does not."""
    num = WAVE_NUMBER[letter]
    parties = raw[raw["sheet"] == "Parties"]
    key = parties["Home organization"].map(N.norm)
    out = []
    for i, (_, o) in enumerate(ordered(orgs, letter, raw).iterrows(), start=1):
        d = o["Nominated by"]
        rows = parties[(parties["Nominated by"] == d) & (key == N.norm(o["home_organization"]))]
        recs = [{c: _text(r.get(c)) for c in ("sheet", *lc.COLUMNS)} for r in rows.to_dict("records")]
        spellings = sorted(set(rows["Home organization"]) - {o["home_organization"]})
        out.append({
            "case": f"W{num}-{i:03d}",
            "org_id": _text(o["org_id"]),
            "batch": math.ceil(i / BATCH),
            "name": o["home_organization"],
            "other_spellings": spellings,
            "nominated_by": [d],
            "wave_delegations": [d],
            "country_context": d,
            "delegates": int(o["n_delegates"]),
            # the queue is built from the Parties sheet only (module docstring)
            "party": int(o["n_delegates"]), "overflow": 0,
            "known_kind": _text(o["org_kind"]),
            "next_step": o["next_step"],
            "list_context": lc.counts(recs),
        })
    return out


def case_input(row: dict, index: dict) -> dict:
    """What evidence-finder is given for one case, in the shape of the wave-5 files. The
    admitted-NGO match is a registration fact, never evidence of a fossil link (rule G2)."""
    from analysis.wave_inputs import ngo_match
    return {"case": row["case"], "name_as_written": row["name"],
            "nominating_country": row["nominated_by"][0],
            "other_spellings": row["other_spellings"], "country_context": row["country_context"],
            "known_kind": row["known_kind"] or None,
            "listed_on_unfccc_admitted_ngos": ngo_match([row["name"], *row["other_spellings"]], index),
            "list_context": row["list_context"]}


def case_files(rows: list[dict], folder) -> None:
    from analysis.wave_inputs import ngo_index
    folder.mkdir(parents=True, exist_ok=True)
    index = ngo_index()
    for r in rows:
        (folder / f"{r['case']}.json").write_text(
            json.dumps(case_input(r, index), ensure_ascii=False, indent=1, default=str))


def main() -> None:
    cmd = sys.argv[1]
    if cmd == "counts":
        print(json.dumps(counts(workbook_orgs()), indent=1, ensure_ascii=False))
    elif cmd == "inputs":
        letter = sys.argv[2].upper()
        path = P.W.R.W.ROOT / "data" / "raw" / "unfcc-full-2026.csv"
        orgs = P.build(path)[1]
        raw = pd.read_csv(path, dtype=str, keep_default_na=False, low_memory=False)
        rows = inputs(orgs, raw, letter)
        folder = BASE / f"wave{WAVE_NUMBER[letter]}"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "inputs.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1))
        case_files(rows, folder / "inputs")
        print(f"wave {letter} ({WAVE_NUMBER[letter]}): {len(rows)} organisations -> {folder}")
    else:
        raise SystemExit("usage: non_eu_waves counts | inputs <A-F>")


if __name__ == "__main__":
    main()
