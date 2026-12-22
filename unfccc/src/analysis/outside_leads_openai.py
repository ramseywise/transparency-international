"""Leads from an outside model (OpenAI, run by Ramsey; model and run date not recorded) on the review lists.

Rule (decisions.md, 2026-12-03): an outside model's finding enters the tables only where the cited page
supports it, in its own columns, labelled unverified, never over this study's result.

    parse  -> data/processed/outside_leads_openai.csv and a URL list for `rag fetch`
    check  -> adds, per row, whether each cited page was saved and whether it names the organisation

Run from unfccc/:
    PYTHONPATH=src:../src uv run python -I -m analysis.outside_leads_openai parse
    PYTHONPATH=src:../src uv run python -I -m analysis.outside_leads_openai check
"""
import csv
import io
import json
import re
import sys
import unicodedata
from pathlib import Path

import pandas as pd

RAW = Path("data/raw/outside-model-openai-review-2026-12-04.md")
OUT = Path("data/processed/outside_leads_openai.csv")
URLS = Path("data/processed/outside_leads_openai_urls.txt")
LIB = Path("literature")
FIELDS = ["org", "kind", "energy", "evidence"]


def parse_text(text: str) -> pd.DataFrame:
    """Records come as CSV lines or as Python-style tuples spread over lines; short records are padded."""
    rows, buf, block = [], None, -1
    for line in text.splitlines():
        s = line.strip()
        if s == ",".join(FIELDS):
            block += 1
        elif s == "(":
            buf = []
        elif s.startswith(")") and buf is not None:
            rows.append((block, buf))
            buf = None
        elif buf is not None:
            buf += re.findall(r'"((?:[^"]|"")*)"', s)
        elif s.startswith('"'):
            rows.append((block, next(csv.reader(io.StringIO(s)))))
    recs = [dict(block=b, **dict(zip(FIELDS, (v + [""] * 4)[:4]))) for b, v in rows]
    o = pd.DataFrame(recs)
    o["kind_lead"] = o.kind.str.extract(r"^(Civil society|Commercial|Public|Other|Unknown)", expand=False).fillna("Unknown")
    e = o.energy.str.casefold()
    o["energy_lead"] = "unknown"
    o.loc[e.str.startswith("none"), "energy_lead"] = "none identified"
    o.loc[e.str.startswith("renewable"), "energy_lead"] = "renewables"
    o.loc[e.str.startswith("fossil tier 3"), "energy_lead"] = "fossil tier 3"
    o.loc[e.str.match(r"fossil tier [12]"), "energy_lead"] = "fossil tier 1 or 2"
    o.loc[e.str.startswith("both"), "energy_lead"] = "both"
    o["urls"] = o.evidence.apply(lambda x: [u.strip() for u in x.split("|") if u.strip().startswith("http")])
    o["search_not_run"] = o.kind.str.contains("did not execute|source file was missing", case=False)
    return o


def key(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s).casefold())
    return re.sub(r"[^a-z0-9]", "", "".join(c for c in s if not unicodedata.combining(c)))


def name_forms(org: str) -> list[str]:
    """The name, its bracketed acronym and the name without the bracket; forms under 3 letters are dropped."""
    forms = {org, re.sub(r"\([^()]*\)", "", org)} | set(re.findall(r"\(([^()]+)\)", org))
    return [k for k in {key(f) for f in forms} if len(k) >= 3]


def page_names_org(text: str, org: str) -> bool:
    t = key(text)
    return any(f in t for f in name_forms(org))


def check(o: pd.DataFrame) -> pd.DataFrame:
    from web.pages import html_text
    saved = {}
    for line in (LIB / "fetch-log.jsonl").read_text().splitlines():
        r = json.loads(line)
        if r.get("path") and r.get("url"):
            saved[r["url"]] = r
    res = []
    for org, urls in zip(o.org, o.urls):
        got, named, when = [], [], []
        for u in urls:
            r = saved.get(u)
            if not r:
                continue
            p = Path(r["path"]) if Path(r["path"]).is_absolute() else LIB / r["path"]
            if not p.exists():
                p = LIB / "raw/pages" / Path(r["path"]).name
            if not p.exists():
                continue
            raw = p.read_text(errors="ignore") if p.suffix in (".html", ".htm", ".txt") else ""
            if p.suffix == ".pdf":
                import pypdf
                raw = " ".join((pg.extract_text() or "") for pg in pypdf.PdfReader(p).pages[:30])
            text = html_text(raw)[0] if p.suffix in (".html", ".htm") else raw
            got.append(u)
            when.append(r.get("retrieved", ""))
            if page_names_org(text, org):
                named.append(u)
        res.append(dict(pages_saved=len(got), pages_naming_org=len(named), page_naming_org=(named or [""])[0],
                        retrieved=(when or [""])[0]))
    o = pd.concat([o.reset_index(drop=True), pd.DataFrame(res)], axis=1)
    o["status"] = "no page cited"
    o.loc[o.urls.str.len() > 0, "status"] = "page not saved"
    o.loc[o.pages_saved > 0, "status"] = "page saved, organisation not named on it"
    o.loc[o.pages_naming_org > 0, "status"] = "page names the organisation (label unverified)"
    return o


def main(step: str) -> None:
    if step == "parse":
        o = parse_text(RAW.read_text())
        o.to_csv(OUT, index=False)
        URLS.write_text("\n".join(sorted({u for us in o.urls for u in us})) + "\n")
        print(len(o), "rows;", o.org.nunique(), "organisations;", sum(len(u) for u in o.urls), "URLs")
        print(pd.crosstab(o.kind_lead, o.energy_lead, margins=True).to_string())
    else:
        o = parse_text(RAW.read_text())
        o = check(o)
        o.to_csv(OUT, index=False)
        print(o.status.value_counts().to_string())


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "parse")
