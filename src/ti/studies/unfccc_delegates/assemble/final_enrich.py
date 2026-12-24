"""Second pass over the final-list delegate table. Rules: docs/decisions.md, 2026-12-08, "final_enrich.py".

Run from the study folder, after final_list.py and final_new_orgs.py build (final_list.py rewrites the table):
    uv run python -I -m ti.studies.unfccc_delegates.assemble.final_enrich

It rewrites data/processed/delegates_working.csv with
1. earlier-year organisations matched to an entity of the provisional list by looser rules
   (earlier_entity* columns; kind_if_/energy_if_earlier_organisation filled when the entity has one label);
2. loose candidates on the Banking on Climate Chaos 2026 expansion company list for earlier-year and new
   organisations (expansion_list_* columns; exact names recorded as such, the rest marked by eye in
   EXPANSION_MARKS; no strict label changes);
3. new organisations given a kind from the name rules or from a saved look-up whose quote was found on its page;
and writes counts-only tables to outputs/final-list/: earlier_entity_match.csv, expansion_list_candidates.csv,
new_organisations_kind.csv, dropped_added_*.csv.
"""

from __future__ import annotations

import re
import unicodedata
from collections import defaultdict
from pathlib import Path

import pandas as pd
from rapidfuzz import fuzz, process

from ti.studies.unfccc_delegates import tables
from ti.studies.unfccc_delegates.assemble import delegates_share
from ti.studies.unfccc_delegates.lookups import one_pass as OP
from ti.studies.unfccc_delegates.prepare.orgs import is_country_scoped, normalise_org_name
from ti.studies.unfccc_delegates.rules import name_rules as N

DELEGATES = tables.WORKING
OUT = Path("outputs/final-list")
REF = Path("data/processed/reference/bocc_expansion_companies_2026.csv")
BIZ = "business_and_commercial"
NEW = (
    "not on the provisional list",
    "same delegation and organisation, but its provisional rows carry different labels",
)
FUZZY = 92

# ---------------------------------------------------------------------------------------------------------------
# 1. earlier-year organisation -> entity


def f_clean(s: str) -> str:
    return normalise_org_name(s, strip_legal=False) or ""


def f_words(s: str) -> str:
    return " ".join(sorted((normalise_org_name(s, strip_legal=True) or "").split()))


def f_expand(s: str) -> str:
    return f_words(N.correct_typos(N.expand(N.norm(s))))


def initials(s: str) -> str:
    w = [
        t
        for t in (normalise_org_name(s, strip_legal=True) or "").split()
        if t
        not in {
            "of",
            "and",
            "the",
            "for",
            "de",
            "du",
            "la",
            "le",
            "el",
            "y",
            "e",
            "et",
            "des",
            "do",
            "da",
        }
    ]
    return "".join(t[0] for t in w) if len(w) >= 3 else ""


FORMS = (
    ("b", "same delegation, a spelling of the entity", "high", f_clean),
    ("c", "same delegation, same words in any order, legal endings removed", "medium", f_words),
    (
        "d",
        "same delegation, abbreviations written out and misspellings corrected",
        "medium",
        f_expand,
    ),
)


class Entities:
    """Spellings of each entity, by delegation. `spellings` has columns org_id, delegation, spelling."""

    def __init__(self, spellings: pd.DataFrame):
        s = spellings.drop_duplicates()
        self.raw = defaultdict(set)
        self.same = {c: defaultdict(set) for c, *_ in FORMS}
        self.anywhere = {c: defaultdict(set) for c, *_ in FORMS}
        self.ini = defaultdict(set)
        self.acr = defaultdict(set)
        self.by_delegation = defaultdict(lambda: defaultdict(set))
        for oid, dl, sp in s.itertuples(index=False):
            self.raw[(dl, sp.strip().casefold())].add(oid)
            for c, _, _, fn in FORMS:
                v = fn(sp)
                if v:
                    self.same[c][(dl, v)].add(oid)
                    self.anywhere[c][v].add(oid)
            if initials(sp):
                self.ini[(dl, initials(sp))].add(oid)
            one = f_clean(sp)
            if one and " " not in one and len(one) >= 3:
                self.acr[(dl, one)].add(oid)
            if f_words(sp):
                self.by_delegation[dl][f_words(sp)].add(oid)

    def match(self, delegation: str, org: str) -> tuple[str, str, str]:
        """(org_id, method, confidence); first rule that points to exactly one entity wins."""

        def one(ids):
            return next(iter(ids)) if len(ids) == 1 else ""

        if hit := one(self.raw.get((delegation, org.strip().casefold()), ())):
            return hit, "a same delegation, same organisation as written", "high"
        for c, label, conf, fn in FORMS:
            v = fn(org)
            if v and (hit := one(self.same[c].get((delegation, v), ()))):
                return hit, f"{c} {label}", conf
        cl = f_clean(org)
        if (
            cl
            and " " not in cl
            and len(cl) >= 3
            and (hit := one(self.ini.get((delegation, cl), ())))
        ):
            return hit, "e same delegation, initials of an entity spelling", "low"
        if initials(org) and (hit := one(self.acr.get((delegation, initials(org)), ()))):
            return hit, "e same delegation, the entity is written as its initials", "low"
        if len(f_words(org).split()) >= 2 and not is_country_scoped(normalise_org_name(org) or ""):
            for c, label, _, fn in FORMS:
                v = fn(org)
                if v and (hit := one(self.anywhere[c].get(v, ()))):
                    return (
                        hit,
                        "f same name under another delegation (" + label.split(", ", 1)[1] + ")",
                        "low",
                    )
        pool = self.by_delegation.get(delegation, {})
        v = f_words(org)
        if v and len(v) >= 6 and pool:
            near = process.extract(
                v, list(pool), scorer=fuzz.token_sort_ratio, score_cutoff=FUZZY, limit=5
            )
            if hit := one({oid for n, _, _ in near for oid in pool[n]}):
                return hit, f"g same delegation, spelling at least {FUZZY}% alike", "low"
        return "", "", ""


