"""Employer and kind of organisation from the list's own Department and Functional title text,
for delegates who give no home organisation. PROVISIONAL, code only: no search, no person
lookup, no model.

Rule 5: every value here is inferred and sits beside the blank original (Home organization is
never touched). Confidence is always "low". Only the codebook's kinds are used (K1 public_sector,
K2 business_and_commercial, K3 civil_society_and_other_non_state, K4 media, K5 other); sector and
fossil tier are never set. The energy signal is a flag for the person who reads the row, not a tier.

Order for one delegate:
  1. Department names an organisation: its kind comes from ti.studies.unfccc_delegates.rules.name_rules (rule id
     "R-DEPT/<name rule>"). A Department that only describes a sector ("private sector") gives
     a kind and no organisation ("R-DEPT-DESC/<name rule>").
  2. Otherwise the title implies the employer type (R-TITLE-* rules below).
  3. Otherwise free text in the Relation column that names a body (R-REL/<name rule>).
  4. Otherwise blank. Cases the codebook does not settle are in OPEN_QUESTIONS, not guessed.

Was used by final_dataset (removed 2026-12-23) as:
    role_rules.infer(df)  -> DataFrame, same index as df
      df needs columns: "Functional title", "Department"; "delegation" and "Relation" optional
      adds columns ROLE_COLS:
        role_org              organisation text taken from Department ("" if none)
        role_kind             codebook kind label ("" if none)
        role_kind_confidence  "low" when role_kind is set, else ""
        role_rule             rule id ("" if none)
        role_basis            how it was inferred, in words ("" if none)
        role_energy_signal    "fossil", "energy" or "" from title and department text; a signal
                              only, never a tier, and set whether or not a kind was inferred
    role_rules.infer_row(title, department, delegation="", relation="") -> dict with the same keys.
Apply it only to delegates whose organisation is "no organisation given" or N-DESC-ROLE.
"""

from __future__ import annotations

import re

import pandas as pd

from ti.studies.unfccc_delegates.rules import name_rules as N

PUB, BUS = "public_sector", "business_and_commercial"
CSO, MEDIA = "civil_society_and_other_non_state", "media"

ROLE_COLS = (
    "role_org",
    "role_kind",
    "role_kind_confidence",
    "role_rule",
    "role_basis",
    "role_energy_signal",
)

# Title patterns. Matched on N.norm(title): lower case, no accents. Order matters; first wins.
TITLE_RULES = (
    (
        "R-TITLE-PUB",
        PUB,
        "title of a state office",
        r"\b(minist\w*|ambassad\w*|ambassador\w*|embajador\w*|member of parliament|"
        r"parliamentar\w*|deputy minister|depute|senator|senateur|governor|gouverneur|"
        r"special envoy|president of the (republic|government)|presidente de la republica|"
        r"fonctionnaire|civil servant|mp for)\b",
    ),
    (
        "R-TITLE-DIPL",
        PUB,
        "diplomatic rank",
        r"\b((first|second|third|1st|2nd|3rd)[- ]secre\w+|career diplomat|diplomat|"
        r"attachee?|foreign affairs officer\w*|minister plenipotentiary)\b",
    ),
    (
        "R-TITLE-ACAD",
        CSO,
        "academic title (universities are K3)",
        r"^(prof\.?|professor|professeur\w*|prof\.? dr\.?)( dr\.?)?$",
    ),
    ("R-TITLE-MEDIA", MEDIA, "journalist", r"\b(journalist\w*|reporter)\b"),
    (
        "R-TITLE-BUS-CORP",
        BUS,
        "title that exists in companies",
        r"\b(supervisory board|board of directors|managing director|branch manager|"
        r"chief financial officer|cfo|business unit|corporate affairs|business leader|"
        r"audit and assurance leader)\b",
    ),
)
TITLE_COMPILED = tuple((r, k, w, re.compile(p)) for r, k, w, p in TITLE_RULES)

# An e-mail address typed into the title, on a government domain (added 2026-11-30, after seeing
# the person-search queue; rule 9).
GOV_MAIL = re.compile(r"@[\w.-]*\b(gov|gouv|gob|mfa)\.[a-z.]+$")

