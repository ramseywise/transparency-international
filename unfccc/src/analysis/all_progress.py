"""All runs so far in one set of charts. PROVISIONAL.

Takes in the country tests (Germany, Luxembourg, Saudi Arabia, codebook 0.13) and every wave
folder that has an inputs.json (wave 1 at 0.16; France, wave 2, and Italy, wave 3, appear as they
run). Kind is pooled across codebook versions, because rules K1-K5 have not changed
(decisions.md 2026-11-26); the fossil result is summarised per version and never pooled.

Writes to outputs/draft-codebook/all/: all_{kind,business,fossil,sector}_PROVISIONAL.png,
all_summary_PROVISIONAL.csv (shares by delegation and badge, weighted and unweighted averages) and
all_progress_PROVISIONAL.csv, the same charts and columns as analysis.wave_progress.
Run from unfccc/: PYTHONPATH=src uv run python -I -m analysis.all_progress
"""
import csv
import json
import re

from analysis import sector as S
from analysis import wave_progress as W

BASE = W.ROOT / "data" / "processed" / "draft-codebook"
COUNTRY_TESTS = (("Germany", "germany-test", "germany"),
                 ("Luxembourg", "luxembourg-test", "luxembourg"),
                 ("Saudi Arabia", "saudi-arabia-test", "saudi_arabia"))
TEST_VERSION = "0.13"
TIER_COLS = W.TIERS
LABELS = {"met", "not_met"}


def _known(value: str, allowed) -> str:
    """A label from the list, or "unknown": the tests store the unknown reason in its place."""
    return value if value in allowed else "unknown"


def fossil_from_test(row: dict) -> str:
    head, line = row["headline"], row["headline_line"]
    if head.startswith("Tier"):
        return f"tier:{line}"
    if head == "no identified link":
        return f"none:{line}"
    return "unknown"


def tiers_from_test(row: dict, inferred: bool) -> str:
    out = []
    for t in TIER_COLS:
        v, line = row[t], row[f"{t}_line"]
        if v in LABELS and (line != "established") == inferred:
            out.append(f"{t}={v}" + (f" ({line})" if inferred else ""))
    return "; ".join(out)


def _evidence(folder: str, row: dict) -> dict:
    case = re.split(r"[;\s]+", row.get("cases") or row["org_key"])[0]
    p = BASE / folder / f"evidence-{TEST_VERSION}" / f"{case}.json"
    return json.loads(p.read_text()) if p.exists() else {}


def test_row(country: str, row: dict, run: str, ev: dict | None = None) -> dict:
    """One country-test organisation in the columns of wave_progress.rows. The test tables keep
    the evidence step's description of the body after its name; it is read as stored text for
    the sector (word match only)."""
    biz = row["business_type"]
    desc = row["name"].split(" (", 1)[1] if " (" in row["name"] else ""
    sec = S.columns(row["kind_group"].startswith("business"), biz, ev or {}, None, desc)
    return sec | {"case": row["org_key"], "name": row["name"], "codebook": TEST_VERSION,
            "delegation": country, "delegates": int(row["delegates"]),
            "party": int(row["party"]), "overflow": int(row["overflow"]),
            "kind": row["kind_group"] or "not_identified",
            "fossil": fossil_from_test(row),
            "tiers_strict": tiers_from_test(row, inferred=False),
            "tiers_inferred": tiers_from_test(row, inferred=True),
            "fossil_unknown_reason": "" if row["fossil_link_kind"] in ("none_established",)
            else row["fossil_link_kind"],
            "tier3_unknown_reason": "" if row["tier_3"] in LABELS else row["tier_3"],
            "tier3_set_by_code": "",
            "business_type": biz if biz in W.BUSINESS_TYPE or biz == "not_business"
            else "unknown",
            "state_ownership": row["state_ownership"],
            "utility": _known(row["utility"], ("yes", "no")),
            "activity_as_found": "", "run": run}


