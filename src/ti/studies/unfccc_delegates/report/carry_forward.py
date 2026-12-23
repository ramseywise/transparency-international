"""A reference list of classified organisations, carried into later years as suggestions only.
PROVISIONAL. Decision of 2026-12-22 (`docs/delegates/decisions.md`), parameters fixed before any match was run.

  build      one row per organisation and label set from data/processed/delegates_working.csv. A label is
             carried only with its page and exact quote: kind, and the fossil result with its tier quotes.
             Name-rule kinds are not carried (the rules re-run each year), nor "unknown" (it means look again),
             nor an outside model's unverified finding. Sector has no stored quote and is not carried.
  match      a later delegate list (an on-site FLOP .xlsx) against the reference. The key is the study's
             organisation key, plus the nominating Party where the name is country-scoped, as for org_id.
             An exact key match is a suggestion. A near match goes to a review list only and is never counted:
             optimal string alignment distance <= MAX_DIST on the key, the reference key at least
             MIN_MATCH_CHAR characters, and a name with more than MAX_MATCH_N near matches dropped
             (the guards of Global Witness's cop26-participants, 02-match-to-classifications.R).
  recheck    re-opens each suggestion's pages live (no cache) and tests the quotes. A suggestion is usable
             only if every quote is still on its page and the codebook version is unchanged; otherwise
             the organisation goes back to a fresh look-up.
  Bagozzi    build adds `keys_translated`: each spelling's machine translation from Bagozzi et al.'s
             UNFCCC Attendance Data (data/raw/bagozzi-2025/), marked as such and kept apart from `keys`.
  observers  the "Business and Industry" constituency of the admitted-observer list: exact matches to the
             reference, and a look-up queue for org-lookup of the rest (one_pass inputs format; no person data).

Nothing here sets a label. Suggestions go beside the new year's own results, as the earlier_* columns do.

Run from unfccc/:
  uv run python -I -m ti.studies.unfccc_delegates.report.carry_forward build
  uv run python -I -m ti.studies.unfccc_delegates.report.carry_forward match <list.xlsx> <label>
  uv run python -I -m ti.studies.unfccc_delegates.report.carry_forward recheck <label> [--sample N]
  uv run python -I -m ti.studies.unfccc_delegates.report.carry_forward observers
Writes layout.CARRY_FORWARD/. Prints counts only, never names.
"""

from __future__ import annotations

import hashlib
import json
import random
import sys
from collections import defaultdict
from pathlib import Path

import pandas as pd
from rapidfuzz import process
from rapidfuzz.distance import OSA

from ti import layout
from ti.studies.unfccc_delegates import tables
from ti.studies.unfccc_delegates.prepare.clean import clean_text
from ti.studies.unfccc_delegates.prepare.orgs import is_country_scoped, normalise_org_name

WORKING = tables.WORKING
OBSERVERS = tables.ADMITTED
OUT = layout.CARRY_FORWARD
SOURCE = "COP31 final on-site list (delegates_working.csv)"
# Bagozzi et al., UNFCCC Attendance Data (CC BY 4.0, commit a305909): Spanish and French affiliations
# machine-translated to English (googletrans). Used only for organisation spellings, never for people.
BAGOZZI = layout.STUDY / "data/raw/bagozzi-2025"
BAGOZZI_NOTE = (
    "machine translation (googletrans) from Bagozzi et al., commit a305909, CC BY 4.0; unchecked"
)

# Fixed on 2026-12-22 before any match was run (rule 9).
MAX_DIST = 2  # optimal string alignment distance; the fuzzyjoin default Global Witness used
MIN_MATCH_CHAR = 5  # a reference key shorter than this never makes a near match
MAX_MATCH_N = 10  # a name with more near matches than this is dropped as too generic
SAMPLE_N = 200  # re-check sample for the test on held data
SEED = 20261222
OBSERVER_CONSTITUENCY = "Business and Industry"
OBSERVER_DELEGATION = "UNFCCC admitted observer (Business and Industry)"

# Fossil results carried: our own searches and checked look-ups, never an outside model or "unknown".
FOSSIL_CARRIED = ("tier:", "none found", "one pass:")
KIND_NOT_CARRIED = (
    "name rule",
    "role",
    "held evidence: 1",
    "held evidence: 3",
    "held evidence: 4",
    "held evidence: spelling",
    "outside model",
    "none yet",
    "left out",
)

