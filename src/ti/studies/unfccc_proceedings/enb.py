"""The saved Bulletin issues, split into sentences, with the Parties and groups each one names.

The Earth Negotiations Bulletin is not fetched. The issues are those a person saved by hand in
``data/raw/proceedings/enb-reports/``. Code and the model may read them (Ramsey, 2027-01-02,
decision log); the publisher has not been asked. The rules below were logged before any issue was
opened.

The Bulletin sets the names of speakers in capitals ("The ARAB GROUP and AFRICAN GROUP opposed
..."). A name counts only in capitals, so a country that is merely mentioned ("Kaarle Kupiainen
(Finland)", a co-facilitator) is not an actor. The actor is a Party, a group or an observer
constituency, never a person.

What is flagged in each sentence, by fixed lists:

actors     names in capitals found in ``ALIASES``, the groups table and the delegates file
acts       'delay', 'oppose', 'insist' (``ACTS``)
topic      'renewables', 'fossil' (the lists of ``wording.py``)
text       which of the four negotiating texts with energy units the heading or the paragraph
           names (``TEXTS``)

Nothing here is coded. A name and a word in one sentence do not prove that the Party did the act:
a sentence can report one Party opposing another's proposal, and "they" in the next sentence is
not resolved. Every flag is a candidate for a person to mark. The Bulletin is a summary and closed
sessions name no Party: a Party not named is 'not reported', never 'did not act'.

Output, in ``processed/proceedings/``:

enb-sources.csv      one row per saved issue
enb-passages.parquet one row per sentence
enb-flags.xlsx       sentences that name an actor and have a topic or one of the four texts, with
                     empty columns for a person's marks
enb-actors.csv       one row per actor: sentences, and sentences by flag; for Parties, the
                     delegation's fossil-tier counts of the part one report table beside them
enb-text-steps.csv   one row per version step of the four texts: the sentences on that text
                     reported between the two versions' dates, and who they name
enb-unresolved.csv   runs of capitals that no list resolves (mostly abbreviations)

All of this is code; no model.
"""

from __future__ import annotations

import re
from collections import Counter
from datetime import date, datetime
from pathlib import Path

import pandas as pd
import pymupdf

from ti.tools import readercopy

from . import group_statements, groups, wording

FOLDER = "data/raw/proceedings/enb-reports"
RULES_STATUS = "logged 2027-01-02 (Ramsey allowed reading); not yet in a codebook"
COLUMN_SPLIT = 300  # a line starting right of this is in the second column
PAGE_HEAD = "Earth Negotiations Bulletin"
OUTCOME = "Final Outcome"  # the summary issue's run-in heading for what was adopted
INDENT = 6  # a line this far right of its column's edge starts a paragraph

