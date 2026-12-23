"""Two work lists for searching by hand or with another tool (Ramsey, 2026-12-03). PROVISIONAL.

  search_1_person.csv              delegates with no usable organisation: the employer is unknown
  search_2_organisation_kind.csv   one row per organisation: searched before, kind still unknown
  search_3_newly_classified.csv    one row per organisation: kind now given by ti.studies.unfccc_delegates.rules.unknown_kinds,
                                   with its fossil and renewable status from the evidence held
  search_2_and_3_delegates.csv     every delegate behind lists 2 and 3, joined on organisation_id
and data/processed/unknown-kinds/fossil_queue.json: the newly classified businesses that need a
fossil and renewable look-up, largest first, in the one-pass queue format (names only, no people).

Never-searched organisations are left out of list 2 (the one-pass run covers them). The person and delegate files hold
delegates' names: git-ignored, never for a report. Every original field is kept as registered;
badge + sheet_row is the key for bringing results back. Reads the final table, changes nothing in it.
"""

from __future__ import annotations

import json
import re

import pandas as pd

from ti import layout
from ti.studies.unfccc_delegates.lookups import one_pass as OP
from ti.studies.unfccc_delegates.lookups import person_results as PS
from ti.studies.unfccc_delegates.rules import name_rules as N
from ti.studies.unfccc_delegates.rules import not_a_body as NB
from ti.studies.unfccc_delegates.rules import outside_kinds as OK
from ti.studies.unfccc_delegates.rules import unknown_kinds as UK
from ti.studies.unfccc_delegates.rules.not_a_body import no_body

ROOT = layout.STUDY
SRC = ROOT / "outputs" / "final" / "delegates_with_names_PROVISIONAL.csv"
OUT = ROOT / "outputs" / "search-lists"
QUEUE = ROOT / "data" / "processed" / "unknown-kinds" / "fossil_queue.json"
# never send these look-ups: one list for every route (data/processed/one-pass/held_keys.json)
HELD = OP.held_keys()
BANK = re.compile(r"(?i)\b(bank|banque|banco)\b")  # tier from the bank table (2026-11-30)
KEY = ["badge", "sheet_row"]
ORIGINAL = [
    "Nominated by",
    "Name",
    "Functional title",
    "Department",
    "Home organization",
    "Relation",
]
G_NEW, G_MOVED, G_DONE = (
    "1 not yet person-searched",
    "2 moved here: entry is not an organisation",
    "3 person search already done, no employer found",
)
G_ROLE = "4 employer unknown, kind inferred from the role"


def earlier(review: str) -> dict:
    """What the earlier organisation search left behind, in plain columns."""
    d = json.loads(review) if review else {}
    s, k = d.get("search") or {}, d.get("kind") or {}
    ev = [e for e in d.get("evidence") or [] if isinstance(e, dict)]
    return {
        "why_unknown": k.get("unknown_reason") or "",
        "earlier_status": s.get("search_status") or "",
        "earlier_match": s.get("matched_entity") or "",
        "earlier_note": s.get("search_note") or "",
        "earlier_pages": " | ".join(
            dict.fromkeys(e["source_url"] for e in ev if e.get("source_url"))
        ),
    }


def _counted_here(review: str) -> str:
    """ "Department" or "Home organization" where unknown_kinds gave the counted kind, else ""."""
    k = (json.loads(review) if review else {}).get("kind") or {}
    m = str(k.get("method") or "")
    if not m.startswith("held evidence: ") or m.endswith("spelling variant in the delegation"):
        return ""
    return k.get("taken_from") or "Home organization"