USABLE, BACK_TO_LOOKUP, CODEBOOK_CHANGED = (
    "usable",
    "back to look-up",
    "re-classify: codebook changed",
)
from ti.tools.web.pages import NOT_ON_PAGE, NOT_OPENED, ON_PAGE  # noqa: E402,F401


def _s(v) -> str:
    return "" if v is None or (isinstance(v, float) and pd.isna(v)) else str(v).strip()


def org_key(raw, nominator) -> str:
    """ "key|scope", the matching key: scope is the nominating Party for a country-scoped name, else "*".
    "" when the value is blank or a placeholder."""
    cleaned = clean_text(_s(raw) or None)
    if not cleaned:
        return ""
    key = normalise_org_name(cleaned)
    if not key:
        return ""
    scope = (clean_text(_s(nominator) or None) or "") if is_country_scoped(key) else "*"
    return f"{key}|{scope}" if scope else ""


def tier_items(urls: str, quotes: str) -> list[dict]:
    """'tier_1: url | tier_2A: url' and 'tier_1: quote | ...' as [{part, url, quote}]."""

    def split(s):
        out = {}
        for piece in _s(s).split(" | "):
            t, _, v = piece.partition(": ")
            if t and v:
                out[t.strip()] = v.strip()
        return out

    u, q = split(urls), split(quotes)
    return [{"part": t, "url": u[t], "quote": q[t]} for t in u if t in q]


def carried(row: dict) -> dict:
    """The labels of one working row that may be carried, each with its pages and quotes."""
    out = {
        "kind": "",
        "kind_method": "",
        "fossil": "",
        "fossil_tier": "",
        "fossil_link": "",
        "quotes": [],
    }
    method = _s(row.get("kind_method"))
    if (
        _s(row.get("kind_quote"))
        and _s(row.get("kind_source_url"))
        and _s(row.get("kind"))
        and _s(row.get("kind")) != "unknown"
        and not method.startswith(KIND_NOT_CARRIED)
    ):
        out.update(kind=_s(row["kind"]), kind_method=method)
        out["quotes"].append(
            {"part": "kind", "url": _s(row["kind_source_url"]), "quote": _s(row["kind_quote"])}
        )
    result = _s(row.get("fossil_result"))
    fossil_quotes = []
    if _s(row.get("fossil_quote")) and _s(row.get("fossil_source_url")):
        fossil_quotes.append(
            {
                "part": "fossil",
                "url": _s(row["fossil_source_url"]),
                "quote": _s(row["fossil_quote"]),
            }
        )
    fossil_quotes += tier_items(row.get("tier_source_url"), row.get("tier_quote"))
    if result.startswith(FOSSIL_CARRIED) and fossil_quotes:
        out.update(
            fossil=result,
            fossil_tier=_s(row.get("fossil_tier")),
            fossil_link=_s(row.get("fossil_link")),
        )
        out["quotes"] += fossil_quotes
    return out


def build(working: pd.DataFrame, codebook: str, date: str) -> pd.DataFrame:
    """One row per organisation and label set; only rows with at least one carried label."""
    w = working.fillna("")
    w = w[w["org_id"] != ""]
    keys = defaultdict(set)  # every spelling of an organisation, all years held
    for oid, raw, nom in zip(w["org_id"], w["Home organization"], w["Nominated by"], strict=False):
        k = org_key(raw, nom)
        if k:
            keys[oid].add(k)
    groups: dict[tuple, dict] = {}
    for r in w.to_dict("records"):
        c = carried(r)
        if not (c["kind"] or c["fossil"]):
            continue
        g = (r["org_id"], c["kind"], c["fossil"], c["fossil_tier"])
        e = groups.setdefault(
            g,
            {
                "org_id": r["org_id"],
                **{k: v for k, v in c.items() if k != "quotes"},
                "organisation": _s(r.get("matched_entity")) or _s(r["Home organization"]),
                "quotes": [],
                "delegates": 0,
                "delegations": set(),
            },
        )
        for q in c["quotes"]:
            if q not in e["quotes"]:
                e["quotes"].append(q)
        e["delegates"] += 1
        e["delegations"].add(r["Nominated by"])
    rows = []
    for e in groups.values():
        labels = f"{e['org_id']}|{e['kind']}|{e['fossil']}|{e['fossil_tier']}"
        rows.append(
            {
                "ref_id": "ref_" + hashlib.sha1(labels.encode()).hexdigest()[:12],
                "org_id": e["org_id"],
                "organisation": e["organisation"],
                "keys": " ; ".join(sorted(keys[e["org_id"]])),
                "kind": e["kind"],
                "kind_method": e["kind_method"],
                "fossil": e["fossil"],
                "fossil_tier": e["fossil_tier"],
                "fossil_link": e["fossil_link"],
                "quotes": json.dumps(e["quotes"], ensure_ascii=False),
                "n_quotes": len(e["quotes"]),
                "delegates": e["delegates"],
                "delegations": len(e["delegations"]),
                "source": SOURCE,
                "codebook_at_build": codebook,
                "built": date,
            }
        )
    return pd.DataFrame(rows).sort_values("ref_id").reset_index(drop=True)