# Names as the Bulletin prints them -> the name used in part one (Parties) or in the groups table.
GROUP_ALIASES = {
    "G-77/CHINA": "G-77 and China",
    "G-77 AND CHINA": "G-77 and China",
    "GROUP OF 77 AND CHINA": "G-77 and China",
    "G-77": "G-77 and China",
    "AFRICAN GROUP": "African Group",
    "ARAB GROUP": "Arab Group",
    "LEAST DEVELOPED COUNTRIES": "LDC",
    "LDCs": "LDC",
    "ALLIANCE OF SMALL ISLAND STATES": "AOSIS",
    "AOSIS": "AOSIS",
    "LANDLOCKED DEVELOPING COUNTRIES": "LLDC",
    "LLDCs": "LLDC",
    "ENVIRONMENTAL INTEGRITY GROUP": "EIG",
    "EIG": "EIG",
    "UMBRELLA GROUP": "Umbrella Group",
    "BOLIVARIAN ALLIANCE FOR THE PEOPLES OF OUR AMERICA": "ALBA",
    "ALBA": "ALBA",
    "INDEPENDENT ALLIANCE OF LATIN AMERICA AND THE CARIBBEAN": "AILAC",
    "AILAC": "AILAC",
    "COALITION FOR RAINFOREST NATIONS": "CfRN",
    "COALITION FOR RAINFORESTS NATIONS": "CfRN",
    "INDEPENDENT ALLIANCE OF LATIN AMERICA AND CARIBBEAN": "AILAC",
    "INDEPENDENT ASSOCIATION FOR LATIN AMERICA AND THE CARIBBEAN": "AILAC",
    "GRUPO SUR": "Group SUR",
    "CfRN": "CfRN",
    "GROUP SUR": "Group SUR",
    "SUR": "Group SUR",
    "BASIC": "BASIC",
    "MOUNTAIN GROUP": "Mountain Group",
    "EUROPEAN UNION": "EU",
    "EU": "EU",
}
# Not in the approved groups table: flagged, and shown apart.
LMDC = "LMDC (not an approved list)"
PSIDS = "Pacific SIDS (not an approved list)"
OTHER_GROUPS = {
    "LIKE-MINDED DEVELOPING COUNTRIES": LMDC,
    "LMDCs": LMDC,
    "PACIFIC SMALL ISLAND DEVELOPING STATES": PSIDS,
    "PACIFIC SIDS": PSIDS,
    "PSIDS": PSIDS,
}
PARTY_ALIASES = {
    "US": "United States of America",
    "UNITED STATES": "United States of America",
    "UK": "United Kingdom of Great Britain and Northern Ireland",
    "UNITED KINGDOM": "United Kingdom of Great Britain and Northern Ireland",
    "RUSSIA": "Russian Federation",
    "BOLIVIA": "Bolivia (Plurinational State of)",
    "VENEZUELA": "Venezuela (Bolivarian Republic of)",
    "IRAN": "Iran (Islamic Republic of)",
    "FEDERATED STATES OF MICRONESIA": "Micronesia (Federated States of)",
    "MICRONESIA": "Micronesia (Federated States of)",
    "TANZANIA": "United Republic of Tanzania",
    "SYRIA": "Syrian Arab Republic",
    "MOLDOVA": "Republic of Moldova",
    "SOUTH KOREA": "Republic of Korea",
    "KOREA": "Republic of Korea",
    "THE GAMBIA": "Gambia",
    "THE BAHAMAS": "Bahamas",
    "TURKEY": "Türkiye",
    "TURKIYE": "Türkiye",
    "UAE": "United Arab Emirates",
    "DRC": "Democratic Republic of the Congo",
    "DEMOCRATIC REPUBLIC OF CONGO": "Democratic Republic of the Congo",
    "LAOS": "Lao People's Democratic Republic",
    "LAO PDR": "Lao People's Democratic Republic",
    "VIETNAM": "Viet Nam",
    "PALESTINE": "State of Palestine",
    "NAURU": "Naoero",
    "CAPE VERDE": "Cabo Verde",
    "COTE D'IVOIRE": "Côte d'Ivoire",
    "CÔTE D’IVOIRE": "Côte d'Ivoire",
    "CZECH REPUBLIC": "Czechia",
    "BRUNEI": "Brunei Darussalam",
    "ST. LUCIA": "Saint Lucia",
    "ST. KITTS AND NEVIS": "Saint Kitts and Nevis",
    "ST. VINCENT AND THE GRENADINES": "Saint Vincent and the Grenadines",
    "SÃO TOMÉ AND PRÍNCIPE": "Sao Tome and Principe",
    "REPUBLIC OF THE CONGO": "Congo",
}
# Observer constituencies and bodies: named so that they do not stand among the unresolved.
OBSERVERS = {
    "INDIGENOUS PEOPLES ORGANIZATIONS": "observer: Indigenous Peoples organizations",
    "INDIGENOUS PEOPLE’S ORGANIZATIONS": "observer: Indigenous Peoples organizations",
    "INDIGENOUS PEOPLES": "observer: Indigenous Peoples organizations",
    "IPOs": "observer: Indigenous Peoples organizations",
    "IPO": "observer: Indigenous Peoples organizations",
    "YOUNGO": "observer: youth NGOs",
    "YOUTH": "observer: youth NGOs",
    "ENVIRONMENTAL NGOs": "observer: environmental NGOs",
    "DEMAND CLIMATE JUSTICE": "observer: environmental NGOs",
    "BUSINESS AND INDUSTRY NGOs": "observer: business and industry NGOs",
    "BINGO": "observer: business and industry NGOs",
    "TRADE UNION NGOs": "observer: trade union NGOs",
    "RESEARCH AND INDEPENDENT NGOs": "observer: research NGOs",
    "YOUTH NON-GOVERNMENTAL ORGANIZATIONS": "observer: youth NGOs",
    "YOUNGOs": "observer: youth NGOs",
    "WOMEN AND GENDER": "observer: women and gender",
    "ENVIRONMENTAL NON-GOVERNMENTAL ORGANIZATIONS": "observer: environmental NGOs",
    "ENGOs": "observer: environmental NGOs",
    "CLIMATE ACTION NETWORK": "observer: environmental NGOs",
    "CAN": "observer: environmental NGOs",
    "BUSINESS AND INDUSTRY NON-GOVERNMENTAL ORGANIZATIONS": "observer: business and industry NGOs",
    "BINGOs": "observer: business and industry NGOs",
    "TRADE UNION NON-GOVERNMENTAL ORGANIZATIONS": "observer: trade union NGOs",
    "TUNGOs": "observer: trade union NGOs",
    "RESEARCH AND INDEPENDENT NON-GOVERNMENTAL ORGANIZATIONS": "observer: research NGOs",
    "RINGOs": "observer: research NGOs",
    "LOCAL GOVERNMENTS AND MUNICIPAL AUTHORITIES": "observer: local governments",
    "LGMA": "observer: local governments",
    "FARMERS": "observer: farmers",
}

