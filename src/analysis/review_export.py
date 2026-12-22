"""Reproducibility folder for the report draft v9 figures: outputs/paper/v9/review/.

No new look-ups, classification or counting rule. The delegate categories are taken from the same
run of outputs/paper/figures_v9.py that makes the v9 tables (its output folder is redirected, so the
existing tables are not overwritten), written out one row per counted delegate with the evidence
behind them, and the v9 tables are recomputed and compared. Run from unfccc/:
    PYTHONPATH=src:../src uv run python -I -c "import sys; sys.path[:0]=['src','../src']; \
        from analysis.review_export import main; main()"

No names of people are written: the Name, title and department columns are never read into the
export, and an entry the cleaning marked as a person or title has its organisation text blanked.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pandas as pd

PAPER = Path("outputs/paper")
V9 = PAPER / "v9"
OUT = V9 / "review"
SNAP = PAPER / "snapshot-v7"
PAGE_CHECK = PAPER / "v7/base5/page_check.csv"
TIERS = ("tier_1", "tier_2A", "tier_2B_O")

# category columns that are counted into the organisation file: name -> boolean column
COUNTS = {"n_public_office": "is_public", "n_civil_media_other": "is_civil_other",
          "n_business_quoted": "biz_quoted", "n_business_some_evidence": "biz_some_evidence",
          "n_unknown_kind": "kind_unknown", "n_no_usable_organisation": "unusable_entry",
          "n_fossil_link": "fossil_link", "n_renewables_named": "renewables_named",
          "n_fossil_and_renewables": "fossil_and_renewables", "n_party_badge": "party_badge"}


def evidence_id(role: str, url: str, quote: str) -> str:
    return "E" + hashlib.sha1(f"{role}\n{url}\n{quote}".encode()).hexdigest()[:12]


def used_quotes(review: dict) -> dict[str, dict]:
    """The stored quotes behind one delegate's kind, fossil and sector values, by role."""
    out = {}
    kind, fossil = review.get("kind") or {}, review.get("fossil") or {}
    sector, one = review.get("sector") or {}, fossil.get("one_pass") or {}
    candidates = [("kind", kind), ("sector", sector), ("fossil_one_pass", one)]
    for tier, entry in (fossil.get("by_tier") or {}).items():
        if (entry or {}).get("label") == "met":
            candidates.append(("fossil_" + tier, entry))
    for role, x in candidates:
        if x.get("quote") and x.get("source_url"):
            out[role] = {"url": x["source_url"], "quote": x["quote"]}
    return out


def fossil_basis(final: str, quotes: dict, status) -> list[str]:
    """Roles of the quotes that make a fossil link count: tier named in the final value and the
    quote found on its page (same test as outputs/paper/figures_v5.py)."""
    if final.startswith("tier: "):
        named = final[6:].split(" + ")
        roles = ["fossil_" + t for t in TIERS if t in named]
    elif final.startswith("one pass: tier_1") or final.startswith("one pass: tier_2"):
        roles = ["fossil_one_pass"]
    else:
        return []
    return [r for r in roles if r in quotes and status(quotes[r]) == "found"]


def organisation_table(d: pd.DataFrame) -> pd.DataFrame:
    """One row per delegation and organisation as written, with delegate counts by category and
    the look-up cases and evidence behind them. Unusable and blank entries keep their own rows."""
    key = ["delegation", "organisation_as_written"]
    g = d.groupby(key, dropna=False, sort=True)
    out = g.size().to_frame("delegates")
    for name, col in COUNTS.items():
        out[name] = g[col].sum().astype(int)
    join = lambda s: " | ".join(sorted({str(v) for v in s if pd.notna(v) and str(v)}))
    for col in ["kind", "kind_route", "kind_method", "sector", "fossil_final", "renewable_final", "case",
                "model", "run_date", "codebook_version", "kind_url", "kind_quote", "kind_page_check",
                "fossil_url", "fossil_quote", "fossil_page_check", "evidence_ids"]:
        out[col] = g[col].agg(join)
    return out.reset_index().sort_values(["delegates"] + key, ascending=[False, True, True])


def compare(old: Path, new: Path) -> list[dict]:
    rows = []
    for f in sorted(old.glob("*.csv")):
        other = new / f.name
        same = other.exists() and pd.read_csv(f).equals(pd.read_csv(other))
        rows.append({"table": f.name, "result": "identical" if same else "DIFFERENT or missing"})
    return rows


def run_figures(tmp: Path) -> dict:
    src = (PAPER / "figures_v9.py").read_text()
    line = 'OUT = Path("outputs/paper/v9")'
    assert src.count(line) == 1
    ns: dict = {}
    exec(src.replace(line, f"OUT = Path({str(tmp)!r})"), ns)
    return ns