def index(ref: pd.DataFrame) -> dict[str, list[str]]:
    """key|scope -> ref_ids."""
    out = defaultdict(list)
    for rid, ks in zip(ref["ref_id"], ref["keys"], strict=False):
        for k in filter(None, ks.split(" ; ")):
            out[k].append(rid)
    return dict(out)


def translation_pairs(original, translated) -> dict[str, set[str]]:
    """Normalised key -> the keys it was translated to or from (both directions), from two row-aligned
    columns. Rows where either key is empty, or both are equal, are skipped."""
    out = defaultdict(set)
    for o, t in zip(original, translated, strict=False):
        ko, kt = (normalise_org_name(clean_text(_s(x) or None) or "") for x in (o, t))
        if ko and kt and ko != kt:
            out[ko].add(kt)
            out[kt].add(ko)
    return dict(out)


def load_translations(folder: Path = BAGOZZI) -> dict[str, set[str]]:
    o = pd.read_csv(folder / "cops.cleaned.csv", usecols=["Year", "Affiliation"], dtype=str)
    t = pd.read_csv(
        folder / "cops.cleaned.translated.csv", usecols=["Year", "Affiliation"], dtype=str
    )
    if len(o) != len(t) or not (o["Year"].values == t["Year"].values).all():
        raise ValueError("the Bagozzi files are not row-aligned")
    m = o["Affiliation"].fillna("") != t["Affiliation"].fillna("")
    return translation_pairs(o.loc[m, "Affiliation"], t.loc[m, "Affiliation"])


def add_translated(ref: pd.DataFrame, pairs: dict[str, set[str]]) -> pd.DataFrame:
    """Add `keys_translated`: each reference spelling's machine translation (or original), as key|scope.
    A country-scoped translation keeps the spelling's Party; one whose spelling has no Party is skipped."""
    col = []
    for ks in ref["keys"]:
        have, new = set(filter(None, ks.split(" ; "))), set()
        for k in have:
            key, scope = k.rsplit("|", 1)
            for t in pairs.get(key, ()):
                if is_country_scoped(t):
                    if scope == "*":
                        continue
                    nk = f"{t}|{scope}"
                else:
                    nk = f"{t}|*"
                if nk not in have:
                    new.add(nk)
        col.append(" ; ".join(sorted(new)))
    return ref.assign(
        keys_translated=col, keys_translated_source=[BAGOZZI_NOTE if c else "" for c in col]
    )


def index_translated(ref: pd.DataFrame) -> dict[str, list[str]]:
    """Machine-translated key|scope -> ref_ids (kept apart from index(): a match here is marked as such)."""
    out = defaultdict(list)
    if "keys_translated" not in ref:
        return {}
    for rid, ks in zip(ref["ref_id"], ref["keys_translated"].fillna(""), strict=False):
        for k in filter(None, ks.split(" ; ")):
            out[k].append(rid)
    return dict(out)


def near(key: str, pool: list[str]) -> tuple[list[tuple[str, int]], bool]:
    """Near matches of one key within its scope's pool: (matches kept, dropped as too many)."""
    hits = [
        (m, int(d))
        for m, d, _ in process.extract(
            key, pool, scorer=OSA.distance, score_cutoff=MAX_DIST, limit=None
        )
        if d > 0
    ]
    if len(hits) > MAX_MATCH_N:
        return [], True
    return [(m, d) for m, d in hits if len(m) >= MIN_MATCH_CHAR], False