def entity_labels(prov: pd.DataFrame) -> pd.DataFrame:
    """Per entity: its kind and energy label when every provisional row of it agrees, else blank."""
    g = prov.dropna(subset=["org_id"]).groupby("org_id")

    def one(s):
        return s.iloc[0] if s.nunique(dropna=False) == 1 and isinstance(s.iloc[0], str) else ""

    return pd.DataFrame(
        {"kind": g.kind.agg(one), "energy": g.energy.agg(one), "name": g.org_canonical_name.first()}
    )


# ---------------------------------------------------------------------------------------------------------------
# 2. expansion company list, loose

LEGAL = {
    "ltd",
    "limited",
    "plc",
    "inc",
    "corp",
    "corporation",
    "co",
    "company",
    "sa",
    "ag",
    "nv",
    "spa",
    "asa",
    "bhd",
    "tbk",
    "pt",
    "pjsc",
    "ojsc",
    "jsc",
    "llc",
    "lp",
    "se",
    "oyj",
    "ab",
    "as",
    "sae",
    "bv",
    "gmbh",
    "pcl",
    "sarl",
    "saoc",
    "saog",
    "psc",
    "kk",
    "lda",
    "srl",
    "pte",
    "pty",
    "the",
    "public",
    "berhad",
    "persero",
    "group",
    "holding",
    "holdings",
}
GENERIC = set(
    [
        "energy",
        "energies",
        "power",
        "petroleum",
        "national",
        "corporation",
        "resources",
        "international",
        "electric",
        "electricity",
        "mining",
        "mineral",
        "minerals",
        "coal",
        "steel",
        "industries",
        "industry",
        "investment",
        "investments",
        "development",
        "china",
        "chinese",
        "india",
        "indian",
        "indonesia",
        "japan",
        "korea",
        "american",
        "america",
        "africa",
        "african",
        "southern",
        "northern",
        "eastern",
        "western",
        "central",
        "pacific",
        "atlantic",
        "global",
        "world",
        "general",
        "united",
        "state",
        "states",
        "generation",
        "generating",
        "authority",
        "company",
        "trading",
        "shipping",
        "natural",
        "pipeline",
        "pipelines",
        "utilities",
        "utility",
        "infrastructure",
        "partners",
        "capital",
        "financial",
        "management",
        "services",
        "service",
        "engineering",
        "construction",
        "chemical",
        "chemicals",
        "heavy",
        "first",
        "great",
        "south",
        "north",
        "east",
        "west",
        "australia",
        "australian",
        "canada",
        "canadian",
        "british",
        "french",
        "german",
        "russian",
        "saudi",
        "arabian",
        "thailand",
        "malaysia",
        "vietnam",
        "turkey",
        "turkish",
        "brazil",
        "mexico",
        "nigeria",
        "enterprise",
        "enterprises",
        "commercial",
        "exploration",
        "production",
        "transmission",
        "distribution",
        "limited",
        "public",
        "holding",
        "midstream",
        "upstream",
        "offshore",
        "operating",
        "products",
        "marine",
        "transport",
        "transportation",
        "technology",
        "technologies",
        "thermal",
        "board",
        "republic",
        "federal",
        "provincial",
        "municipal",
        "bank",
        "banking",
        "union",
        "standard",
        "alliance",
        "pioneer",
        "summit",
        "frontier",
        "continental",
        "reliance",
        "tokyo",
        "osaka",
        "kansai",
        "beijing",
        "shanghai",
        "guangdong",
        "shandong",
        "shanxi",
        "jiangsu",
        "zhejiang",
        "hubei",
        "hunan",
        "texas",
        "dakota",
        "colorado",
        "oklahoma",
        "delta",
        "sierra",
        "harbour",
        "harbor",
        "vista",
        "ocean",
        "river",
        "mountain",
        "valley",
        "crescent",
        "diamond",
        "golden",
        "silver",
        "black",
        "white",
        "green",
        "blue",
        "cement",
        "metals",
        "metal",
        "aluminium",
        "copper",
        "nuclear",
        "renewable",
        "renewables",
        "solar",
        "university",
        "institute",
        "ministry",
        "agency",
        "council",
        "foundation",
        "association",
        "commission",
        "office",
        "department",
        "urban",
        "communications",
        "cooperative",
        "asset",
        "assets",
        "environnement",
        "agricultural",
        "special",
        "europe",
        "azerbaijan",
        "shenzhen",
        "private",
        "county",
        "trust",
        "paulo",
        "islands",
        "guangxi",
        "district",
        "mongolia",
        "industrial",
        "clean",
        "france",
        "hydropower",
        "markets",
        "basin",
        "supply",
        "energie",
        "kuwait",
        "societe",
        "terra",
        "bulgarian",
        "division",
        "dhabi",
        "banco",
        "grupo",
        "california",
        "export",
        "import",
        "grand",
        "brasileiro",
        "joint",
        "anhui",
        "integrated",
        "belgium",
        "tierra",
        "hebei",
        "italia",
        "tianjin",
        "argentina",
        "reform",
        "liability",
        "negara",
        "three",
        "conservancy",
        "petroleo",
        "branch",
        "ontario",
        "stock",
        "press",
        "overseas",
        "motor",
        "luxembourg",
        "ports",
        "companhia",
        "corridor",
        "empresa",
        "colombia",
        "equipment",
        "companies",
        "invest",
        "citizen",
        "material",
        "suriname",
        "wisconsin",
        "corps",
        "alberta",
        "machinery",
        "petrochemical",
        "electricite",
        "pearl",
        "harbin",
        "express",
        "nexus",
        "ningxia",
        "challenge",
        "range",
        "infrastructures",
        "nasional",
        "light",
        "camino",
        "commodities",
        "comision",
        "double",
        "eagle",
        "dubai",
        "elevation",
        "transfer",
        "plastics",
        "generacion",
        "genesis",
        "guizhou",
        "energetica",
        "jinan",
        "manufacturing",
        "metro",
        "hellas",
        "paper",
        "olympus",
        "industri",
        "prairie",
        "qingdao",
        "qinghai",
        "ranger",
        "revolution",
        "jilin",
        "financing",
        "yulin",
        "flame",
        "street",
        "societa",
        "trans",
        "vital",
        "zhangzhou",
    ]
)

