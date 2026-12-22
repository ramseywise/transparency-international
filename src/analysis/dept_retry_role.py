"""Wave 17: a provisional kind and energy signal from the Department text alone (decision log
2026-12-01, Ramsey: "go ahead").

role_rules.py states its own scope: delegates whose organisation is "no organisation given" or
N-DESC-ROLE. Wave 17's delegates do not meet that - Home organization is non-blank, just an
unusable place name (Riyadh, Kinshasa, ...), which is why wave 17 exists at all. Running
role_rules on wave 17's Department text is a deliberate widening of that scope, not role_rules'
documented use. Logged here, in codebook 0.23 and in decisions.md (2026-12-01), not folded into
role_rules' own docstring, which still states its narrower, approved scope.

Title and Relation are left blank on purpose: wave 17's cases are grouped on Department text
alone (`dept_retry_wave.inputs`), so a result that also read title/relation could disagree within
one case. Department alone is also exactly what role_rules checks first (its step 1), so this
keeps one case to one result.

Every field here is PROVISIONAL and low confidence. It never changes `next_step` ("organisation
search" stands - the organisation itself is still unidentified) and never touches Home
organization, Department or any other original column (rule 5).

    PYTHONPATH=src uv run python -I -m analysis.dept_retry_role
"""

from __future__ import annotations

import json

import pandas as pd

from analysis import dept_retry_wave as W17
from analysis import role_rules as R
from analysis.wave_inputs import BASE


def delegate_roles() -> pd.DataFrame:
    """Wave 17's delegate queue with ROLE_COLS added from Department text alone."""
    d = W17.queue()
    rows = [R.infer_row("", dept, deleg) for dept, deleg in zip(d["body"], d["delegation"])]
    for c in R.ROLE_COLS:
        d[c] = [r[c] for r in rows]
    return d


def case_roles(d: pd.DataFrame) -> list[dict]:
    """One row per case, in the same order `dept_retry_wave.inputs` builds them, so case ids
    line up with wave17/inputs.json. A case's role fields are set only when every delegate in it
    agrees (they are grouped on the same Department text, so they should); otherwise left blank
    rather than picking one."""
    groups = []
    for (deleg, key), part in d.groupby(["delegation", "key"]):
        groups.append((len(part), deleg, key, part))
    groups.sort(key=lambda g: (-g[0], g[1], g[2]))
    out = []
    for i, (n, deleg, _, part) in enumerate(groups, start=1):
        kinds = part["role_kind"].unique()
        rules = part["role_rule"].unique()
        orgs = part["role_org"].unique()
        energy = part["role_energy_signal"].unique()
        kind = kinds[0] if len(kinds) == 1 else ""
        out.append({
            "case": f"W{W17.WAVE}-{i:04d}",
            "role_kind": kind,
            "role_kind_confidence": "low" if kind else "",
            "role_rule": rules[0] if len(rules) == 1 else "",
            "role_org": orgs[0] if len(orgs) == 1 else "",
            "role_energy_signal": energy[0] if len(energy) == 1 else "",
            "role_basis": "" if not kind and not energy[0] else (
                "PROVISIONAL, low confidence: inferred from the Department text alone with "
                "role_rules, used here beyond its documented scope (Home organization is a "
                "place name, not blank) - see codebook 0.23 and decisions.md 2026-12-01"),
        })
    return out


def main() -> None:
    d = delegate_roles()
    summary = R.summary(d)
    print(f"{summary['delegates']} delegates, kind_any={summary['kind_any']}, "
          f"energy_signal={summary['energy_signal']}")
    rows = case_roles(d)
    folder = BASE / f"wave{W17.WAVE}"
    cases = json.loads((folder / "inputs.json").read_text())
    by_case = {r["case"]: r for r in rows}
    for c in cases:
        r = by_case.get(c["case"], {})
        c["role_inferred"] = {k: r.get(k, "") for k in
                               ("role_kind", "role_kind_confidence", "role_rule", "role_org",
                                "role_energy_signal", "role_basis")}
    (folder / "inputs.json").write_text(json.dumps(cases, ensure_ascii=False, indent=1))
    print(folder / "inputs.json", "updated with role_inferred (provisional)")


if __name__ == "__main__":
    main()
