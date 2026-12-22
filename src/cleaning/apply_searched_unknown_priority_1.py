"""First URL-backed batch from the searched-unknown organisation queue.

Only named organisations with a source that settles their identity/activity are
included.  Placeholders and place names remain unresolved.
"""
from __future__ import annotations

from pathlib import Path
import unicodedata

import pandas as pd

CSV = Path("data/processed/delegates_with_references.csv")
FIELDS = ("research_kind", "research_sector", "research_fossil_link",
          "research_renewable_link", "research_confidence", "research_evidence_ref",
          "research_notes")


def fold(s: str) -> str:
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().casefold().strip()


FINDINGS = (
    ("Russian Federation", "Rosatom", "business_and_commercial", "nuclear-energy production chain",
     "not assessed (nuclear is not a fossil-fuel activity)", "not assessed (nuclear is not renewable)",
     "https://www.report.rosatom.ru/go_eng/go_rosatom_eng_2024/rosatom_2024_eng.pdf#page=7"),
    ("Nigeria", "OSOPADEC", "public_sector", "state oil-producing-areas development agency",
     "public-body mandate for oil-producing areas; no operational fossil activity established", "not assessed",
     "https://osopadec.gov.ng/what-we-do/"),
    ("Côte d'Ivoire", "Union Des Villes Et Communes De Côte D'Ivoire", "public_sector",
     "association of municipalities and local-government administration", "not assessed", "not assessed",
     "https://uvicoci.com/index.php/contact/"),
    ("France", "MEAE", "public_sector", "foreign affairs ministry / public administration",
     "not assessed", "not assessed", "https://diplomatie.gouv.fr/fr"),
    ("European Union", "European External Action Service", "public_sector",
     "European Union diplomatic service / public administration", "not assessed", "not assessed",
     "https://www.eeas.europa.eu/eeas/about-european-external-action-service_en"),
    ("Sweden", "Business Sweden", "business_and_commercial", "export and investment promotion",
     "not assessed", "not assessed", "https://www.business-sweden.com/about-us/"),
    ("Chad", "CCIAMA", "business_and_commercial", "chamber of commerce, industry, agriculture, mines and crafts",
     "represents extractive-industry interests; no operational fossil activity established", "not assessed",
     "https://www.cciama-td.com/"),
    ("Nigeria", "African Heritage and Global Peace Initiative", "civil_society_and_other_non_state",
     "non-governmental environmental and peace organisation", "not assessed", "not assessed",
     "https://www.unccd.int/cso/african-heritage-and-global-peace-initiative"),
)


def main() -> None:
    d = pd.read_csv(CSV, dtype=str, keep_default_na=False, low_memory=False)
    for field in FIELDS:
        if field not in d:
            d[field] = ""
    changed = 0
    for delegation, name, kind, sector, fossil, renewable, url in FINDINGS:
        hit = d["Nominated by"].eq(delegation) & d["Home organization"].map(fold).eq(fold(name))
        hit &= d["research_evidence_ref"].eq("")
        count = int(hit.sum())
        if not count:
            raise ValueError(f"No unannotated rows for {delegation}: {name}")
        d.loc[hit, list(FIELDS)] = [kind, sector, fossil, renewable,
                                     "medium (first-party or UN source; not expert-checked)", url,
                                     "Searched-unknown priority batch 1, 2026-12-03. "
                                     "Positive or bounded evidence only; absence is not a negative finding."]
        changed += count
        print(f"{name}: {count}")
    d.to_csv(CSV, index=False)
    print(f"Updated {changed} rows")


if __name__ == "__main__":
    main()
