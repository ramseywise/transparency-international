"""Name-rule kind for organisations that were searched but came back unknown. PROVISIONAL.

Decided 2026-12-02 (Ramsey, AskUserQuestion, overriding the assistant's recommendation): the
codebook 0.19 name-rule pass also applies to organisations whose identity search found nothing
(`label_source` "organisation search", `next_step` "organisation search: kind", `kind_final`
"unknown" in `outputs/final/organisations_PROVISIONAL.csv`), not only to never-searched ones. A
name is still not evidence (rule 5): the inferred kind sits beside the "unknown" search result,
never over it, basis "name rule", confidence from `analysis.name_rules.confidence` (medium only
for a form of the state named outright; low otherwise). Sector and fossil link are never touched.

Reads the published organisations table (does not modify it) and writes only the rows the name
rule newly settles to a side file, so a later rebuild of `final_dataset` can merge it in without
guessing which rows are new.
"""

import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from analysis import name_rules

ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT / "unfccc" / "outputs" / "final" / "organisations_PROVISIONAL.csv"
OUTPUT = ROOT / "unfccc" / "outputs" / "final" / "name_rule_searched_unidentified_PROVISIONAL.csv"


def candidates(rows):
    for row in rows:
        if (
            row.get("label_source") == "organisation search"
            and row.get("next_step") == "organisation search: kind"
            and row.get("kind_final") == "unknown"
        ):
            yield row


def run():
    with open(SOURCE, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    settled = []
    for row in candidates(rows):
        k, rid = name_rules.kind(row["organisation"], row["delegation"])
        if not k:
            continue
        settled.append({
            "delegation": row["delegation"],
            "organisation": row["organisation"],
            "kind_final_searched": row["kind_final"],
            "org_kind_inferred": k,
            "org_kind_inferred_confidence": name_rules.confidence(rid, row["organisation"]),
            "org_kind_inferred_rule": rid,
            "org_kind_inferred_basis": "name rule, applied to a searched-but-unidentified "
                                        "organisation (Ramsey, 2026-12-02)",
        })

    fields = ["delegation", "organisation", "kind_final_searched", "org_kind_inferred",
              "org_kind_inferred_confidence", "org_kind_inferred_rule", "org_kind_inferred_basis"]
    with open(OUTPUT, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(settled)

    checked = sum(1 for _ in candidates(rows))
    print(f"searched-but-unidentified organisations checked: {checked}")
    print(f"newly settled by name rule: {len(settled)}")
    print(f"written to {OUTPUT}")
    return settled


if __name__ == "__main__":
    run()
