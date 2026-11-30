"""Where each EU organisation (Party and Party overflow badges) stands. PROVISIONAL.

One row per organisation in data/processed/organisations_eu.parquet, with its kind, where the
kind came from (classified record, or a name rule), and the next step:
  done                          kind and fossil outcome both settled by a classified record
  excluded from search: ...     non-business kind (no energy or commercial word in the name),
                                or every delegate holds a service role; fossil = "not searched"
  organisation search: kind     no kind yet
  organisation search: fossil   business, or a body with an energy remit, fossil not settled
Labels come from analysis.parties_workbook.label, so the Parties workbook and this table agree.

Run from unfccc/: PYTHONPATH=src uv run python -I -m analysis.eu_status
Writes data/processed/eu_org_status_PROVISIONAL.csv (organisation names, no people) and
outputs/eu_org_kind_PROVISIONAL.png + outputs/eu_org_kind_counts_PROVISIONAL.csv.
"""
from pathlib import Path

import pandas as pd

from analysis import name_rules as N
from analysis import parties_workbook as P

ROOT = Path(__file__).resolve().parents[2]
EU_ORGS = ROOT / "data" / "processed" / "organisations_eu.parquet"
EU_DELEGATES = ROOT / "data" / "processed" / "delegates_eu.parquet"
OUT = ROOT / "data" / "processed" / "eu_org_status_PROVISIONAL.csv"
KINDS = ("public_sector", "civil_society_and_other_non_state", "business_and_commercial",
         "media", "other", "unknown", "")


def status() -> pd.DataFrame:
    orgs = pd.read_parquet(EU_ORGS)
    dele = pd.read_parquet(EU_DELEGATES)
    _, by_org = P.classified()
    titles = dele.groupby("org_id")["Functional title"].apply(list).to_dict()
    rows = []
    for o in orgs.to_dict("records"):
        rec = by_org.get(o["org_id"])
        ts = titles.get(o["org_id"], [""])
        row = {"Home organization": o["canonical_name"], "Nominated by": o["country_context"],
               # the org is left out by role only if every delegate holds a service role
               "Functional title": ts[0] if all(N.role_excluded(t) for t in ts) else ""}
        hit = None
        if rec:
            hit = {k: rec[k] for k in ("org_kind", "org_kind_confidence", "org_business_sector",
                                       "org_sector_confidence", "org_fossil_link", "org_id")}
        lab = P.label(row, hit, rec)
        if not lab["org_kind"]:  # try the other spellings of the same organisation
            for sp in o["clean_spellings"]:
                alt = P.label(row | {"Home organization": sp}, None, None)
                if alt["org_kind"]:
                    lab = alt
                    break
        nxt = lab["next_step"] or "done"
        rows.append({"org_id": o["org_id"], "canonical_name": o["canonical_name"],
                     "country": o["country_context"], "n_delegates": o["n_delegates"],
                     **{k: lab[k] for k in P.ADDED if k != "next_step"}, "next_step": nxt,
                     "source_urls": lab["_urls"]})
    return pd.DataFrame(rows)


def chart(s: pd.DataFrame, path: Path) -> pd.DataFrame:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    s = s.assign(kind=s["org_kind"].replace({"": "no kind yet", "unknown": "no kind yet"}),
                 basis=s["label_source"].str.startswith("classified").map(
                     {True: "web evidence", False: "name only"}))
    t = (s.groupby(["kind", "basis"]).size().unstack(fill_value=0)
         .reindex(columns=["web evidence", "name only"], fill_value=0))
    t["total"] = t.sum(axis=1)
    t = t.sort_values("total")
    nice = {"public_sector": "Public sector", "civil_society_and_other_non_state":
            "Civil society, academia", "business_and_commercial": "Business",
            "media": "Media", "other": "Other", "no kind yet": "No kind yet"}
    fig, ax = plt.subplots(figsize=(7.5, 3.6), dpi=200)
    y = range(len(t))
    ax.barh(y, t["web evidence"], color="#257de0", height=0.6, label="searched on the web",
            edgecolor="white", linewidth=1)
    ax.barh(y, t["name only"], left=t["web evidence"], color="#f47230", height=0.6,
            label="not searched (kind inferred from the name, or none)", edgecolor="white", linewidth=1)
    for i, v in enumerate(t["total"]):
        ax.text(v + 8, i, f"{v:,}", va="center", fontsize=8, color="#191919")
    ax.set_yticks(list(y), [nice.get(k, k) for k in t.index], fontsize=8, color="#191919")
    ax.tick_params(axis="x", labelsize=7, colors="#666666")
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color("#cccccc")
    ax.grid(axis="x", color="#eeeeee", linewidth=0.6)
    ax.set_axisbelow(True)
    ax.set_xlim(0, t["total"].max() * 1.12)
    ax.set_xlabel("organisations", fontsize=8, color="#666666")
    ax.set_title(f"EU delegations (Party and overflow badges): kind of the "
                 f"{len(s):,} organisations. PROVISIONAL", fontsize=9, loc="left",
                 color="#191919")
    ax.legend(fontsize=7, frameon=False, loc="lower right")
    fig.tight_layout()
    fig.savefig(path, facecolor="white")
    return t.reset_index()


def delegate_rows(s: pd.DataFrame) -> list[dict]:
    """One row per (delegation, kind) with Party and overflow delegate counts, in the form
    wave_progress.draw_kind takes. Media goes with other, as in all_kind_PROVISIONAL.png; a
    blank or unknown kind, or no organisation given, is "not identified"."""
    dele = pd.read_parquet(EU_DELEGATES)
    kind = s.set_index("org_id")["org_kind"].to_dict()
    k = dele["org_id"].map(kind).fillna("").replace({"media": "other", "unknown": "", "": "not_identified"})
    d = dele.assign(kind=k, party=(dele["badge_type"] == "Party").astype(int))
    d["overflow"] = 1 - d["party"]
    g = d.groupby(["nominated_by_clean", "kind"])[["party", "overflow"]].sum().reset_index()
    return [{"delegation": r["nominated_by_clean"], "kind": r["kind"], "codebook": "",
             "party": int(r["party"]), "overflow": int(r["overflow"]),
             "delegates": int(r["party"] + r["overflow"])} for r in g.to_dict("records")]


def main() -> None:
    from analysis import wave_progress as WP

    s = status()
    s.to_csv(OUT, index=False)
    out = ROOT / "outputs"
    out.mkdir(exist_ok=True)
    t = chart(s, out / "eu_org_kind_PROVISIONAL.png")
    t.to_csv(out / "eu_org_kind_counts_PROVISIONAL.csv", index=False)
    rows = delegate_rows(s)
    n = sum(r["delegates"] for r in rows)
    WP.draw_kind(rows, f"EU Party delegations: who the delegates represent, by badge "
                       f"({n:,} delegates). PROVISIONAL",
                 "Kind from a classified record (web evidence + classifier) where one exists,\n"
                 "otherwise from the name rules (inferred from the name only, not checked).\n"
                 "Not identified = no kind yet, or no organisation given. Hatched = Party "
                 "overflow badge. Not checked by the expert.",
                 out / "eu_delegates_kind_PROVISIONAL.png")
    pd.DataFrame(rows).drop(columns="codebook").to_csv(
        out / "eu_delegates_kind_counts_PROVISIONAL.csv", index=False)
    print(t.to_string(index=False))
    print(s["next_step"].value_counts().to_string())
    q = s[s["next_step"].str.startswith("organisation search")]
    print("to search:", len(q), "orgs,", int(q["n_delegates"].sum()), "delegates")


if __name__ == "__main__":
    main()
