"""The tables of the delegates study that can be published (decisions of 2026-12-23 and 2026-12-24,
version 3, PROVISIONAL).

  delegates_cop28.csv ... delegates_cop31.csv
        one row per person on the Parties and Party overflow sheets of one conference, each person once.
        First the list's own columns as UNFCCC published them (names included), then the added columns:
        the organisation the row was matched to, the kind of body, sector and energy result, each with how
        it was reached and at what confidence.
  organisations.csv
        one row per organisation: a clean name, every spelling it was found under, every stored page and
        quote, and the delegates matched to it at each conference (Party badge, overflow badge, observer
        sheets, other sheets).

Nothing is classified here. COP31 values are the working table's; for COP28 to COP30 they are carried from
the COP31 organisation by name match and were not re-checked for that year.

What is shown of the energy result (rule 7): a fossil link only where every COP31 row of the organisation
has confidence high AND the decision log records this version of the tables as approved (`links_approved`:
a row for `data/public/delegates/` under "## Document status" with status approved and this VERSION).
Until then every fossil link, like a draft tier 3, a link at lower confidence and every open value, is
written as `open: not settled`, with the sector, the fossil pages and quotes and the count of sources left
out, so that a suspected organisation cannot be told apart. `tests/test_public_labels.py` refuses a
published file that names a link without that row.

Left out of the organisation table, as in `lookups/public_records.py`: rows that read like a person, contain
a delegate's name, or sit under a held key. E-mail addresses are replaced.

Run from the workspace root (client and model are recorded in run.json as given; the code calls no model):
    uv run python -I -m ti.studies.unfccc_delegates.report.public_tables [--client <name> --model <id>]
"""

from __future__ import annotations

import datetime as dt
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd

from ti import layout
from ti.server import status
from ti.studies.unfccc_delegates import tables
from ti.studies.unfccc_delegates.assemble.delegates_share import sector_cells
from ti.studies.unfccc_delegates.lookups import one_pass as OP
from ti.studies.unfccc_delegates.lookups import public_records as PR
from ti.studies.unfccc_delegates.prepare.clean import COUNTRY_ALIASES, clean_text
from ti.studies.unfccc_delegates.prepare.orgs import normalise_org_name
from ti.studies.unfccc_delegates.report import carry_forward as CF
from ti.studies.unfccc_delegates.report import earlier_years as E
from ti.tools.library.catalogue.public import EMAIL, EMAIL_MARK

OUT = layout.PUBLIC / "delegates"
EARLIER = ("COP28", "COP29", "COP30")
LATEST = "COP31"
OBSERVER = {"observer state", "UN and agencies", "IGO", "NGO"}
SIDES = ("party", "overflow", "observer", "other_sheets")
VERSION = 3
# The name this folder has in the decision log's status table. Approval there is for one version only.
PUBLIC_NAME = "data/public/delegates/"
NOT_STATED = "not stated"  # client and model are given by whoever runs the build, never assumed
JOIN = " | "

LIST_COLUMNS = [
    "Nominated by",
    "Name",
    "Functional title",
    "Department",
    "Home organization",
    "Relation",
]
ADDED_COLUMNS = [
    "party",
    "no_org_reason",
    "org_id",
    "entity",
    "match_how",
    "kind",
    "kind_how",
    "kind_confidence",
    "business_sector",
    "sector_code",
    "sector_name",
    "sector_how",
    "energy_category",
    "energy_confidence",
]
DELEGATE_COLUMNS = ["cop", "sheet", "sheet_row", "badge", *LIST_COLUMNS, *ADDED_COLUMNS]
EVIDENCE_COLUMNS = [
    "kind_url",
    "kind_quote",
    "sector_url",
    "fossil_url",
    "fossil_quote",
    "evidence_tier",
    "tier_url",
    "tier_quote",
    "sources_on_file",
]
HIDDEN_WHEN_OPEN = (
    "sector_url",
    "fossil_url",
    "fossil_quote",
    "evidence_tier",
    "tier_url",
    "tier_quote",
    "sources_on_file",  # a count that includes the fossil pages: it would tell a suspected body apart
)
QUOTE_COLUMNS = ("kind_quote", "fossil_quote", "tier_quote")
ORG_COLUMNS = [
    "org_id",
    "entity",
    "entity_how",
    "organisation_as_identified",
    "spellings",
    "n_spellings",
    "kind",
    "kind_how",
    "kind_confidence",
    "identified_by",
    "business_sector",
    "sector_code",
    "sector_name",
    "sector_how",
    "energy_category",
    "energy_confidence",
    *EVIDENCE_COLUMNS,
    "states",
    "rows_disagree",
    "matched_across_years",
]

