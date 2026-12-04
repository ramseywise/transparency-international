"""Fossil-fuel results for business delegates, in detail. PROVISIONAL.

Takes the organisation table that analysis.final_dataset writes (outputs/final/
organisations_PROVISIONAL.csv), keeps kind business_and_commercial, and opens each case's stored
records (classified/, evidence/, tier3_run.json) to say why each result is what it is:

  tier          which tiers are met, overlapping and as a headline (codebook 5.2: the first met in
                the order 1, 2A, 2B-O, 3; decision 35's version uses 2B-S in place of 2B-O), and the
                "tier 1, any activity" variant
  none found    what the negative rests on: strict N1, or inferred P1/P2 beside an unknown; the
                level and type of the source; which tiers it covers
  unknown       the reason recorded, and what could settle it (code, a decision, or a new search)
  not assessed  why there is no result yet
  renewable     what the records say about renewable energy (F2, 5.2, sector group D35.1R, the
                fuel word "renewables")

Every count is split by codebook version (never pooled) and given as delegates, organisation rows
(an organisation as written within a delegation) and cases (one search record).

infer() applies one existing rule only (5.2 with P1: tiers 2A, 2B-O and 2B-S apply to utilities
alone) and returns values beside the original (rule 5); it never changes a record. No model call,
no web search. Output holds counts only, no names.

Run from unfccc/: PYTHONPATH=src uv run python -I -m analysis.fossil_detail
"""
from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

import pandas as pd

from analysis import all_progress as A
from analysis import sector as S
from analysis import wave_progress as WP

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "data" / "processed" / "draft-codebook"
OUT = ROOT / "outputs" / "final"
ORGS = OUT / "organisations_PROVISIONAL.csv"
BUSINESS = "business_and_commercial"

TIERS = WP.TIERS
SHORT = {"tier_1": "1", "tier_2A": "2A", "tier_2B_O": "2B-O", "tier_2B_S": "2B-S", "tier_3": "3"}
ORDER = {"2B-O": ("tier_1", "tier_2A", "tier_2B_O", "tier_3"),      # codebook 5.2
         "2B-S": ("tier_1", "tier_2A", "tier_2B_S", "tier_3")}      # decision 35
TIER_2 = ("tier_2A", "tier_2B_O", "tier_2B_S")
LEVEL = {1: "A", 2: "B", 3: "C", 4: "D", 5: "E"}
NEGATIVE = ("not_met", "none_established", "no_link")
# NACE groups from analysis.sector where a fossil link is plausible; not a codebook list
FOSSIL_GROUPS = ("B05", "B06", "B06.1", "B06.2", "B09", "B09.1", "C19", "C19.1", "C19.2",
                 "D35.1", "D35.1F", "D35.1N", "D35.2", "D35.3", "G46.81", "H49.5")


# ---------- loading ----------

def load(case: str, base: Path = BASE) -> tuple[dict | None, dict]:
    """(attributes with tier 3 as code set it, evidence record) for one case; None if not
    classified. Same reading as final_dataset.case_entry."""
    m = re.match(r"W(\d+)-", case)
    if not m:
        return None, {}
    f = base / f"wave{m.group(1)}"
    read = lambda p: json.loads(p.read_text()) if p.exists() else None  # noqa: E731
    rec, ev = read(f / "classified" / f"{case}.json"), read(f / "evidence" / f"{case}.json")
    t3 = (read(f / "tier3_run.json") or {}).get("results", {}).get(case)
    attrs = WP.attrs_of(rec)
    return (WP.with_tier3(attrs, t3) if attrs else None), (ev or {})


def sector_rows() -> dict:
    """case -> wave_progress row (sector group, fuels named), for the result waves only."""
    return {r["case"]: r for w in A.waves() for r in WP.rows(w)}


SNAPSHOT = OUT / "organisation_searches_PROVISIONAL.json"
_SNAP: dict = {}


def snapshot(path: Path = SNAPSHOT) -> dict:
    """case -> entry of the consolidated search file, read once per path."""
    if path not in _SNAP:
        data = json.loads(path.read_text()) if path.exists() else {}
        _SNAP[path] = {e["case"]: e for e in data.get("organisations", [])}
    return _SNAP[path]


