"""Person search where the organisation search could not identify the listed organisation
(Ramsey, 2026-12-01: test on Saudi Arabia, Guinea-Bissau, Dominican Republic, DR Congo, Bahrain).

    PYTHONPATH=src uv run python -I -m analysis.person_search_unresolved prompts [delegation ...]
    PYTHONPATH=src uv run python -I -m analysis.person_search_unresolved import <batch> <returned.csv>
    PYTHONPATH=src uv run python -I -m analysis.person_search_unresolved next

The rows: delegates counted once whose Home organization was searched and whose kind is still
unknown (final_dataset.identified_by "3 searched, still unknown") and who have an organisation
listed - often a city (Riyadh, Kinshasa), an address or an acronym. Rule 8 allows a look-up of
the person here: the search by the organisation's name could not identify it. Rows whose
organisation was not searched yet go to the organisation search first.

Same prompt, same acceptance checks and same import as analysis.person_search (fixed before
these results are read, rule 9); the listed organisation is given as a clue. Batches U01, U02,
... with their own ids and results files, apart from the main person search:
  data/processed/person_search/unresolved_ids.csv
  data/processed/person_search/prompts/U<nn>.txt
  data/raw/person_search/U<nn>.csv              the returned CSV as pasted, never edited
  data/processed/person_search/unresolved_results.csv
Results do not enter the final dataset yet: this is a test of the yield.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pandas as pd

from analysis import person_search as PS

IDS = PS.DIR / "unresolved_ids.csv"
RESULTS = PS.DIR / "unresolved_results.csv"
TEST = ["Saudi Arabia", "Guinea-Bissau", "Dominican Republic",
        "Democratic Republic of the Congo", "Bahrain"]
LANG = ("Search in the delegation's languages too: Arabic for Saudi Arabia and Bahrain (the "
        "name in Arabic script), French for DR Congo, Portuguese for Guinea-Bissau, Spanish for "
        "the Dominican Republic.")


def prompt_text() -> str:
    p = PS.PROMPT
    swaps = [
        ("gave no organisation in the official participant list.",
         "listed an organisation in the official participant list that our own search could "
         "not identify: often a city, an address or an acronym (column listed_org). Use it as "
         "a clue, never as the answer."),
        (p[p.index("Türkiye is the host country"):p.index("INPUT columns")], LANG + "\n\n"),
        ("row_id | name | title | department | delegation | conference",
         "row_id | name | title | department | listed_org | delegation | conference"),
    ]
    for a, b in swaps:
        assert a in p, a[:40]
        p = p.replace(a, b)
    return p


def rows(full: pd.DataFrame, delegations: list[str]) -> pd.Series:
    from analysis import final_dataset as F
    return (full["counted_once"] & full["delegation"].isin(delegations)
            & ~F.no_org(full) & full["kind_counted"].fillna("").isin(["unknown", ""])
            & (F.identified_by(full) == "3 searched, still unknown"))


def make_prompts(delegations: list[str], size: int = PS.BATCH) -> None:
    from analysis import final_dataset as F
    sheet = F.sheet_rows()
    full, *_ = F.build()
    m = rows(full, delegations).to_numpy()
    s = sheet[m].copy()
    s["badge"], s["sheet_row"] = full.loc[m, "badge"].to_numpy(), full.loc[m, "sheet_row"].to_numpy()
    s["listed_org"] = full.loc[m, "Home organization"].fillna("").astype(str).to_numpy()
    ids = pd.read_csv(IDS) if IDS.exists() else pd.DataFrame(columns=["batch", "row_id", "badge", "sheet_row"])
    done = set(zip(ids["badge"], ids["sheet_row"].astype(int)))
    s = s[[(b, int(r)) not in done for b, r in zip(s["badge"], s["sheet_row"])]]
    n0 = max((int(b[1:]) for b in ids["batch"]), default=0)
    head, new, k = prompt_text().format(conf=PS.CONFERENCE, cols=",".join(PS.COLS)), [], n0
    (PS.DIR / "prompts").mkdir(parents=True, exist_ok=True)
    order = {d: i for i, d in enumerate(delegations)}
    s = s.assign(_o=s["delegation"].map(order)).sort_values(["_o", "badge", "sheet_row"])
    for dlg, g in s.groupby("delegation", sort=False):
        for start in range(0, len(g), size):
            k += 1
            b, lines = f"U{k:02d}", ["row_id|name|title|department|listed_org|delegation|conference"]
            for j, (_, r) in enumerate(g.iloc[start:start + size].iterrows(), 1):
                t, d = ("" if PS.blank(r[c]) else str(r[c]).strip()
                        for c in ("Functional title", "Department"))
                lines.append("|".join([f"{b}-{j:02d}", str(r["Name"]).strip(), t, d,
                                       r["listed_org"].strip(), dlg, PS.CONFERENCE]))
                new.append({"batch": b, "row_id": f"{b}-{j:02d}", "badge": r["badge"],
                            "sheet_row": int(r["sheet_row"])})
            (PS.DIR / "prompts" / f"{b}.txt").write_text(head + "\n".join(lines) + "\n")
            print(b, dlg, len(lines) - 1, "rows")
    pd.concat([ids, pd.DataFrame(new)]).to_csv(IDS, index=False)


def import_batch(batch: str, path: Path) -> pd.DataFrame:
    """analysis.person_search.import_batch on this run's ids and results files."""
    PS.IDS, PS.RESULTS = IDS, RESULTS
    return PS.import_batch(batch, path)


def next_prompt() -> None:
    ids = pd.read_csv(IDS)
    done = set(pd.read_csv(RESULTS, dtype=str)["batch"]) if RESULTS.exists() else set()
    todo = [b for b in dict.fromkeys(ids["batch"]) if b not in done]
    if not todo:
        print("all batches imported")
        return
    subprocess.run(["pbcopy"], input=(PS.DIR / "prompts" / f"{todo[0]}.txt").read_bytes(), check=True)
    print(todo[0], "copied;", len(todo) - 1, "left after it")


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "prompts":
        make_prompts(sys.argv[2:] or TEST)
    elif cmd == "import":
        import_batch(sys.argv[2], Path(sys.argv[3]))
    elif cmd == "next":
        next_prompt()