# --- what is shown of the energy result -------------------------------------------------------------------
LINKS = ("fossil link, tier 1", "fossil link, tier 2")
OPEN = "open: not settled"
HIGH = "high"
NOT_CARRIED = "no: no stored quote for this organisation, so it is not matched in other years"
DISAGREE = "not carried: the organisation's COP31 rows disagree"
CONFLICT = "the name matched COP31 organisations with different labels; none was used"
FACT_COLUMNS = (
    "kind",
    "kind_method",
    "kind_confidence",
    "business_sector",
    "sector_code",
    "sector_name",
    "sector_basis",
    "energy",
    "fossil_confidence",
)


def sensitive(category: str) -> bool:
    """A value that names, or points towards, a fossil link."""
    return category.startswith(("fossil link", "open"))


def links_approved(root: Path = layout.STUDY, version: int = VERSION) -> bool:
    """Whether the decision log records this version of the public tables as approved (rule 7).

    Read from the status table and nowhere else. No row, another status or another version is "no":
    silence is not approval, and approval of one version does not cover the next."""
    row = status.document_status(root, layout.NAME).get(PUBLIC_NAME)
    if not row or row["status"] != "approved":
        return False
    return bool(re.search(rf"(?<![\d.])(?:v|version ){version}(?![\d.])", row["version"], re.I))


def shown_energy(category: str, confidence: str, approved: bool = False) -> str:
    """One row's energy result as it may be shown. A link needs confidence high and an approved version."""
    if category in LINKS:
        return category if approved and confidence == HIGH else OPEN
    return OPEN if sensitive(category) else category


def org_facts(working: pd.DataFrame, approved: bool = False) -> dict[str, dict]:
    """org_id -> the distinct values of each fact over the organisation's COP31 rows, and `energy_shown`:
    a link only if this version is approved and every row holds the same link at confidence high,
    `open: not settled` if any row is sensitive, else None (each row keeps its own value)."""
    w = working[working["org_id"] != ""]
    rows = w.to_dict("records")
    cells = [sector_cells(r) for r in rows]
    values: dict[str, dict[str, list[str]]] = defaultdict(lambda: {c: [] for c in FACT_COLUMNS})
    pairs: dict[str, set[tuple[str, str]]] = defaultdict(set)
    for r, (group, code, name) in zip(rows, cells, strict=True):
        got = {
            **r,
            "business_sector": group,
            "sector_code": code,
            "sector_name": name,
            "energy": r.get("energy_category_proposed", ""),
        }
        v = values[r["org_id"]]
        for c in FACT_COLUMNS:
            x = got.get(c, "")
            if x not in v[c]:
                v[c].append(x)
        pairs[r["org_id"]].add((got["energy"], r.get("fossil_confidence", "")))
    out = {}
    for oid, v in values.items():
        cats = {c for c, _ in pairs[oid]}
        if (
            approved
            and len(cats) == 1
            and next(iter(cats)) in LINKS
            and all(conf == HIGH for _, conf in pairs[oid])
        ):
            shown = next(iter(cats))
        elif any(sensitive(c) for c in cats):
            shown = OPEN
        else:
            shown = None
        out[oid] = {**v, "energy_shown": shown}
    return out


def one_value(values: list[str]) -> str | None:
    """The value all rows share, or None when they differ."""
    return values[0] if len(values) == 1 else None


