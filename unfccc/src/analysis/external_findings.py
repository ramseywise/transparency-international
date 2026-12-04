"""Fossil and renewable findings made by an outside model (OpenAI chats, pasted by Ramsey on
2026-12-02), read into one table and kept beside our own labels (rule 5), never over them.

Ramsey, 2026-12-03: "if OpenAI found a link, then let's go with them ... provide the evidence
with a URL for where this is mentioned". So:

  - a finding WITH a web address is taken as a provisional fossil or renewable link for the
    organisation, marked as an outside model's finding (not made under the codebook, not checked
    by an expert);
  - a finding WITHOUT a web address is a lead only: listed, applied nowhere (rule 2);
  - "no direct fossil activity established" is not imported: not finding is not a negative
    (rule 4);
  - each address is re-opened by the citation-checker; the result is in URL_CHECK. The fossil
    side and the renewable side are checked apart: a side is applied only where the page was
    opened and supports that side. A page that does not support it, or could not be opened, leaves
    the finding a lead (rule 2).

The tier is OpenAI's where it gave one (F1, F2a, F2b). Where it only said "direct operational
link", a tier is proposed from its own activity words (PROPOSE below), low confidence.

    PYTHONPATH=src uv run python -I -m analysis.external_findings
"""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "outputs" / "final"
WORKBOOK = ROOT / "docs" / "COP31_chat_recovered_evidence_workbook.xlsx"
SIMPLE = ROOT / "docs" / "COP31_simple_delegation_delegate_org_kind_energy_citation (1).csv"
URL_CHECK = ROOT / "data" / "processed" / "external-findings" / "url_check.json"
TABLE = OUT / "external_findings_PROVISIONAL.csv"
SOURCE = "outside model (OpenAI chat, pasted 2026-12-02), not expert-checked"
COLS = ("org_fossil_external", "org_renewable_external", "org_external_url",
        "org_external_quote", "org_external_check", "org_external_source")

TIER = {"Fossil link identified (F1)": "tier_1", "Fossil link identified (F2a)": "tier_2A",
        "Fossil link identified (F2b)": "tier_2B"}
FOSSIL_WORDS = ("Fossil and renewable activity", "Fossil activity / infrastructure")
RENEW_WORDS = ("Renewable activity", "Fossil and renewable activity")
FOSSIL_STATUS = ("direct operational link", "present",
                 "fossil-sector research/support; tier not assigned")
OPEN = "tier not assigned"
# a tier proposed from OpenAI's own activity words, first match wins (assistant's reading of the
# codebook tiers: 1 = producing, refining, carrying or trading the fuel is the business;
# 2 = a utility that supplies or burns it). Low confidence; "research" proposes nothing.
PROPOSE = (
    (r"research", ""),
    (r"explor|extract|upstream|refin|coal mining|lignite|petroleum gas processing|"
     r"lng and trades|sources natural gas|gas; lng; power trading", "tier_1"),
    (r"gas distribution|gas transmission|gas transport|lng terminal|thermal power", "tier_2A"),
)
LEGAL = r"\b(s\.?\s?p\.?\s?a\.?|se|llc|pjsc|mmc|oyj|oy|kft\.?|ag|sa|s\.a\.|ltd|limited|jsc|co\.?|inc\.?)\b"


def key(name: str) -> str:
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\(.*?\)", " ", s)
    return re.sub(r"[^a-z0-9]+", " ", re.sub(LEGAL, " ", s)).strip()


def _delegation(d: str) -> str:
    return re.sub(r"\s*\(.*?\)", "", d).replace("’", "'").strip()


def proposed_tier(text: str) -> str:
    low = text.lower()
    return next((t for pat, t in PROPOSE if re.search(pat, low)), "")