def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def build() -> None:
    if OUT.exists():
        shutil.rmtree(OUT)
    tables = OUT / "tables_rebuilt"
    tables.mkdir(parents=True)
    ns = run_figures(tables)
    f = ns["d"].reset_index(drop=True)
    reviews = ns["ns"]["J"]
    assert len(reviews) == len(f)
    assert [(j.get("search") or {}).get("case", "") for j in reviews] == list(f.case)

    pc = pd.read_csv(PAGE_CHECK)
    checks = {(r.url, r.quote): r for r in pc.itertuples()}
    status = lambda q: checks[(q["url"], q["quote"])].status if (q["url"], q["quote"]) in checks else "not checked"

    used: dict[str, dict] = {}
    cols: dict[str, list] = {k: [] for k in [
        "kind_url", "kind_quote", "kind_page_check", "kind_rule", "kind_confidence", "fossil_url",
        "fossil_quote", "fossil_page_check", "fossil_rule", "evidence_ids", "model", "run_date",
        "codebook_version", "client", "matched_entity", "sector_method", "sector_inferred_method"]}
    for j, final, met in zip(reviews, f.fossil_final.fillna("unknown"), f.met):
        quotes = used_quotes(j)
        ids = []
        for role, q in quotes.items():
            i = evidence_id(role, q["url"], q["quote"])
            ids.append(i)
            c = checks.get((q["url"], q["quote"]))
            used.setdefault(i, {
                "evidence_id": i, "role": role, "url": q["url"], "quote": q["quote"],
                "web_source": q["url"].startswith("http"), "page_check": status(q),
                "page_check_reason": getattr(c, "reason", None), "page_checked_on": getattr(c, "checked", None),
                "page_date": getattr(c, "page_date", None), "delegates": 0})
            used[i]["delegates"] += 1
        kind, search = j.get("kind") or {}, j.get("search") or {}
        k = quotes.get("kind")
        basis = fossil_basis(final, quotes, status) if met else []
        assert bool(basis) == bool(met), ("fossil link without its quote", final)
        cols["kind_url"].append(k["url"] if k else "")
        cols["kind_quote"].append(k["quote"] if k else "")
        cols["kind_page_check"].append(status(k) if k else "")
        cols["kind_rule"].append(kind.get("rule") or "")
        cols["kind_confidence"].append(kind.get("confidence") or "")
        cols["fossil_url"].append(" | ".join(quotes[r]["url"] for r in basis))
        cols["fossil_quote"].append(" | ".join(quotes[r]["quote"] for r in basis))
        cols["fossil_page_check"].append(" | ".join("found" for _ in basis))
        by = (j.get("fossil") or {}).get("by_tier") or {}
        cols["fossil_rule"].append(" | ".join(str(by.get(r[7:], {}).get("rule") or "one pass") for r in basis))
        cols["evidence_ids"].append(" ".join(ids))
        for col in ["model", "run_date", "codebook_version", "client", "matched_entity"]:
            cols[col].append(search.get(col) or "")
        cols["sector_method"].append((j.get("sector") or {}).get("method") or "")
        cols["sector_inferred_method"].append(str(((j.get("sector") or {}).get("inferred") or {}).get("method") or ""))

    person = f.no_org_reason == "person_or_title"
    d = pd.DataFrame({
        "delegate_id": f.over.map({False: "P", True: "O"}) + f.sheet_row.astype(str),
        "badge": f.badge, "sheet_row": f.sheet_row, "delegation": f.delegation,
        "organisation_as_written": f["Home organization"].mask(person, ""),
        "no_org_reason": f.no_org_reason, "unusable_entry": f.unusable, "party_badge": ~f.over,
        "relation_as_written": f.Relation, "relation_group": f.rel,
        "kind": f.kind, "kind_group": f.kind4, "kind_route": f.kind_route, "kind_route_chart": f.route4,
        "unknown_why": f.unknown_why, "k6": f.k6, "class_relation_chart": f.cls,
        "is_public": f.kind4 == "public office",
        "is_civil_other": f.kind4.isin(["civil society and other non-state", "media and other"]),
        "kind_unknown": f.unknown, "business": f.business, "biz_quoted": f.biz_q,
        "biz_some_evidence": f.weak_biz, "fossil_link": f.met, "renewables_named": f.ren_q,
        "fossil_and_renewables": f.met & f.ren_q, "energy_signal": f.signal,
        "sector": f.sector, "sector_final_raw": f.sector_final, "sector_inferred_beside": f.sector_inferred,
        "fossil_final": f.fossil_final, "fossil_unverified_tier": f.unver_tier,
        "fossil_other_outcome": f.fother, "renewable_final": f.renewable_final,
        "bank_match": f.bank, "bank_tier3_draft": f.t3_bank, "state_ownership_flag": f.soe, "kind_method": f.kind_method, "case": f.case,
        **cols, "region": f.region,
        **{"in_" + b.replace(" ", "_").replace("-", "_"): f.delegation.isin(ns["member"][b]) for b in ns["BLOCS"]},
    })
    assert d.delegate_id.is_unique and len(d) == ns["TOT"]
    d.to_csv(OUT / "delegates_v9.csv", index=False)
    d.to_parquet(OUT / "delegates_v9.parquet", index=False)

    orgs = organisation_table(d)
    assert orgs.delegates.sum() == len(d)
    orgs.to_csv(OUT / "organisations_v9.csv", index=False)
    pd.DataFrame(used.values()).sort_values(["role", "evidence_id"]).to_csv(OUT / "evidence_used_v9.csv", index=False)

    # every look-up behind those delegates, with everything it gathered
    found = json.loads((SNAP / "organisation_searches_PROVISIONAL.json").read_text())["organisations"]
    n_by_case = d[d.case != ""].groupby("case").size()
    assert set(n_by_case.index) <= {e["case"] for e in found}
    looks, gathered = [], []
    for e in found:
        row = {k: v for k, v in e.items() if k not in ("evidence", "kind", "business_sector", "fossil",
                                                        "delegations", "other_spellings")}
        row.update(delegations=" | ".join(e.get("delegations") or []),
                   other_spellings=" | ".join(map(str, e.get("other_spellings") or [])),
                   delegates_in_v9=int(n_by_case.get(e["case"], 0)), evidence_items=len(e.get("evidence") or []),
                   **{k + "_json": json.dumps(e.get(k), ensure_ascii=False) for k in ("kind", "business_sector", "fossil")})
        looks.append(row)
        gathered += [{"case": e["case"], "item": n, **x} for n, x in enumerate(e.get("evidence") or [], 1)]
    pd.DataFrame(looks).to_csv(OUT / "lookups_v9.csv", index=False)
    pd.DataFrame(gathered).rename(columns={"source_url": "url", "date": "evidence_date"}).to_csv(
        OUT / "lookup_evidence_all_v9.csv", index=False)

    rules = d.groupby(["kind_route", "kind_method", "kind_rule", "codebook_version"]).size()
    rules.to_frame("delegates").reset_index().to_csv(OUT / "kind_rules_used.csv", index=False)

    checked = pd.DataFrame(compare(V9, tables))
    checked.to_csv(OUT / "check_tables.csv", index=False)
    copy_inputs()
    print(f"delegates {len(d)}, organisation rows {len(orgs)}, quotes used {len(used)}, look-ups {len(looks)}, "
          f"evidence items {len(gathered)}")
    print(checked.result.value_counts().to_string())
    print("quotes by page check:", pd.DataFrame(used.values()).page_check.value_counts().to_dict())
    print("delegates with a kind quote whose source is not a web page:",
          int(((d.kind_url != "") & ~d.kind_url.str.startswith("http")).sum()),
          "| of them business quoted:", int((d.biz_quoted & ~d.kind_url.str.startswith("http")).sum()))