def joined(values) -> str:
    return JOIN.join(dict.fromkeys(v for v in values if v))


# --- the clean name ---------------------------------------------------------------------------------------
DESCRIBING = "a|an|the|its|which|formerly|listed|operator|registered|business name|short name|UEN|EDRPOU|Companies House"
CUT = re.compile(rf"\s+\(|\s[-–—]\s|:\s|;\s|,\s+(?=(?:{DESCRIBING})\b)")
DOUBLE_QUOTES = re.compile('["“”„«»‹›]')
EDGE = " \t,;:"
SINGLE_QUOTES = "'‘’"
SMALL = E.STOP | {
    "for",
    "in",
    "on",
    "to",
    "at",
    "by",
    "van",
    "von",
    "der",
    "den",
    "das",
    "dos",
    "el",
    "al",
    "ve",
}
WEB = "2 identified by web search"


def tidy(text: str) -> str:
    """Without double quotation marks, doubled spaces, edge punctuation, or single quotes around the whole."""
    t = re.sub(r"\s+", " ", DOUBLE_QUOTES.sub("", text)).strip(EDGE)
    if len(t) > 2 and t[0] in SINGLE_QUOTES and t[-1] in SINGLE_QUOTES:
        t = t[1:-1].strip(EDGE)
    return t


def one_case(text: str) -> bool:
    letters = [c for c in text if c.isalpha()]
    return bool(letters) and (
        all(c.isupper() for c in letters) or all(c.islower() for c in letters)
    )


def recase(text: str) -> str:
    """Capital first letters; linking words small; tokens of up to three capitals are left (likely initials)."""
    out = []
    for i, tok in enumerate(text.split(" ")):
        low = tok.replace("İ", "i").lower()
        if i and low in SMALL:
            out.append(low)
        elif tok.isupper() and sum(c.isalpha() for c in tok) <= 3:
            out.append(tok)
        else:
            out.append("-".join(p[:1].upper() + p[1:] for p in low.split("-")))
    return " ".join(out)


def longer_form(acronym: str, spellings: list[str]) -> str:
    """A spelling of the same organisation that spells the acronym out, or ""."""
    want = acronym.lower().replace("&", "")
    found = []
    for s in spellings:
        t = tidy(s)
        m = re.match(rf"^(.*\S)\s*\(\s*{re.escape(acronym)}\s*\)$", t, flags=re.IGNORECASE)
        if m:
            t = tidy(m.group(1))
        if not t or E.ACRONYM.match(t):
            continue
        if m or E.initials(normalise_org_name(t, strip_legal=False) or "") == want:
            found.append(recase(t) if one_case(t) else t)
    return min(found, key=lambda t: (len(t), t)) if found else ""


def clean_entity(name: str, spellings: list[str], from_web: bool) -> tuple[str, str]:
    """(clean name, what was done). The clean name is for display; matching uses the organisation key."""
    how = []
    text = name.strip()
    if from_web:
        m = CUT.search(text)
        if m and len(tidy(text[: m.start()])) >= 2:
            text = text[: m.start()]
            how.append("description after the name cut")
    t = tidy(text)
    if t != text.strip():
        how.append("quotation marks or edge punctuation removed")
    text = t
    if E.ACRONYM.match(text):
        full = longer_form(text, spellings)
        if full:
            return f"{full} ({text})", "; ".join(
                [*how, "acronym spelled out from a spelling on file"]
            )
        return text, "; ".join([*how, "acronym: no longer spelling on file"])
    if one_case(text) and (" " in text or len(text) > 8):
        same = [
            s2
            for s in spellings
            if (s2 := tidy(s)).casefold() == text.casefold() and not one_case(s2)
        ]
        if same:
            return Counter(same).most_common(1)[0][0], "; ".join(
                [*how, "case from a spelling on file"]
            )
        return recase(text), "; ".join([*how, "re-cased by rule"])
    return text, "; ".join(how) or "as identified"