# Department patterns that name a body N.kind gives no kind for (added 2026-11-30 after seeing
# the person-search queue, so logged under rule 9; provisional). Matched on N.norm(department).
# Only a body's type in its own name decides; an acronym alone never does (rule 2: no kind
# from memory), and goes to the organisation search instead (R-DEPT-ORG).
DEPT_RULES = (
    (
        "R-DEPT-FR-PUB",
        PUB,
        "a provincial government, a national fund or agency, the head of "
        "state's office, or a ministry's name without the word 'ministere'",
        r"^(province (de |du )?\w|fonds? (forestiers? nationale?|nationale? redd)\b|"
        r"agence (congolaise?|nationale?)\b|cadastre minier$|agriculture et environnement$|"
        r".*\bconseiller special du chef de l'etat\b)",
    ),
    (
        "R-DEPT-FR-CSO",
        CSO,
        "an association, ASBL, Red Cross society or humanitarian society",
        r"\b(association|asbl|croix[- ]rouge|humanitarian [a-z ]*society)\b|^(initiative|intiative)\b",
    ),
    ("R-DEPT-BUS", BUS, "a firm name ending in 'Consult'", r"\bconsult\b"),
)
DEPT_COMPILED = tuple((r, k, w, re.compile(p)) for r, k, w, p in DEPT_RULES)

# A Department that is a job, a status or a topic, not a body: the person search looks for the
# employer. Anything else that names no kind is treated as a body's name (R-DEPT-ORG).
GENERIC_DEPT = re.compile(
    r"^(the )?((independ[ae]nt|external|private|national|senior|yna|bsf) )?"
    r"((climate change|energy) )?(expert|student|volunteer|consultant|advis[eo]r|freelancer?|"
    r"freelance|independ[ae]nt)( (volunteer|expert|for [a-z ]+|on [a-z ,&]+))?$"
    r"|^(protocol service|markets|adaptation|advoc[a]?ncy|advocacy|information integrity|not available|xx|"
    r"climate change and [a-z ]+|personne de ressource\b.*|p\d+|[./ -]+)$"
)

# An executive title with a named body after "of/at/de": the body's kind decides, through
# name_rules. Business only when the body is a business by name_rules (a legal form).
EXEC = re.compile(
    r"\b(ceo|chief executive officer|founder|co-founder|chairman|president|"
    r"director general|general manager|managing partner|partner)\b"
)
AFTER = re.compile(r"\b(?:of|at|for|de|du|des|d'|chez|pour)\s+(?:the\s+|la\s+|le\s+|l')?(.+)$")

ENERGY_RE = re.compile(
    r"\b(energy|energie|energi|enerji|electric\w*|electrif\w*|power|nuclear|"
    r"atomic|atomique|utilit\w*|solar|wind|renewables?|mining|minier|"
    r"mineral\w*|elektrik)\b"
)
FOSSIL_RE = re.compile(
    r"\b(oil|gas|gaz|petrol\w*|petrole|petroleo|petrolier|coal|charbon|lng|"
    r"hydrocarbon\w*|hydrocarbure\w*|fossil\w*|refiner\w*|upstream|"
    r"downstream)\b"
)

# Cases the codebook does not cover (reported, left blank). Counts come from the data run.
OPEN_QUESTIONS = (
    "youth delegates ('young negotiator'): employer type unknown; K3 only if youth delegates "
    "are counted as civil society, which the codebook does not say",
    "service roles (interpreter, driver, security, protocol): employer is the delegation or a "
    "contractor; N.role_excluded already keeps them out of the fossil search",
    "an acronym in Department or title ('Expert ANAM', 'CONAJEC'): no kind without the body's "
    "identity; needs the organisation search, not the person search",
    "'Member of X' / 'Expert X' where X is a name with no legal form or type word",
    "executive titles (CEO, founder, director general) with no body named: K2 or K3 undecidable",
    "'Expert', 'consultant', 'volunteer', 'independent' as title or department: no employer",
    "a Department that names a province or governorate in a French-speaking delegation "
    "('Province de X'): name_rules covers 'province of' but not 'province de'",
    "titles of a ruling-party or political-party office: public sector or civil society is not "
    "settled by K1-K5",
    "family members and guests ('spouse', 'accompanying parent', 'First Lady'): no employer",
)


def _blank(text) -> bool:
    return N.is_placeholder(text)


def energy_signal(*texts) -> str:
    """ "fossil" if any text names oil, gas, coal and the like; "energy" if it names an energy
    or extractive sector; "" otherwise. A flag only, never a tier (codebook section 5)."""
    s = " ".join(N.norm(t) for t in texts if not _blank(t))
    if FOSSIL_RE.search(s):
        return "fossil"
    return "energy" if ENERGY_RE.search(s) else ""


def _empty() -> dict:
    return {c: "" for c in ROLE_COLS}


# The standard answers of the Relation column. Anything else is free text typed into it (often
# the delegate's post or body), which is read like a title or a department.
STANDARD_RELATION = re.compile(
    r"^(paid relationship|guest of|unpaid advisory|choose not to disclose|partner/sponsorship|"
    r"interpreter|stakeholder|other|party overflow|singapore delegate)"
)


