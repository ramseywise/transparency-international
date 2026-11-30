"""Kind from the open registers before any paid search (Ramsey, 2026-11-30).

    PYTHONPATH=src uv run python -I -m analysis.register_prepass fetch <wave>
    PYTHONPATH=src uv run python -I -m analysis.register_prepass kinds <wave>

`fetch` asks Wikidata and GLEIF by name for every case of the wave (free, no search credit).
The answers go to `<wave>/registers/`, the same cache lookup.gather reads, so a later gather
asks nothing twice.

`kinds` reads them and writes `<wave>/register_kinds.json`: for each case, the kind Wikidata
gives, or nothing. A hit counts only when it is the same body, by a fixed test decided before
the kinds were looked at (rule 9):
  - the Wikidata label, or the name, matches the name as written or one of its other spellings
    after normalising (name_rules.norm), and
  - the item's country (P17) is the nominating country, or the item has no country and is an
    intergovernmental body.
Its "instance of" (P31) values are then mapped to a kind by the fixed lists below. Mixed
signals (a business class and a non-business class on the same item) give nothing.

The kind is an inferred value, basis "register: Wikidata", confidence low (codebook 6.1: an
encyclopaedia is first identification only). It never sets sector or fossil link. What it
decides is only the next step:
  - non-business kind: no paid search; the fossil column stays "not searched";
  - business: the full search (6 credits), except a commercial bank, whose tier 3 comes from
    the bank table in code (Ramsey, 2026-11-30): no paid search;
  - no clear answer: the identity search (1 credit), as before.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

from analysis import name_rules as N
from analysis.wave_inputs import BASE
from lookup import registries

BUSINESS = "business_and_commercial"
# P31 labels (lower case) to kind, codebook 3.1-3.2. A bare "association" or "organization"
# maps to nothing: its members decide (B4, K3 note), so it goes to the identity search.
PUBLIC = re.compile(r"\b(ministry|government agency|government department|public agency|"
                    r"executive agency|regulatory agency|regulator|independent agency|"
                    r"state agency|federal agency|national agency|statutory (body|authority)|public body|public authority|government organi[sz]ation|"
                    # W12-0088 "commissioned service-type quasi-governmental institution"
                    # (added 2026-11-30, rule 9 logged)
                    r"quasi-governmental|"
                    # W12-0188 "administrative agency in Norway"; Japan's "incorporated
                    # administrative agency" (added 2026-11-30, rule 9 logged)
                    r"administrative agency|"
                    r"legislature|parliament|national assembly|municipality|city council|"
                    r"local government|provincial government|state government|"
                    r"central bank|embassy|diplomatic mission|"
                    r"permanent mission|consulate|national park|meteorological|"
                    r"geological survey|statistical office|office of the president|"
                    r"cabinet|council of ministers|presidency|armed forces|police|court)\b")
IGO = re.compile(r"\b(inter-?governmental (financial )?organi[sz]ation|"  # hyphen form added 2026-11-30 (W12-0161); "financial" (W12-0083 ESM) added 2026-11-30, rule 9 logged
                 r"international organi[sz]ation|"
                 r"united nations (specialized agency|programme|fund|body|organ)|"
                 r"multilateral development bank|regional organi[sz]ation|"
                 # interstate commission/council (added 2026-11-30, rule 9 logged)
                 r"interstate (commission|council|organi[sz]ation)|"
                 r"international financial institution)\b")
CIVIL = re.compile(r"\b(non-governmental organi[sz]ation|ngo|nonprofit organi[sz]ation|"
                   r"non-profit organi[sz]ation|not-for-profit|charitable organi[sz]ation|"
                   r"charity|foundation|advocacy group|think tank|"
                   r"trade union|labor union|labour union|political party|"
                   r"university|college|school|research institute|research center|"
                   r"research centre|academy of sciences|learned society|"
                   r"scientific organi[sz]ation|"
                   r"youth organi[sz]ation|religious organi[sz]ation|"
                   r"indigenous|environmental organi[sz]ation)\b")
MEDIA = re.compile(r"\b(newspaper|news agency|broadcaster|public broadcaster|"
                   r"television (station|channel|network)|radio station|news website|"
                   r"magazine|media company|news media)\b")
# Industry (P421/P452) values that make a body media even when "instance of" is generic
# (W12-0110: "organization" + industry "publishing of newspapers"). Book and academic
# publishing stay out: not news media (codebook K4). Added 2026-11-30, rule 9 logged.
MEDIA_INDUSTRY = re.compile(r"\b(publishing of newspapers|newspaper publishing|"
                            r"news publishing|broadcasting|news media|journalism)\b")
COMPANY = re.compile(r"\b(business|enterprise|company|corporation|conglomerate|"
                     r"subsidiary|joint-stock|public limited|limited liability|"
                     r"state-owned enterprise|airline|manufacturer|consulting firm|"
                     r"law firm|bank|insurance|holding|trade association|"
                     r"business association|industry association|employers' organi[sz]ation|"
                     r"chamber of commerce)\b")
# Kept apart: a central or development bank is not a commercial bank.
COMMERCIAL_BANK = re.compile(r"\b(commercial bank|bank|investment bank|universal bank|"
                             r"retail bank|savings bank|cooperative bank)\b")
NOT_COMMERCIAL_BANK = re.compile(r"\b(central bank|development bank|multilateral)\b")


def _lines(page: dict) -> dict:
    out = {}
    for ln in page.get("text", "").splitlines():
        if ": " in ln and not ln.startswith("Wikidata item"):
            k, v = ln.split(": ", 1)
            out[k] = [x.strip() for x in v.split(";")]
    return out


def kind_of(classes: list[str], industries: list[str] = ()) -> tuple[str, str]:
    """(kind, reason) from P31 labels, plus the industry line for media only;
    ("", why) when unclear or mixed."""
    cs = [c.lower() for c in classes]
    hits = {
        "intergovernmental": any(IGO.search(c) for c in cs),
        "media": any(MEDIA.search(c) for c in cs)
        or any(MEDIA_INDUSTRY.search(i.lower()) for i in industries),
        "public_sector": any(PUBLIC.search(c) for c in cs),
        "civil_society_and_other_non_state": any(CIVIL.search(c) for c in cs),
        BUSINESS: any(COMPANY.search(c) and not NOT_COMMERCIAL_BANK.search(c) for c in cs),
    }
    if hits["intergovernmental"]:
        return "other", "intergovernmental body"
    if hits["media"]:  # K4 whoever owns it (B15)
        return "media", ""
    non = [k for k in ("public_sector", "civil_society_and_other_non_state") if hits[k]]
    if hits[BUSINESS] and non:
        return "", "mixed classes"
    if len(non) == 2:
        return "", "mixed classes"
    if non:
        return non[0], ""
    if hits[BUSINESS]:
        return BUSINESS, ""
    return "", "no class mapped" if cs else "no class"


def _same(a: str, b: str) -> bool:
    return bool(a) and N.norm(a) == N.norm(b)


def _country_ok(countries: list[str], delegation: str) -> bool:
    """The item's country is the nominating country: equal, or one name contains the other
    ("United Kingdom" in "United Kingdom of Great Britain and Northern Ireland")."""
    d = delegation.lower()
    return any(c and (c == d or c in d or d in c) for c in countries)


def assess(case: dict, pages: list[dict]) -> dict:
    names = [case["name"], *(case.get("other_spellings") or [])]
    country = (case.get("country_context") or "").lower()
    for p in pages:
        if p.get("kind") != "registry:wikidata":
            continue
        if not any(_same(p.get("title") or "", n) for n in names):
            continue
        f = _lines(p)
        classes = f.get("instance of", [])
        kind, why = kind_of(classes, f.get("industry", []))
        countries = [c.lower() for c in f.get("country", [])]
        if countries and not _country_ok(countries, country):
            continue
        if not countries and why != "intergovernmental body":
            continue
        if not kind:
            return {"kind": "", "reason": why, "url": p["url"], "instance_of": classes}
        bank = kind == BUSINESS and any(COMMERCIAL_BANK.search(c.lower())
                                        and not NOT_COMMERCIAL_BANK.search(c.lower())
                                        for c in classes)
        return {"kind": kind, "reason": why, "url": p["url"], "instance_of": classes,
                "commercial_bank": bank, "quote": "instance of: " + "; ".join(classes)}
    return {"kind": "", "reason": "no matching item"}


def next_step(case: dict, k: dict, ref: dict | None = None) -> str:
    """ref: the case's reference_kinds entry (admitted-NGO list), which comes first."""
    if ref and ref.get("next_step"):
        return ref["next_step"]
    if k.get("kind") == BUSINESS:
        return "no search: commercial bank, tier 3 from the bank table" if k.get(
            "commercial_bank") else "full search"
    if k.get("kind"):
        return "no search: non-business body (register)"
    kind, rid = N.kind(case["name"], case.get("country_context", ""))
    if rid == "N-BUS-BANK":
        return "no search: commercial bank, tier 3 from the bank table"
    # The name rules as they stand now, not the known_kind stored when the queue was built
    # (rules added after the queue was built still apply; 2026-11-30, rule 9 logged). A
    # non-business body with an energy or commercial word keeps its search (F11).
    if kind and kind != BUSINESS and not N.energy_remit(case["name"]):
        return "no search: non-business body (name rule)"
    return "full search" if BUSINESS in (kind, case.get("known_kind")) else "identity search"