# --- delegates --------------------------------------------------------------------------------------------
def scrub(series: pd.Series) -> pd.Series:
    return series.fillna("").astype(str).str.replace(EMAIL, EMAIL_MARK, regex=True)


def load_rows(path) -> pd.DataFrame:
    """Party and overflow rows of one list with every column of the list, their sheet and row number, each
    person once (D6)."""
    frames = []
    for sheet, badge in E.SHEETS.items():
        d = pd.read_excel(path, sheet_name=sheet, dtype=str).rename(columns=E.COLUMN_ALIASES)
        d = d.reindex(columns=LIST_COLUMNS).copy()
        d.insert(0, "badge", badge)
        d.insert(1, "sheet", sheet)
        d.insert(2, "sheet_row", range(2, len(d) + 2))  # row 1 of the sheet is the header
        frames.append(d)
    raw = pd.concat(frames, ignore_index=True)
    names = raw["Name"]
    kept = E.prepare(raw.assign(_row=range(len(raw))))  # prepare drops Name; put it back by row
    return kept.assign(Name=names.loc[kept["_row"]].to_numpy()).drop(columns=["_row"])


def sector_of(kind: str, facts: dict | None, shown: str) -> tuple[str, str, str, str]:
    """(business_sector, sector_code, sector_name, sector_how) carried from the COP31 organisation."""
    if facts is None:
        return "", "", "", ""
    if shown == OPEN:
        return OPEN, OPEN, OPEN, ""
    cells = [one_value(facts[c]) for c in ("business_sector", "sector_code", "sector_name")]
    if None in cells:
        return "", "", "", DISAGREE
    basis = one_value(facts["sector_basis"]) or ""
    return (*cells, f"carried from COP31{': ' + basis if basis else ''}")


def earlier_table(classified: pd.DataFrame, cop: str, facts: dict[str, dict]) -> pd.DataFrame:
    """The public columns of one earlier conference. `classified` is `earlier_years.classify` output with the
    list's columns, sheet and sheet_row."""
    d = classified.copy()
    added = []
    for oid, kind, how, conflict in zip(
        d["entity"], d["kind"], d["kind_how"], d["conflict"], strict=True
    ):
        f = facts.get(oid) if oid else None
        row = dict.fromkeys(ADDED_COLUMNS, "")
        row.update(org_id=oid, kind=kind, match_how=CONFLICT if conflict else "")
        if how == "name rule":
            row.update(kind_how="name rule", kind_confidence="low")
        elif how:
            method = (one_value(f["kind_method"]) if f else None) or "differs between its rows"
            row.update(
                kind_how=f"carried from COP31 ({how.removeprefix('reference: ')}); COP31 method: {method}",
                kind_confidence=(one_value(f["kind_confidence"]) if f else None) or "",
            )
        if f:
            row["match_how"] = "name match to a COP31 organisation" + (
                f" ({how.removeprefix('reference: ')})" if how.startswith("reference: ") else ""
            )
            shown = f["energy_shown"]
            if shown is None:
                shown = one_value(f["energy"])
                conf = one_value(f["fossil_confidence"]) or ""
            else:
                conf = HIGH if shown in LINKS else ""
            group, code, name, s_how = sector_of(kind, f, shown or "")
            row.update(
                business_sector=group,
                sector_code=code,
                sector_name=name,
                sector_how=s_how,
                energy_category=shown if shown is not None else "",
                energy_confidence=conf if shown else "",
            )
            if shown is None:
                row["sector_how"] = row["sector_how"] or DISAGREE
        added.append(row)
    new = pd.DataFrame(added, columns=ADDED_COLUMNS).drop(columns=["party", "no_org_reason"])
    out = pd.concat(
        [d.drop(columns=[c for c in new.columns if c in d.columns]).reset_index(drop=True), new],
        axis=1,
    )
    out["cop"] = cop
    return finish(out)