def snapshot_renewable(case: str, path: Path = SNAPSHOT) -> str:
    """The renewable signal of a case whose wave folder is no longer on disk, from the evidence
    and sector kept in the consolidated search file. Added 2026-12-03: after the wave folders
    were deleted (decisions.md) the signal was computed for the waves on disk only, so it went
    blank for every other searched business. Same words and rules as renewable(); the snapshot
    has no activity text and no tier 1 fuel, so a signal that rested on those alone is not
    recovered. '' when the case is not in the file or was not classified."""
    e = snapshot(path).get(case)
    if not e or not e.get("classified"):
        return ""
    by_tier = (e.get("fossil") or {}).get("by_tier") or {}
    attrs = {t: {"label": (by_tier.get(t) or {}).get("label", "unknown")} for t in TIERS}
    return renewable(attrs, S.columns_from_snapshot(e), {"evidence": e.get("evidence") or []})


def snapshot_load(case: str, path: Path = SNAPSHOT) -> tuple[dict | None, dict, dict]:
    """(attributes, evidence, sector row) of a case whose wave folder is no longer on disk, from
    the consolidated search file, so that an unknown keeps its reason and what could settle it.
    Added 2026-12-03. The file kept the link kind, the five tiers and what code had inferred
    beside them; it did not keep 'tier 1, any activity', the utility flag, the activity text or
    the parent, so those read 'unknown' here and settle() cannot take the branches that rest on
    them. (None, {}, {}) when the case is not in the file or was not classified."""
    e = snapshot(path).get(case)
    f = (e or {}).get("fossil") or {}
    if not e or not e.get("classified") or not f.get("by_tier"):
        return None, {}, {}
    blank = {"label": "unknown"}
    attrs = {t: f["by_tier"].get(t) or dict(blank) for t in TIERS}
    attrs |= {"fossil_link_kind": f.get("link_kind") or dict(blank),
              "tier_1_any_activity": dict(blank), "utility": dict(blank)}
    kept = f.get("inferred_beside_strict")
    if isinstance(kept, dict) and kept:
        attrs["kept_inferred"] = kept
    return attrs, {"evidence": e.get("evidence") or []}, S.columns_from_snapshot(e)


# ---------- question 1: tiers ----------

def met(attrs: dict) -> list[str]:
    """Tiers met on the strict label, in codebook order."""
    return [t for t in TIERS if attrs[t]["label"] == "met"]


def headline(tiers: list[str], version: str = "2B-O") -> str:
    """The first tier met in the headline order (5.2). A body that meets only a tier outside
    the order (2B-S only, under the 2B-O version) has no headline: 'outside this order'."""
    for t in ORDER[version]:
        if t in tiers:
            return SHORT[t]
    return "outside this order" if tiers else ""


def combination(tiers: list[str]) -> str:
    return " + ".join(SHORT[t] for t in tiers)


# ---------- question 2: none found ----------

def _source(ev: dict, url: str | None) -> tuple[str, str]:
    items = [i for i in ev.get("evidence", []) if url and i.get("source_url") == url]
    lv = sorted({i.get("level") for i in items if isinstance(i.get("level"), int)})
    st = sorted({i.get("source_type") or "" for i in items})
    return ("".join(LEVEL[x] for x in lv) or "source not in evidence record",
            ", ".join(s for s in st if s) or "-")


def none_basis(attrs: dict, ev: dict) -> dict:
    """What a 'none found' rests on. basis: 'N1 strict' or 'P1 ...'/'P2 ...' (inferred, beside an
    unknown strict label); level and source_type of the cited source; scope: which of the
    tiers 1, 2A, 2B-O, 2B-S carry a negative; check: why it may not meet its own rule."""
    fl = attrs["fossil_link_kind"]
    four = ("tier_1",) + TIER_2
    if fl["label"] in ("none_established", "no_link"):
        level, st = _source(ev, fl.get("source_url"))
        neg = [t for t in four if attrs[t]["label"] in NEGATIVE]
        return {"basis": f"{fl.get('rule') or '?'} strict", "level": level, "source_type": st,
                "scope": _scope(neg), "check": "" if level[:1] in ("A", "B") else
                "5.4 needs level A or B"}
    inf = [(t, attrs[t].get("inferred")) for t in TIERS + ("fossil_link_kind",)]
    inf = [(t, i) for t, i in inf if i and i.get("label") in NEGATIVE]
    if not inf:
        return {"basis": "", "level": "", "source_type": "", "scope": "", "check": ""}
    first = inf[0][1]
    level, st = _source(ev, first.get("source_url"))
    rule = first.get("rule") or "?"
    neg = [t for t, _ in inf if t in four]
    check = ""
    if rule == "P1" and st != "registry":
        check = "P1 needs a founding law or government register; source is " + st
    return {"basis": f"{rule} {first.get('basis') or ''}".strip(), "level": level,
            "source_type": st, "scope": _scope(neg), "check": check}