def load(workbook: Path = WORKBOOK, simple: Path = SIMPLE) -> pd.DataFrame:
    """One row per organisation named with a fossil or renewable link, from both files."""
    rows: dict[tuple, dict] = {}

    def row(delegation, org):
        k = (_delegation(delegation), key(org.split(" / ")[-1]))
        return rows.setdefault(k, {
            "delegation": k[0], "external_name": org, "fossil": "", "renewable": "",
            "activity": "", "urls": [], "quote": "", "files": []})

    if simple.exists():
        s = pd.read_csv(simple, dtype=str).fillna("")
        for r in s.itertuples():
            fossil = TIER.get(r.energy, OPEN if r.energy in FOSSIL_WORDS else "")
            renew = r.energy in RENEW_WORDS
            if not fossil and not renew:
                continue
            e = row(r.delegation, r.org)
            if fossil and e["fossil"] in ("", OPEN):
                e["fossil"] = fossil
            e["renewable"] = "yes" if renew else e["renewable"]
            if r.citation and r.citation not in e["urls"]:
                e["urls"].append(r.citation)
            if simple.name not in e["files"]:
                e["files"].append(simple.name)
    if workbook.exists():
        w = pd.read_excel(workbook, sheet_name="Existing evidence 511", dtype=str).fillna("")
        for r in w.itertuples():
            fossil = r.fossil_link_status in FOSSIL_STATUS
            renew = r.renewable_link_status.startswith("present")
            if not fossil and not renew:
                continue
            e = row(r.country_or_delegation, r.home_organisation_as_recorded)
            e["fossil"] = e["fossil"] or (OPEN if fossil else "")
            e["renewable"] = "yes" if renew else e["renewable"]
            e["activity"] = r.sector
            if r.evidence_source_url:   # the page OpenAI quoted from goes first
                e["urls"] = [r.evidence_source_url] + [
                    u for u in e["urls"] if u != r.evidence_source_url]
                e["quote"] = r.evidence_quote_or_excerpt
            if workbook.name not in e["files"]:
                e["files"].append(workbook.name)
    out = pd.DataFrame(rows.values())
    if out.empty:
        return out
    out["proposed_tier"] = [
        proposed_tier(f"{a} {q}") if f == OPEN else "" for f, a, q in
        zip(out["fossil"], out["activity"], out["quote"])]
    return out


def leads(workbook: Path = WORKBOOK) -> pd.DataFrame:
    """The 'recovered chat findings': a summary of a chat with no address and no excerpt."""
    if not workbook.exists():
        return pd.DataFrame()
    return pd.read_excel(workbook, sheet_name="Recovered chat findings", dtype=str).fillna("")


def checks(path: Path = URL_CHECK) -> dict:
    return json.loads(path.read_text()) if path.exists() else {}


def match(found: pd.DataFrame, orgs: pd.DataFrame) -> pd.DataFrame:
    """One row per (finding, our organisation row). Same delegation; the names agree once legal
    forms are dropped, or every word of one name is in the other."""
    if found.empty:
        return found.assign(organisation="", case="", our_delegation="")
    ours: dict[str, list] = {}
    for r in orgs[["delegation", "organisation", "case"]].fillna("").itertuples():
        ours.setdefault(r.delegation.replace("’", "'"), []).append(
            (set(key(r.organisation).split()), r.organisation, r.case, r.delegation))
    out = []
    for f in found.to_dict("records"):
        names = {frozenset(key(n).split()) for n in f["external_name"].split(" / ")} - {frozenset()}
        # our name inside theirs counts only from two words up ("Oman" is not "Jindal Steel Oman")
        # "United Kingdom" is our "United Kingdom of Great Britain and Northern Ireland"
        rows = ours.get(f["delegation"]) or [x for d, v in ours.items() if f["delegation"]
                                             and d.startswith(f["delegation"] + " ") for x in v]
        hits = [(o, c, d) for w, o, c, d in rows
                if w and "@" not in o and any(n <= w or (w <= n and len(w) > 1) for n in names)]
        for o, c, d in hits or [("", "", "")]:
            out.append(f | {"organisation": o, "case": c, "our_delegation": d})
    return pd.DataFrame(out)


GOOD = ("supports", "partly")


def _side(f: dict, done: dict, side: str) -> tuple[str, dict]:
    """(url, check) of the first address whose page the checker opened and found to support
    this side ("fossil" or "renewable") of the finding; ("", {}) without one."""
    for u in f["urls"]:
        c = done.get(f"{f['external_name']}||{u}") or {}
        if c.get("verdict") in GOOD and c.get(f"{side}_supported") == "yes":
            return u, c
    return "", {}


def _other_body(f: dict) -> bool:
    """Our name has words the finding's name lacks ("SOCAR Green"): perhaps a subsidiary, and a
    page about the parent says nothing about it."""
    ours = set(key(f["organisation"]).split())
    return bool(ours) and all(ours - set(key(n).split()) for n in f["external_name"].split(" / "))