def latest_table(
    working: pd.DataFrame, facts: dict[str, dict], approved: bool = False
) -> pd.DataFrame:
    """The public columns of COP31, from the working table: each person once."""
    d = working[working["counted_once"].str.lower() == "true"].copy()
    rows = d.to_dict("records")
    energy, conf, sectors = [], [], []
    for r in rows:
        f = facts.get(r["org_id"])
        own = shown_energy(
            r.get("energy_category_proposed", ""), r.get("fossil_confidence", ""), approved
        )
        shown = own if not f or f["energy_shown"] is None or not own else f["energy_shown"]
        energy.append(shown)
        conf.append("" if shown in ("", OPEN) else r.get("fossil_confidence", ""))
        sectors.append(
            (OPEN, OPEN, OPEN, "")
            if shown == OPEN
            else (*sector_cells(r), r.get("sector_basis", ""))
        )
    group, code, name, basis = zip(*sectors, strict=True) if sectors else ((), (), (), ())
    out = d.assign(
        cop=LATEST,
        badge=d["badge_type"],
        sheet=d["badge_type"].map({v: k for k, v in E.SHEETS.items()}),
        party=[E.party(p) for p in d["Nominated by"]],
        kind_how=d["kind_method"],
        match_how=["organisation key of the COP31 list" if o else "" for o in d["org_id"]],
        business_sector=list(group),
        sector_code=list(code),
        sector_name=list(name),
        sector_how=list(basis),
        energy_category=energy,
        energy_confidence=conf,
    )
    return finish(out)


def finish(d: pd.DataFrame) -> pd.DataFrame:
    d = d.reindex(columns=[c for c in DELEGATE_COLUMNS if c != "entity"]).fillna("")
    for c in LIST_COLUMNS:
        d[c] = scrub(d[c])
    return d.reset_index(drop=True)


# --- organisations ----------------------------------------------------------------------------------------
def sheet_entity(home, nom, m: E.Matcher) -> tuple[str, str]:
    """(org_id, text that matched) for one observer-sheet row: by the home organisation, else by the
    nominating body. ("", "") when neither matches one organisation."""
    scope = clean_text(E._s(nom) or None) or ""
    for raw, sc in ((home, scope), (nom, "")):
        if clean_text(E._s(raw) or None):
            rids, _ = m.find(raw, sc)
            lab = m.labels(rids) if rids else None
            if lab:
                return lab["org_id"], E._s(raw)
    return "", ""


def sheet_counts(
    d: pd.DataFrame, cop: str, m: E.Matcher
) -> tuple[pd.DataFrame, dict[str, set[str]]]:
    """org_id, cop, side (observer / other_sheets), delegates: the rows of every sheet but the Party ones;
    and the texts that matched each organisation."""
    cache: dict[tuple[str, str], tuple[str, str]] = {}
    out, seen = [], defaultdict(set)
    obs = d[d["sheet_group"] != "Party"]
    for nom, home, g in zip(
        obs["Nominated by"], obs["Home organization"], obs["sheet_group"], strict=False
    ):
        ck = (E._s(home), E._s(nom))
        if ck not in cache:
            cache[ck] = sheet_entity(home, nom, m)
        oid, text = cache[ck]
        if oid:
            out.append((oid, cop, "observer" if g in OBSERVER else "other_sheets"))
            seen[oid].add(text)
    f = pd.DataFrame(out, columns=["org_id", "cop", "side"])
    return f.groupby(["org_id", "cop", "side"]).size().rename("delegates").reset_index(), seen


def badge_counts(d: pd.DataFrame) -> pd.DataFrame:
    """org_id, cop, side (party / overflow), delegates: the matched Party-badge rows, each person once."""
    c = d[d["org_id"] != ""]
    side = c["badge"].map({"Party": "party", "Party overflow": "overflow"})
    return (
        c.assign(side=side)
        .groupby(["org_id", "cop", "side"])
        .size()
        .rename("delegates")
        .reset_index()
    )


def held_row(states: str, texts: list[str], held: set[str]) -> bool:
    return any(
        OP.key(s.strip(), t) in held for s in states.split(";") for t in texts if s.strip() and t
    )


