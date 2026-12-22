"""Look-up of EU organisations at COP28 and COP29 that no earlier result covers. PROVISIONAL.

Decision of 2026-12-22 (docs/unfccc-delegates/decisions.md, "Look-up of EU organisations at COP28 and COP29"),
fixed before any look-up was sent. Same method as the COP30 look-up (analysis.eu_cop30_lookup): one org-lookup
helper per organisation, run by Claude Code; code orders the work, saves each reply and checks its quote against
the page. The queue holds EU Party and overflow organisations at COP28 or COP29 that are (1) business with no
fossil result, then (2) named but of unknown kind; it leaves out held keys and every organisation already in the
COP30 queue or records (their results reach COP28 and COP29 by name). Records sit apart from the COP30 ones;
analysis.eu_over_time reads both.

    PYTHONPATH=src uv run python -I -m analysis.eu_earlier_lookup build                   write the queue
    PYTHONPATH=src uv run python -I -m analysis.eu_earlier_lookup next <n> [business]      next n cases
    PYTHONPATH=src uv run python -I -m analysis.eu_earlier_lookup save <replies.jsonl>     one reply per line
    PYTHONPATH=src uv run python -I -m analysis.eu_earlier_lookup status                   counts only
    PYTHONPATH=src uv run python -I -m analysis.eu_earlier_lookup review                   fossil links to confirm
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

from analysis import earlier_years as EY
from analysis import eu_cop30_lookup as LK
from analysis import one_pass as OP

QUEUE = EY.OUT / "eu_cop28_29_search_queue.json"
RECORDS = EY.OUT / "eu-cop28-29-records"
REVIEW = EY.OUT.parents[2] / "output" / "groups" / "eu-cop28-29" / "fossil-links-to-confirm.csv"
COPS = ("COP28", "COP29")
BUSINESS = "business, fossil not searched"
KIND = "kind unknown"
LEADS = ("tier_1", "tier_2", "tier_3")


def candidates(tables: dict[str, pd.DataFrame], eu: list[str], skip: set[str]) -> list[dict]:
    """One entry per (delegation, organisation) across the years, business first, most delegates first.
    `tables` maps a COP to its eu_over_time.cop_table; `skip` holds keys never to queue."""
    from analysis import eu_over_time as E
    rows = []
    for cop, t in tables.items():
        x = t[t.state.isin(eu) & t.organization.notna()]
        usable = ~x.identified_by.str.startswith("no usable organisation")
        biz = x.energy_category.eq(E.NOT_SEARCHED)
        unk = usable & x.kind.isna()
        for msk, why in ((biz, BUSINESS), (unk & ~biz, KIND)):
            for (st, org), n in x[msk].groupby(["state", "organization"]).size().items():
                rows.append({"key": OP.key(st, org), "delegation": st, "organisation": org, "why": why,
                             "cop": cop, "n": int(n)})
    if not rows:
        return []
    d = pd.DataFrame(rows)
    d = d[~d.key.isin(skip)]
    g = d.groupby("key").agg(delegation=("delegation", "first"), organisation=("organisation", "first"),
                             why=("why", lambda s: BUSINESS if (s == BUSINESS).any() else KIND),
                             delegates=("n", "sum"), cops=("cop", lambda s: ",".join(sorted(set(s)))))
    g = g.reset_index().assign(b=lambda f: f.why != BUSINESS).sort_values(["b", "delegates", "key"],
                                                                          ascending=[True, False, True])
    return [{k: (int(v) if k == "delegates" else v) for k, v in r.items() if k != "b"} for r in g.to_dict("records")]


def build() -> list[dict]:
    from analysis import eu_over_time as E
    d31 = E.R.load()
    skip = OP.held_keys() | {r["key"] for r in json.loads(LK.QUEUE.read_text())} | set(OP.load(LK.RECORDS))
    q = candidates({c: E.cop_table(d31, c) for c in COPS}, E.eu_members(), skip)
    QUEUE.write_text(json.dumps(q, ensure_ascii=False, indent=0))
    return q


def queue(path: Path = QUEUE, held: set[str] | None = None) -> list[dict]:
    held = OP.held_keys() if held is None else held
    return [r for r in json.loads(path.read_text()) if r["key"] not in held]   # order kept: business first


def review(q: list[dict], records: Path = RECORDS, confirmed: dict | None = None) -> pd.DataFrame:
    """Saved records pointing to a fossil tier and not yet confirmed (rule 7): the list the researcher reviews."""
    from analysis import eu_over_time as E
    confirmed = E.load_confirmed() if confirmed is None else confirmed
    done = OP.load(records)
    rows = []
    for r in q:
        rec = done.get(r["key"])
        if not rec or rec.get("fossil") not in LEADS or r["key"] in confirmed:
            continue
        rows.append({"proposed": rec["fossil"], "organisation": r["organisation"], "delegation": r["delegation"],
                     "delegates": r["delegates"], "cops": r["cops"], "kind": rec.get("kind"),
                     "sector": rec.get("sector"), "check": rec.get("check"), "url": rec.get("url"),
                     "quote": rec.get("quote"), "note": rec.get("note"), "key": r["key"]})
    return pd.DataFrame(rows)


def main(argv: list[str]) -> None:
    if argv[:1] == ["build"]:
        q = build()
        print(len(q), "organisations;", sum(r["why"] == BUSINESS for r in q), "business;",
              sum(r["delegates"] for r in q), "delegates")
        return
    q = queue()
    if argv[:1] == ["next"]:
        n = int(argv[1]) if len(argv) > 1 else 20
        p = [r for r in LK.pending(q, RECORDS) if argv[2:3] != ["business"] or r["why"] == BUSINESS]
        print(json.dumps([{k: r[k] for k in ("key", "organisation", "delegation")} for r in p[:n]],
                         ensure_ascii=False))
    elif argv[:1] == ["save"]:
        import httpx

        from web import pages
        replies = [json.loads(x) for x in Path(argv[1]).read_text().splitlines() if x.strip()]
        with httpx.Client(headers={"User-Agent": pages.USER_AGENT}, timeout=30, follow_redirects=True) as http:
            out = LK.save(replies, q, http, records=RECORDS)
        print(f"{len(out)} saved of {len(replies)} replies;",
              {c: sum(1 for r in out if r["check"] == c) for c in {r["check"] for r in out}})
    elif argv[:1] == ["status"]:
        s = LK.status(q, RECORDS)
        s["business_to_do"] = sum(1 for r in LK.pending(q, RECORDS) if r["why"] == BUSINESS)
        print(json.dumps(s, indent=1))
    elif argv[:1] == ["review"]:
        t = review(q)
        REVIEW.parent.mkdir(parents=True, exist_ok=True)
        t.to_csv(REVIEW, index=False)
        print(len(t), "to confirm,", int(t.delegates.sum()) if len(t) else 0, "delegates ->", REVIEW)
    else:
        print(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