def match(new: pd.DataFrame, ref: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Suggestions (exact, one consistent label set) and a review list (conflicts and near matches)
    for each distinct organisation and Party of a new list. Columns needed: Home organization, Nominated by."""
    idx, by_id = index(ref), ref.set_index("ref_id")
    pools = defaultdict(list)
    for k in idx:
        key, scope = k.rsplit("|", 1)
        pools[scope].append(key)
    n = new.fillna("")
    n = n.assign(
        match_key=[
            org_key(o, p) for o, p in zip(n["Home organization"], n["Nominated by"], strict=False)
        ]
    )
    n = n[n["match_key"] != ""]
    g = (
        n.groupby(["match_key", "Home organization", "Nominated by"])
        .size()
        .reset_index(name="delegates")
    )
    sugg, review = [], []
    stats = {
        "rows_with_organisation": int(len(n)),
        "names": int(len(g)),
        "exact": 0,
        "conflict": 0,
        "near": 0,
        "near_dropped_too_many": 0,
        "no_match": 0,
    }
    for r in g.to_dict("records"):
        base = {
            "as_written": r["Home organization"],
            "nominated_by": r["Nominated by"],
            "match_key": r["match_key"],
            "delegates": r["delegates"],
        }
        rids = idx.get(r["match_key"])
        if rids:
            refs = by_id.loc[rids]
            sets = {
                (a, b, c)
                for a, b, c in zip(refs["kind"], refs["fossil"], refs["fossil_tier"], strict=False)
            }
            if len(set(refs["org_id"])) == 1 and len(sets) == 1:
                stats["exact"] += 1
                sugg.append(
                    {
                        **base,
                        "method": "exact key",
                        "ref_id": rids[0],
                        **refs.iloc[0][
                            [
                                "org_id",
                                "organisation",
                                "kind",
                                "fossil",
                                "fossil_tier",
                                "quotes",
                                "codebook_at_build",
                            ]
                        ].to_dict(),
                    }
                )
            else:
                stats["conflict"] += 1
                review.append(
                    {
                        **base,
                        "method": "exact key, reference rows disagree",
                        "ref_ids": " ; ".join(rids),
                        "distance": 0,
                    }
                )
            continue
        key, scope = r["match_key"].rsplit("|", 1)
        hits, dropped = near(key, pools.get(scope, []))
        if dropped:
            stats["near_dropped_too_many"] += 1
        elif hits:
            stats["near"] += 1
            for m, d in hits:
                review.append(
                    {
                        **base,
                        "method": "near match, review only",
                        "distance": d,
                        "ref_ids": " ; ".join(idx[f"{m}|{scope}"]),
                        "reference_key": m,
                    }
                )
        else:
            stats["no_match"] += 1
    s = pd.DataFrame(sugg)
    stats["delegates_exact"] = int(s["delegates"].sum()) if len(s) else 0
    return s, pd.DataFrame(review), stats


def check_quotes(quotes: list[dict], client) -> list[str]:
    """Re-open each page live and test its quote."""
    from ti.tools.web import pages

    out, seen = [], {}
    for q in quotes:
        if q["url"] not in seen:
            seen[q["url"]] = pages.fetch(q["url"], client, cache=None)
        out.append(pages.check_quote(q["quote"], seen[q["url"]]))
    return out


def verdict(checks: list[str], codebook_at_build: str, codebook_now: str) -> str:
    if codebook_at_build != codebook_now:
        return CODEBOOK_CHANGED
    return USABLE if checks and all(c == ON_PAGE for c in checks) else BACK_TO_LOOKUP


def observers(obs: pd.DataFrame, ref: pd.DataFrame) -> tuple[pd.DataFrame, list[dict]]:
    """Business and Industry observers: exact matches to the reference, and a look-up queue of the rest.
    A country-scoped name has no nominating Party here, so it never matches and is queued."""
    from ti.studies.unfccc_delegates.lookups import one_pass as OP

    idx = index(ref)
    b = obs[obs["constituency"].fillna("") == OBSERVER_CONSTITUENCY].fillna("")
    found, queue = [], []
    for name, site, country in zip(b["official_name"], b["website"], b["country"], strict=False):
        k = org_key(name, "")
        if k in idx:
            found.append(
                {
                    "official_name": name,
                    "country": country,
                    "match_key": k,
                    "ref_ids": " ; ".join(idx[k]),
                }
            )
        else:
            queue.append(
                {
                    "key": OP.key(OBSERVER_DELEGATION, name),
                    "delegation": OBSERVER_DELEGATION,
                    "organisation": name,
                    "website": site,
                    "country": country,
                }
            )
    return pd.DataFrame(found), queue


def main(argv: list[str]) -> None:
    from ti.studies.unfccc_delegates.lookups import one_pass as OP
    from ti.tools.web import pages

    cmd = argv[0] if argv else ""
    OUT.mkdir(parents=True, exist_ok=True)
    if cmd == "build":
        ref = build(pd.read_csv(WORKING, dtype=str), OP.codebook_version(), pages.today())
        if (BAGOZZI / "cops.cleaned.translated.csv").exists():
            ref = add_translated(ref, load_translations())
        ref.to_csv(OUT / "reference.csv", index=False)
        print(
            json.dumps(
                {
                    "reference_rows": len(ref),
                    "organisations": int(ref.org_id.nunique()),
                    "with_kind": int((ref.kind != "").sum()),
                    "with_fossil": int((ref.fossil != "").sum()),
                    "keys": len(index(ref)),
                    "translated_keys": len(index_translated(ref)),
                    "codebook": ref.codebook_at_build.iloc[0],
                }
            )
        )
    elif cmd == "match":
        from ti.studies.unfccc_delegates.prepare.clean import load_party_sheets

        path, label = argv[1], argv[2]
        sugg, review, stats = match(
            load_party_sheets(path), pd.read_csv(OUT / "reference.csv", dtype=str).fillna("")
        )
        sugg.to_csv(OUT / f"suggestions_{label}.csv", index=False)
        review.to_csv(OUT / f"review_{label}.csv", index=False)
        stats["list"] = Path(path).name
        (OUT / f"summary_{label}.json").write_text(json.dumps(stats, indent=1))
        print(json.dumps(stats))
    elif cmd == "recheck":
        label = argv[1]
        n = int(argv[argv.index("--sample") + 1]) if "--sample" in argv else None
        s = pd.read_csv(OUT / f"suggestions_{label}.csv", dtype=str).fillna("")
        if n is not None and n < len(s):
            s = s.iloc[sorted(random.Random(SEED).sample(range(len(s)), n))]
        now, rows = OP.codebook_version(), []
        with pages.client() as client:
            for r in s.to_dict("records"):
                checks = check_quotes(json.loads(r["quotes"]), client)
                rows.append(
                    {
                        **{k: r[k] for k in ("ref_id", "org_id", "kind", "fossil", "delegates")},
                        "checks": " ; ".join(checks),
                        "verdict": verdict(checks, r["codebook_at_build"], now),
                        "codebook_now": now,
                        "checked": pages.today(),
                    }
                )
        out = pd.DataFrame(rows)
        out.to_csv(OUT / f"recheck_{label}.csv", index=False)
        print(
            json.dumps(
                {
                    "checked": len(out),
                    "sample_seed": SEED if n else None,
                    **out.verdict.value_counts().to_dict(),
                    "fossil_checked": int((out.fossil != "").sum()),
                    "fossil_usable": int(((out.fossil != "") & (out.verdict == USABLE)).sum()),
                }
            )
        )
    elif cmd == "observers":
        found, queue = observers(
            pd.read_csv(OBSERVERS, dtype=str),
            pd.read_csv(OUT / "reference.csv", dtype=str).fillna(""),
        )
        found.to_csv(OUT / "observers_in_reference.csv", index=False)
        (OUT / "observer_lookup_queue.json").write_text(
            json.dumps(queue, indent=1, ensure_ascii=False)
        )
        cost = OP.past_cost_per_case()
        print(
            json.dumps(
                {
                    "constituency": OBSERVER_CONSTITUENCY,
                    "in_reference": len(found),
                    "queued": len(queue),
                    "estimated_dollars": round(cost * len(queue), 2) if cost else None,
                }
            )
        )
    else:
        print(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