def withheld_reason(r: dict, names: set[str], held: set[str]) -> str:
    spellings = [s.strip() for s in r["spellings"].split("|")]
    if held_row(r["states"], [r["organisation"], *spellings], held):
        return "held key"
    if any(PR.PERSON_LIKE.search(t) for t in (r["organisation"], r["spellings"])):
        return "reads like a person"
    texts = (r["organisation"], r["spellings"], *(r.get(c, "") for c in QUOTE_COLUMNS))
    if any(PR.contains_name(t, names) for t in texts):
        return "contains a delegate's name"
    return ""


def organisations_table(
    orgs: pd.DataFrame,
    facts: dict[str, dict],
    counts: pd.DataFrame,
    spellings: dict[str, set[str]],
    in_reference: set[str],
    names: set[str],
    held: set[str],
) -> tuple[pd.DataFrame, dict[str, int]]:
    """One row per organisation, and how many organisations were left out, by reason."""
    rows, reasons = [], []
    for oid, g in orgs.fillna("").groupby("org_id", sort=False):
        recs = g.to_dict("records")
        why = next((w for w in (withheld_reason(r, names, held) for r in recs) if w), "")
        if why:
            reasons.append(why)
            continue
        f = facts.get(oid) or {**{c: [] for c in FACT_COLUMNS}, "energy_shown": None}
        shown = f["energy_shown"]
        opened = shown == OPEN
        forms = sorted(
            {s.strip() for r in recs for s in r["spellings"].split("|")}
            | spellings.get(oid, set()) - {""}
        )
        forms = [s for s in forms if s]
        first = recs[0]
        entity, how = clean_entity(
            first["organisation"], forms, first["identified_by"].startswith(WEB)
        )
        row = {
            "org_id": oid,
            "entity": entity,
            "entity_how": how,
            "organisation_as_identified": joined(r["organisation"] for r in recs),
            "spellings": JOIN.join(forms),
            "n_spellings": len(forms),
            "kind": joined(f["kind"]) or joined(r["kind"] for r in recs),
            "kind_how": joined(f["kind_method"]),
            "kind_confidence": joined(f["kind_confidence"]),
            "identified_by": joined(r["identified_by"] for r in recs),
            "energy_category": shown if shown is not None else joined(f["energy"]),
            "energy_confidence": "" if opened else joined(f["fossil_confidence"]),
            "states": "; ".join(
                dict.fromkeys(s.strip() for r in recs for s in r["states"].split(";") if s.strip())
            ),
            "rows_disagree": ", ".join(
                c for c in ("kind", "business_sector", "sector_code", "energy") if len(f[c]) > 1
            ),
            "matched_across_years": "yes" if oid in in_reference else NOT_CARRIED,
        }
        for c in ("business_sector", "sector_code", "sector_name"):
            row[c] = OPEN if opened else joined(f[c])
        row["sector_how"] = "" if opened else joined(f["sector_basis"])
        for c in EVIDENCE_COLUMNS:
            row[c] = "" if opened and c in HIDDEN_WHEN_OPEN else joined(r.get(c, "") for r in recs)
        rows.append(row)
    out = pd.DataFrame(rows, columns=ORG_COLUMNS)
    for c in out.columns:
        if c != "n_spellings":
            out[c] = scrub(out[c])
    wide = counts.pivot_table(
        index="org_id", columns=["cop", "side"], values="delegates", aggfunc="sum"
    )
    matched = out["org_id"].isin(in_reference)
    for cop in (*EARLIER, LATEST):
        for side in SIDES:
            col = wide[(cop, side)] if (cop, side) in wide.columns else pd.Series(dtype=float)
            n = out["org_id"].map(col).fillna(0).astype(int).astype(str)
            always = cop == LATEST and side in (
                "party",
                "overflow",
            )  # counted on the organisation's own list
            out[f"{cop.lower()}_{side}"] = (
                n if always else n.where(matched, "")
            )  # blank, not zero, if unmatched
    return out, dict(Counter(reasons))