def copy_inputs() -> None:
    """Frozen copies of what the figures read, the code and the rules, with a hash of each."""
    inputs = OUT / "inputs"
    inputs.mkdir()
    for name in ["delegates_PROVISIONAL.csv", "organisations_PROVISIONAL.csv", "organisation_searches_PROVISIONAL.json"]:
        with (SNAP / name).open("rb") as a, gzip.open(inputs / (name + ".gz"), "wb") as b:
            shutil.copyfileobj(a, b)
    # only the columns the figures use: the participant file also holds names
    pd.read_parquet("data/processed/delegates.parquet",
                    columns=["badge_type", "sheet_row", "counted_once", "Relation", "no_org_reason"]
                    ).to_parquet(inputs / "participant_list_columns.parquet", index=False)
    files = {
        "inputs": [PAGE_CHECK, Path("data/processed/bank_matches.csv"),
                   Path("data/literature/unfccc-literature/processed/tables/blocs-2026-12-04.csv"),
                   Path("data/literature/unfccc-literature/processed/tables/regional-groups-2026-12-04.csv"),
                   Path("data/literature/unfccc-literature/processed/tables/bankingonclimatechaos-top12-2026.csv")],
        "code": [PAPER / "figures_v9.py", PAPER / "charts_v9.py", PAPER / "regional_groups_v9.py",
                 PAPER / "v7/scripts/figures_v5.py", PAPER / "page_check_v5.py", PAPER / "rebuild_v7.py",
                 Path("src/analysis/review_export.py"), Path("src/analysis/review_recount.py"),
                 Path("src/analysis/final_charts.py"),
                 Path("src/analysis/name_rules.py"), Path("src/analysis/role_rules.py")],
        "rules": [Path("docs/codebook.md"), Path("docs/decisions.md")],
        "report": [Path("report/draft-v9.md")],
        "charts": sorted(V9.glob("*.png")),
        "tables_reported": sorted(V9.glob("*.csv")),
    }
    for folder, paths in files.items():
        (OUT / folder).mkdir(exist_ok=True)
        for p in paths:
            shutil.copy2(p, OUT / folder / p.name)
    shutil.copy2("src/analysis/review_readme.md", OUT / "README.md")
    shutil.copy2("src/analysis/review_recount.py", OUT / "recount.py")


def manifest() -> None:
    rows = [{"file": str(p.relative_to(OUT)), "bytes": p.stat().st_size, "sha256": sha(p)}
            for p in sorted(OUT.rglob("*")) if p.is_file() and p.name != "MANIFEST.csv"]
    pd.DataFrame(rows).to_csv(OUT / "MANIFEST.csv", index=False)


def main() -> None:
    build()
    subprocess.run([sys.executable, "-I", str(OUT / "recount.py")], check=True)
    manifest()