ACTS = {
    "delay": (
        r"postpon(?:e|es|ed|ing|ement)",
        r"defer(?:s|red|ring|ral)?",
        r"delay(?:s|ed|ing)?",
        r"premature",
        r"more time",
        r"next session",
        r"future session",
        r"rule 16",
        r"not ready",
        r"could not agree",
    ),
    "oppose": (
        r"oppos(?:e|es|ed|ing)",
        r"object(?:s|ed|ing)",
        r"reject(?:s|ed|ing)?",
        r"could not accept",
        r"cannot accept",
        r"caution(?:s|ed|ing) against",
        r"delet(?:e|es|ed|ing|ion|ions)",
        r"remov(?:e|es|ed|ing|al)",
        r"bracket(?:s|ed|ing)?",
        r"red ?lines?",
        r"no mandate",
        r"outside the mandate",
        r"beyond the mandate",
    ),
    "insist": (
        r"insist(?:s|ed|ing)?",
        r"stress(?:es|ed|ing)",
        r"underscor(?:e|es|ed|ing)",
        r"emphasi[sz](?:e|es|ed|ing)",
        r"urg(?:e|es|ed|ing)",
        r"call(?:s|ed|ing)? for",
        r"demand(?:s|ed|ing)?",
        r"propos(?:e|es|ed|ing)",
        r"prefer(?:s|red|ring)?",
    ),
}
ACT_RE = {
    act: re.compile(r"\b(?:" + "|".join(terms) + r")\b", re.IGNORECASE)
    for act, terms in ACTS.items()
}

# The four negotiating texts with energy units (wording.py run of 2027-01-02), by chain. There
# were five until "tripling" left the renewables list that day: the adaptation goal text (16177)
# held only "tripling adaptation finance" and fell out by the same rule (decision log).
TEXTS = {
    "16184": ("mitigation work programme", "mitigation ambition and implementation", "MWP"),
    "16185": ("just transition", "JTWP"),
    "16186": ("response measures",),
    # "Presidency consultations" was on this list and taken off after the first run: it is the
    # Bulletin's section for several other items too (decision log, 2027-01-02)
    "16308": ("Antalya Pact", "cover decision", "Presidency-led"),
}

DATE = re.compile(
    r"\b(?:Mon|Tues|Wednes|Thurs|Fri|Satur|Sun)day,\s+(\d{1,2})\s+([A-Z][a-z]+)\s+(20\d\d)\b"
)
ISSUE = re.compile(r"Vol\.\s*(\d+)\s*No\.\s*(\d+)")
CAPS_WORD = r"[A-ZÀ-Þ][A-ZÀ-Þ0-9’'./-]*[A-ZÀ-Þ0-9]"
CAPS_RUN = re.compile(rf"\b{CAPS_WORD}(?:\s+(?:(?:AND|OF|THE|FOR)\s+)*{CAPS_WORD})*(?:s\b)?")
SENTENCE = re.compile(r"(?<=[.!?])[”\"]?\s+(?=[A-Z“\"])")
MARKS = (
    "the actor did the act (yes / no / unsure)",
    "for / against / neither (energy measures)",
    "note",
)