# --- the folder -------------------------------------------------------------------------------------------
def readme(
    frames: dict[str, pd.DataFrame],
    o: pd.DataFrame,
    withheld: dict[str, int],
    today: str,
    approved: bool = False,
    model: str = NOT_STATED,
) -> str:
    links = o[o["energy_category"].isin(LINKS)]
    matched = int((o["matched_across_years"] == "yes").sum())
    per_cop = "; ".join(f"{c} {len(d):,}" for c, d in frames.items())
    return "\n".join(
        [
            "# Delegates study: public tables",
            "",
            f"Version {VERSION}, written {today} by "
            f"`src/ti/studies/unfccc_delegates/report/public_tables.py` (model: {model}). "
            + (
                f"Version {VERSION} is recorded as approved in the decision log. "
                if approved
                else "PROVISIONAL: not approved by the lead researcher, not checked by a second reader. "
            )
            + "Definitions: `docs/unfccc-delegates/decisions.md`, rows of 2026-12-23 and 2026-12-24.",
            "",
            "## delegates_cop28.csv, delegates_cop29.csv, delegates_cop30.csv, delegates_cop31.csv",
            "",
            f"One row per person on the Parties and Party overflow sheets, each person once per conference: {per_cop}.",
            "",
            "- `Nominated by` to `Relation`: the list as UNFCCC published it. `sheet` and `sheet_row` give the row. "
            "The only change: an e-mail address is replaced by `[e-mail removed]`.",
            "- Every column after `Relation` was added by the study. None was stated by the delegate.",
            "- `org_id` points to `organisations.csv`, where the name, spellings, pages and quotes are. A few "
            "`org_id` have no row there (see below).",
            "- `kind`, `kind_how`, `kind_confidence`: the kind of body, the method and the confidence.",
            "- `business_sector`, `sector_code`, `sector_name`, `sector_how`: for businesses. `NaN` = not a business, "
            "`null` = a business with no sector found.",
            "- `energy_category`, `energy_confidence`: fossil link (tier 1 or 2), renewables named only, no link found, "
            f"proposed neither, or `{OPEN}`.",
            "- A fossil link is shown only at confidence high, and only once the lead researcher has approved "
            "this version of the tables (a row in the decision log). "
            + (
                ""
                if approved
                else f"This version is not approved, so no fossil link is shown: each reads `{OPEN}`. "
            )
            + f"`{OPEN}` covers everything not decided: no result "
            "yet, a result waiting for review or approval, a draft. It says nothing about the organisation "
            "either way.",
            "- COP28 to COP30: the values are those of the COP31 organisation with the same name (`match_how`). "
            "They were not checked again for that year, and an organisation can change. Blank = no match, so nothing "
            "is known; it does not mean no link.",
            "",
            "## organisations.csv",
            "",
            f"{len(o):,} organisations, one row each.",
            "",
            "- `entity`: a clean name for display. `entity_how` says what was changed; `organisation_as_identified` "
            "keeps the text it came from. `spellings`: every form found on the lists, separated by ` | `.",
            "- `kind_url`, `kind_quote`, `sector_url`, `fossil_url`, `fossil_quote`, `tier_url`, `tier_quote`: the pages "
            "and exact words on file. Several are separated by ` | `. Quotes were stored at look-up time.",
            "- `rows_disagree`: the organisation had several rows at COP31 that differ in these columns; all values "
            "are given.",
            f"- {len(links):,} organisations carry a fossil link here. For `{OPEN}` the sector, the fossil pages "
            "and the count of sources are left out.",
            "- `cop28_party` ... `cop31_other_sheets`: delegates matched to the organisation by name. `observer`: "
            "sheets for observer States, UN bodies, agencies, intergovernmental and non-governmental organisations. "
            "`other_sheets`: media, global climate action, host country guests, invitees, temporary passes.",
            f"- Matching across years is possible for {matched:,} organisations (`matched_across_years`). For the "
            "others those cells are blank: not matched, which is not the same as not there.",
            "- A 0 means no row matched the spellings on file. Another spelling would not be found.",
            "- Left out: "
            + ("; ".join(f"{n:,} ({r})" for r, n in sorted(withheld.items())) or "none")
            + ".",
            "",
        ]
    )