# Candidates read by eye from the two names only (organisation as normalised by `norm`, listed issuer name).
# Marks: "same company", "group member", "different", "unsure". Anything not listed here stays "not yet read".
# Read on 2026-12-08: every pair found through one shared word is a different body (the word is an everyday
# one such as 'environment' or 'water'); the one pair found through initials alone is left unsure.
EXPANSION_MARKS: dict[tuple[str, str], str] = {
    (
        "agenci nacional de aguas e saneamento basico ana",
        "Empresa Nacional del Petroleo (ENAP)",
    ): "different",
    (
        "agencia nacional de telecomunicacoes brazilian national telecommunications agency anatel",
        "Empresa Nacional del Petroleo (ENAP)",
    ): "different",
    (
        "azerbaijan state water resources agency",
        "Chongqing Three Gorges Water Conservancy and Electric Power Co Ltd",
    ): "different",
    (
        "azerbaijan state water resources agency",
        "Dubai Electricity and Water Authority PJSC",
    ): "different",
    ("business development", "Xuzhou Mining Business Group Co Ltd"): "different",
    (
        "conseil economique et social",
        "Rudong County Dongtai Social Development Investment Co Ltd",
    ): "different",
    ("consejo nacional para la etica publica", "Empresa Nacional del Petroleo (ENAP)"): "different",
    (
        "conselho nacional de desenvolvimento cientifico e tecnologico",
        "Empresa Nacional del Petroleo (ENAP)",
    ): "different",
    ("director of hrh crown prince s protocol", "Triple Crown Resources LLC"): "different",
    (
        "district secretariat of environment of bogota",
        "Wuxi Huaguang Environment & Energy Group Co Ltd",
    ): "different",
    ("environment", "Wuxi Huaguang Environment & Energy Group Co Ltd"): "different",
    (
        "environment and climate change",
        "Wuxi Huaguang Environment & Energy Group Co Ltd",
    ): "different",
    (
        "environment and urban planning of olinda",
        "Wuxi Huaguang Environment & Energy Group Co Ltd",
    ): "different",
    ("environment department", "Wuxi Huaguang Environment & Energy Group Co Ltd"): "different",
    ("environment hubs", "Wuxi Huaguang Environment & Energy Group Co Ltd"): "different",
    (
        "federal ministry of budget and economic planning",
        "Adani Ports and Special Economic Zone Ltd",
    ): "different",
    (
        "federal ministry of budget and economic planning",
        "Rongcheng Economic Development Investment Corp",
    ): "different",
    (
        "federation of egyptian industries",
        "Egyptian General Petroleum Corporation (EGPC)",
    ): "different",
    (
        "friends of environment center",
        "Wuxi Huaguang Environment & Energy Group Co Ltd",
    ): "different",
    (
        "general directorate for defence and security",
        "Japan Organization for Metals and Energy Security (JOGMEC)",
    ): "different",
    (
        "green shield organization",
        "Japan Organization for Metals and Energy Security (JOGMEC)",
    ): "different",
    ("higher economic school", "Adani Ports and Special Economic Zone Ltd"): "different",
    ("higher economic school", "Rongcheng Economic Development Investment Corp"): "different",
    ("hrh crown prince media", "Triple Crown Resources LLC"): "different",
    ("hrh crown prince protocol", "Triple Crown Resources LLC"): "different",
    (
        "inner west community energy",
        "Inner Mongolia Mengdian Huaneng Thermal Power Co Ltd",
    ): "different",
    ("inner west community energy", "Inner Mongolia Yitai Coal Co Ltd"): "different",
    (
        "japan water forum",
        "Chongqing Three Gorges Water Conservancy and Electric Power Co Ltd",
    ): "different",
    ("japan water forum", "Dubai Electricity and Water Authority PJSC"): "different",
    (
        "ministry of economic development of russian federation",
        "Adani Ports and Special Economic Zone Ltd",
    ): "different",
    (
        "ministry of economic development of russian federation",
        "Rongcheng Economic Development Investment Corp",
    ): "different",
    ("ministry of environment", "Wuxi Huaguang Environment & Energy Group Co Ltd"): "different",
    (
        "ministry of environment and energy security",
        "Japan Organization for Metals and Energy Security (JOGMEC)",
    ): "different",
    (
        "ministry of environment and energy security",
        "Wuxi Huaguang Environment & Energy Group Co Ltd",
    ): "different",
    (
        "ministry of environment and natural resources",
        "Wuxi Huaguang Environment & Energy Group Co Ltd",
    ): "different",
    (
        "ministry of environment and security energy",
        "Japan Organization for Metals and Energy Security (JOGMEC)",
    ): "different",
    (
        "ministry of environment and security energy",
        "Wuxi Huaguang Environment & Energy Group Co Ltd",
    ): "different",
    (
        "ministry of environment and tourism",
        "Wuxi Huaguang Environment & Energy Group Co Ltd",
    ): "different",
    (
        "ministry of environment climate change and natural resources gambia",
        "Wuxi Huaguang Environment & Energy Group Co Ltd",
    ): "different",
    (
        "ministry of environment egypt",
        "Wuxi Huaguang Environment & Energy Group Co Ltd",
    ): "different",
    (
        "ministry of environment plateau",
        "Wuxi Huaguang Environment & Energy Group Co Ltd",
    ): "different",
    (
        "ministry of environment urbanisation and climate change",
        "Wuxi Huaguang Environment & Energy Group Co Ltd",
    ): "different",
    (
        "ministry of environment urbanization and climate change",
        "Wuxi Huaguang Environment & Energy Group Co Ltd",
    ): "different",
    (
        "ministry of internally displaced persons from occupied territories labour health and social affairs of georgia",
        "Rudong County Dongtai Social Development Investment Co Ltd",
    ): "different",
    (
        "ministry of labour and social protection of population",
        "Rudong County Dongtai Social Development Investment Co Ltd",
    ): "different",
    (
        "ministry of natural resources environment and climate change",
        "Wuxi Huaguang Environment & Energy Group Co Ltd",
    ): "different",
    (
        "ministry of planning and economic development and international cooperation national initiative for smart green projects",
        "Adani Ports and Special Economic Zone Ltd",
    ): "different",
    (
        "ministry of planning and economic development and international cooperation national initiative for smart green projects",
        "Rongcheng Economic Development Investment Corp",
    ): "different",
    (
        "ministry of security",
        "Japan Organization for Metals and Energy Security (JOGMEC)",
    ): "different",
    (
        "ministry of social welfare family care and demography",
        "Rudong County Dongtai Social Development Investment Co Ltd",
    ): "different",
    (
        "ministry of water and energy of federal democratic republic of ethiopia",
        "Chongqing Three Gorges Water Conservancy and Electric Power Co Ltd",
    ): "different",
    (
        "ministry of water and energy of federal democratic republic of ethiopia",
        "Dubai Electricity and Water Authority PJSC",
    ): "different",
    (
        "ministry of water and environment",
        "Chongqing Three Gorges Water Conservancy and Electric Power Co Ltd",
    ): "different",
    (
        "ministry of water and environment",
        "Dubai Electricity and Water Authority PJSC",
    ): "different",
    (
        "ministry of water and environment",
        "Wuxi Huaguang Environment & Energy Group Co Ltd",
    ): "different",
    (
        "ministry of water resources bangladesh",
        "Chongqing Three Gorges Water Conservancy and Electric Power Co Ltd",
    ): "different",
    (
        "ministry of water resources bangladesh",
        "Dubai Electricity and Water Authority PJSC",
    ): "different",
    (
        "municipal state enterprise on right of economic management secondary school no 101",
        "Adani Ports and Special Economic Zone Ltd",
    ): "different",
    (
        "municipal state enterprise on right of economic management secondary school no 101",
        "Rongcheng Economic Development Investment Corp",
    ): "different",
    (
        "nam youth organization",
        "Japan Organization for Metals and Energy Security (JOGMEC)",
    ): "different",
    (
        "national agency for social protection under president of republic of uzbekistan",
        "Rudong County Dongtai Social Development Investment Co Ltd",
    ): "different",
    (
        "national committee on energy efficiency innovation and certification nceeic",
        "SK Innovation Co Ltd",
    ): "different",
    (
        "national committee on energy efficiency innovation and certification nceeic",
        "Shandong Hi-Tech Innovation Construction Investment Group Co Ltd",
    ): "different",
    (
        "national intelligence and security service",
        "Japan Organization for Metals and Energy Security (JOGMEC)",
    ): "different",
    (
        "national water and basic sanitation agency ana",
        "Chongqing Three Gorges Water Conservancy and Electric Power Co Ltd",
    ): "different",
    (
        "national water and basic sanitation agency ana",
        "Dubai Electricity and Water Authority PJSC",
    ): "different",
    (
        "norwegian ministry of climate and environment",
        "Wuxi Huaguang Environment & Energy Group Co Ltd",
    ): "different",
    (
        "republican state enterprise on right of economic management y altynsarin national academy of education of ministry of education of republic of kazakhstan",
        "Adani Ports and Special Economic Zone Ltd",
    ): "different",
    (
        "republican state enterprise on right of economic management y altynsarin national academy of education of ministry of education of republic of kazakhstan",
        "Rongcheng Economic Development Investment Corp",
    ): "different",
    ("turkish ukrainian business association", "Xuzhou Mining Business Group Co Ltd"): "different",
    (
        "turkish water institute suen",
        "Chongqing Three Gorges Water Conservancy and Electric Power Co Ltd",
    ): "different",
    ("turkish water institute suen", "Dubai Electricity and Water Authority PJSC"): "different",
    (
        "united nations environment programme unep",
        "Wuxi Huaguang Environment & Energy Group Co Ltd",
    ): "different",
    ("wanita kreasi indonesia", "PT Petrindo Jaya Kreasi Tbk"): "different",
    ("water", "Chongqing Three Gorges Water Conservancy and Electric Power Co Ltd"): "different",
    ("water", "Dubai Electricity and Water Authority PJSC"): "different",
    ("wep", "Wisconsin Electric Power Company"): "unsure",
    (
        "women action towards economic development wated",
        "Adani Ports and Special Economic Zone Ltd",
    ): "different",
    (
        "women action towards economic development wated",
        "Rongcheng Economic Development Investment Corp",
    ): "different",
}