def _style(span: dict) -> str:
    font = span.get("font", "")
    if not font.startswith("Times"):
        # the summary issue sets the bullets of an outcome in another face; they are running text
        return "bullet" if span.get("text", "").startswith("•") else "other"
    if "Bold" in font and "Ital" in font:
        # bold italic at body size is a run-in heading ("Final Outcome:"), larger is a section
        return "section" if float(span.get("size", 0)) > 10.5 else "bold"
    if "Bold" in font:
        return "bold"
    return "body"


def pdf_lines(path: Path) -> list[dict]:
    """Lines of one issue in reading order, each with its page, left edge and spans by style."""
    doc = pymupdf.open(path)
    out = []
    for pno, page in enumerate(doc, start=1):
        for block in page.get_text("dict").get("blocks", []):
            for ln in block.get("lines", []):
                spans = [
                    (s.get("text", ""), _style(s), round(float(s.get("size", 0)), 1))
                    for s in ln.get("spans", [])
                ]
                if "".join(t for t, _, _ in spans).strip():
                    out.append({"page": pno, "x": float(ln["bbox"][0]), "spans": spans})
    doc.close()
    return out


def _day(match: re.Match) -> str:
    try:
        parsed = datetime.strptime(" ".join(match.groups()), "%d %B %Y")
    except ValueError:
        return ""
    return parsed.date().isoformat()


def masthead(lines: list[dict]) -> dict:
    """Issue number, date of issue and day reported, from the first page. A daily issue prints
    two dates: its own, and below it the day it reports. Where only one is found the day reported
    is left empty (the summary issue covers the whole meeting)."""
    first = [ln for ln in lines if ln["page"] == 1]
    text = " ".join("".join(t for t, _, _ in ln["spans"]) for ln in first)
    issue = ISSUE.search(text)
    days = []
    for ln in first:
        found = DATE.search("".join(t for t, _, _ in ln["spans"]))
        if found and _day(found):
            days.append((ln["spans"][0][1], _day(found)))
    issued = next((d for style, d in days if style == "other"), "")
    reported = next((d for style, d in days if style == "bold"), "")
    return {
        "issue": f"Vol. {issue.group(1)} No. {issue.group(2)}" if issue else "",
        "issue_date": issued,
        "day_reported": reported if issued else "",
    }


def _join(parts: list[str]) -> str:
    text = ""
    for part in parts:
        part = part.strip()
        if not part:
            continue
        if text.endswith("-") and not text.endswith(" -"):
            text += part  # a word broken at the line end keeps its hyphen: "capacity-building"
        else:
            text += (" " if text else "") + part
    return re.sub(r"\s+", " ", text)


def paragraphs(lines: list[dict]) -> list[dict]:
    """Paragraphs of the running text. A section heading (bold italic) and an item heading (bold,
    run in at the start of a paragraph and ending in a colon) are carried on every paragraph that
    follows them. Lines in another face (masthead, colophon, page head) are left out."""
    edges: dict[tuple[int, int], float] = {}
    for ln in lines:
        if ln["spans"][0][1] in ("body", "bold", "bullet"):
            key = (ln["page"], int(ln["x"] >= COLUMN_SPLIT))
            edges[key] = min(edges.get(key, ln["x"]), ln["x"])
    out: list[dict] = []
    section, item = "", ""
    section_parts: list[str] = []
    current: dict | None = None

    def close() -> None:
        nonlocal current
        if current is not None:
            head = _join(current.pop("head"))
            text = _join(current.pop("parts"))
            if head.startswith(OUTCOME):
                text = f"{head} {text}".strip()  # an outcome belongs to the item above it
            elif head:
                current["item"] = head.rstrip(":").strip()
            if text:
                current["text"] = text
                out.append(current)
        current = None

    for ln in lines:
        styles = {style for text, style, _ in ln["spans"] if text.strip()}
        if styles == {"other"} or not styles:
            continue
        if styles <= {"section", "other"}:
            if _join([t for t, s, _ in ln["spans"] if s == "section"]) == PAGE_HEAD:
                continue  # the running head of a page; the paragraph goes on below it
            close()
            section_parts.append("".join(t for t, s, _ in ln["spans"] if s == "section"))
            continue
        if section_parts:
            section, item = _join(section_parts), ""
            section_parts = []
        if styles == {"bold"} and max(z for _, _, z in ln["spans"]) > 10.5:
            close()  # a title line of the front page, not running text
            continue
        key = (ln["page"], int(ln["x"] >= COLUMN_SPLIT))
        indented = ln["x"] - edges.get(key, ln["x"]) > INDENT
        bullet = "bullet" in styles
        heading = ln["spans"][0][1] == "bold"
        inside_bullet = current is not None and current["bullet"] and not bullet and not heading
        if (indented and not inside_bullet) or bullet or current is None:
            close()
            if out and out[-1]["section"] == section:
                item = out[-1]["item"]
            current = {
                "page": ln["page"],
                "section": section,
                "item": item,
                "head": [],
                "parts": [],
                "heading_open": True,
                "bullet": bullet,
            }
        for text, style, _ in ln["spans"]:
            if style == "other":
                continue
            if style == "bold" and current["heading_open"] and not current["parts"]:
                current["head"].append(text)
                if text.rstrip().endswith(":"):
                    current["heading_open"] = False
            else:
                if text.strip():
                    current["heading_open"] = False
                current["parts"].append(text)
    close()
    for n, para in enumerate(out, start=1):
        para.pop("heading_open", None)
        para.pop("bullet", None)
        para["para"] = n
    return out