def infer_row(title, department, delegation: str = "", relation: str = "") -> dict:
    out = _empty()
    out["role_energy_signal"] = energy_signal(title, department)
    # 1. Department names an organisation
    if not _blank(department):
        dept = str(department).strip()
        k, why = N.kind(dept, delegation)
        if k:
            desc = why.startswith("N-DESC")
            out |= {
                "role_org": "" if desc else dept,
                "role_kind": k,
                "role_kind_confidence": "low",
                "role_rule": f"{'R-DEPT-DESC' if desc else 'R-DEPT'}/{why}",
                "role_basis": "inferred from the Department column "
                + ("(describes a sector, names no body)" if desc else "(names a body)")
                + "; Home organization is blank",
            }
            return out
        d = N.norm(dept)
        for rid, k, what, p in DEPT_COMPILED:
            if p.search(d):
                return out | {
                    "role_org": dept,
                    "role_kind": k,
                    "role_kind_confidence": "low",
                    "role_rule": rid,
                    "role_basis": f"inferred from the Department column ({what}); "
                    "Home organization is blank",
                }
    # 2. Title implies the employer type
    if not _blank(title):
        t = N.norm(title)
        if GOV_MAIL.search(str(title).strip().casefold()):
            return out | {
                "role_kind": PUB,
                "role_kind_confidence": "low",
                "role_rule": "R-TITLE-GOVMAIL",
                "role_basis": "inferred from a government e-mail domain typed into "
                "the title; Home organization is blank",
            }
        for rid, k, what, p in TITLE_COMPILED:
            if p.search(t):
                return out | {
                    "role_kind": k,
                    "role_kind_confidence": "low",
                    "role_rule": rid,
                    "role_basis": f"inferred from the title ({what}); Home organization is blank",
                }
        if EXEC.search(t):
            m = AFTER.search(t)
            if m:
                k, why = N.kind(m.group(1), delegation)
                if k == BUS and not why.startswith("N-DESC"):
                    return out | {
                        "role_kind": k,
                        "role_kind_confidence": "low",
                        "role_rule": f"R-TITLE-BUS-FIRM/{why}",
                        "role_basis": "inferred from the title (executive of a body "
                        "whose name has a company form); "
                        "Home organization is blank",
                    }
    # 3. Relation holds free text that names a body
    if not _blank(relation) and not STANDARD_RELATION.match(N.norm(relation)):
        k, why = N.kind(str(relation).strip(), delegation)
        if k and not why.startswith("N-DESC"):
            return out | {
                "role_kind": k,
                "role_kind_confidence": "low",
                "role_rule": f"R-REL/{why}",
                "role_basis": "inferred from free text in the Relation column; "
                "Home organization is blank",
            }
    # 4. Department names a body no rule gives a kind for (an acronym, a research body, a name
    # with no type word): the organisation search, not the person search
    if not _blank(department) and not is_generic_dept(department):
        return out | {
            "role_org": str(department).strip(),
            "role_rule": "R-DEPT-ORG",
            "role_basis": "the Department names a body whose kind no rule settles; "
            "organisation search",
        }
    return out


def is_generic_dept(department) -> bool:
    d = N.norm(department)
    return _blank(department) or N.is_role_description(department) or bool(GENERIC_DEPT.match(d))


def infer(df: pd.DataFrame) -> pd.DataFrame:
    """Add ROLE_COLS to a copy of the delegates' rows; the original columns are untouched."""
    dele = df["delegation"] if "delegation" in df else [""] * len(df)
    rel = df["Relation"] if "Relation" in df else [""] * len(df)
    rows = [
        infer_row(t, d, x, r)
        for t, d, x, r in zip(df["Functional title"], df["Department"], dele, rel, strict=False)
    ]
    return pd.concat([df, pd.DataFrame(rows, index=df.index, columns=list(ROLE_COLS))], axis=1)


def summary(res: pd.DataFrame) -> dict:
    """Counts for a decision-log paragraph (no names)."""
    has_org = res["role_org"] != ""
    has_kind = res["role_kind"] != ""
    return {
        "delegates": len(res),
        "org_from_department": int(has_org.sum()),
        "org_from_department_by_kind": res[has_org]["role_kind"].value_counts().to_dict(),
        "kind_from_title": int(res["role_rule"].str.startswith("R-TITLE").sum()),
        "kind_from_title_by_kind": res[res["role_rule"].str.startswith("R-TITLE")]["role_kind"]
        .value_counts()
        .to_dict(),
        "kind_any": int(has_kind.sum()),
        "by_rule": res[has_kind]["role_rule"].str.split("/").str[0].value_counts().to_dict(),
        "energy_signal": res["role_energy_signal"].value_counts().to_dict(),
    }