def norm(s: str) -> str:
    s = (
        unicodedata.normalize("NFKD", str(s))
        .encode("ascii", "ignore")
        .decode()
        .lower()
        .replace("&", " and ")
    )
    return " ".join(t for t in re.sub(r"[^a-z0-9 ]", " ", s).split() if t not in LEGAL)


class ExpansionList:
    def __init__(self, ref: pd.DataFrame):
        self.ref = ref.fillna("").reset_index(drop=True)
        self.exact: dict[str, int] = {}
        self.phr, self.tok, self.ini = [], defaultdict(set), defaultdict(set)
        for i, r in self.ref.iterrows():
            full, short = norm(r.name_no_bracket), norm(r.short_name)
            for k in {full, short, norm(r.issuer_name)} - {""}:
                self.exact.setdefault(k, i)
            if len(full.split()) >= 2 or len(full) >= 8:
                self.phr.append(
                    (
                        re.compile(rf"(?<![a-z0-9]){re.escape(full)}(?![a-z0-9])"),
                        i,
                        "contains listed name",
                    )
                )
            if len(short) >= 4:
                self.phr.append(
                    (
                        re.compile(rf"(?<![a-z0-9]){re.escape(short)}(?![a-z0-9])"),
                        i,
                        "contains short name",
                    )
                )
            for t in set((full + " " + short).split()):
                if len(t) >= 5 and t not in GENERIC and not t.isdigit():
                    self.tok[t].add(i)
            w = [t for t in full.split() if t not in {"of", "and", "de", "do", "du", "la", "el"}]
            if len(w) >= 3:
                self.ini["".join(x[0] for x in w)].add(i)

    def candidates(self, org: str) -> list[tuple[str, str]]:
        """[(listed issuer name, why)]; an exact name gives one row with why 'exact name'."""
        n = norm(org)
        if not n:
            return []
        if n in self.exact:
            return [(self.ref.issuer_name[self.exact[n]], "exact name")]
        found: dict[int, str] = {}
        for pat, i, why in self.phr:
            if pat.search(n):
                found.setdefault(i, why)
        for t in set(n.split()):
            if t in self.tok and len(self.tok[t]) <= 3:
                for i in self.tok[t]:
                    found.setdefault(i, f"shares the word '{t}'")
        if " " not in n and len(n) >= 3:
            for i in self.ini.get(n, ()):
                found.setdefault(i, "initials of listed name")
        return [(self.ref.issuer_name[i], why) for i, why in found.items()]


