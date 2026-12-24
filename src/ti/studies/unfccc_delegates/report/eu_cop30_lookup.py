"""Look-up of the EU COP30 unknowns. PROVISIONAL.

Decision of 2026-12-22 (docs/unfccc-delegates/decisions.md, "Look-up of the EU COP30 unknowns"), fixed before any
look-up was sent. The queue is ti.studies.unfccc_delegates.report.eu_over_time's search list (held keys already left out). One org-lookup
helper per organisation, run by Claude Code; this module only orders the work and saves the replies, with the
quote checked against its page by code (one_pass.save). Records sit apart from the COP31 ones.

    uv run python -I -m ti.studies.unfccc_delegates.report.eu_cop30_lookup next <n>             next n cases, most delegates first
    uv run python -I -m ti.studies.unfccc_delegates.report.eu_cop30_lookup save <replies.jsonl>  one helper reply (JSON) per line
    uv run python -I -m ti.studies.unfccc_delegates.report.eu_cop30_lookup status                counts only

ti.studies.unfccc_delegates.report.eu_over_time uses only records whose quote is on the page.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from ti.studies.unfccc_delegates.lookups import one_pass as OP
from ti.studies.unfccc_delegates.report import earlier_years as EY
from ti.tools.web import llm

QUEUE = EY.OUT / "eu_cop30_search_queue.json"
RECORDS = EY.OUT / "eu-cop30-records"
CLIENT = "Claude Code, org-lookup helper"


def queue(path: Path = QUEUE, held: set[str] | None = None) -> list[dict]:
    held = OP.held_keys() if held is None else held
    q = [r for r in json.loads(path.read_text()) if r["key"] not in held]
    return sorted(q, key=lambda r: (-int(r["delegates"]), r["key"]))


def pending(q: list[dict], records: Path = RECORDS) -> list[dict]:
    return [r for r in q if not (records / f"{r['key']}.json").exists()]


def save(
    replies: list[dict], q: list[dict], client, records: Path = RECORDS, codebook: str | None = None
) -> list[dict]:
    """Save each reply whose case is in the queue; a case not in the queue (or held) is never saved."""
    by = {r["key"]: r for r in q}
    codebook = codebook or OP.codebook_version()
    # the replies come from org-lookup helpers, so the model recorded is the one that agent file pins
    model = llm.agent_model("org-lookup")
    out = []
    for rep in replies:
        row = by.get(str(rep.get("case", "")).strip())
        if row:
            out.append(
                OP.save(row, rep, model, codebook, client, records=records, client_name=CLIENT)
            )
    return out


def status(q: list[dict], records: Path = RECORDS) -> dict:
    done = OP.load(records)
    recs = [done[r["key"]] for r in q if r["key"] in done]

    def count(f):
        return {
            v: sum(1 for x in recs if x.get(f) == v) for v in sorted({x.get(f, "") for x in recs})
        }

    return {
        "queue": len(q),
        "saved": len(recs),
        "to_do": len(q) - len(recs),
        "delegates_saved": sum(int(r["delegates"]) for r in q if r["key"] in done),
        "check": count("check"),
        "identified": count("identified"),
        "kind": count("kind"),
        "fossil": count("fossil"),
        "renewable": count("renewable"),
    }


def main(argv: list[str]) -> None:
    q = queue()
    if argv[:1] == ["next"]:
        n = int(argv[1]) if len(argv) > 1 else 20
        print(
            json.dumps(
                [{k: r[k] for k in ("key", "organisation", "delegation")} for r in pending(q)[:n]],
                ensure_ascii=False,
            )
        )
    elif argv[:1] == ["save"]:
        from ti.tools.web import pages

        replies = [json.loads(x) for x in Path(argv[1]).read_text().splitlines() if x.strip()]
        with pages.client() as http:
            out = save(replies, q, http)
        print(
            f"{len(out)} saved of {len(replies)} replies;",
            {c: sum(1 for r in out if r["check"] == c) for c in {r["check"] for r in out}},
        )
    elif argv[:1] == ["status"]:
        print(json.dumps(status(q), indent=1))
    else:
        print(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
