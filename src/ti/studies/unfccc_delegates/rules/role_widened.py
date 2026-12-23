"""Commercial or not commercial from title and department, for delegates whose kind is not identified.

Codebook 0.25, PROVISIONAL (decisions.md 2026-12-09, Ramsey: "title and department is possible to define
whether commercial or not"). Not approved by the lead researcher. Made after the word counts of this group
were seen, so not blind (rule 9).

role_rules.py keeps its own narrower, documented scope (delegates with no organisation given). This module is
the widening, kept apart as dept_retry_role.py was: it runs on every delegate whose kind is not identified,
with or without an organisation named.

Order, first match wins:
  1. role_rules.infer_row, unchanged. Its kind is kept.
  2. Rules on title and department together (RULES below).
  3. Expert, consultant, adviser, independent, freelance - only where no body is named anywhere (no usable
     organisation, and role_rules found none in the Department): "individual expert or consultant, employer
     not stated". Read as not commercial on Ramsey's instruction; the title describes the person, not who
     pays, so it is its own group and no K1-K5 kind is set.

The Relation column decides nothing here. Every value is inferred, confidence "low", and sits beside the
original columns; `kind` is never changed (rule 5). Sector and fossil tier are never set.

    uv run python -I -m ti.studies.unfccc_delegates.rules.role_widened
"""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path

import pandas as pd

from ti.studies.unfccc_delegates.rules import role_rules as R

COLS = ("wide_commercial", "wide_group", "wide_kind", "wide_confidence", "wide_rule", "wide_basis",
        "needs_human_review")
COUNTS = Path("outputs/review/role_widened_counts.csv")

NOT_COMMERCIAL = "not commercial"
COMMERCIAL = "commercial"
BUSINESS = "business_and_commercial"

# rule id, group shown to the reviewer, kind (K1-K5 or "" where the rule sets none), commercial, pattern
RULES = (
    ("W-SUPPORT", "support or service role", "", NOT_COMMERCIAL,
     r"\b(interpret\w*|translat\w*|traduct\w*|tradut\w*|driver|chauffeur|chofer|bodyguard|garde du corps|"
     r"(?<!food )(?<!energy )(?<!water )(?<!social )(?<!climate )(?<!cyber )security (officer|guard|agent|detail|personnel|staff)|agent de securite|close protection|"
     r"protocol\w? (officer|staff|assistant|service|agent)|(chief|head|officer|agent|chef|jefe) (of|du|de) "
     r"protocol\w?|crew|technician|technicien\w*|tecnico|photograph\w*|fotograf\w*|camera ?(man|woman|"
     r"operator)|videographer)\b|^protocol\w?$|^security$"),
    ("W-MEDIA", "media role", "media", NOT_COMMERCIAL,
     r"\b(journalist\w*|periodista|jornalista|reporter|correspondent|correspondant\w*|editor|redacteur|"
     r"broadcaster|news anchor)\b"),
    ("W-STUDENT", "student, volunteer, youth delegate or artist", "", NOT_COMMERCIAL,
     r"\b(student\w*|etudiant\w*|estudiante|estudante|doctorant\w*|phd candidate|volunteer\w*|benevole|"
     r"voluntari[oa]|youth (delegate|representative|ambassador|advocate|activist|leader)|jeune delegue\w*|"
     r"artist\w*|musician|intern|stagiaire)\b"),
    ("W-PUBLIC", "public office", "public_sector", NOT_COMMERCIAL,
     r"\b(minist\w+|government\w*|gouvernement\w*|gobierno|governo|parliament\w*|parlement\w*|senator|"
     r"senateur|ambassador|ambassadeur|ambassadrice|embassy|ambassade|embajad\w+|mayor|maire|municipal\w*|"
     r"governor|gouverneur|civil servant|fonctionnaire|member of parliament|state secretary|"
     r"permanent secretary|presidency|presidence|diplomat\w*|commissioner)\b"),
    ("W-NGO", "civil society body or role", "civil_society_and_other_non_state", NOT_COMMERCIAL,
     r"\b(ngo|ong|non[- ]governmental|association|foundation|fondation|fundacion|fundacao|charity|"
     r"non[- ]?profit|civil society|societe civile|sociedad civil|activist\w*|campaigner|trade union|"
     r"syndicat|sindicato)\b"),
    ("W-COMPANY", "company role, organisation not known", BUSINESS, COMMERCIAL,
     r"\b(ceo|chief executive|founder|co-?founder|fondateur|fondatrice|fundador\w*|owner|proprietor|"
     r"managing director|entrepreneur\w*|empresari[oa]|pdg)\b"),
)
COMPILED = tuple((r, g, k, c, re.compile(p)) for r, g, k, c, p in RULES)