def expansion_columns(orgs: pd.Series, xl: ExpansionList, marks: dict) -> pd.DataFrame:
    """For each organisation text: the best candidate, how it was found, and its mark."""
    rank = {
        "same company (exact name)": 0,
        "same company": 1,
        "group member": 2,
        "unsure": 3,
        "not yet read": 4,
        "different": 5,
    }
    out = []
    for o in orgs:
        best = ("", "", "")
        for issuer, why in xl.candidates(o) if o else []:
            mark = (
                "same company (exact name)"
                if why == "exact name"
                else marks.get((norm(o), issuer), "not yet read")
            )
            if not best[0] or rank[mark] < rank[best[2]]:
                best = (issuer, why, mark)
        out.append(best)
    return pd.DataFrame(
        out,
        columns=["expansion_list_company", "expansion_list_method", "expansion_list_mark"],
        index=orgs.index,
    )


# ---------------------------------------------------------------------------------------------------------------
# 3. new organisations: a kind from the name rule or a quote-checked look-up


def new_kind(rule: dict | None, rec: dict | None) -> dict:
    """Columns for one new organisation. `rule` is its line of the rule table, `rec` its saved look-up."""
    o = dict(
        kind="",
        kind_method="",
        identified_by="",
        kind_confidence="",
        kind_rule="",
        kind_source_url="",
        kind_quote="",
        new_lookup_fossil="",
        new_lookup_renewable="",
        new_lookup_check="",
    )
    if rec:
        o.update(
            new_lookup_fossil=rec.get("fossil", ""),
            new_lookup_renewable=rec.get("renewable", ""),
            new_lookup_check=rec.get("check", "") or "no quote given",
        )
    by_rule = rule and rule.get("kind_by_name_rule") not in (None, "", "unknown")
    if (
        rec
        and rec.get("check") == OP.ON_PAGE
        and rec.get("identified") == "yes"
        and rec.get("kind") not in ("", "unknown")
    ):
        o.update(
            kind=rec["kind"],
            kind_method="organisation look-up (quote on page, new on the final list)",
            identified_by="2 identified by web search",
            kind_confidence="medium",
            kind_source_url=rec.get("url", ""),
            kind_quote=rec.get("quote", ""),
        )
    elif by_rule:
        o.update(
            kind=rule["kind_by_name_rule"],
            kind_method="name rule (new on the final list)",
            identified_by="1 identified by rule",
            kind_confidence=rule.get("name_rule_confidence", ""),
            kind_rule=rule.get("name_rule", ""),
        )
    elif rec:
        o.update(
            kind="unknown",
            kind_method="organisation look-up, not identified (new on the final list)",
            identified_by="3 searched, still unknown",
        )
    if o["kind"] == BIZ:
        o.update(
            business_sector="unknown",
            energy_category="open",
            energy_category_proposed="open: still unknown",
        )
    else:
        o.update(business_sector="", energy_category="", energy_category_proposed="")
    return o