def build(
    out: Path = OUT,
    today: str | None = None,
    client: str = NOT_STATED,
    model: str = NOT_STATED,
    approved: bool | None = None,
) -> dict:
    today = today or dt.date.today().isoformat()
    approved = links_approved() if approved is None else approved
    ref = pd.read_csv(CF.OUT / "reference.csv", dtype=str).fillna("")
    working = pd.read_csv(tables.WORKING, dtype=str, encoding="utf-8-sig").fillna("")
    facts = org_facts(working, approved)
    m = E.Matcher(ref, E.parties_of(working[["org_id", "Nominated by"]]))
    frames: dict[str, pd.DataFrame] = {}
    counts, spellings = [], defaultdict(set)
    for cop, f in E.COPS.items():
        if cop in EARLIER:
            d = load_rows(E.RAW / f)
            ck = {
                normalise_org_name(x, strip_legal=False)
                for x in set(d["Nominated by"].dropna()) | set(COUNTRY_ALIASES)
            }
            frames[cop] = earlier_table(
                E.classify(d, m, {}, ck), cop, facts
            )  # the expansion list is not used
            hit = frames[cop][frames[cop]["org_id"] != ""]
            for oid, text in zip(hit["org_id"], hit["Home organization"], strict=True):
                spellings[oid].add(text)
        else:
            frames[cop] = latest_table(working, facts, approved)
        counts.append(badge_counts(frames[cop]))
        n, seen = sheet_counts(E.load_orgs(E.RAW / f), cop, m)
        counts.append(n)
        for oid, texts in seen.items():
            spellings[oid] |= texts
    names = PR.load_names()
    orgs, withheld = organisations_table(
        tables.read(tables.ORGANISATIONS, blanks=True),
        facts,
        pd.concat(counts, ignore_index=True),
        spellings,
        set(ref["org_id"]),
        names,
        OP.held_keys(),
    )
    entity = dict(zip(orgs["org_id"], orgs["entity"], strict=True))
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("delegates_cop*.csv"):
        old.unlink()
    for cop, d in frames.items():
        d.insert(d.columns.get_loc("org_id") + 1, "entity", d["org_id"].map(entity).fillna(""))
        d[DELEGATE_COLUMNS].to_csv(out / f"delegates_{cop.lower()}.csv", index=False)
    orgs.to_csv(out / "organisations.csv", index=False)
    (out / "README.md").write_text(
        readme(frames, orgs, withheld, today, approved, model), encoding="utf-8"
    )
    run = {
        "date": today,
        "client": client,
        "model": model,
        "provisional": not approved,
        "version": VERSION,
        "fossil_links_approved": approved,
        "codebook_at_reference_build": sorted(set(ref.get("codebook_at_build", [])) - {""}),
        "delegate_rows": {c: len(d) for c, d in frames.items()},
        "organisation_rows": len(orgs),
        "organisations_left_out": withheld,
        "organisations_with_a_fossil_link_shown": int(orgs["energy_category"].isin(LINKS).sum()),
        "organisations_open_not_settled": int((orgs["energy_category"] == OPEN).sum()),
    }
    (out / "run.json").write_text(json.dumps(run, indent=1), encoding="utf-8")
    return run


def main(argv: list[str]) -> None:
    """Optional: --client <name> --model <id>, recorded in run.json (rule 11). The code calls no model."""
    given = dict(zip(argv[::2], argv[1::2], strict=False))
    if len(argv) % 2 or set(given) - {"--client", "--model"}:
        raise SystemExit(__doc__)
    run = build(client=given.get("--client", NOT_STATED), model=given.get("--model", NOT_STATED))
    print(json.dumps(run, indent=1))


if __name__ == "__main__":
    main(sys.argv[1:])
