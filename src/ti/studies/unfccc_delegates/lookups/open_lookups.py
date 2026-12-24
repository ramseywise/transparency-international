"""Open business organisations on the final list: the look-up queue and the reading of look-up results.

Rules: docs/decisions.md, 2026-12-08, "Open group". Ramsey's instruction, not the lead researcher's approval.

build   queue of business organisations whose fossil question is open ("open: ..." in
        energy_category_proposed) and that no look-up has covered: no saved record under the organisation's key
        or entity, no new_lookup result, not a held key, more than one word, not the same text as a delegate's
        name, at least MIN_DELEGATES delegates ("build 1" takes single-delegate organisations too:
        decisions.md, 2026-12-08, "Open group: single-delegate organisations"). Organisation names only, never
        a person. Adds to QUEUE: organisations queued earlier stay in it, so apply still fills their columns.
save    stores look-up replies for queued keys (one JSON object per line, "case" = key); the quote is checked on
        its page exactly as in ti.studies.unfccc_delegates.lookups.one_pass.
apply   fills new_lookup_* for the queued keys from their records and re-reads the open rows (reread). Run after
        final_enrich.py, which rewrites the table, and before delegates_share.py.

reread keeps every strict label. An open row becomes "proposed neither: look-up found no fossil activity" when a
look-up whose quote is on its page found none (the rule of fossil_unknown_rules, removed 2026-12-23: "none found" is
evidence of neither), unless the stored sector is fossil or electricity. A look-up that points to a tier stays
open, as a label to confirm: no organisation is named fossil-linked here. The exception is APPROVED: ten keys
whose tier Ramsey approved (docs/delegates/decisions.md: seven on 2026-12-08, "Seven tier candidates approved";
three on 2026-12-09, "Three look-ups of one oil company approved"); they take the tier of their look-up when its
quote is on the page. Keys only, no names.

Run from the study folder:
    uv run python -I -m ti.studies.unfccc_delegates.lookups.open_lookups build [min delegates]|apply
    uv run python -I -m ti.studies.unfccc_delegates.lookups.open_lookups save <replies.jsonl> <model>
Prints counts only. Provisional: not independently checked.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

from ti.studies.unfccc_delegates import tables
from ti.studies.unfccc_delegates.lookups import one_pass as OP
from ti.studies.unfccc_delegates.rules import name_rules as N

DELEGATES = tables.WORKING
QUEUE = OP.DIR / "open_batch.json"
BIZ = "business_and_commercial"
MIN_DELEGATES = 2
NEITHER = "proposed neither: look-up found no fossil activity"
TIER_OPEN = "open: look-up points to a fossil link, to confirm"
ONE_PASS_NONE = "one pass: none found"
ENERGY_SECTORS = ("fossil", "electricity")
APPROVED = {
    "2bb8b4a452b9": "tier_1",
    "2df305775e6b": "tier_1",
    "27113abd4694": "tier_1",
    "b6cf6cfb092f": "tier_2",
    "fa1fd344c725": "tier_3",
    "c338a88870cc": "tier_3",
    "674bfd28d977": "tier_3",
    "914a5d8460cb": "tier_1",
    "a9381bc7f790": "tier_1",
    "0178ba662e9a": "tier_1",
}
TIER_LABEL = {
    "tier_1": "fossil link, tier 1",
    "tier_2": "fossil link, tier 2",
    "tier_3": "fossil link, draft tier 3",
}


def approved(proposed: str, key: str, lookup_fossil: str, lookup_check: str) -> str:
    """An approved key takes its tier, only from the candidate label and only while the look-up still says so."""
    if proposed == TIER_OPEN and APPROVED.get(key) == lookup_fossil and lookup_check == OP.ON_PAGE:
        return TIER_LABEL[lookup_fossil]
    return proposed


def reread(
    proposed: str, sector: str, strict_result: str, lookup_fossil: str, lookup_check: str
) -> str:
    """The proposed reading of one business row after look-up results are taken in."""
    if not proposed.startswith("open"):
        return proposed
    checked = lookup_check == OP.ON_PAGE
    if checked and lookup_fossil.startswith("tier_"):
        return TIER_OPEN
    none = strict_result == ONE_PASS_NONE or (checked and lookup_fossil == "none_found")
    if none and sector not in ENERGY_SECTORS:
        return NEITHER
    return proposed


def load() -> pd.DataFrame:
    from ti.studies.unfccc_delegates.prepare.clean import clean_series_steps

    d = pd.read_csv(DELEGATES, dtype=str, encoding="utf-8-sig").fillna("")
    return d.assign(
        key=[
            OP.key(a, o)
            for a, o in zip(
                clean_series_steps(d["Nominated by"])["final"], d["Home organization"], strict=False
            )
        ]
    )


def queue(
    d: pd.DataFrame, saved: set[str], held: set[str], min_delegates: int = MIN_DELEGATES
) -> list[dict]:
    op = d[
        (d.kind == BIZ)
        & d.energy_category_proposed.str.startswith("open")
        & (d["Home organization"] != "")
    ]
    covered = set(op.org_id[op.key.isin(saved) & (op.org_id != "")])
    names = {N.norm(x) for x in d["Name"]}
    op = op[~op.key.isin(saved | held) & ~op.org_id.isin(covered) & (op.new_lookup_fossil == "")]
    g = op.groupby("key", sort=False).agg(
        delegation=("Nominated by", "first"),
        organisation=("Home organization", "first"),
        delegates=("key", "size"),
    )
    g = g[
        (g.organisation.str.split().str.len() > 1)
        & ~g.organisation.map(N.norm).isin(names)
        & (g.delegates >= min_delegates)
    ]
    g = g.sort_values(["delegates", "delegation", "organisation"], ascending=[False, True, True])
    return g.reset_index().to_dict("records")


def merge(old: list[dict], new: list[dict]) -> list[dict]:
    """Earlier queue first, then organisations not yet in it: a rebuild never drops a key already looked up."""
    seen = {r["key"] for r in old}
    return old + [r for r in new if r["key"] not in seen]


def apply(d: pd.DataFrame, records: dict, queued: set[str]) -> pd.DataFrame:
    d = d.copy()
    for k in queued & set(records):
        r, m = records[k], d.key == k
        d.loc[m, "new_lookup_fossil"] = r.get("fossil", "")
        d.loc[m, "new_lookup_renewable"] = r.get("renewable", "")
        d.loc[m, "new_lookup_check"] = r.get("check", "") or "no quote given"
    b = d.kind == BIZ
    d.loc[b, "energy_category_proposed"] = [
        reread(*t)
        for t in zip(
            d.energy_category_proposed[b],
            d.business_sector[b],
            d.fossil_result[b],
            d.new_lookup_fossil[b],
            d.new_lookup_check[b],
            strict=False,
        )
    ]
    d.loc[b, "energy_category_proposed"] = [
        approved(*t)
        for t in zip(
            d.energy_category_proposed[b],
            d.key[b],
            d.new_lookup_fossil[b],
            d.new_lookup_check[b],
            strict=False,
        )
    ]
    return d


def main(argv: list[str]) -> None:
    d = load()
    if argv[:1] == ["build"]:
        least = int(argv[1]) if len(argv) > 1 else MIN_DELEGATES
        q = queue(d, {p.stem for p in OP.RECORDS.glob("*.json")}, OP.held_keys(), least)
        old = json.loads(QUEUE.read_text()) if QUEUE.exists() else []
        QUEUE.write_text(json.dumps(merge(old, q), indent=1, ensure_ascii=False))
        print(
            len(q),
            "organisations to look up,",
            sum(r["delegates"] for r in q),
            "delegates;",
            len(merge(old, q)),
            "in the queue file",
        )
    elif argv[:1] == ["save"] and len(argv) > 2:
        from ti.studies.unfccc_delegates.lookups.final_new_orgs import save_replies
        from ti.tools.web import pages

        rows = {r["key"]: r for r in json.loads(QUEUE.read_text())}
        with pages.client() as http:
            out = save_replies(
                Path(argv[1]).read_text().splitlines(), argv[2], http, rows, OP.held_keys()
            )
        print(
            len(out),
            "saved;",
            pd.Series([r["check"] or "no quote given" for r in out]).value_counts().to_dict(),
        )
    elif argv[:1] == ["apply"]:
        queued = {r["key"] for r in json.loads(QUEUE.read_text())} if QUEUE.exists() else set()
        before = d.energy_category_proposed.copy()
        d = apply(d, OP.reviewed(OP.RECORDS), queued)
        moved = d[before != d.energy_category_proposed]
        print(moved.energy_category_proposed.value_counts().to_dict())
        d.drop(columns="key").to_csv(DELEGATES, index=False, encoding="utf-8-sig")
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