def _scope(neg: list[str]) -> str:
    four = ("tier_1",) + TIER_2
    if set(four) <= set(neg):
        return "tiers 1, 2A, 2B-O, 2B-S"
    if set(TIER_2) <= set(neg) and "tier_1" not in neg:
        return "tier 2 only (tier 1 unknown)"
    return combination(neg) + " only" if neg else "link kind only"


# ---------- question 3: unknown ----------

def unknown_reason(attrs: dict) -> str:
    """The reason on the link kind; where a link kind is set but no tier, say so."""
    fl = attrs["fossil_link_kind"]
    if fl["label"] not in (None, "unknown"):
        t1 = attrs["tier_1"]
        if attrs["tier_1_any_activity"]["label"] == "met":
            return (f"link found ({fl['label']}), tier 1 any activity met, core business "
                    f"{t1.get('unknown_reason') or t1['label']}")
        return f"link found ({fl['label']}), no tier"
    return fl.get("unknown_reason") or "no reason recorded"


def settle(attrs: dict, ev: dict, srow: dict | None) -> str:
    """What could settle an unknown, first match wins. Only 'code:' lines are done by infer();
    the rest need a decision or a new search."""
    a, s = attrs, srow or {}
    reason = unknown_reason(a)
    if infer(a):
        return "code: tiers 2 not met beside (5.2 with P1); tier 1 still open"
    if reason.startswith("link found") and "any activity met" in reason:
        return "decision: tier 1 any activity met, core business not shown (variant only)"
    if "bank table" in reason or "bank table" in str(a["tier_3"].get("unknown_reason")):
        return "decision: tier 3 (bank table) pending"
    if reason == "not assessed by rule":
        return "decision: not assessed by rule (5.3: consultancy, law firm, association)"
    if a["utility"]["label"] == "yes":
        return "search: utility, fuel mix of supply not shown"
    if s.get("sector_group") in FOSSIL_GROUPS:
        return f"search or new rule: sector group {s['sector_group']} in evidence, no tier set"
    code = ((ev.get("activity") or {}).get("code") or {}).get("value")
    if code and s.get("sector_group") not in (None, "", "unknown"):
        return "new rule: register code outside fossil groups, P1 not applied"
    if (ev.get("parent") or {}).get("name"):
        return "search: own activity not shown (parent named; parent tier is a variant only)"
    return f"search: {reason}"


# ---------- question 4: not assessed ----------

def not_assessed(row: dict, has_evidence: bool, classified: bool) -> str:
    if classified:
        return "classified, no fossil label (check)"
    if has_evidence:
        return "evidence stored, not yet classified"
    step = row.get("next_step") or ""
    if step == "person search: employer":
        return "no organisation named: person search needed"
    if step.startswith("organisation search"):
        return "never searched: kind by name rule only"
    return f"other: {step or 'no next step'}"


# ---------- question 5: renewable ----------

# Renewable words in any stored quote or activity text, wider than the plant words of
# analysis.sector (which place a sector) and than its fuel words (which say a plant is run).
# Added 2026-11-30 after the results were seen (decisions.md, PROVISIONAL): of 937 searched
# businesses, 138 had such words and 24 carried a signal. A word says the body names renewables,
# not that it generates them: developers, equipment makers, investors and promoters all match,
# and so does a fossil company that mentions a solar project. Low confidence, for a person.
RENEW_WORDS = re.compile(
    r"renewabl|wind ?(power|energy|farms?|parks?|turbines?)|offshore wind|solar|photovolta"
    r"|hydro ?(power|electric)|geotherm|biomass|bioenerg|biogas|green hydrogen|erneuerbar"
    r"|windkraft|énergies? renouvelables?|éolien|rinnovabil|eolic|renovables?\b|renováve"
    r"|förnybar|fornybar|vedvarende|uusiutuv|tuulivoima|vindkraft", re.I)


