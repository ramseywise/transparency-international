"""Recount the main v9 tables from delegates_v9.parquet alone, and test how far the counted
categories rest on a quote found on its page. Sits in the review folder as recount.py:
    uv run python -I recount.py
Writes check_recount.csv and check_quote_coverage.csv beside itself.
"""
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent


def recounted(d: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """The counts, laid out like the tables of the same name (count columns only)."""
    declared = d.no_org_reason.fillna("names an organisation")
    q = d[d.biz_quoted]
    sector = pd.crosstab(q.sector, q.energy_signal)
    sector["quoted_business"] = sector.sum(axis=1)
    sector["some_evidence_business"] = d[d.biz_some_evidence].sector.value_counts()
    sector = sector.fillna(0)
    sector.loc["all"] = sector.sum()
    parts = {
        "non-commercial kind (public office, civil society, media, other): not searched for fossil links":
            (~d.business & ~d.kind_unknown).sum(),
        "kind unknown, no usable organisation": (d.kind_unknown & d.unusable_entry).sum(),
        "kind unknown, names an organisation": (d.kind_unknown & ~d.unusable_entry).sum(),
        "business, some evidence": d.biz_some_evidence.sum(), "business, quoted": d.biz_quoted.sum()}
    by = lambda m: m.groupby(d.delegation).sum()
    delegations = pd.DataFrame({
        "delegates": d.groupby("delegation").size(), "party_badges": by(d.party_badge),
        "unusable": by(d.unusable_entry), "unknown": by(d.kind_unknown), "public": by(d.is_public),
        "civil_other": by(d.is_civil_other), "biz_q": by(d.biz_quoted), "biz_some": by(d.biz_some_evidence),
        "fossil": by(d.fossil_link), "renew": by(d.renewables_named), "both": by(d.fossil_and_renewables),
        "finance": by(d.biz_quoted & (d.sector == "finance"))})
    relation = pd.crosstab(d.class_relation_chart, d.relation_group)
    relation.loc["finance sector (within quoted business)"] = q[q.sector == "finance"].relation_group.value_counts()
    relation.loc["all quoted business"] = q.relation_group.value_counts()
    relation.loc["all delegates"] = d.relation_group.value_counts()
    relation = relation.fillna(0)
    relation["delegates"] = relation.sum(axis=1)
    groups = {}
    for name, x in [("EU", d[d.in_EU]), ("G-77 and China", d[d.in_G_77_and_China]), ("AOSIS", d[d.in_AOSIS]),
                    ("LDC", d[d.in_LDC]), *d.groupby("region"), ("all", d)]:
        groups[name] = dict(delegates=len(x), party_badges=x.party_badge.sum(), fossil=x.fossil_link.sum(),
                            renew=x.renewables_named.sum(), both=x.fossil_and_renewables.sum(),
                            **x.k6.value_counts().to_dict())
    return {
        "c1_declared": declared.value_counts().to_frame("delegates"),
        "c2_kind_by_route": pd.crosstab(d.kind_group, d.kind_route_chart),
        "c2_unknown_why": d[d.kind_unknown].unknown_why.value_counts().to_frame("delegates"),
        "c3_all_delegates": pd.Series(parts).to_frame("delegates"),
        "c3_sector_by_signal": sector,
        "c3_finance": pd.Series({
            "finance, quoted business": (d.biz_quoted & (d.sector == "finance")).sum(),
            "finance, some evidence": (d.biz_some_evidence & (d.sector == "finance")).sum(),
            "matched to a bank on the saved bank list (draft tier 3, unapproved, in no total)":
                (d.biz_quoted & d.bank_tier3_draft).sum(),
            "finance, quoted, Party badge": (d.biz_quoted & (d.sector == "finance") & d.party_badge).sum()}
        ).to_frame("delegates"),
        "delegations": delegations,
        "groups": pd.DataFrame(groups).fillna(0),
        "relation_by_class": relation,
    }


# rows of the groups table that are counts; its shares and profile rows are not recounted here
GROUP_ROWS = ["delegates", "party_badges", "fossil", "renew", "both", "public office",
              "civil society, media and other", "business, quoted", "business, some evidence",
              "unknown, names an organisation", "unknown, no usable organisation"]


def differences(new: pd.DataFrame, old: pd.DataFrame) -> tuple[int, int]:
    """(cells compared, cells that differ) over the reported table's rows and the columns both have.
    A reported row the recount lacks counts as zero in the recount."""
    rows = list(old.index)
    cols = [c for c in new.columns if c in old.columns]
    a = new.reindex(index=rows, columns=cols).fillna(0)
    b = old.loc[rows, cols].apply(pd.to_numeric).fillna(0)
    return a.size, int((a.astype(float) != b.astype(float)).sum().sum())


def coverage(d: pd.DataFrame) -> pd.DataFrame:
    found = d.kind_page_check.fillna("") == "found"
    web = d.kind_url.fillna("").str.startswith("http")
    sets = {"business, quoted": d.biz_quoted, "fossil link": d.fossil_link, "renewables named": d.renewables_named,
            "kind set by a look-up, quotation found": d.kind_route_chart == "look-up, quotation found at source"}
    rows = []
    for name, m in sets.items():
        rows.append({"category": name, "delegates": int(m.sum()),
                     "kind quote found on page": int((m & found).sum()),
                     "kind quote from a web page": int((m & web).sum()),
                     "fossil quote found on page": int((m & d.fossil_quote.fillna("").ne("")).sum()),
                     "no quote of any kind in the row": int((m & d.evidence_ids.fillna("").eq("")).sum())})
    return pd.DataFrame(rows)


def main() -> None:
    d = pd.read_parquet(HERE / "delegates_v9.parquet")
    result = []
    for name, new in recounted(d).items():
        old = pd.read_csv(HERE / "tables_reported" / f"{name}.csv", index_col=0)
        if name == "groups":
            old = old.loc[GROUP_ROWS]
        cells, wrong = differences(new, old)
        result.append({"table": name, "cells_compared": cells, "cells_different": wrong})
    out = pd.DataFrame(result)
    out.to_csv(HERE / "check_recount.csv", index=False)
    cov = coverage(d)
    cov.to_csv(HERE / "check_quote_coverage.csv", index=False)
    print(out.to_string(index=False))
    print(cov.T.to_string())


if __name__ == "__main__":
    main()
