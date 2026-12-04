"""Wave 15: the last businesses with a name to search and no case in any wave (2026-12-01).

    PYTHONPATH=src uv run python -I -m analysis.gap_wave15 counts
    PYTHONPATH=src uv run python -I -m analysis.gap_wave15 inputs

Two groups, both business_and_commercial with fossil not yet assessed:
  1. organisations named in the list, kind by a name rule set after wave 14's inputs were written
     (the same queue as business_gap_wave, against waves 12, 13 and 14);
  2. employers named by the person search for delegates who gave no organisation. The employer
     is an unverified lead from an external model, so the search must first confirm that the
     body exists; it is never evidence about the delegate (rule 8: organisation level only).
A case already in any wave, matched on the loose key the final dataset joins on, is left out.
Delegates with no name to search ("privé", "private sector", a business title) are not here:
their next step is a person search. Order fixed before any search (rule 9): group, delegates,
delegation, name.
"""

from __future__ import annotations

import glob
import json
import re
import sys

import pandas as pd

from analysis import business_gap_wave as G
from analysis import non_eu_waves as NE
from analysis import unsearched_wave as U
from analysis.final_dataset import loose
from analysis.wave_inputs import BASE

WAVE = 15
EARLIER = (12, 13, 14)
DELEGATES = U.FINAL.parent / "delegates_PROVISIONAL.csv"
PS_METHOD = "person search (external model, unverified)"
EMPLOYER_RE = re.compile(r"^person search: employer (.+?)(?:,\s*https?://.*)?$")


def employer(rule: str) -> str:
    """'person search: employer Acme Ltd, https://... (model: ...)' -> 'Acme Ltd'. The URL and
    what follows it are left out: the page is about the person, not the body (rule 8)."""
    m = EMPLOYER_RE.match((rule or "").strip())
    return m.group(1).strip() if m else ""


def case_keys(base=BASE) -> set[tuple[str, str]]:
    """(delegation, loose name) for every spelling of every case in every wave."""
    keys = set()
    for f in glob.glob(str(base / "wave*" / "inputs.json")):
        for r in json.loads(open(f).read()):
            for n in (r["name"], *r.get("other_spellings", [])):
                for d in r["nominated_by"]:
                    keys.add((d, loose(n)))
    return keys


def employers(delegates: pd.DataFrame, keys: set) -> pd.DataFrame:
    """One row per (delegation, employer) from person-search business delegates with no case."""
    d = delegates[(delegates["kind_final"] == U.BUSINESS) & (delegates["counted_once"] == "True")
                  & (delegates["fossil_final"] == "unknown")]
    rows = []
    for r in d.to_dict("records"):
        k = json.loads(r["review_json"])["kind"]
        name = employer(k.get("rule", "")) if k.get("method") == PS_METHOD else ""
        if name and (r["delegation"], loose(name)) not in keys:
            rows.append({"delegation": r["delegation"], "organisation": name,
                         "party": int(r["badge"] == "Party"), "overflow": int(r["badge"] != "Party")})
    if not rows:
        return pd.DataFrame(columns=["delegation", "organisation", "delegates", "party", "overflow"])
    e = pd.DataFrame(rows)
    e["_k"] = e["organisation"].map(loose)
    e = (e.groupby(["delegation", "_k"], sort=True)
         .agg(organisation=("organisation", "first"), party=("party", "sum"),
              overflow=("overflow", "sum")).reset_index().drop(columns="_k"))
    e["delegates"] = e["party"] + e["overflow"]
    return e.sort_values(["delegates", "delegation", "organisation"],
                         ascending=[False, True, True], kind="stable")


def queue(final: pd.DataFrame, delegates: pd.DataFrame) -> pd.DataFrame:
    keys = case_keys()
    named = G.queue(final, G.queued_keys(EARLIER))
    named = named[[(d, loose(o)) not in keys for d, o in zip(named["delegation"], named["organisation"])]]
    named = named.assign(source="named in the list")
    emp = employers(delegates, keys).assign(
        source=PS_METHOD, org_kind=U.BUSINESS, next_step=NE.SECTOR)
    cols = ["delegation", "organisation", "delegates", "party", "overflow", "org_kind",
            "next_step", "source"]
    return pd.concat([named[cols], emp[cols]], ignore_index=True)


def main() -> None:
    final = pd.read_csv(U.FINAL, dtype=str, keep_default_na=False)
    dels = pd.read_csv(DELEGATES, dtype=str, keep_default_na=False)
    q = queue(final, dels)
    if sys.argv[1] == "counts":
        print(q.groupby("source")["delegates"].agg(["size", "sum"])
              .rename(columns={"size": "organisations", "sum": "delegates"}).to_string())
        return
    rows = U.inputs(final, NE.parties_raw(), q=q, wave=WAVE)
    for r, src in zip(rows, q["source"]):
        r["source"] = src
    folder = BASE / f"wave{WAVE}"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "inputs.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1))
    NE.case_files(rows, folder / "inputs")
    print(folder, len(rows), "cases")


if __name__ == "__main__":
    main()