def renewable_words(ev: dict | None) -> tuple[str, str]:
    """(word, quote) of the first renewable word in the stored evidence, or ('', '')."""
    for text, _ in S._texts(ev or {}):
        m = RENEW_WORDS.search(text or "")
        if m:
            return m.group(0), text
    return "", ""


def renewable(attrs: dict | None, srow: dict | None, ev: dict | None = None) -> str:
    """The strongest renewable signal in the records, or ''. Only the first line is a label set
    under a codebook rule; the others are words or codes in the evidence."""
    s = srow or {}
    words = "renewables" in str(s.get("fuels_named") or "")
    if attrs and met(attrs) == ["tier_2B_S"]:
        return "2B-S only (5.2: renewable-only utility, supply main activity)"
    if s.get("sector_group") == "D35.1R":
        return "sector group D35.1R (renewable generation)"
    if words:
        fossil = bool(attrs and met(attrs))
        return "renewables named, also a tier met" if fossil else "renewables named, fossil open"
    word, _ = renewable_words(ev)
    if word:
        fossil = bool(attrs and met(attrs))
        return (f"renewable word in evidence ({word.lower()}), "
                + ("also a tier met" if fossil else "fossil open") + "; low, to check")
    return ""


# ---------- proposed results, beside the strict label (rule 5) ----------
# Rules written 2026-11-30 after the results were seen (rule 9; decisions.md, PROVISIONAL, not
# approved). They never change org_fossil_result; they say what a written rule would give, so the
# lead researcher can approve a rule once instead of deciding each case.
#   R-NF  a register code (not a word, not the business type) in a group with no fossil activity,
#         and tiers 2 not met or utility no: tier 1 not met either, so "none found". Not for
#         finance (tier 3 is a separate table), associations (members' industry not recorded),
#         holding or head-office codes (say nothing of the group's activity).
#   R-T1  a fossil extraction or refining group (B05, B06, B09, C19) in the evidence: tier 1
#         candidate. Publication-sensitive (rule 7): each to be confirmed.
#   R-2   a generation group (D35.1) with fossil fuels named in the evidence: tier 2A candidate;
#         with renewables only: 2B-S candidate. Each to be confirmed.
# Added 2026-12-01 (Ramsey: the fossil signal should cover every fossil-relevant sector code;
# decisions.md, PROVISIONAL, not approved):
#   R-T1  also pipeline transport (H49.5) and wholesale of fuels (G46.81): F1 names transporting
#         and wholesale trading. Open question for the lead researcher: B09 (support services to
#         mining) is a service sold to fossil companies, which F1 does not list as tier 1.
#   R-2   also fossil-fired generation by code (D35.1F): tier 2A candidate; gas supply (D35.2):
#         tier 2A candidate (F3 names a gas supplier); steam and heat (D35.3): as D35.1.
NO_FOSSIL_GROUPS = ("10-33", "36-39", "41-43", "45-47", "49-53", "58-60", "61-63", "68", "69-75",
                    "69.1", "70.2", "77-82", "94-96")
T1_GROUPS = ("B05", "B06", "B06.1", "B06.2", "B09", "B09.1", "C19", "C19.1", "C19.2", "G46.81",
             "H49.5")
T2_CODE_GROUPS = ("D35.1F", "D35.2")   # tier 2A candidate from the code alone
GEN_GROUPS = ("D35.1", "D35.3")        # tier 2 candidate only with the fuels named


def propose(attrs: dict, srow: dict | None, settle_line: str) -> dict:
    """{"result", "rule", "confidence", "basis"} a proposed rule would give, or {}."""
    s = srow or {}
    g, basis = s.get("sector_group") or "", s.get("sector_basis") or ""
    fuels = set(filter(None, (f.strip() for f in str(s.get("fuels_named") or "").split(";"))))
    word = s.get("sector_word") or s.get("sector_code") or g
    if (settle_line.startswith(("code:", "new rule:")) and basis == "register code"
            and g in NO_FOSSIL_GROUPS and attrs["tier_1"]["label"] == "unknown"):
        return {"result": "none found", "rule": "R-NF", "confidence": "low",
                "basis": f"register code {s.get('sector_code') or ''} (group {g})".strip()}
    if g in T1_GROUPS:
        return {"result": "tier: tier_1 (candidate)", "rule": "R-T1", "confidence": "low",
                "basis": f"{basis} ({word})"}
    if g in T2_CODE_GROUPS:
        return {"result": "tier: tier_2A (candidate)", "rule": "R-2", "confidence": "low",
                "basis": f"{basis} ({word})"}
    if g in GEN_GROUPS and fuels & {"coal", "oil", "gas", "oil or gas"}:
        return {"result": "tier: tier_2A (candidate)", "rule": "R-2", "confidence": "low",
                "basis": f"{basis} ({word}); fuels named: {'; '.join(sorted(fuels))}"}
    if g in GEN_GROUPS and fuels == {"renewables"}:
        return {"result": "tier: tier_2B_S (candidate)", "rule": "R-2", "confidence": "low",
                "basis": f"{basis} ({word}); fuels named: renewables only"}
    return {}


