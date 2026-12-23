"""Three tables asked for in the review of draft v23. No label is changed; everything is a recount.

  evidence_levels.csv        business delegates by strength of the energy evidence (three levels)
  fossil_evidence_basis.csv  the tier 1 and 2 count by kind of evidence, and the count under each exclusion
  carry_over.csv             how each delegate on the final list got its organisation label

Run from the study folder:
    uv run python -I -m ti.studies.unfccc_delegates.report.evidence_levels
"""

import pandas as pd

from ti import layout
from ti.studies.unfccc_delegates import tables
from ti.studies.unfccc_delegates.report import report_final as RF

WORKING = tables.WORKING
OUT = layout.REPORT_TABLES
EXPANSION = "expansion company list (name match)"
CONFIRMED, SCREENED, OPEN = "1 documented by a source", "2 screened, not documented", "3 unresolved"
LEVEL = {
    RF.F1: CONFIRMED,
    RF.F2: CONFIRMED,
    RF.F3: CONFIRMED,
    RF.REN_L: CONFIRMED,
    RF.NONE_L: CONFIRMED,
    RF.FSC: SCREENED,
    RF.NEI_L: SCREENED,
    RF.OPEN_L: OPEN,
}


def levels(b: pd.DataFrame) -> pd.DataFrame:
    """b: business delegates with the report's `energy` label."""
    t = (
        b.groupby([b.energy.map(LEVEL).rename("level"), "energy"])
        .size()
        .rename("delegates")
        .reset_index()
    )
    tot = t.groupby("level").delegates.sum().rename("delegates").reset_index().assign(energy="all")
    t = pd.concat([t, tot]).sort_values(["level", "energy"]).reset_index(drop=True)
    t["share_of_business"] = (100 * t.delegates / len(b)).round(1)
    return t


def basis(b: pd.DataFrame, expansion: int) -> pd.DataFrame:
    """expansion: tier 1 and 2 delegates whose tier rests on the expansion-list match (all have a source label)."""
    sourced, code = int(b.energy.isin([RF.F1, RF.F2]).sum()), int((b.energy == RF.FSC).sum())
    pipe = int(((b.energy == RF.FSC) & (b.sector_code == RF.PIPELINES)).sum())
    rows = [
        ("evidence", "source page read, tier from the page", sourced - expansion),
        ("evidence", "source page read, tier from the expansion-company list", expansion),
        ("evidence", "sector code alone, no page read", code),
        ("evidence", "  of which pipelines", pipe),
        ("count", "all tier 1 and 2", sourced + code),
        ("count", "without the sector-code delegates", sourced),
        ("count", "without pipelines", sourced + code - pipe),
        ("count", "without the expansion-list matches", sourced + code - expansion),
        ("count", "without sector-code delegates and expansion-list matches", sourced - expansion),
    ]
    t = pd.DataFrame(rows, columns=["row", "what", "delegates"])
    t["share_of_business"] = (100 * t.delegates / len(b)).round(1)
    return t


def carry(w: pd.DataFrame) -> pd.DataFrame:
    w = w.assign(match_method=w.match_method.replace("", "not recorded"))
    t = (
        w.groupby(["match_method", "match_confidence"])
        .agg(
            delegates=("kind", "size"),
            business=("kind", lambda k: int((k == RF.BIZ_KIND).sum())),
            tier_1_2=("energy_category_proposed", lambda e: int(e.isin([RF.F1, RF.F2]).sum())),
        )
        .reset_index()
    )
    return t.sort_values("delegates", ascending=False).reset_index(drop=True)


def main() -> None:
    d = RF.load()
    b = d[d.business]
    w = pd.read_csv(WORKING, dtype=str, low_memory=False).fillna("")
    w = w[w.counted_once == "True"]
    wb = w[(w.kind == RF.BIZ_KIND) & w.energy_category_proposed.isin([RF.F1, RF.F2])]
    assert len(w) == len(d) and len(wb) == int(b.energy.isin([RF.F1, RF.F2]).sum())
    tables = {
        "evidence_levels": levels(b),
        "fossil_evidence_basis": basis(b, int((wb.basis == EXPANSION).sum())),
        "carry_over": carry(w),
    }
    for name, t in tables.items():
        t.to_csv(OUT / f"{name}.csv", index=False)
        print(name, t.to_string(index=False), sep="\n", end="\n\n")


if __name__ == "__main__":
    main()