def deleted_country_test_rows(country: str) -> list[dict]:
    """A country-test folder (germany-test, luxembourg-test, saudi-arabia-test) deleted from disk
    (2026-12-03): unlike a deleted wave folder, these never had an entry in
    organisation_searches_PROVISIONAL.json (that snapshot's `wave` field is never a country-test
    folder), so there is nothing to rebuild the per-case evidence or tiers from. The published
    organisation table (outputs/final/organisations_PROVISIONAL.csv) is the only surviving source,
    and only for its own two columns: kind_final and fossil_final. Per rule 3 everything else
    (tiers, business_type, state_ownership, utility, sector) is left unknown rather than guessed.
    """
    if not ORG_TABLE.exists():
        return []
    out = []
    with open(ORG_TABLE, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r.get("delegation") != country:
                continue
            kind = _KIND_MAP.get((r.get("kind_final") or "").lower().replace(" ", "_"),
                                  "not_identified")
            fossil_final = (r.get("fossil_final") or "").strip()
            fossil = "tier:established" if fossil_final == "tier" else (
                "none:established" if fossil_final in ("none", "none found") else "unknown")
            out.append({"case": r.get("case", ""), "name": r.get("organisation", ""),
                        "codebook": r.get("codebook_version", ""), "delegation": country,
                        "delegates": int(r["delegates"]) if (r.get("delegates") or "").isdigit() else 0,
                        "party": int(r["party"]) if (r.get("party") or "").isdigit() else 0,
                        "overflow": int(r["overflow"]) if (r.get("overflow") or "").isdigit() else 0,
                        "kind": kind, "fossil": fossil, "tiers_strict": "", "tiers_inferred": "",
                        "fossil_unknown_reason": "deleted country-test folder: not reconstructed"
                                                 " from the published table",
                        "tier3_unknown_reason": "deleted country-test folder: not reconstructed"
                                                 " from the published table",
                        "tier3_set_by_code": "", "business_type": "", "state_ownership": "",
                        "utility": "", "activity_as_found": "",
                        "run": f"{country} (deleted country-test folder, published table only)"}
                       | dict.fromkeys(S.COLUMNS, ""))
    return out


def country_test_rows() -> list[dict]:
    run = f"Country tests · codebook {TEST_VERSION}"
    out = []
    for country, folder, stem in COUNTRY_TESTS:
        path = BASE / folder / f"{stem}_by_organisation_with_lookups_{TEST_VERSION}_PROVISIONAL.csv"
        if not path.exists():
            out += deleted_country_test_rows(country)
            continue
        with open(path, newline="") as fh:
            out += [test_row(country, r, run, _evidence(folder, r)) for r in csv.DictReader(fh)]
    return out


def waves() -> list[int]:
    # waves 90 and up are pilots (analysis.hybrid_pilot): re-runs of wave-5 cases, never a
    # result of their own
    found = [int(m.group(1)) for p in BASE.glob("wave*/inputs.json")
             if (m := re.fullmatch(r"wave(\d+)", p.parent.name)) and int(m.group(1)) < 90]
    return sorted(found)


SNAPSHOT = W.ROOT / "outputs" / "final" / "organisation_searches_PROVISIONAL.json"
ORG_TABLE = W.ROOT / "outputs" / "final" / "organisations_PROVISIONAL.csv"
_KIND_MAP = {"business_and_commercial": "business_and_commercial",
            "public_sector": "public_sector",
            "civil_society_and_other_non_state": "civil_society_and_other_non_state",
            "other": "other", "media": "other"}


def _org_counts() -> dict:
    """{case: (delegates, party, overflow)} from the published organisation table. A secondary
    join, used only to recover these three counts for a deleted wave's cases: the snapshot's own
    `_input` reconstruction (analysis.final_dataset._snapshot_entries) leaves them out."""
    if not ORG_TABLE.exists():
        return {}
    with open(ORG_TABLE, newline="", encoding="utf-8") as f:
        return {r["case"]: (r.get("delegates", ""), r.get("party", ""), r.get("overflow", ""))
                for r in csv.DictReader(f) if r.get("case")}


def deleted_wave_rows() -> list[dict]:
    """Organisations of a wave folder deleted from disk (2026-12-02 incident, decisions.md
    row 347), rebuilt from outputs/final/organisation_searches_PROVISIONAL.json -- the same
    snapshot analysis.final_dataset._snapshot_entries() already falls back to for searches().

    `kind`, the fossil result and (from 2026-12-03) the sector columns stored in the snapshot are
    reused here, with the fuels read again from the stored evidence quotes
    (sector.columns_from_snapshot). Tiers (strict and inferred), business_type, state_ownership,
    utility and the activity text are not in the snapshot and are left "unknown" rather than
    guessed (rule 3) -- a deleted-wave organisation can still be counted by kind and by fossil
    result on the "all" charts, but drops out of any chart keyed on those other columns.
    Delegate/party/overflow counts are recovered by the join above where the case appears in the
    published table; a case missing from it is left at zero rather than guessed.
    """
    if not SNAPSHOT.exists():
        return []
    on_disk = set(waves())
    counts = _org_counts()
    out = []
    for e in json.loads(SNAPSHOT.read_text()).get("organisations", []):
        wave = e.get("wave")
        if wave is None or wave in on_disk or wave >= 90:
            continue
        kind = _KIND_MAP.get(str((e.get("kind") or {}).get("label") or "").lower()
                              .replace(" ", "_").replace("-", "_"), "not_identified")
        result = (e.get("fossil") or {}).get("result")
        if result == "tier":
            fossil = "tier:established"
        elif result == "none found":
            fossil = "none:established"
        else:
            fossil = "unknown"
        d, p, o = counts.get(e.get("case", ""), ("", "", ""))
        out.append({"case": e.get("case", ""),
                    "name": e.get("matched_entity") or e.get("name_as_written", ""),
                    "codebook": e.get("codebook_version", ""),
                    "delegation": "; ".join(e.get("delegations") or []),
                    "delegates": int(d) if str(d).isdigit() else 0,
                    "party": int(p) if str(p).isdigit() else 0,
                    "overflow": int(o) if str(o).isdigit() else 0,
                    "kind": kind, "fossil": fossil, "tiers_strict": "", "tiers_inferred": "",
                    "fossil_unknown_reason": "deleted wave folder: not reconstructed from"
                                             " the snapshot",
                    "tier3_unknown_reason": "deleted wave folder: not reconstructed from"
                                            " the snapshot",
                    "tier3_set_by_code": "", "business_type": "", "state_ownership": "",
                    "utility": "", "activity_as_found": "",
                    "run": f"Wave {wave} (deleted folder, snapshot only)"}
                   | (S.columns_from_snapshot(e) if kind == "business_and_commercial"
                      else dict.fromkeys(S.COLUMNS, "")))
    return out


def all_rows() -> list[dict]:
    """Every classified organisation. Organisations of a wave still being run ("not_run") are left
    out: the wave charts show progress, this view only results, so they are never a denominator."""
    data = country_test_rows()
    for n in waves():
        wave = [r for r in W.rows(n) if r["kind"] != "not_run"]
        if wave:
            label = W.run_label(n, wave)
            data += [r | {"run": label} for r in wave]
    data += deleted_wave_rows()
    return data


KINDS = {"public_sector": "public_sector", "civil_society": "civil_society_and_other_non_state",
         "other": "other", "business": "business_and_commercial", "not_identified": "not_identified"}
SUMMARY_COLS = ("codebook", "delegation", "badge", "delegates", "organisations") + tuple(
    f"{k}_pct" for k in KINDS) + ("business_state_majority", "fossil_tier_orgs",
                                  "fossil_unknown_pct")


def _shares(rows: list[dict], badge: str) -> dict:
    """Shares of delegates by kind for one group of rows, counting only the given badge
    ("party", "overflow" or "delegates" for both)."""
    n = sum(r[badge] for r in rows)
    out = {"badge": badge, "delegates": n, "organisations": sum(r[badge] > 0 for r in rows)}
    for k, key in KINDS.items():
        out[f"{k}_pct"] = round(100 * sum(r[badge] for r in rows if r["kind"] == key) / n, 1) if n else ""
    biz = [r for r in rows if r["kind"] == KINDS["business"] and r[badge] > 0]
    out["business_state_majority"] = sum(r["state_ownership"] == "majority_state" for r in biz)
    out["fossil_tier_orgs"] = sum(r["fossil"].startswith("tier:") for r in rows if r[badge] > 0)
    out["fossil_unknown_pct"] = (round(100 * sum(r[badge] for r in rows
                                                 if r["fossil"] == "unknown") / n, 1) if n else "")
    return out


def summary(data: list[dict]) -> list[dict]:
    """Per codebook version: each delegation, by badge, plus two averages that answer different
    questions: `all delegates (weighted)` pools every delegate, so large delegations weigh more
    (the figure the charts draw); `mean of delegations (unweighted)` averages the delegations'
    percentages, so each delegation counts once. When there is more than one version, a block
    "all versions (kind only)" adds the pooled kind shares; its fossil columns are left blank,
    because fossil results are never pooled across versions."""
    out = []
    groups = W.version_groups(data)
    blocks = [(v, g, False) for v, g in groups]
    if len(groups) > 1:
        blocks.append(("all versions (kind only)", data, True))
    for run, g, kind_only in blocks:
        per = {}
        for r in g:
            per.setdefault(r["delegation"], []).append(r)
        for badge in ("delegates", "party", "overflow"):
            rows_ = [{"codebook": run, "delegation": d} | _shares(rs, badge)
                     for d, rs in per.items()]
            pooled = {"codebook": run, "delegation": "all delegates (weighted)"} | _shares(g, badge)
            if kind_only:
                for x in rows_ + [pooled]:
                    x["fossil_tier_orgs"] = x["fossil_unknown_pct"] = ""
            out += rows_
            out.append(pooled)
            mean = {"codebook": run, "delegation": "mean of delegations (unweighted)",
                    "badge": badge}
            for k in KINDS:
                vals = [x[f"{k}_pct"] for x in rows_ if x[f"{k}_pct"] != ""]
                mean[f"{k}_pct"] = round(sum(vals) / len(vals), 1) if vals else ""
            out.append(mean)
    return out


def main() -> None:
    data = all_rows()
    out = W.ROOT / "outputs" / "draft-codebook" / "all"
    W.charts(data, "All delegations so far", out, "all")
    with open(out / "all_summary_PROVISIONAL.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, SUMMARY_COLS)
        w.writeheader()
        w.writerows(summary(data))


if __name__ == "__main__":
    main()