# ---------------------------------------------------------------------------------------------------------------
# 4. dropped and added delegates, counts only


def dropped_added(prov: pd.DataFrame, fin: pd.DataFrame, by: str) -> pd.DataFrame:
    """`prov` and `fin`: one row per person counted once, with person_key and the column `by`.
    Per value: how many were on each list, how many left and joined, and the shares."""
    p, f = prov.dropna(subset=["person_key"]), fin.dropna(subset=["person_key"])
    gone, came = ~p.person_key.isin(set(f.person_key)), ~f.person_key.isin(set(p.person_key))
    t = (
        pd.DataFrame(
            {
                "provisional": p[by].value_counts(),
                "dropped": p.loc[gone, by].value_counts(),
                "final": f[by].value_counts(),
                "added": f.loc[came, by].value_counts(),
            }
        )
        .fillna(0)
        .astype(int)
    )
    t["dropped_pct_of_provisional"] = (
        100 * t.dropped / t.provisional.where(t.provisional > 0)
    ).round(1)
    t["added_pct_of_final"] = (100 * t.added / t.final.where(t.final > 0)).round(1)
    t["net"] = t.final - t.provisional
    return t.rename_axis(by).sort_values("provisional", ascending=False).reset_index()


NEAR_NAME = 90


def fold_name(n: str) -> str:
    """A name with accents, dotless letters, punctuation and word order ignored."""
    t = (
        unicodedata.normalize("NFKD", str(n).replace("ı", "i").replace("İ", "I"))
        .encode("ascii", "ignore")
        .decode()
    )
    return " ".join(sorted(re.sub(r"[^a-z0-9 ]", " ", t.lower()).split()))