def sentences(text: str) -> list[str]:
    return [s.strip() for s in SENTENCE.split(text) if s.strip()]


def aliases(parties: list[str]) -> dict[str, str]:
    """Every name the Bulletin may print in capitals -> the actor it stands for."""
    table = {name.upper(): name for name in parties}
    for name in parties:  # "Bolivia (Plurinational State of)" is printed as BOLIVIA
        short = re.sub(r"\s*\(.*?\)", "", name).strip()
        table.setdefault(short.upper(), name)
        table.setdefault(short.upper().replace("'", "’"), name)
    table.update(PARTY_ALIASES)
    table.update(OBSERVERS)
    table.update({k: f"group: {v}" for k, v in GROUP_ALIASES.items()})
    table.update({k: f"group: {v}" for k, v in OTHER_GROUPS.items()})
    return table


def _finder(table: dict[str, str]) -> re.Pattern:
    names = sorted(table, key=len, reverse=True)
    return re.compile(r"(?<![\w’'-])(?:" + "|".join(re.escape(n) for n in names) + r")(?![\w-])")


def actors(text: str, table: dict[str, str], finder: re.Pattern) -> tuple[list[str], list[str]]:
    """(actors named in capitals, runs of capitals that no list resolves). Case counts: "Finland"
    after a co-facilitator's name is not an actor, "FINLAND" is."""
    found: list[str] = []
    rest = text
    for match in finder.finditer(text):
        actor = table[match.group(0)]
        if actor not in found:
            found.append(actor)
    rest = finder.sub(" ; ", rest)
    unresolved = [m.group(0) for m in CAPS_RUN.finditer(rest) if len(m.group(0)) > 2]
    return found, unresolved


def acts(text: str) -> dict[str, str]:
    return {
        act: "; ".join(sorted({m.group(0).lower() for m in pattern.finditer(text)}))
        for act, pattern in ACT_RE.items()
    }


def which_text(*places: str) -> str:
    """Chains of the four texts named in any of ``places`` (heading, paragraph)."""
    found = []
    for chain, names in TEXTS.items():
        for name in names:
            flags = 0 if name.isupper() else re.IGNORECASE
            if any(re.search(rf"\b{re.escape(name)}\b", place, flags) for place in places):
                found.append(chain)
                break
    return "; ".join(found)


def passages(issues: list[dict], table: dict[str, str]) -> tuple[pd.DataFrame, Counter]:
    """One row per sentence of every issue. ``issues``: dicts with file, issue, issue_date,
    day_reported and paragraphs."""
    finder = _finder(table)
    rows = []
    loose: Counter = Counter()
    for issue in issues:
        for para in issue["paragraphs"]:
            heading = f"{para['section']} | {para['item']}"
            in_heading = which_text(heading)
            in_para = which_text(para["text"])
            para_actors, _ = actors(para["text"], table, finder)
            for n, sentence in enumerate(sentences(para["text"]), start=1):
                named, unresolved = actors(sentence, table, finder)
                loose.update(unresolved)
                rows.append(
                    {
                        "file": issue["file"],
                        "issue": issue["issue"],
                        "day_reported": issue["day_reported"],
                        "page": para["page"],
                        "para": para["para"],
                        "sentence": n,
                        "section": para["section"],
                        "item": para["item"],
                        "text": sentence,
                        "actors": "; ".join(named),
                        "paragraph_actors": "; ".join(para_actors),
                        **acts(sentence),
                        "topic": wording.topic(sentence),
                        "paragraph_topic": wording.topic(para["text"]),
                        "text_in_heading": in_heading,
                        "text_in_paragraph": in_para,
                    }
                )
    return pd.DataFrame(rows), loose