EXPERT = re.compile(r"\b(expert\w*|consult\w+|advis[eo]r\w*|conseill\w+|asesor\w*|independent|independant\w*|"
                    r"independiente|freelance\w*|self[- ]employed)\b")
EXPERT_GROUP = "individual expert or consultant, employer not stated"

KIND_GROUP = {
    "public_sector": "public office",
    BUSINESS: "company role, organisation not known",
    "civil_society_and_other_non_state": "civil society body or role",
    "media": "media role",
}


def _norm(text) -> str:
    t = unicodedata.normalize("NFKD", str(text or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", t).strip(" -.,;:")


def _empty() -> dict:
    return {**{c: "" for c in COLS}, "wide_commercial": "not known", "needs_human_review": "yes"}


def _hit(rule, group, kind, commercial, basis) -> dict:
    return {"wide_commercial": commercial, "wide_group": group, "wide_kind": kind, "wide_confidence": "low",
            "wide_rule": rule, "wide_basis": basis, "needs_human_review": "no"}


def infer_row(title, department, delegation: str = "", relation: str = "", body_named: bool = False) -> dict:
    """One delegate. `body_named` is True where the list gives a usable organisation name."""
    base = R.infer_row(title, department, delegation, relation)
    if base["role_kind"]:
        k = base["role_kind"]
        return _hit(base["role_rule"], KIND_GROUP.get(k, "other body"), k,
                    COMMERCIAL if k == BUSINESS else NOT_COMMERCIAL, base["role_basis"])
    t, d = _norm(title), _norm(department)
    for rule, group, kind, commercial, pat in COMPILED:
        for col, text in (("Functional title", t), ("Department", d)):
            m = pat.search(text)
            if m:
                return _hit(rule, group, kind, commercial, f'{col}: "{m.group(0)}"')
    if not body_named and not base["role_org"]:
        for col, text in (("Functional title", t), ("Department", d)):
            m = EXPERT.search(text)
            if m:
                return _hit("W-EXPERT", EXPERT_GROUP, "", NOT_COMMERCIAL,
                            f'{col}: "{m.group(0)}", no body named')
    return _empty()


def infer(df: pd.DataFrame) -> pd.DataFrame:
    """COLS for a frame with the columns of delegates.csv (title, department, state, relation,
    identified_by)."""
    named = ~df["identified_by"].str.startswith("no usable organisation")
    rows = [infer_row(t, d, s, r, b) for t, d, s, r, b in
            zip(df["title"], df["department"], df["state"], df["relation"], named, strict=False)]
    return pd.DataFrame(rows, index=df.index, columns=list(COLS))


def counts(sheet: pd.DataFrame) -> pd.DataFrame:
    """Delegates by review group, result, group and rule family. `sheet` is the unknowns sheet with COLS."""
    s = sheet[sheet["review_group"].str.startswith("kind not identified")].copy()
    s["rule_family"] = s["wide_rule"].str.replace(r"/.*$", "", regex=True)
    out = (s.groupby(["review_group", "wide_commercial", "wide_group", "rule_family", "needs_human_review"])
           .size().rename("delegates").reset_index())
    return out.sort_values(["review_group", "wide_commercial", "delegates"], ascending=[True, True, False])


def main() -> None:
    from ti.studies.unfccc_delegates.validation import review_sheets as S

    sheet = S.build()["unknown"]
    c = counts(sheet)
    COUNTS.parent.mkdir(parents=True, exist_ok=True)
    c.to_csv(COUNTS, index=False)
    print(c.to_string(index=False))
    print("\n", c.groupby(["wide_commercial", "needs_human_review"]).delegates.sum().to_string())
    print(COUNTS)


if __name__ == "__main__":
    main()