def respelled(prov: pd.DataFrame, fin: pd.DataFrame) -> pd.DataFrame:
    """Per delegation: dropped and added persons, and how many added persons have a dropped person in the same
    delegation whose name shares two or more words and is at least NEAR_NAME% alike (one name may contain the
    other). Those are probably one person written differently, counted as both dropped and added. Counts only."""
    p, f = prov.dropna(subset=["person_key"]), fin.dropna(subset=["person_key"])
    gone, came = p[~p.person_key.isin(set(f.person_key))], f[~f.person_key.isin(set(p.person_key))]
    rows = []
    for dl in sorted(set(gone.delegation) | set(came.delegation)):
        a = [fold_name(n) for n in gone.Name[gone.delegation == dl]]
        b = [fold_name(n) for n in came.Name[came.delegation == dl]]
        same = 0
        for x in b:
            near = (
                process.extract(x, a, scorer=fuzz.token_set_ratio, score_cutoff=NEAR_NAME, limit=5)
                if a
                else []
            )
            same += any(len(set(x.split()) & set(y.split())) >= 2 for y, _, _ in near)
        rows.append((dl, len(a), len(b), same))
    return pd.DataFrame(
        rows, columns=["delegation", "dropped", "added", "added_probably_same_person_respelled"]
    )


# ---------------------------------------------------------------------------------------------------------------