def _split(value: str) -> list[str]:
    return [v.strip() for v in str(value or "").split(";") if v.strip()]


def actor_table(
    sent: pd.DataFrame,
    eu: list[str],
    energy: pd.DataFrame | None,
    members: dict[str, list[str]] | None = None,
) -> pd.DataFrame:
    """One row per actor named at least once in a daily issue. The summary issue retells the
    daily ones, so its sentences are counted apart (``summary_issue_sentences``) and are in no
    other column. ``energy_sentences`` are sentences with a renewables
    or fossil term. The act columns count energy sentences that also hold a word of that list; they
    do not say the actor did the act. Tier columns are the part one report table, copied: a
    Party's own delegation, and for an approved group the sum over its members' delegations
    (``delegation: members`` says how many; a Party in two groups is in both sums)."""
    rows: dict[str, Counter] = {}
    summary = sent[sent["day_reported"] == ""]
    sent = sent[sent["day_reported"] != ""]
    in_summary: Counter = Counter()
    for value in summary["actors"]:
        in_summary.update(_split(value))
    for record in sent.to_dict("records"):
        for actor in _split(record["actors"]):
            tally = rows.setdefault(actor, Counter())
            tally["sentences"] += 1
            if record["topic"]:
                tally["energy_sentences"] += 1
                for act in ACTS:
                    tally[f"energy_{act}"] += bool(record[act])
            if record["text_in_heading"]:
                tally["sentences_on_the_energy_texts"] += 1
    issues = {
        actor: sent.loc[sent["actors"].map(lambda v, a=actor: a in _split(v)), "file"].nunique()
        for actor in rows
    }
    columns = ["sentences", "energy_sentences", *[f"energy_{a}" for a in ACTS]]
    columns.append("sentences_on_the_energy_texts")
    out = []
    eu_actors = set(eu) | {"group: EU"}
    tiers = energy.set_index("delegation") if energy is not None else None
    for actor, tally in rows.items():
        row = {"actor": actor, "eu": actor in eu_actors, "issues": issues[actor]}
        row.update({c: int(tally[c]) for c in columns})
        row["summary_issue_sentences"] = int(in_summary[actor])
        if tiers is not None:
            group = actor.removeprefix("group: ") if actor.startswith("group: ") else ""
            names = (members or {}).get(group, []) if group else [actor]
            held = [n for n in names if n in tiers.index]
            row["delegation: members"] = len(held) if group else ""
            for col in tiers.columns:
                row[f"delegation: {col}"] = int(tiers.loc[held, col].sum()) if held else ""
        out.append(row)
    table = pd.DataFrame(out)
    return table.sort_values(["sentences", "actor"], ascending=[False, True], ignore_index=True)


def text_steps(sent: pd.DataFrame, changes: pd.DataFrame, docs: pd.DataFrame) -> pd.DataFrame:
    """For every version step of the four texts: the sentences under a heading that names the
    text, reported on a day from the older version's date to the newer's, and who they name.
    ``sentences_on_the_text_all_days`` counts the daily issues' sentences under that heading on
    any day: much of the talk on a text is reported before the first version held.
    What was reported in the room while the text changed; not who wrote a change."""
    when = docs.set_index("id")["publicationDate"].astype(str).str[:10]
    steps = changes[changes["chain"].astype(str).isin(TEXTS)][
        ["chain", "from_id", "to_id", "from_symbol", "to_symbol"]
    ].drop_duplicates()
    dated = sent[sent["day_reported"] != ""]
    rows = []
    for step in steps.to_dict("records"):
        chain = str(step["chain"])
        start, end = when.get(step["from_id"], ""), when.get(step["to_id"], "")
        on_text = dated[dated["text_in_heading"].map(lambda v, c=chain: c in _split(v))]
        window = on_text[(on_text["day_reported"] >= start) & (on_text["day_reported"] <= end)]
        named: Counter = Counter()
        for value in window["actors"]:
            named.update(_split(value))
        rows.append(
            {
                **step,
                "text": TEXTS[chain][0],
                "from_date": start,
                "to_date": end,
                "sentences_on_the_text_all_days": len(on_text),
                "sentences_reported": len(window),
                "with_an_actor": int((window["actors"] != "").sum()),
                "energy_sentences": int((window["topic"] != "").sum()),
                **{act: int((window[act] != "").sum()) for act in ACTS},
                "actors_named": "; ".join(f"{a} ({n})" for a, n in named.most_common()),
            }
        )
    return pd.DataFrame(rows)


