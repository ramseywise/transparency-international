"""Organisations that are new on the FINAL COP31 list: name rules first, then the look-up queue.

A final-list row is "new" when its organisation is not on the provisional list, or is there with
conflicting labels (match_method in NEW). Nothing in data/processed/delegates_working.csv is changed here.

build   applies the study's name rules (ti.studies.unfccc_delegates.rules.name_rules) to each new organisation and writes
        outputs/final-list/new_organisations_rules.csv: kind by name rule, rule id, confidence. These are
        inferences from the name alone and sit beside the blank label; they are not look-up results.
        It then writes the look-up queue, organisation names only and never a person, in batches of
        BATCH to data/processed/one-pass/final_new_batch_<n>.json. Queued: no kind from the name,
        business by name (its fossil question is open), and public bodies whose name has an energy
        remit (a state energy company can look like a ministry). Held keys are never queued.
run     looks up one batch with the same code path as `ti.studies.unfccc_delegates.lookups.one_pass run` (one_pass.run: the
        org-lookup prompt and model, quote checked on the page, one record per key, saved records
        and single-word entries skipped) and logs the run in data/processed/lookup_runs.jsonl. Needs ANTHROPIC_API_KEY.
save    stores replies that org-lookup helpers gave in a chat session (one JSON object per line, each
        with the queue key as "case"). The delegation and organisation are taken from the queue, never
        from the reply, and the quote is checked on the page exactly as in `run`.

Run from the study folder:
    uv run python -I -m ti.studies.unfccc_delegates.lookups.final_new_orgs build
    uv run python -I -m ti.studies.unfccc_delegates.lookups.final_new_orgs run 1 [--limit N] [--dry-run] [--approved-cases N]
    uv run python -I -m ti.studies.unfccc_delegates.lookups.final_new_orgs save <replies.jsonl> <model>
Prints counts only, never names. Provisional: not independently checked.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pandas as pd

from ti.studies.unfccc_delegates import tables
from ti.studies.unfccc_delegates.lookups import one_pass as OP
from ti.studies.unfccc_delegates.rules import name_rules as N

DELEGATES = tables.WORKING
TABLE = Path("outputs/final-list/new_organisations_rules.csv")
BATCH = 200
BIZ = "business_and_commercial"
NEW = (
    "not on the provisional list",
    "same delegation and organisation, but its provisional rows carry different labels",
)


def new_rows(d: pd.DataFrame, delegation: pd.Series) -> pd.DataFrame:
    """Final-list rows with a usable organisation that is new, with the cleaned delegation beside them."""
    d = d.assign(delegation=delegation)
    return d[d.match_method.isin(NEW) & (d.no_org_reason.fillna("") == "")]


def rule_table(rows: pd.DataFrame) -> pd.DataFrame:
    """One line per look-up key: the name-rule kind beside the organisation, and why it is or is not queued."""
    rows = rows.assign(
        key=[
            OP.key(a, o) for a, o in zip(rows.delegation, rows["Home organization"], strict=False)
        ],
        once=rows.counted_once.astype(str).str.lower().eq("true"),
    )
    g = rows.groupby("key", sort=False)
    t = pd.DataFrame(
        {
            "delegation": g.delegation.first(),
            "organisation": g["Home organization"].agg(lambda s: s.value_counts().index[0]),
            "delegates_counted_once": g.once.sum().astype(int),
        }
    ).reset_index()
    kinds = [N.kind(o, d) for o, d in zip(t.organisation, t.delegation, strict=False)]
    t["kind_by_name_rule"] = [k for k, _ in kinds]
    t["name_rule"] = [r for _, r in kinds]
    t["name_rule_confidence"] = [
        N.confidence(r, o) if k not in ("", "unknown") else ""
        for (k, r), o in zip(kinds, t.organisation, strict=False)
    ]
    t["energy_remit_in_name"] = ["yes" if N.energy_remit(o) else "" for o in t.organisation]
    t["not_a_body"] = [
        (
            "placeholder"
            if N.is_placeholder(o)
            else "place"
            if N.is_place(o, d)
            else "role description"
            if N.is_role_description(o)
            else ""
        )
        for o, d in zip(t.organisation, t.delegation, strict=False)
    ]
    t["search"] = [why_search(r) for r in t.itertuples()]
    return t.sort_values(["search", "delegates_counted_once"], ascending=[True, False]).reset_index(
        drop=True
    )


def why_search(r) -> str:
    if r.not_a_body:
        return ""
    if r.kind_by_name_rule in ("", "unknown"):
        return "1 no kind from the name"
    if r.kind_by_name_rule == BIZ:
        return "2 business by name, fossil question open"
    if r.energy_remit_in_name:
        return "3 public or other body with an energy remit in its name"
    return ""


def queue(t: pd.DataFrame, held: set[str]) -> list[dict]:
    """The look-up rows: key, delegation and organisation only. No person, no held key."""
    q = t[(t.search != "") & ~t.key.isin(held)]
    return q[["key", "delegation", "organisation"]].to_dict("records")


def batches(rows: list[dict], size: int = BATCH) -> list[list[dict]]:
    return [rows[i : i + size] for i in range(0, len(rows), size)]


def load() -> pd.DataFrame:
    from ti.studies.unfccc_delegates.prepare.clean import clean_series_steps

    d = pd.read_csv(DELEGATES, dtype=str, encoding="utf-8-sig").fillna("")
    return new_rows(d, clean_series_steps(d["Nominated by"])["final"])


def build() -> None:
    rows = load()
    t = rule_table(rows)
    TABLE.parent.mkdir(parents=True, exist_ok=True)
    t.to_csv(TABLE, index=False, encoding="utf-8-sig")
    q = queue(t, OP.held_keys())
    for old in OP.DIR.glob("final_new_batch_*.json"):
        old.unlink()
    for i, b in enumerate(batches(q), 1):
        (OP.DIR / f"final_new_batch_{i}.json").write_text(
            json.dumps(b, indent=1, ensure_ascii=False)
        )
    print(
        len(rows),
        "rows,",
        len(t),
        "organisations,",
        int(t.delegates_counted_once.sum()),
        "delegates counted once",
    )
    by = t.groupby("kind_by_name_rule").agg(
        organisations=("key", "size"), delegates=("delegates_counted_once", "sum")
    )
    print(by.to_string())
    print(t[t.search != ""].groupby("search").size().to_string())
    print(len(q), "queued in", len(batches(q)), "batches of up to", BATCH, "->", OP.DIR)


def split_batch(rows: list[dict], held: set[str], records: Path) -> dict:
    """Which queue rows to send. A single word (an abbreviation, a city, a first name) is not enough to
    identify a body and is never sent (Ramsey's instruction, 2026-12-08)."""
    p = {"todo": [], "held": [], "saved": [], "missing": [], "one_word": []}
    for r in rows:
        where = (
            "held"
            if r["key"] in held
            else "saved"
            if (records / f"{r['key']}.json").exists()
            else "one_word"
            if len(r["organisation"].split()) < 2
            else "todo"
        )
        p[where].append(r)
    return p


def run_batch(argv: list[str]) -> None:
    path = OP.DIR / f"final_new_batch_{argv[0]}.json"
    rows = json.loads(path.read_text())
    p = split_batch(rows, OP.held_keys(), OP.RECORDS)
    if "--limit" in argv:
        p["todo"] = p["todo"][: int(argv[argv.index("--limit") + 1])]
    per = OP.past_cost_per_case()
    print(
        f"{len(p['todo'])} to look up; {len(p['held'])} held, {len(p['saved'])} already saved, {len(p['one_word'])} single words skipped;",
        f"about ${per * len(p['todo']):.2f}"
        if per
        else "no cost estimate yet (no earlier run logged)",
    )
    if "--dry-run" in argv or not p["todo"]:
        return
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise SystemExit("ANTHROPIC_API_KEY is not set: nothing was sent.")
    from ti.tools.web import llm, pages, runs

    approved = runs.approved_cases(argv)
    runs.check_cases(len(p["todo"]), approved)
    model, version, usage = llm.agent_model("org-lookup"), OP.codebook_version(), llm.Usage()
    llm.price(model)
    with pages.client() as http:
        _, entry = OP.run_logged(
            "final_new_orgs run " + " ".join(argv),
            p,
            p["todo"],
            llm.make_client(),
            http,
            usage,
            model,
            version,
            pages.today(),
            approved=approved,
            records=OP.RECORDS,
            log=OP.RUNS,
        )
    print(
        f"saved {entry['saved']}, errors {entry['errors']}, quote on page {entry['quote_on_page']},",
        f"about ${entry['estimated_dollars']}",
    )


def queued() -> dict:
    return {
        r["key"]: r
        for f in sorted(OP.DIR.glob("final_new_batch_*.json"))
        for r in json.loads(f.read_text())
    }


def save_replies(
    lines: list[str],
    model: str,
    http,
    rows: dict,
    held: set,
    records: Path = OP.RECORDS,
    cache: Path | None = OP.PAGES,
) -> list[dict]:
    """Save helper replies for queued keys only; a reply for an unknown or held key is refused."""
    from ti.tools.web.llm import parse

    out = []
    for line in filter(str.strip, lines):
        reply = parse(line)
        k = str(reply.get("case") or "")
        if k not in rows or k in held:
            raise SystemExit(
                f"reply for a key that is not queued or is held: {k!r}; nothing more was saved"
            )
        out.append(OP.save(rows[k], reply, model, OP.codebook_version(), http, records, cache))
    return out


def save_command(argv: list[str]) -> None:
    from ti.tools.web import pages

    with pages.client() as http:
        saved = save_replies(
            Path(argv[0]).read_text().splitlines(), argv[1], http, queued(), OP.held_keys()
        )
    print(
        len(saved),
        "saved;",
        pd.Series([r["check"] or "no quote given" for r in saved]).value_counts().to_dict(),
    )


if __name__ == "__main__":
    if sys.argv[1:2] == ["build"]:
        build()
    elif sys.argv[1:2] == ["save"] and len(sys.argv) > 3:
        save_command(sys.argv[2:])
    elif sys.argv[1:2] == ["run"] and len(sys.argv) > 2:
        run_batch(sys.argv[2:])
    else:
        raise SystemExit(__doc__)