def queue(settle_line: str, prop: dict) -> str:
    """Where an unknown goes: to the lead researcher (a rule to approve or a decision), or
    still open (a new search, which is not hers to do)."""
    if prop:
        return f"researcher: approve rule {prop['rule']}"
    if settle_line.startswith("decision:"):
        return "researcher: " + settle_line
    if settle_line.startswith("search or new rule:"):
        return "researcher: " + settle_line.replace("search or new rule: ", "rule or search: ")
    return "open: needs a new search (" + settle_line.split(": ", 1)[-1] + ")"


# ---------- inferred values beside the original (rule 5) ----------

def infer(attrs: dict, version: str = "") -> dict:
    """Values code can infer from an existing rule, beside the strict label; {} if none.

    Rule 5.2: tiers 2A, 2B-O and 2B-S apply to utilities alone. Where utility is "no" beside an
    unknown strict label under P1 (S1 from 0.17), P1's own outcome for those tiers is "not
    met", on the same source and no higher confidence. Where utility is "no" on the strict
    label (5.4 evidence, from 0.17), they are "not met" outright. Only tiers whose strict label
    is unknown and that carry no inferred value are filled. Tier 1 is never touched: utility
    "no" says nothing about it, so the overall result stays unknown.
    """
    if attrs.get("kept_inferred"):  # a record read back from the search file (snapshot_load)
        return attrs["kept_inferred"]
    u = attrs.get("utility") or {}
    ui = u.get("inferred") or {}
    if u.get("label") == "no" and version != "0.16":  # 0.16 allowed a register code for "no"
        src = {"rule": "5.2 (S1 no)", "basis": "established", "confidence": u.get("confidence"),
               "source_url": u.get("source_url"), "quote": u.get("quote")}
    elif u.get("label") == "unknown" and ui.get("label") == "no" and ui.get("rule") == "P1":
        conf = ui.get("confidence") if ui.get("confidence") in ("low", "medium") else "medium"
        src = {"rule": "P1 (5.2, utility no)", "basis": ui.get("basis") or "limited_evidence",
               "confidence": conf, "source_url": ui.get("source_url"), "quote": ui.get("quote")}
    else:
        return {}
    return {t: {"label": "not_met", **src, "derived_from": "utility"} for t in TIER_2
            if attrs[t]["label"] == "unknown" and not attrs[t].get("inferred")}


# ---------- per case and the table ----------

def detail(attrs: dict | None, ev: dict, srow: dict | None, row: dict) -> dict:
    """One business organisation row -> its detail fields (what final_dataset can add)."""
    res = row.get("org_fossil_result") or ""
    out = {"section_value": "", "renewable": renewable(attrs, srow, ev), "inferred": {}}
    if not res or attrs is None:
        out["not_assessed"] = not_assessed(row, bool(ev), attrs is not None)
        return out
    tiers = met(attrs)
    out.update(tiers=tiers, headline=headline(tiers, "2B-O"), headline_s=headline(tiers, "2B-S"),
               any_activity=attrs["tier_1_any_activity"]["label"],
               inferred=infer(attrs, row.get("codebook_version", "")))
    if res == "none found":
        out["none"] = none_basis(attrs, ev)
    elif res == "unknown":
        out["unknown"] = unknown_reason(attrs)
        out["settle"] = settle(attrs, ev, srow)
        out["proposed"] = propose(attrs, srow, out["settle"])
        out["queue"] = queue(out["settle"], out["proposed"])
    return out


def business(orgs: pd.DataFrame) -> pd.DataFrame:
    b = orgs[orgs["org_kind"] == BUSINESS].copy()
    b["delegates"] = b["delegates"].astype(int)
    b["codebook_version"] = b["codebook_version"].replace("", "none")
    return b


