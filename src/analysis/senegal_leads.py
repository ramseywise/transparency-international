"""Senegal delegates whose Home organization says only "secteur privé": the body in Department and
what the pasted research says of it (docs/archived/pasted-research-senegal.md). LEADS ONLY: the
paste gives site names but no page address or quote, so nothing here enters the final tables.

  PYTHONPATH=src:../src uv run python -I -m analysis.senegal_leads
"""
import re

import pandas as pd

from analysis.final_dataset import ROOT

OUT = ROOT / "outputs" / "senegal-department-bodies_PROVISIONAL.csv"
NONE = "not in the paste"
# pattern on Department -> (body, the paste's claim, shortened)
BODIES = [
    ("senelec", "SENELEC", "electricity utility, majority public, mixed generation"),
    ("sapco", "SAPCO", "tourism development company, 98.75% state-owned"),
    ("climate foundation", "African Climate Foundation", "a foundation, not a business"),
    ("senter", "SEN-TER", "rail-asset company"),
    ("cnaas|cnass", "CNAAS", "public-private agricultural insurer"),
    ("fonsis", "FONSIS", "sovereign fund"),
    ("rgs", "RGS", "gas pipeline company, majority public; called a direct fossil-gas link"),
    ("sonaged", "SONAGED", "national waste company"),
    ("sococim", "SOCOCIM", "cement company, Vicat subsidiary"),
    ("bargny", "Centrale de Bargny", "power plant, legal entity unconfirmed"),
    ("joliba|@", "Joliba Capital", "private equity"),
    ("service associates", "International Service Associates", "consultancy"),
    ("banque agricole", "La Banque Agricole", "majority state-owned bank"),
    ("fongip", "FONGIP", "public guarantee fund"),
    ("credit mutuel", "Crédit Mutuel", "bank"),
    ("development finance", "Development Finance Advisory", NONE),
    ("excaf", "EXCAF", NONE), ("ville verte", "Projet ville verte", NONE),
    ("pgs africa", "PGS Africa", NONE), ("orascom", "Casa Orascom", NONE),
]


def body(dept: str) -> tuple[str, str]:
    for pat, name, claim in BODIES:
        if re.search(pat, dept.lower()):
            return name, claim
    return "(no organisation that can be searched)", NONE


def main() -> None:
    d = pd.read_csv(ROOT / "outputs" / "final" / "delegates_with_names_PROVISIONAL.csv", dtype=str,
                    usecols=["delegation", "Department", "Home organization", "counted_once",
                             "kind_final"]).fillna("")
    s = d[(d["delegation"] == "Senegal") & (d["counted_once"] == "True")
          & d["Home organization"].str.contains("secteur priv", case=False)]
    t = pd.DataFrame([body(x) for x in s["Department"]], columns=["body", "paste_claim"])
    t["our_kind_by_words_only"] = s["kind_final"].values
    t = t.value_counts().rename("delegates").reset_index()
    t["our_search"] = "none"
    t["needed"] = ["person search" if b.startswith("(") else
                   "organisation look-up: kind, sector, fossil tier, page and quote" for b in t["body"]]
    t.to_csv(OUT, index=False)
    print(t[["body", "delegates", "paste_claim"]].to_string(), t["delegates"].sum(), sep="\n")


if __name__ == "__main__":
    main()
