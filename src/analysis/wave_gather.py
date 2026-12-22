"""Run the code-gather step (lookup.gather) for every case of a wave that has not been gathered.

    PYTHONPATH=src uv run python -I -m analysis.wave_gather <wave> [--identity-only] [case ...]

--identity-only runs the identity search alone (1 credit a case). A case gathered that way is
gathered again in full when the command is run without the flag (its identity search comes
from the cache); a case already gathered in full is skipped.

Reads `<wave>/inputs.json`, skips cases already gathered (their searches are cached, so a rerun
would cost nothing anyway), and stops at once when the search credits run out: the cases left
go to the evidence-finder agent instead (decision of 2026-11-29). Copy sites are listed but not
opened, as in evidence_gate. Prints the credits spent and what is left on the plan.
"""

from __future__ import annotations

import json
import sys


from analysis.evidence_gate import is_copy_site
from analysis.wave_inputs import BASE
from lookup import gather, registries
from web import search


def _done(path, identity_only: bool) -> bool:
    """A gathered file that already covers what is asked for (a full one covers both)."""
    if not path.exists():
        return False
    return identity_only or json.loads(path.read_text()).get("scope") != "identity only"


def run(wave: int, cases: list[str] | None = None, identity_only: bool = False) -> dict:
    folder = BASE / f"wave{wave}"
    rows = json.loads((folder / "inputs.json").read_text())
    if cases:
        rows = [r for r in rows if r["case"] in cases]
    key = search.api_key()
    done, spent, left_over, stopped = [], 0, [], None
    with registries.client() as http:  # sends the shared User-Agent (Wikidata requires one)
        for i, row in enumerate(rows):
            if _done(folder / "gathered" / f"{row['case']}.json", identity_only):
                continue
            try:
                s = gather.gather(row, http, key, folder, skip=is_copy_site,
                                  identity_only=identity_only)
            except search.BudgetExhausted as e:
                stopped, left_over = str(e), [r["case"] for r in rows[i:]]
                break
            done.append(row["case"])
            spent += s["credits"]
        plan = search.usage(http, key)
    return {"wave": wave, "gathered": len(done), "credits_spent": spent, "plan": plan,
            "stopped": stopped, "not_gathered": left_over}


if __name__ == "__main__":
    args = sys.argv[2:]
    only = "--identity-only" in args
    cases = [a for a in args if a != "--identity-only"]
    print(json.dumps(run(int(sys.argv[1]), cases or None, identity_only=only), indent=1))