def table(orgs: pd.DataFrame, srows: dict | None = None, base: Path = BASE) -> pd.DataFrame:
    """Counts by section and category, one line per codebook version."""
    srows = srows if srows is not None else {}
    lines = []
    for row in business(orgs).to_dict("records"):
        case = row.get("case") or ""
        attrs, ev = load(case, base) if case else (None, {})
        srow = srows.get(case)
        if attrs is None and case and base == BASE:
            attrs, ev, srow = snapshot_load(case)
        d = detail(attrs, ev, srow, row)
        if attrs is None and case and base == BASE:
            d["renewable"] = snapshot_renewable(case)
        cats = [("result", row.get("org_fossil_result") or "not yet assessed")]
        for t in d.get("tiers", []):
            cats.append(("tier, overlapping", SHORT[t]))
        if d.get("tiers"):
            cats += [("tier, combination", combination(d["tiers"])),
                     ("tier, headline (1, 2A, 2B-O, 3)", d["headline"]),
                     ("tier, headline (1, 2A, 2B-S, 3)", d["headline_s"])]
        if d.get("any_activity") == "met":
            cats.append(("tier 1 any activity met (variant), by result",
                         row.get("org_fossil_result")))
        if "none" in d:
            n = d["none"]
            cats += [("none found: basis", n["basis"]),
                     ("none found: basis and level", f"{n['basis']}, level {n['level']}, "
                                                     f"{n['source_type']}"),
                     ("none found: scope", n["scope"])]
            if n["check"]:
                cats.append(("none found: check", n["check"]))
        if "unknown" in d:
            cats += [("unknown: reason", d["unknown"]), ("unknown: what could settle it",
                                                         d["settle"])]
        if "not_assessed" in d:
            cats.append(("not assessed: why", d["not_assessed"]))
        if d["renewable"]:
            cats.append(("renewable", d["renewable"]))
        if d["inferred"]:
            cats.append(("code can infer beside (rule 5)",
                         f"{next(iter(d['inferred'].values()))['rule']}: tiers "
                         + ", ".join(SHORT[t] for t in d["inferred"]) + " not met"))
        for sec, cat in cats:
            lines.append({"section": sec, "category": cat, "codebook_version":
                          row["codebook_version"], "delegates": row["delegates"],
                          "case": case, "_row": 1})
    if not lines:
        return pd.DataFrame(columns=["section", "category", "codebook_version", "delegates",
                                     "organisations", "cases"])
    df = pd.DataFrame(lines)
    return (df.groupby(["section", "category", "codebook_version"], sort=True)
            .agg(delegates=("delegates", "sum"), organisations=("_row", "sum"),
                 cases=("case", lambda s: s[s != ""].nunique()))
            .reset_index())


PROPOSED = [
    ("R-A", "A 'none found' needs a negative on tier 1 and the tier 2 flags together; a negative "
            "on tier 2 alone (utility 'no') or tier 1 alone is reported as 'unknown, tier 2 not "
            "met' rather than 'none found' (wave_progress.fossil_key counts any one inferred "
            "'not met' as 'none')."),
    ("R-B", "Which register codes 'leave no room for a fossil fuel activity' (P1): for example "
            "every NACE group outside analysis.sector FOSSIL_RELEVANT and outside 64-66. Not in "
            "the codebook; code applies P1 only where the classifier did."),
    ("R-C", "Whether 'tier 1, any activity' met with core business unknown is shown as its own "
            "line in the tier table (the variant), or stays 'unknown'."),
    ("R-D", "Whether a register code in a fossil group (B05, B06, C19, D35.1F, D35.2, H49.5 ...) "
            "is enough for tier 1 or 2 at low confidence (a positive proxy; publication-"
            "sensitive, rule 7)."),
    ("R-E", "Whether renewable-only utilities are reported as their own group beside 2B-S."),
]


def main() -> None:
    orgs = pd.read_csv(ORGS, dtype=str, keep_default_na=False)
    t = table(orgs, sector_rows())
    out = OUT / "fossil_detail_PROVISIONAL.csv"
    t.to_csv(out, index=False)
    print(out, len(t), "lines")
    tot = t[t.section == "result"].groupby("category").delegates.sum()
    print(tot.to_string())


if __name__ == "__main__":
    main()