def _why(f: dict, done: dict) -> str:
    """Why nothing was applied, from what the checker said of the addresses."""
    if not f["urls"]:
        return "no web address: lead only"
    v = {(done.get(f"{f['external_name']}||{u}") or {}).get("verdict", "not re-opened")
         for u in f["urls"]}
    return ("page does not support the finding" if "does not support" in v or v & set(GOOD) else
            "address could not be opened: lead only" if "could not open" in v else
            "address not re-opened yet: lead only")


def table(orgs: pd.DataFrame, found: pd.DataFrame | None = None,
          done: dict | None = None) -> pd.DataFrame:
    """Every finding, matched to our rows, with what was applied and why."""
    found = load() if found is None else found
    done = checks() if done is None else done
    m = match(found, orgs)
    rows = []
    for f in m.to_dict("records"):
        fu, fc = _side(f, done, "fossil") if f["fossil"] else ("", {})
        ru, rc = _side(f, done, "renewable") if f["renewable"] else ("", {})
        url, c = (fu, fc) if fu else (ru, rc)
        why = ("" if url and f["organisation"] else
               "not in our organisation table" if url else _why(f, done))
        if not why and _other_body(f):
            why = "our name has more words than the finding's (perhaps a subsidiary): lead only"
        if not url and f["urls"]:
            url = f["urls"][0]
            c = done.get(f"{f['external_name']}||{url}") or {}
        tier = f["fossil"] if f["fossil"] != OPEN else (f["proposed_tier"] or OPEN)
        part = [x for x, wanted, got in (("fossil side not supported", f["fossil"], fu),
                                         ("renewable side not supported", f["renewable"], ru))
                if wanted and not got and not why]
        rows.append({
            "delegation": f["our_delegation"] or f["delegation"],
            "organisation": f["organisation"], "case": f["case"],
            "external_name": f["external_name"],
            "external_fossil": f["fossil"], "external_renewable": f["renewable"],
            "proposed_tier": f["proposed_tier"],
            "fossil_applied": f"fossil link: {tier}" if fu and not why else "",
            "renewable_applied": "renewables named" if ru and not why else "",
            "external_activity": f["activity"], "url": url,
            "renewable_url": ru if ru and ru != url else "",
            "other_urls": " | ".join(u for u in f["urls"] if u not in (url, ru)),
            "external_excerpt": f["quote"],
            "url_check": c.get("verdict", "not re-opened" if url else "no address"),
            "url_check_quote": c.get("quote", ""), "url_check_note": c.get("note", ""),
            "not_applied_because": why or "; ".join(part),
            "files": "; ".join(f["files"]), "source": SOURCE})
    return pd.DataFrame(rows)


def columns(orgs: pd.DataFrame, t: pd.DataFrame | None = None) -> pd.DataFrame:
    """COLS on the organisation table: blank except where a finding with an address applies."""
    orgs = orgs.copy()
    for c in COLS:
        orgs[c] = ""
    t = table(orgs) if t is None else t
    if t.empty:
        return orgs
    by = {(r["delegation"], r["organisation"]): r for r in t.to_dict("records")
          if r["fossil_applied"] or r["renewable_applied"]}
    for i, d, o in zip(orgs.index, orgs["delegation"], orgs["organisation"]):
        r = by.get((d, o))
        if r:
            orgs.loc[i, list(COLS)] = [
                r["fossil_applied"], r["renewable_applied"], r["url"],
                r["url_check_quote"] or r["external_excerpt"], r["url_check"], SOURCE]
    return orgs


def write(orgs: pd.DataFrame) -> None:
    t = table(orgs)
    OUT.mkdir(parents=True, exist_ok=True)
    t.to_csv(TABLE, index=False)
    lead = leads()
    lead.to_csv(OUT / "external_leads_no_url_PROVISIONAL.csv", index=False)
    print(len(t), "rows;", t["external_name"].nunique(), "organisations named;",
          (t["fossil_applied"] != "").sum(), "fossil applied;",
          (t["renewable_applied"] != "").sum(), "renewable applied;",
          len(lead), "leads with no address")
    print(t["not_applied_because"].replace("", "applied").value_counts().to_string())
    print(t["url_check"].value_counts().to_string())


def main() -> None:
    write(pd.read_csv(OUT / "organisations_PROVISIONAL.csv", dtype=str).fillna(""))


if __name__ == "__main__":
    main()
