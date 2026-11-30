"""All Party delegations (every country, Party and overflow badges): who the delegates represent.
PROVISIONAL.

Each row of the published Parties and Party overflow sheets gets a kind from
analysis.parties_workbook.label: a classified record where one exists (joined by badge and
sheet row, checked by name), otherwise the name rules. Media goes with other; a blank or unknown
kind, or no organisation given, is "not identified". An overflow row whose person is also on the
Party badge of the same delegation is counted once (as cleaning/clean.py does, rule D6).

Run from unfccc/: PYTHONPATH=src uv run python -I -m analysis.parties_kind
Writes outputs/parties_delegates_kind_PROVISIONAL.png and
outputs/parties_delegates_kind_counts_PROVISIONAL.csv (counts only, no names).
"""
from pathlib import Path

import pandas as pd

from analysis import parties_workbook as P
from analysis import review_workbook as W
from analysis import wave_progress as WP
from cleaning.clean import person_key

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "unfcc-full-2026.csv"
SHEETS = {"Parties": "Party", "Party overflow": "Party overflow"}
# Chart labels only; the counts table keeps the names as published.
SHORT = {"United Kingdom of Great Britain and Northern Ireland": "United Kingdom",
         "Democratic People's Republic of Korea": "DPR Korea",
         "Democratic Republic of the Congo": "DR Congo",
         "Lao People's Democratic Republic": "Lao PDR",
         "Saint Vincent and the Grenadines": "St Vincent and the Grenadines"}
CHART_KIND = {"media": "other", "unknown": "not_identified", "": "not_identified"}


def labelled() -> pd.DataFrame:
    c = pd.read_csv(RAW, dtype=str, keep_default_na=False, low_memory=False)
    delegates, orgs = W.build(None)
    by_org = {o["org_id"]: o for o in orgs}
    hits = {(d["badge_type"], int(d["sheet_row"])): d for d in delegates}
    parts = []
    for sheet, badge in SHEETS.items():
        p = c[c["sheet"] == sheet].reset_index(drop=True)
        kinds = []
        for i, row in enumerate(p.to_dict("records"), start=1):
            hit = hits.get((badge, i))
            if hit and hit["Name"] != row["Name"]:
                raise ValueError(f"{badge} row {i} joins a different delegate")
            kinds.append(P.label(row, hit, by_org.get(hit["org_id"]) if hit else None)["org_kind"])
        parts.append(pd.DataFrame({
            "delegation": p["Nominated by"].str.strip(), "badge": badge, "kind": kinds,
            "key": [person_key(n, d) for n, d in zip(p["Name"], p["Nominated by"])]}))
    d = pd.concat(parts, ignore_index=True)
    on_party = set(d.loc[d["badge"] == "Party", "key"].dropna())
    dup = (d["badge"] == "Party overflow") & d["key"].isin(on_party)
    d = d[~dup].drop(columns="key")
    d["kind"] = d["kind"].replace(CHART_KIND)
    print(f"{int(dup.sum())} overflow rows also on the Party badge, counted once")
    return d


def rows(d: pd.DataFrame) -> list[dict]:
    d = d.assign(party=(d["badge"] == "Party").astype(int))
    d["overflow"] = 1 - d["party"]
    g = d.groupby(["delegation", "kind"])[["party", "overflow"]].sum().reset_index()
    return [{"delegation": r["delegation"], "kind": r["kind"], "codebook": "",
             "party": int(r["party"]), "overflow": int(r["overflow"]),
             "delegates": int(r["party"] + r["overflow"])} for r in g.to_dict("records")]


def main() -> None:
    out = ROOT / "outputs"
    out.mkdir(exist_ok=True)
    r = rows(labelled())
    n = sum(x["delegates"] for x in r)
    nd = len({x["delegation"] for x in r})
    short = [x | {"delegation": SHORT.get(x["delegation"], x["delegation"].split(" (")[0])}
             for x in r]
    WP.draw_kind(short, f"All {nd} Party delegations: who the {n:,} delegates represent. "
                        f"PROVISIONAL",
                 "Kind from a classified record (web evidence + classifier) where one exists,\n"
                 "otherwise from the name rules (inferred from the name only, not checked).\n"
                 "Not identified = no kind yet, or no organisation given. Hatched = Party "
                 "overflow badge.\nA person on both badges is counted once. Not checked by the "
                 "expert.",
                 out / "parties_delegates_kind_PROVISIONAL.png")
    t = pd.DataFrame(r).drop(columns="codebook")
    t.to_csv(out / "parties_delegates_kind_counts_PROVISIONAL.csv", index=False)
    k = t.groupby("kind")[["party", "overflow", "delegates"]].sum()
    k["share"] = (100 * k["delegates"] / n).round(1)
    print(k.sort_values("delegates", ascending=False).to_string())
    b = (t[t["kind"] == "business_and_commercial"].sort_values("delegates", ascending=False)
         .head(10)[["delegation", "party", "overflow", "delegates"]])
    print(b.to_string(index=False))


if __name__ == "__main__":
    main()
