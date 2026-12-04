"""Apply the 2026-12-02 pasted-research batch to delegates_with_references.csv.

Appends research_kind / research_sector / research_fossil_link /
research_renewable_link / research_confidence / research_evidence_ref /
research_notes columns, keyed by source_row. The first 11 columns (the raw
delegate data) and the existing admitted_*/bank_in_* badge columns are left
untouched; this only adds columns at the end.

Source material (kept verbatim, not re-derived here):
- unfccc/docs/archived/pasted-research-drc.md
- unfccc/docs/archived/pasted-research-dominican-republic.md
- unfccc/docs/archived/pasted-research-saudi-arabia.md
- unfccc/data/processed/draft-codebook/wave6/classified/W6-094.json (MAAC, Guinea-Bissau)
- unfccc/data/processed/draft-codebook/wave8/classified/W8-226.json (MNE, Guinea-Bissau)
- unfccc/data/processed/draft-codebook/wave8/classified/W8-227.json (MNECIC, Guinea-Bissau)

Guyana has no pasted research in this batch and is left unknown (rule 3:
unknown beats a guess) rather than guessed at.

Decision to use the pasted research directly, instead of running it back
through evidence-finder/org-classifier, is logged in docs/decisions.md
under "2026-12-02".
"""

from __future__ import annotations

import csv
from pathlib import Path

CSV_PATH = Path("unfccc/data/processed/delegates_with_references.csv")
BATCH_NOTE = "batch 2026-12-02, Claude Code, claude-sonnet-5, from researcher-supplied tables"

NEW_COLUMNS = [
    "research_kind",
    "research_sector",
    "research_fossil_link",
    "research_renewable_link",
    "research_confidence",
    "research_evidence_ref",
    "research_notes",
]


def expand(spec: str) -> list[int]:
    """Expand '12536, 12538-12544, 12596' into a list of ints."""
    rows: list[int] = []
    for part in spec.split(","):
        part = part.strip()
        if "-" in part:
            start, end = part.split("-")
            rows.extend(range(int(start), int(end) + 1))
        else:
            rows.append(int(part))
    return rows


def entry(kind, sector, fossil, renewable, confidence, evidence_ref, notes):
    return {
        "research_kind": kind,
        "research_sector": sector,
        "research_fossil_link": fossil,
        "research_renewable_link": renewable,
        "research_confidence": confidence,
        "research_evidence_ref": evidence_ref,
        "research_notes": notes,
    }


