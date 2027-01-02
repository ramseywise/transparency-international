"""The EU side by side: what part one holds on each EU delegation, and what the proceedings hold
that can be tied to it.

"The EU" is the EU and its member states, on Party and on overflow badges (Ramsey, 2027-01-02,
decision log). The members are the approved EU list of the party-groups table (``groups.py``).

One row per delegation:

badges                 delegates on Party and on overflow badges (``data/processed/delegates.csv``)
tier_1, tier_2, ...    delegates by fossil tier and by renewables only, per badge, as in the report
                       table ``data/tables/energy_by_delegation_badge.csv`` (not recomputed here)
submissions_own_name   submissions in the index with this delegation as the only submitting country
submissions_for_eu     submissions in the index made on behalf of the EU and its member states
                       (on the EU's row, and on the row of each Party that delivered one)
statements_coded       coded Bulletin rows in the delegation's name. 'not coded' while
                       ``enb-coded.csv`` does not exist: unknown, never 0

The two halves stand beside each other; nothing here says that a delegation's make-up explains a
text change. Delegations only, no organisation and no person. All of this is code; no model.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from . import group_statements, groups

GROUP = "EU"
EU_NAMES = ("European Union",)
NOT_CODED = "not coded"
SUBMISSIONS = ("Submission", "in-session submission")


def members(study: Path) -> list[str]:
    table = pd.read_csv(study / groups.OUT)
    table = group_statements.approved(table)
    return sorted(table.loc[table["group"] == GROUP, "member"])


def _countries(value: object) -> list[str]:
    return [c.strip() for c in str(value or "").split(";") if c.strip()]


def table(
    names: list[str],
    delegates: pd.DataFrame,
    energy: pd.DataFrame,
    docs: pd.DataFrame,
    coded: pd.DataFrame | None,
) -> pd.DataFrame:
    badges = delegates.groupby(["state", "badge"]).size().unstack(fill_value=0)
    energy = energy.set_index("delegation")
    sub = docs[
        docs["document_type"].isin(SUBMISSIONS) & (docs["submitting_entity_type"] == "Party")
    ]
    listed = sub["submitting_country"].map(_countries)
    for_eu = listed.map(lambda cs: any(c in EU_NAMES for c in cs)) | sub["onBehalfOf"].notna()
    rows = []
    for name in names:
        row = {"delegation": name}
        for badge in ("Party", "Party overflow"):
            row[f"badges, {badge}"] = (
                int(badges.at[name, badge]) if name in badges.index and badge in badges else 0
            )
        for col in energy.columns:
            row[col] = int(energy.at[name, col]) if name in energy.index else 0
        alone = pd.Series([cs == [name] for cs in listed], index=listed.index, dtype=bool)
        among = pd.Series([name in cs for cs in listed], index=listed.index, dtype=bool)
        row["submissions_own_name"] = int((alone & ~for_eu).sum())
        row["submissions_for_eu"] = int((among & for_eu).sum())
        if coded is None:
            row["statements_coded"] = NOT_CODED
        else:
            row["statements_coded"] = int((coded["actor"] == name).sum())
        rows.append(row)
    return pd.DataFrame(rows)


def run(study: Path) -> dict:
    out_root = study / "data" / "processed" / "proceedings"
    coded_path = study / group_statements.CODED
    t = table(
        members(study),
        pd.read_csv(study / "data/processed/delegates.csv", usecols=["state", "badge"]),
        pd.read_csv(study / "data/tables/energy_by_delegation_badge.csv"),
        pd.read_parquet(out_root / "documents.parquet"),
        pd.read_csv(coded_path) if coded_path.exists() else None,
    )
    t.to_csv(out_root / "eu-delegations.csv", index=False)
    # a submission for the EU stands on the EU's row and on the deliverer's: not a total
    numeric = t.drop(columns=["delegation", "statements_coded", "submissions_for_eu"])
    return {
        "delegations": len(t),
        "totals": {k: int(v) for k, v in numeric.sum().items()},
        "delegations_with_a_tier_1_or_2_delegate": int((t["tier_1_and_2_documented"] > 0).sum()),
        "delegations_with_a_submission": int(
            ((t["submissions_own_name"] + t["submissions_for_eu"]) > 0).sum()
        ),
        "statements_coded": NOT_CODED if coded_path.exists() is False else "coded",
        "file": str(out_root / "eu-delegations.csv"),
    }