def flags(sent: pd.DataFrame) -> pd.DataFrame:
    """The sheet for a person: sentences that name an actor and have a topic or stand under one of
    the four texts."""
    keep = (sent["actors"] != "") & ((sent["topic"] != "") | (sent["text_in_heading"] != ""))
    sheet = sent[keep].copy()
    for mark in MARKS:
        sheet[mark] = ""
    return sheet.reset_index(drop=True)


def run(study: Path) -> dict:
    out_root = study / "data" / "processed" / "proceedings"
    folder = study / FOLDER
    files = sorted(folder.glob("*.pdf"))
    if not files:
        raise SystemExit(f"no saved Bulletin issue in {FOLDER}")
    delegates = pd.read_csv(study / "data/processed/delegates.csv", usecols=["state", "badge"])
    parties = set(delegates.loc[delegates["badge"].isin(["Party", "Party overflow"]), "state"])
    group_table = group_statements.approved(pd.read_csv(study / groups.OUT))
    parties |= set(group_table["member"])
    table = aliases(sorted(parties))

    issues, sources = [], []
    for path in files:
        lines = pdf_lines(path)
        head = masthead(lines)
        paras = paragraphs(lines)
        issues.append({"file": path.name, **head, "paragraphs": paras})
        sources.append(
            {
                "file": path.name,
                **head,
                "address": "not recorded (the issue prints only the meeting's page)",
                "saved_by": "by hand (decision log, 2026-12-09)",
                "saved": date.fromtimestamp(path.stat().st_mtime).isoformat(),
                "pages": max((ln["page"] for ln in lines), default=0),
                "paragraphs": len(paras),
            }
        )
    sent, loose = passages(issues, table)
    sent.to_parquet(out_root / "enb-passages.parquet", index=False)
    pd.DataFrame(sources).to_csv(out_root / "enb-sources.csv", index=False)
    pd.DataFrame(loose.most_common(), columns=["capitals", "times"]).to_csv(
        out_root / "enb-unresolved.csv", index=False
    )
    sheet = flags(sent)
    written = readercopy.write(sheet, out_root / "enb-flags.xlsx")
    eu = sorted(group_table.loc[group_table["group"] == "EU", "member"])
    energy_path = study / "data/tables/energy_by_delegation_badge.csv"
    who = actor_table(
        sent,
        eu,
        pd.read_csv(energy_path) if energy_path.exists() else None,
        {g: sorted(rows["member"]) for g, rows in group_table.groupby("group")},
    )
    who.to_csv(out_root / "enb-actors.csv", index=False)
    steps = text_steps(
        sent,
        pd.read_parquet(out_root / "changes.parquet"),
        pd.read_parquet(out_root / "documents.parquet"),
    )
    steps.to_csv(out_root / "enb-text-steps.csv", index=False)
    named = sent[sent["actors"] != ""]
    return {
        "issues": len(files),
        "issues_with_a_day_reported": int(sum(bool(s["day_reported"]) for s in sources)),
        "paragraphs": int(sum(s["paragraphs"] for s in sources)),
        "sentences": len(sent),
        "sentences_naming_an_actor": len(named),
        "actors_named": len(who),
        "energy_sentences": int((sent["topic"] != "").sum()),
        "energy_sentences_naming_an_actor": int((named["topic"] != "").sum()),
        "sentences_on_the_sheet": len(sheet),
        "unresolved_runs_of_capitals": len(loose),
        "version_steps": len(steps),
        "cells_cut": written["cells_cut"] if isinstance(written, dict) else 0,
        "rules": RULES_STATUS,
    }