def main() -> None:
    cmd, wave = sys.argv[1], int(sys.argv[2])
    folder = BASE / f"wave{wave}"
    rows = json.loads((folder / "inputs.json").read_text())
    if cmd == "fetch":
        problems = 0
        with registries.client() as http:
            for i, r in enumerate(rows, 1):
                _, prob = registries.lookup(r["name"], http, folder / "registers")
                problems += bool(prob)
                if i % 100 == 0:
                    print(i, "looked up,", problems, "with a register not reached", flush=True)
        print(len(rows), "looked up,", problems, "with a register not reached")
        return
    from analysis import reference_kinds as RK
    ref = RK.load()["orgs"]
    out = {}
    for r in rows:
        k = assess(r, cached_pages(r["name"], folder / "registers"))
        key = f"{r['country_context']}||{N.norm(r['name'])}"
        k["next_step"] = next_step(r, k, ref.get(key))
        out[r["case"]] = {"key": key, **k}
    (folder / "register_kinds.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print(Counter(v["next_step"] for v in out.values()))
    print(Counter(v.get("kind") or "-" for v in out.values()))


def cached_pages(name: str, cache: Path) -> list[dict]:
    """Register pages from the cache only, never the network (same keys as registries.lookup)."""
    pages = []
    for source in ("wikidata", "gleif"):
        p = cache / f"{hashlib.sha256(f'{source}:{name}'.encode()).hexdigest()[:24]}.json"
        if p.exists():
            pages += json.loads(p.read_text())
    return pages


if __name__ == "__main__":
    main()