def split(d: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    d = d[d["counted_once"].str.lower().isin(["true", "yes", "1"])]
    st, step = d["status"].str.extract(r"needs work: (\d)")[0].fillna(""), d["next_step"]
    unknown = d["kind_final"].isin(["", "unknown"])
    dept = step.eq(NB.DEPT_STEP)
    # kinds counted from held evidence (ti.studies.unfccc_delegates.rules.gap_fill) stay in the lists as classified
    how = d["review_json"].map(_counted_here)
    dept = dept | how.eq("Department")
    org = dept | how.ne("") | (st.eq("3") & unknown & step.isin([NB.KIND_STEP, OK.NOT_FOUND_STEP]))
    moved = org & ~dept & d["Home organization"].map(no_body)
    group = pd.Series("", index=d.index)
    group[st.eq("5")] = G_NEW
    group[st.eq("3") & step.eq(NB.PERSON_STEP)] = G_DONE
    group[moved] = G_MOVED
    group[d["status"].eq("done") & step.eq(NB.PERSON_STEP)] = G_ROLE
    p = d[group.ne("")][KEY + ["delegation"] + ORIGINAL].assign(
        group=group[group.ne("")], kind_so_far=d["kind_final"]
    )
    done = PS.searched()
    p["already_person_searched"] = [
        "yes" if (b, int(r)) in done or (b, r) in done else "no"
        for b, r in zip(p["badge"], p["sheet_row"], strict=False)
    ]
    useful = (
        p[["Functional title", "Department", "Home organization"]]
        .apply(lambda c: c.str.strip().str.len().gt(2))
        .sum(axis=1)
    )
    p = p.assign(extra_fields_filled=useful).sort_values(
        ["group", "extra_fields_filled", "delegation"], ascending=[True, False, True], kind="stable"
    )
    o = d[org & ~moved]
    name = o["Home organization"].where(~dept[o.index], o["Department"])
    e = pd.DataFrame(
        [earlier(x) for x in o["review_json"]],
        index=o.index,
        columns=["why_unknown", "earlier_status", "earlier_match", "earlier_note", "earlier_pages"],
    )
    o = pd.concat([o[KEY + ["delegation"] + ORIGINAL], e], axis=1)
    o.insert(0, "organisation_to_search", name)
    o.insert(
        1,
        "organisation_taken_from",
        dept[o.index].map({True: "Department", False: "Home organization"}),
    )
    k = o["delegation"] + "|" + name.map(N.norm)
    o.insert(2, "delegates_same_organisation", k.map(k.value_counts()))
    o = (
        o.assign(_k=k)
        .sort_values(["delegates_same_organisation", "_k"], ascending=[False, True], kind="stable")
        .drop(columns="_k")
    )
    return p[["group"] + [c for c in p if c != "group"]], o


def with_kinds(o: pd.DataFrame, d: pd.DataFrame, rd: dict | None = None) -> pd.DataFrame:
    """Delegate rows with the new kinds, the links held and an organisation_id."""
    dept = o["organisation_taken_from"].eq("Department")
    o = o.assign(review_json=d["review_json"][o.index].where(~dept, ""))
    # the stored search was about the Home organization entry, not the body in Department
    o.loc[
        dept, ["why_unknown", "earlier_status", "earlier_match", "earlier_note", "earlier_pages"]
    ] = ""
    o = pd.concat([o, UK.classify(o, d, rd)], axis=1)
    o = pd.concat([o, UK.links(o, d, rd)], axis=1).drop(columns="review_json")
    s = o["organisation_to_search"].map(UK.same)
    s = s.where(s.str.len().gt(4), s + "|" + o["delegation"]) + "|" + o["kind"]
    o.insert(0, "organisation_id", "ORG-" + (pd.factorize(s)[0] + 1).astype(str).astype(object))
    return o


def flags(g: pd.DataFrame, rd: dict) -> str:
    keys = set(g["delegation"] + "|" + g["organisation_to_search"].map(N.norm))
    note = " ".join(g["earlier_note"]).lower() + " " + " ".join(g["why_unknown"]).lower()
    out = [
        label
        for k, label in (
            ("not_a_body", "perhaps not an organisation"),
            ("open", "codebook question: what it is is partly known, the kind is not settled"),
            ("held", "name is ambiguous or names several bodies"),
            ("read_unknown", "stored quotes do not show the kind"),
        )
        if keys & set(rd.get(k, []))
    ]
    open_label = "codebook question: what it is is partly known, the kind is not settled"
    if open_label in out and "identity only: full search needed" in note:
        out[out.index(open_label)] = "identified only: needs one look-up for the kind"
    if g["organisation_taken_from"].eq("Department").any():
        out.append("never searched under this name (from Department)")
    if "lookup failed" in note or g["earlier_status"].str.contains("lookup failed").any():
        out.append("earlier look-up failed: probably never really searched")
    if "non-business body" in note:
        out.append("earlier note says non-business body (hint only)")
    return " ; ".join(out)


def organisations(o: pd.DataFrame, rd: dict | None = None) -> pd.DataFrame:
    """One row per organisation, largest first. No delegate names."""
    rd = UK.load() if rd is None else rd

    def join(c):
        return " | ".join(dict.fromkeys(x for x in c if x))

    rows = []
    for i, g in o.groupby("organisation_id", sort=False):
        first = g.iloc[0]
        names = g["organisation_to_search"].value_counts().index.tolist()
        rows.append(
            {
                "organisation_id": i,
                "organisation": names[0],
                "delegates": len(g),
                "delegations": join(g["delegation"]),
                "other_spellings": " | ".join(names[1:]),
                **{c: first[c] for c in UK.COLS},
                **{
                    c: join(g[c])
                    for c in (
                        "fossil",
                        "renewable",
                        "renewable_quote",
                        "renewable_url",
                        "link_candidate_to_check",
                        "fossil_renewable_lookup_needed",
                    )
                },
                "flags": flags(g, rd),
                "taken_from": join(g["organisation_taken_from"]),
                **{
                    c: join(g[c])
                    for c in (
                        "earlier_status",
                        "earlier_match",
                        "earlier_note",
                        "why_unknown",
                        "earlier_pages",
                    )
                },
            }
        )
    return pd.DataFrame(rows).sort_values(
        ["delegates", "organisation"], ascending=[False, True], kind="stable"
    )


def fossil_queue(
    orgs: pd.DataFrame, o: pd.DataFrame, table: pd.DataFrame, done: set
) -> tuple[list, dict]:
    """(queue, left out): one entry per business needing a look-up, largest first. The key is a
    (delegation, spelling) the organisation table holds, so one_pass can save the reply; the other
    spellings' keys are kept in also_keys, to carry the result across later."""
    have = {OP.key(a, b) for a, b in zip(table["delegation"], table["organisation"], strict=False)}
    queue, out = [], {"bank": [], "held": [], "already looked up": [], "not in the table": []}
    need = orgs[orgs["fossil_renewable_lookup_needed"].eq("yes")]
    for r in need.sort_values(["delegates", "organisation"], ascending=[False, True]).to_dict(
        "records"
    ):
        g = o[o["organisation_id"].eq(r["organisation_id"])]
        pairs = g[["delegation", "organisation_to_search"]].value_counts().index.tolist()
        keys = [OP.key(d, n) for d, n in pairs]
        pick = next((i for i, k in enumerate(keys) if k in have), None)
        why = (
            "held"
            if HELD & set(keys)
            else "bank"
            if BANK.search(r["organisation"])
            else "already looked up"
            if done & set(keys)
            else "not in the table"
            if pick is None
            else ""
        )
        if why:
            out[why].append(r["organisation"])
            continue
        queue.append(
            {
                "key": keys[pick],
                "delegation": pairs[pick][0],
                "organisation": pairs[pick][1],
                "delegates": len(g),
                "also_keys": [k for k in keys if k != keys[pick]],
            }
        )
    return queue, out


def main() -> None:
    if not SRC.exists():
        raise SystemExit(
            "search_lists cannot run: it reads outputs/final/delegates_with_names_PROVISIONAL.csv and the "
            "organisation-within-delegation table of the earlier pipeline, which are no longer written "
            "(see NO_QUEUE_TABLE in lookups/one_pass.py). Its functions are still used and tested."
        )
    d = pd.read_csv(SRC, dtype=str, keep_default_na=False)
    p, o = split(d)
    OUT.mkdir(parents=True, exist_ok=True)
    o = with_kinds(o, d)
    orgs = organisations(o)
    left = orgs[orgs["kind"].eq("")].drop(
        columns=UK.COLS
        + [
            "fossil",
            "renewable",
            "renewable_quote",
            "renewable_url",
            "fossil_renewable_lookup_needed",
        ]
    )
    new = orgs[orgs["kind"].ne("")].drop(columns=["flags", "why_unknown"])
    p.to_csv(OUT / "search_1_person.csv", index=False, encoding="utf-8-sig")
    left.to_csv(OUT / "search_2_organisation_kind.csv", index=False, encoding="utf-8-sig")
    new.to_csv(OUT / "search_3_newly_classified.csv", index=False, encoding="utf-8-sig")
    o.to_csv(OUT / "search_2_and_3_delegates.csv", index=False, encoding="utf-8-sig")
    table = pd.read_csv(
        SRC.with_name("organisations_PROVISIONAL.csv"), dtype=str, keep_default_na=False
    )
    queue, skipped = fossil_queue(new, o, table, set(OP.load()))
    QUEUE.parent.mkdir(parents=True, exist_ok=True)
    QUEUE.write_text(json.dumps(queue, indent=1, ensure_ascii=False))
    print(
        "fossil queue",
        len(queue),
        "organisations",
        sum(q["delegates"] for q in queue),
        "delegates;",
        {k: len(v) for k, v in skipped.items()},
    )
    print(p["group"].value_counts().sort_index().to_string(), "\ntotal person", len(p))
    print(o["organisation_taken_from"].value_counts().to_string(), "\ntotal organisation", len(o))
    for label, t in (("still unknown", left), ("newly classified", new)):
        print(label, len(t), "organisations", t["delegates"].sum(), "delegates")
    print(new.groupby(["kind", "kind_method"])["delegates"].agg(["count", "sum"]).to_string())


if __name__ == "__main__":
    main()