def main() -> None:
    from ti.studies.unfccc_delegates.assemble import final_list as FL
    from ti.studies.unfccc_delegates.prepare.clean import clean_series_steps, person_key

    d = pd.read_csv(DELEGATES, dtype=str, encoding="utf-8-sig").fillna("")
    d["delegation"] = clean_series_steps(d["Nominated by"])["final"]
    prov = FL.load_provisional()
    orgs = pd.read_parquet(tables.ORGS_CLEANED)

    # 1 ---- entity spellings per delegation
    where = prov.dropna(subset=["org_id"])[["org_id", "delegation"]].drop_duplicates()
    sp = pd.concat(
        [
            orgs[["org_id", c]].explode(c).rename(columns={c: "spelling"})
            for c in ("raw_spellings", "clean_spellings")
        ]
        + [
            orgs[["org_id", "canonical_name"]].rename(columns={"canonical_name": "spelling"}),
            prov.dropna(subset=["org_id"])[["org_id", "Home organization"]].rename(
                columns={"Home organization": "spelling"}
            ),
        ]
    ).dropna()
    sp = sp[sp.spelling.astype(str).str.strip() != ""].drop_duplicates()
    ents = Entities(where.merge(sp, on="org_id")[["org_id", "delegation", "spelling"]])
    lab = entity_labels(prov)
    cache: dict = {}
    hits = [
        cache.setdefault((a, o), ents.match(a, o)) if o else ("", "", "")
        for a, o in zip(d.delegation, d.earlier_organisation, strict=False)
    ]
    d["earlier_entity_id"] = [h[0] for h in hits]
    d["earlier_entity"] = d.earlier_entity_id.map(lab.name).fillna("")
    d["earlier_entity_method"] = [h[1] for h in hits]
    d["earlier_entity_confidence"] = [h[2] for h in hits]
    ek, ee = (
        d.earlier_entity_id.map(lab.kind).fillna(""),
        d.earlier_entity_id.map(lab.energy).fillna(""),
    )
    d["kind_if_earlier_organisation"] = d.kind_if_earlier_organisation.where(
        d.kind_if_earlier_organisation != "", ek
    )
    fill = (d.energy_if_earlier_organisation == "") & (d.kind_if_earlier_organisation == BIZ)
    d.loc[fill, "energy_if_earlier_organisation"] = ee[fill]
    e = d[d.earlier_organisation != ""]
    t = e.assign(
        method=e.earlier_entity_method.replace("", "no entity found"),
        label=e.kind_if_earlier_organisation.replace("", "(no single label)"),
    )
    pd.crosstab(t.method, t.label, margins=True).to_csv(OUT / "earlier_entity_match.csv")

    # 3 ---- new organisations
    is_new = d.match_method.isin(NEW) & (d.no_org_reason == "")
    rules = pd.read_csv(
        OUT / "new_organisations_rules.csv", dtype=str, encoding="utf-8-sig"
    ).fillna("")
    rules = rules.set_index("key").to_dict("index")
    recs = OP.reviewed(OP.RECORDS)
    keys = pd.Series(
        [
            OP.key(a, o)
            for a, o in zip(d.delegation[is_new], d["Home organization"][is_new], strict=False)
        ],
        index=d.index[is_new],
    )
    for c in ("new_lookup_fossil", "new_lookup_renewable", "new_lookup_check"):
        d[c] = ""
    filled = pd.DataFrame([new_kind(rules.get(k), recs.get(k)) for k in keys], index=keys.index)
    d.loc[is_new, filled.columns] = filled
    n = d[is_new & d.counted_once.str.lower().eq("true")]
    n.assign(
        kind=n.kind.replace("", "(not yet looked up)"),
        kind_method=n.kind_method.replace("", "(none)"),
    ).groupby(["kind_method", "kind"]).size().rename("delegates").reset_index().to_csv(
        OUT / "new_organisations_kind.csv", index=False
    )

    # 2 ---- expansion list, loose, for earlier-year and new organisations
    xl = ExpansionList(pd.read_csv(REF))
    text = d.earlier_organisation.where(
        d.earlier_organisation != "", d["Home organization"].where(is_new, "")
    )
    uniq = pd.Series(sorted(set(text) - {""}))
    cols = expansion_columns(uniq, xl, EXPANSION_MARKS).assign(org=uniq.values).set_index("org")
    for c in cols.columns:
        d[c] = text.map(cols[c]).fillna("")
    cand = [
        (
            o,
            norm(o),
            issuer,
            why,
            "same company (exact name)"
            if why == "exact name"
            else EXPANSION_MARKS.get((norm(o), issuer), "not yet read"),
        )
        for o in uniq
        for issuer, why in xl.candidates(o)
    ]
    cand = pd.DataFrame(
        cand, columns=["organisation", "organisation_normalised", "listed_company", "why", "mark"]
    )
    count = text[text != ""].value_counts()
    cand["delegate_rows"] = cand.organisation.map(count)
    cand.to_csv(OUT / "expansion_list_candidates.csv", index=False, encoding="utf-8-sig")

    d.drop(columns="delegation").to_csv(DELEGATES, index=False, encoding="utf-8-sig")
    delegates_share.main()

    # 4 ---- dropped and added
    fin = d[d.counted_once.str.lower().eq("true")].copy()
    fin["person_key"] = [person_key(a, b) for a, b in zip(fin.Name, fin.delegation, strict=False)]
    fin["badge"] = fin.badge_type.replace({"Party overflow": "overflow"})
    fin["kind"] = fin.kind.replace("", "no usable or not yet looked up")
    fin["sector"] = fin.business_sector.where(fin.kind == BIZ, "(not a business)")
    fin["energy"] = fin.energy_category.where(fin.kind == BIZ, "(not a business)")
    p = prov.copy()
    p["kind"] = p.kind.fillna("no usable or not yet looked up")
    p["sector"] = p.sector.where(p.kind == BIZ, "(not a business)").fillna("unknown")
    p["energy"] = p.energy.where(p.kind == BIZ, "(not a business)")
    for by in ("badge", "delegation", "kind", "sector", "energy"):
        dropped_added(p, fin, by).to_csv(OUT / f"dropped_added_by_{by}.csv", index=False)
    names = pd.read_parquet(tables.CLEANED, columns=["badge_type", "sheet_row", "Name"])
    names["badge"] = names.badge_type.replace({"Party overflow": "overflow"})
    rs = respelled(
        p.merge(names[["badge", "sheet_row", "Name"]], on=["badge", "sheet_row"], how="left"), fin
    )
    rs.to_csv(OUT / "dropped_added_respelled.csv", index=False)
    pk_p, pk_f = set(p.person_key.dropna()), set(fin.person_key.dropna())
    pd.DataFrame(
        [
            ("provisional delegates (person counted once)", p.person_key.notna().sum()),
            ("final delegates (person counted once)", fin.person_key.notna().sum()),
            ("on both lists", len(pk_p & pk_f)),
            (
                "dropped: on the provisional list, not on the final list",
                int((~p.person_key.dropna().isin(pk_f)).sum()),
            ),
            (
                "added: on the final list, not on the provisional list",
                int((~fin.person_key.dropna().isin(pk_p)).sum()),
            ),
            (
                f"added who are probably a dropped person written differently (same delegation, {NEAR_NAME}% alike)",
                int(rs.added_probably_same_person_respelled.sum()),
            ),
        ],
        columns=["measure", "value"],
    ).to_csv(OUT / "dropped_added_totals.csv", index=False)

    for name in (
        "earlier_entity_match",
        "new_organisations_kind",
        "dropped_added_totals",
        "dropped_added_by_badge",
        "dropped_added_by_kind",
        "dropped_added_by_sector",
        "dropped_added_by_energy",
    ):
        print(f"\n== {name}\n" + pd.read_csv(OUT / f"{name}.csv").to_string(index=False))
    print("\nexpansion list candidates:", len(cand), "pairs;", cand.mark.value_counts().to_dict())


if __name__ == "__main__":
    main()