def build_mapping() -> dict[int, dict]:
    m: dict[int, dict] = {}

    def add(rows, **kwargs):
        rec = entry(**kwargs)
        for r in rows:
            if r in m:
                raise ValueError(f"source_row {r} assigned twice")
            m[r] = rec

    # --- Guinea-Bissau --------------------------------------------------
    add(
        [6518, 6520, 6524, 6525, 6530, 6537],
        kind="public_sector",
        sector="government ministry (environment/climate)",
        fossil="no evidence",
        renewable="not applicable",
        confidence="low (inferred/proxy, rule I4; strict label unknown)",
        evidence_ref="wave6/classified/W6-094.json (MAAC)",
        notes=(
            "Identity uncertain: the acronym MAAC is never found written out in any "
            "source opened; inferred to be Guinea-Bissau's environment/climate ministry "
            "from list context and ministry descriptions (codebook I3). Strict kind "
            "label is unknown; public_sector is an inferred proxy value, not the strict "
            "label. " + BATCH_NOTE
        ),
    )
    add(
        [6527, 6535],
        kind="public_sector",
        sector="government ministry (foreign affairs)",
        fossil="no evidence",
        renewable="not applicable",
        confidence="low (own-site self-description, rule 3.1)",
        evidence_ref="wave8/classified/W8-227.json (MNECIC)",
        notes=(
            "Identity confidence high: mne.gw (same ministry as MNE/W8-226) labels "
            "itself MNECIC in its own navigation/footer. " + BATCH_NOTE
        ),
    )
    add(
        [6541],
        kind="public_sector",
        sector="government ministry (foreign affairs)",
        fossil="no evidence",
        renewable="not applicable",
        confidence="low (own-site self-description, rule 3.1)",
        evidence_ref="wave8/classified/W8-226.json (MNE)",
        notes="Ministry of Foreign Affairs, Guinea-Bissau (mne.gw). " + BATCH_NOTE,
    )

    # --- Dominican Republic (records 4814-4853) -------------------------
    dr_orgs = {
        "Ministry of Environment and Natural Resources (MMARN)": "4814,4820,4822-4823,4825-4826,4828-4840,4842,4844,4846-4851",
        "National Council for Climate Change and Carbon Market (CNCCMC)": "4815,4818-4821,4824,4827,4834-4835,4839",
        "Ministry of Foreign Affairs (MIREX)": "4817,4852",
        "National Energy Commission (CNE)": "4841",
        "Ministry of Agriculture": "4843",
        "Directorate General of Customs (DGA)": "4845",
    }
    dr_assigned: set[int] = set()
    for org, spec in dr_orgs.items():
        rows = expand(spec)
        dr_assigned.update(rows)
        add(
            [r for r in rows if r not in m],
            kind="public_sector",
            sector="government ministry/agency",
            fossil="not applicable to commercial-entity screening",
            renewable="not applicable to commercial-entity screening",
            confidence="medium (official government source, not independently re-verified)",
            evidence_ref="docs/archived/pasted-research-dominican-republic.md",
            notes=f"Identified as {org}. " + BATCH_NOTE,
        )
    # The doc's overall recommendation covers all 40 records (4814-4853);
    # two rows (4816, 4853) were not individually identified in the table.
    for r in range(4814, 4854):
        if r not in dr_assigned and r not in m:
            add(
                [r],
                kind="public_sector",
                sector="government ministry/agency (unspecified in supplied table)",
                fossil="not applicable to commercial-entity screening",
                renewable="not applicable to commercial-entity screening",
                confidence="low (not individually identified; covered by the table's overall recommendation only)",
                evidence_ref="docs/archived/pasted-research-dominican-republic.md",
                notes="Not individually named in the supplied table. " + BATCH_NOTE,
            )

    # --- DR Congo ---------------------------------------------------------
    add(
        [4320, 4402],
        kind="commercial",
        sector="commercial banking",
        fossil="no evidence",
        renewable="yes - financing exposure to hydropower (Kamoa-Kakula, 150 MW)",
        confidence="high",
        evidence_ref="docs/archived/pasted-research-drc.md (Rawbank SA)",
        notes=BATCH_NOTE,
    )
    add(
        [4316, 4334, 4344, 4468, 4348, 4386],
        kind="commercial",
        sector="forest carbon / REDD+ project development",
        fossil="no evidence",
        renewable="no evidence",
        confidence="high",
        evidence_ref="docs/archived/pasted-research-drc.md (ERA-Congo / Wildlife Works)",
        notes="ERA-Congo is Wildlife Works' wholly owned DRC subsidiary. " + BATCH_NOTE,
    )
    add(
        [4434],
        kind="commercial",
        sector="agriculture / food processing",
        fossil="no evidence",
        renewable="yes - operational use of hydroelectricity",
        confidence="high",
        evidence_ref="docs/archived/pasted-research-drc.md (COPAK SARL)",
        notes=BATCH_NOTE,
    )
    add(
        [4574, 4575],
        kind="commercial",
        sector="carbon asset management",
        fossil="no evidence",
        renewable="yes - solar projects in managed portfolio",
        confidence="high",
        evidence_ref="docs/archived/pasted-research-drc.md (Econetix)",
        notes=BATCH_NOTE,
    )
    add(
        [4580],
        kind="commercial",
        sector="financial services / banking",
        fossil="no evidence",
        renewable="no evidence",
        confidence="high",
        evidence_ref="docs/archived/pasted-research-drc.md (Equity Group Holdings / EquityBCDC)",
        notes=BATCH_NOTE,
    )
    add(
        [4449, 4583],
        kind="commercial",
        sector="consulting / professional services",
        fossil="unknown",
        renewable="unknown",
        confidence="provisional (legal form SARL supports a private consultancy; exact entity not independently verified)",
        evidence_ref="docs/archived/pasted-research-drc.md (GMT Consulting SARL)",
        notes=BATCH_NOTE,
    )
    add(
        [4531],
        kind="commercial",
        sector="unknown",
        fossil="unknown",
        renewable="unknown",
        confidence="provisional (legal form SARL only; activity and exact identity not verified)",
        evidence_ref="docs/archived/pasted-research-drc.md (UpCongo SARL)",
        notes=BATCH_NOTE,
    )
    add(
        [4331, 4489, 4494, 4496, 4507, 4512],
        kind="civil_society",
        sector="research institute",
        fossil="not applicable",
        renewable="not applicable",
        confidence="high",
        evidence_ref="docs/archived/pasted-research-drc.md (Woodwell Climate Research Center)",
        notes=BATCH_NOTE,
    )
    add(
        [4530],
        kind="civil_society",
        sector="NGO",
        fossil="not applicable",
        renewable="not applicable",
        confidence="high",
        evidence_ref="docs/archived/pasted-research-drc.md (African Development Assistance Consult / ADAC)",
        notes=BATCH_NOTE,
    )
    add(
        [4308, 4420],
        kind="civil_society",
        sector="environmental / agro-rural NGO",
        fossil="not applicable",
        renewable="not applicable",
        confidence="high",
        evidence_ref="docs/archived/pasted-research-drc.md (SOCEARUCO)",
        notes=BATCH_NOTE,
    )
    add(
        [4581, 4582, 4589, 4590],
        kind="public_sector",
        sector="national sovereign carbon registry",
        fossil="not applicable",
        renewable="not applicable",
        confidence="high",
        evidence_ref="docs/archived/pasted-research-drc.md (Registre Lumière)",
        notes="Established under the DRC's 2026 carbon-market legislation. " + BATCH_NOTE,
    )
    add(
        [4428],
        kind="unknown",
        sector="unknown",
        fossil="unknown",
        renewable="unknown",
        confidence="unresolved",
        evidence_ref="docs/archived/pasted-research-drc.md (ONG SB Agri)",
        notes=(
            "UN Global Compact lists it as an SME (farming/fishing/ranching/plantations), "
            "but the name includes ONG (NGO); legal identity not confirmed, left unresolved "
            "rather than assumed commercial. " + BATCH_NOTE
        ),
    )
    add(
        [4351],
        kind="unknown",
        sector="unknown",
        fossil="unknown",
        renewable="unknown",
        confidence="unresolved",
        evidence_ref="docs/archived/pasted-research-drc.md (multimediacongo.net)",
        notes=(
            "Employer appears to be a media outlet; evidence of legal/commercial status "
            "not strong enough to classify. " + BATCH_NOTE
        ),
    )

    # --- Saudi Arabia (department-level, partial extract) ---------------
    sa_named = {
        "Ministry of Foreign Affairs (MOFA)": ("12537,12578", "public_sector"),
        "Ministry of Environment, Water and Agriculture (MEWA)": ("12545,12553,12559,12568,12597", "public_sector"),
        "General Authority of Civil Aviation (GACA)": ("12552", "public_sector"),
        "King Abdulaziz City for Science and Technology (KACST)": ("12558,12587", "public_sector"),
        "Ministry of Finance (MOF)": ("12591", "public_sector"),
        "MoEnS - likely Ministry of Energy, abbreviation unconfirmed": ("12548-12549", "public_sector"),
    }
    sa_assigned: set[int] = set()
    for org, (spec, kind) in sa_named.items():
        rows = expand(spec)
        sa_assigned.update(rows)
        provisional = "MoEnS" in org
        add(
            rows,
            kind=kind,
            sector="government ministry/agency",
            fossil="not applicable to department-level extract",
            renewable="not applicable to department-level extract",
            confidence="provisional (abbreviation not confirmed)" if provisional else "medium (department-level identification only)",
            evidence_ref="docs/archived/pasted-research-saudi-arabia.md",
            notes=f"Identified as {org}. " + BATCH_NOTE,
        )
    for r in range(12536, 12598):
        if r not in sa_assigned and r not in m:
            add(
                [r],
                kind="public_sector",
                sector="government ministry/agency (Ministry of Energy, MoEn)",
                fossil="not applicable to department-level extract",
                renewable="not applicable to department-level extract",
                confidence="medium (department-level identification only)",
                evidence_ref="docs/archived/pasted-research-saudi-arabia.md",
                notes="Identified as Saudi Ministry of Energy (MoEn). " + BATCH_NOTE,
            )

    return m


def main() -> int:
    mapping = build_mapping()

    with CSV_PATH.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames or []
        rows = list(reader)

    out_fields = fieldnames + [c for c in NEW_COLUMNS if c not in fieldnames]

    updated = 0
    for row in rows:
        source_row = int(row["source_row"])
        found = mapping.get(source_row)
        if found:
            row.update(found)
            updated += 1
        else:
            for c in NEW_COLUMNS:
                row.setdefault(c, "")

    with CSV_PATH.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=out_fields)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Updated {updated} of {len(rows)} rows with research findings.")
    print(f"Mapping covered {len(mapping)} distinct source_row values.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
