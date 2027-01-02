"""EU group charts (report sections 5.3-5.7) on the study team's reviewed labels, not yet in delegates.csv.

delegates.csv is not changed. For the EU's COP31 delegates the fossil label is replaced, in this order, by
1. the tier of the organisation in the multi-year workbook (eu_fossil_over_time: decision, own label, reference list),
2. "no tier" for an organisation that workbook leaves out, with the label that matches its reason,
3. the label in the EU review sheet COP31-EU, tab "EU delegates", as downloaded on 2 January 2027
   (data/processed/review-eu/eu-cop31-delegate-labels-2027-01-02.csv, one row per delegate), where it has one.
The kind of body is taken from the review sheet where it gives one. Everything else is as in delegates.csv.
None of these labels is approved by the lead researcher: output goes to data/output/groups/eu/reviewed/, beside the
figures built from delegates.csv alone (data/output/groups/eu/).

Run from the workspace root: uv run python -I -m ti.studies.unfccc_delegates.report.eu_group_reviewed
"""

import sys

import pandas as pd

from ti import layout
from ti.studies.unfccc_delegates.report import eu_fossil_over_time as F
from ti.studies.unfccc_delegates.report import group_report as G
from ti.studies.unfccc_delegates.report import report_final as R

TIER = {F.T1: "fossil link, tier 1", F.T2: "fossil link, tier 2", F.T3: "fossil link, draft tier 3"}
FIN = "proposed neither, pending the tier 3 rule: finance"
NONE_FOUND = "proposed neither: look-up found no fossil activity"
SERVICES = "proposed neither: other sector (services)"
# The review sheet spells the kinds for readers; delegates.csv uses these.
KIND = {
    "public sector": "public_sector",
    "business": "business_and_commercial",
    "civil society and other non-state": "civil_society_and_other_non_state",
}
SHEET = layout.DATA / "review-eu" / "eu-cop31-delegate-labels-2027-01-02.csv"
TITLE = "EU and its member states, reviewed labels"
SOURCE = (
    "data/processed/delegates.csv with the EU review labels of 31 December 2026 and 2 January 2027"
)


def left_label(reason: str) -> str:
    """The delegates.csv label for an organisation the workbook leaves out."""
    if reason.startswith("financial body"):
        return FIN
    if reason.startswith("contractor"):
        return SERVICES
    return NONE_FOUND


def overlay(
    raw: pd.DataFrame, labels: pd.DataFrame, tiers: dict, left: dict
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """`raw`: delegates.csv. `labels`: review sheet rows (delegation, organisation_as_listed, fossil_label, kind, and
    `name` when the sheet has one row per delegate; labels are then matched on the delegate, not the organisation).
    `tiers`, `left`: (delegation, organisation as listed) -> tier label / left-out label. Returns the changed
    table and one row per changed (delegation, organisation, label before, label now) with its delegates."""
    d = raw.copy()
    key = list(zip(d.state, d.organization.fillna("").str.strip(), strict=True))
    per_person = "name" in labels.columns
    who = d.name.fillna("").str.strip() if per_person else [""] * len(d)
    lab = {
        (r.delegation, r.organisation_as_listed.strip(), r.name.strip() if per_person else ""): r
        for r in labels.itertuples()
    }
    before, kind_before = d.energy_category.copy(), d.kind.copy()
    kinds = set(raw.kind.dropna())
    new_e, new_k = [], []
    for k, w, e, kd in zip(key, who, d.energy_category, d.kind, strict=True):
        r = lab.get((*k, w))
        if k in tiers:
            e = tiers[k]
        elif k in left:
            e = left[k]
        elif r is not None and r.fossil_label:
            e = r.fossil_label
        if r is not None and KIND.get(r.kind, r.kind) in kinds:
            kd = KIND.get(r.kind, r.kind)
        new_e.append(e)
        new_k.append(kd)
    d["energy_category"], d["kind"] = new_e, new_k
    ch = d[before.fillna("") != d.energy_category.fillna("")].assign(label_before=before)
    changes = (
        ch.groupby(["label_before", "energy_category"], dropna=False)
        .size()
        .rename("delegates")
        .reset_index()
        .rename(columns={"energy_category": "label_now"})
    )
    changes.attrs["kind_changed"] = int((kind_before.fillna("") != d.kind.fillna("")).sum())
    return d, changes


def main(argv: list[str]) -> None:
    raw = pd.read_csv(R.SOURCE, low_memory=False)
    eu = set(G.members(R.load(raw), "EU", None)[1])
    a, _ = F.classify(F.load_rows(), *F.bank_names(), F.lookup_index(), F.decisions())
    a31 = a[a.cop == "COP31"]
    tiers = {(r.delegation, r.org): TIER[r.status] for r in a31.itertuples() if r.status in TIER}
    left = {k: left_label(x["reason"]) for x in a.attrs["left_out"] for k in x["rows31"]}
    labels = pd.read_csv(SHEET, dtype=str).fillna("")
    labels = labels[labels.delegation.isin(eu)]
    d, changes = overlay(raw, labels, tiers, left)
    assert (
        d[~d.state.isin(eu)].energy_category.fillna("")
        == raw[~raw.state.isin(eu)].energy_category.fillna("")
    ).all()
    out = G.run(
        "EU",
        name="reviewed",
        out_root=layout.GROUP_REPORTS / "eu",
        d=R.load(d),
        title=TITLE,
        source=SOURCE,
    )
    changes.to_csv(out / "tables" / "label_changes.csv", index=False)
    print(f"wrote {out.relative_to(layout.STUDY)}")
    print(changes.to_string(index=False))
    print("kind of body changed for", changes.attrs["kind_changed"], "delegates")
    print((out / "numbers.md").read_text())


if __name__ == "__main__":
    main(sys.argv[1:])
