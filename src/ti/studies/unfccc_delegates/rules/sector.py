"""Sector of each business organisation, set by code from what is stored, never by a model.
PROVISIONAL.

The codebook (3.3) leaves the sector label "unknown" until the lead researcher chooses the list of
sectors. What this module gives is a record beside it: a NACE group with the basis it rests on, for
the charts and for her to choose from. The grouping in GROUPS (NACE Rev. 2 sections, with the
fossil-relevant divisions split out) is a proposal, open in decisions.md.

Order of evidence, the first that answers decides:
1. `register code`: an official activity code (NACE, or a national version of it that is the same
   to four digits: NAF rév. 2, WZ 2008, ATECO 2007) for the very entity the evidence step
   identified, from a register record saved under <run>/register/ or recorded by evidence-finder in
   `activity.code`. Head office and holding codes (64.20, 70.10) say nothing about what the group
   does and give "holding or head office".
2. `code in quote`: an activity code, or a NACE class title given whole, in a stored quote, in the
   form a register prints it (see QUOTED_CODE). Medium confidence: the quote is from the
   evidence step, the edition of the code is not known.
3. `business type (C4)`: the classifier's business type where it has an exact NACE equivalent
   (financial institution: 64-66; consultancy: 70.2; law firm: 69.1; trade or industry
   association: 94.1). The association's members' industry is not recorded.
4. `word match`: an activity word in the stored activity text or quotes: fossil-relevant words
   (WORDS), and from 2026-11-26 a short list of self-descriptions for other divisions
   (OTHER_WORDS). Low confidence, and to be checked by a person: a quote may name coal or gas
   without the body doing either.
5. otherwise "sector unknown", with the reason.

Divisions and titles follow NACE Rev. 2.1 (Eurostat, 2025; study library europa-ks-gq-24-007-en-n,
table 4 p. 33).

Register lookup (France only, wave 2 on): `recherche-entreprises.api.gouv.fr`, free, no key. By
SIREN where the evidence records one; otherwise by the organisation's names (as written, as
matched, in its own language), accepted only when exactly one active entry shares a form with
them, acronyms, bracketed parts, legal forms and accents counting as the same (see `pick`). Only the name or SIREN is sent. Officers' names in
the reply are dropped and never stored (workspace rule 8).
Run from unfccc/: uv run python -I -m ti.studies.unfccc_delegates.rules.sector lookup-fr <wave>
"""

import json
import re
import sys
import unicodedata
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

from ti import layout

ROOT = layout.STUDY
BASE = ROOT / "data" / "processed" / "draft-codebook"

# (key, label): fossil-relevant first, then the other divisions, then what code cannot place.
# Labels name NACE divisions and plain titles, not section letters: NACE Rev. 2.1 moved the letters
# from J on (2.1 p. 33, table 4: J publishing 58-60, K telecom and computing 61-63, L finance 64-66,
# M real estate 68, N professional 69-75, O administrative 77-82, ... T other services 94-96), so a
# letter would mean different things in the two editions. The divisions are the same in both. The
# keys of the fossil groups keep their letters (B, C, D, G, H), which did not move.
GROUPS = (
    ("B05", "05 Coal and lignite mining"),
    ("B06.1", "06.1 Crude petroleum extraction"),
    ("B06.2", "06.2 Natural gas extraction"),
    ("B06", "06 Oil and gas extraction (not split)"),
    ("B09.1", "09.1 Support for oil and gas extraction"),
    ("B09", "09 Mining support services (not split)"),
    ("C19.1", "19.1 Coke oven products (coal)"),
    ("C19.2", "19.2 Refined petroleum products"),
    ("C19", "19 Coke and refined petroleum (not split)"),
    ("D35.1F", "35.11 Electricity, non-renewable (fossil or nuclear: code does not say)"),
    ("D35.1", "35.1 Electricity, source not known"),
    ("D35.2", "35.2 Gas supply (fossil or bio: code does not say)"),
    ("D35.3", "35.3 Heat and cooling"),
    ("G46.81", "46.81 Wholesale of fuels"),
    ("H49.5", "49.5 Pipelines"),
    ("64-66", "64-66 Finance and insurance"),
    ("D35.1R", "35.12 Electricity from renewables"),
    ("D35.1N", "35.13-16 Electricity grids, trade, storage"),
    ("01-03", "01-03 Agriculture, forestry, fishing"),
    ("07-08", "07-08 Other mining and quarrying"),
    ("10-33", "10-33 Other manufacturing"),
    ("36-39", "36-39 Water, waste"),
    ("41-43", "41-43 Construction"),
    ("45-47", "45-47 Other trade"),
    ("49-53", "49-53 Other transport"),
    ("55-56", "55-56 Accommodation, food"),
    ("58-60", "58-60 Publishing, broadcasting"),
    ("61-63", "61-63 Telecom, computer programming"),
    ("68", "68 Real estate"),
    ("69.1", "69.1 Law firms"),
    ("70.2", "70.2 Consultancy"),
    ("69-75", "69-75 Other professional, scientific"),
    ("77-82", "77-82 Administrative services"),
    ("84", "84 Public administration"),
    ("85", "85 Education"),
    ("86-88", "86-88 Health, social work"),
    ("90-93", "90-93 Arts, sports, recreation"),
    ("94.1", "94.1 Business associations"),
    ("94-96", "94-96 Other services"),
    ("holding", "Holding or head office (code says nothing of activity)"),
    ("unknown", "Sector unknown"),
)
LABEL = dict(GROUPS)
FOSSIL_RELEVANT = (
    "B05",
    "B06.1",
    "B06.2",
    "B06",
    "B09.1",
    "B09",
    "C19.1",
    "C19.2",
    "C19",
    "D35.1F",
    "D35.1",
    "D35.2",
    "D35.3",
    "G46.81",
    "H49.5",
    "64-66",
)

# Electricity is split by source only in NACE Rev. 2.1 (2025 edition, p. 213: 35.11 "from
# non-renewable sources (e.g. natural gas, coal and other fossil fuels), and from emission-free
# non-renewable sources (e.g. nuclear)"; 35.12 "from renewable sources"; 35.13-35.16 transmission,
# distribution, trade, storage). Under the older versions (NACE Rev. 2, NAF rév. 2, ATECO 2007,
# WZ 2008) the four-digit codes in 35.1 mean other things, and the library does not hold that
# edition, so a 35.1 code is split only when it is known to be Rev. 2.1 (NAF 2025, ATECO 2025,
# WZ 2025); otherwise it is "electricity, source not known". The same rule holds for the other
# splits below division level that say the fuel (06.1 crude petroleum, 06.2 natural gas, 09.1
# support for oil and gas, 19.1 coke, 19.2 refined petroleum, 46.81 wholesale of fuels; pp. 48-60):
# under another version the division is kept whole ("not split").
REV21 = re.compile(r"2\.1|2025")


def nace_version(text: str | None) -> str:
    """'2.1' where the code's classification is named as NACE Rev. 2.1 or a 2025 national
    version of it, else '' (not known)."""
    return "2.1" if text and REV21.search(text) else ""


# Division ranges, checked against NACE Rev. 2.1 p. 33 (table 4) and the first division of each
# section in the structure (pp. 46-74). Divisions 97-99 (households, extraterritorial bodies) are
# not a business sector and stay "unknown".
SECTION_OF = [
    ((1, 3), "01-03"),
    ((5, 9), "07-08"),
    ((10, 33), "10-33"),
    ((36, 39), "36-39"),
    ((41, 43), "41-43"),
    ((45, 47), "45-47"),
    ((49, 53), "49-53"),
    ((55, 56), "55-56"),
    ((58, 60), "58-60"),
    ((61, 63), "61-63"),
    ((64, 66), "64-66"),
    ((68, 68), "68"),
    ((69, 75), "69-75"),
    ((77, 82), "77-82"),
    ((84, 84), "84"),
    ((85, 85), "85"),
    ((86, 88), "86-88"),
    ((90, 93), "90-93"),
    ((94, 96), "94-96"),
]


def group_of_code(code: str, version: str = "") -> str:
    """NACE group of an activity code ("06.10Z", "0610", "35.11", "49.50"). "unknown" if the code
    cannot be read. `version` "2.1" splits electricity by source (see REV21)."""
    digits = re.sub(r"\D", "", code or "")
    if len(digits) < 2:
        return "unknown"
    div, four = int(digits[:2]), digits[:4]
    if four in ("6420", "7010"):
        return "holding"
    rev21 = version == "2.1" and len(digits) >= 3
    if div == 5:
        return "B05"
    if div == 6:
        return {"1": "B06.1", "2": "B06.2"}.get(digits[2], "B06") if rev21 else "B06"
    if div in (7, 8):
        return "07-08"
    if div == 9:
        return "B09.1" if rev21 and digits[2] == "1" else "B09"
    if div == 19:
        return {"1": "C19.1", "2": "C19.2"}.get(digits[2], "C19") if rev21 else "C19"
    if div == 35:
        if digits[2:3] == "1":
            if version != "2.1" or len(digits) < 4:
                return "D35.1"
            return {"1": "D35.1F", "2": "D35.1R"}.get(digits[3], "D35.1N")
        return {"2": "D35.2", "3": "D35.3"}.get(digits[2:3], "unknown")
    if rev21 and digits[:4] == "4681":
        return "G46.81"
    if digits[:3] == "495":
        return "H49.5"
    if digits[:3] in ("691", "702", "941"):
        return f"{digits[:2]}.{digits[2]}"
    for (lo, hi), sec in SECTION_OF:
        if lo <= div <= hi:
            return sec if sec in LABEL else "unknown"
    return "unknown"


BY_TYPE = {
    "financial_institution": "64-66",
    "consultancy": "70.2",
    "law_firm": "69.1",
    "trade_or_industry_association": "94.1",
}

# Fossil-relevant activity words, in the languages of the lists. Kept narrow on purpose:
# "pipeline" alone, "energy" or "utility" would match too much.
WORDS = (
    (
        "B05",
        r"coal min(e|es|ing)\b|lignite min|braunkohletagebau|extraction de charbon"
        r"|estrazione di carbone|extracción de carbón",
    ),
    (
        "B06",
        r"oil and gas (exploration|production|extraction)|upstream oil|crude oil production"
        r"|natural gas production|erdöl- und erdgasförderung|extraction de (pétrole|gaz)"
        r"|estrazione di (petrolio|gas)|extracción de (petróleo|gas)"
        # added 2026-11-30 (decisions.md): the company describing itself as an oil or gas firm
        r"|\b(integrated |independent )?oil and (natural )?gas (company|corporation|producer"
        r"|operator|group)|national oil (and gas )?company"
        r"|exploration and production (company|of oil|of (natural )?gas)|upstream (oil|gas)"
        r"|\blng (producer|production|exporter)|liquefied natural gas (producer|production)"
        r"|(natural )?gas (producer|production company)|crude oil (producer|exporter)"
        r"|companhia de petróleo|petróleo e gás natural|empresa de petróleo y gas"
        r"|société pétrolière|compagnia petrolifera|нефтегаз|нефтяная компания"
        r"|добыч[аиу] нефти|石油天然气"
        r"|production of (crude )?oil\b|production of natural gas|gas condensate",
    ),
    (
        "B09",
        r"oilfield services|drilling services|support activities for petroleum"
        r"|oil and gas (services|drilling) (company|contractor)|offshore drilling",
    ),
    (
        "C19",
        # a sugar refinery is not a petroleum refinery: the same guard as the "oil" fuel rule below
        r"(?<!sugar )\brefiner(y|ies)\b|oil refining|raffinerie|raffineria|refinería"
        r"|refin(es|ing) (crude|petroleum)|petroleum products (company|producer|marketer)"
        r"|refinaria|нефтепереработ"
        r"|石油炼制|炼油",
    ),
    (
        "D35.1",
        r"electricity (generation|production|supply|distribution|transmission)"
        r"|power (generation|plants?|stations?)|transmission system operator"
        r"|stromerzeugung|stromversorgung|production d'électricité"
        r"|produzione di energia elettrica|generación eléctrica"
        # added 2026-11-30 (decisions.md)
        r"|electric(ity|al)? (power )?(utility|company|producer)|power (company|utility"
        r"|producer)|independent power producer|generation, transmission and distribution"
        r"|electric power (generation|supply|transmission|distribution)"
        r"|distribuidora de energia elétrica"
        r"|producteur d'électricité|empresa eléctrica|società elettrica"
        r"|электроэнергетическ\w+ компани|генерирующ\w+ компани|发电|电力公司|電力会社|발전소|발전회사"
        r"|production et (de )?la distribution d'électricité|generation of electricity",
    ),
    # the plant or its output, not the technology: an equipment maker writes "hydropower" or
    # "wind turbines" too (Andritz Hydro, wave 1, makes turbines and is not a generator)
    (
        "D35.1R",
        r"(wind|offshore wind|onshore wind|solar|photovoltaic|pv) (farms?|parks?)|windparks?"
        r"|solarparks?|(solar|photovoltaic|hydro(power|electric)?) (power )?(plants?|stations?)"
        r"|renewable (electricity|power) (generation|production)|parcs? (éoliens?|solaires?"
        r"|photovoltaïques?)|centrales? (hydroélectriques?|solaires?)|parchi? eolici"
        r"|parco eolico|impianti? (fotovoltaici?|idroelettrici?)|parques? (eólicos?|solares?)"
        r"|wasserkraftwerke?"
        # added 2026-11-30: the company says it produces or develops renewable power
        r"|renewable (energy|power) (company|producer|generator|developer|ipp)"
        r"|(wind|solar) (energy|power) (company|producer|developer|operator)"
        r"|(wind|solar) (farm|park|project) developer|produtora de energia renovável"
        r"|producteur d'énergies? renouvelables?|productora de energ[ií]a renovable",
    ),
    (
        "D35.2",
        r"gas (supply|distribution|transmission|grid|network|storage)\b|lng terminal"
        r"|gasversorgung|gasnetz|distribution de gaz|distribuzione (del )?gas"
        r"|trade of gas through mains",
    ),
    ("D35.3", r"district heating|fernwärme|chauffage urbain|teleriscaldamento"),
    (
        "H49.5",
        r"(oil|gas) pipelines?\b|pipeline operator|oléoduc|gazoduc|gasdotto|oleodotto"
        r"|gasoducto|oleoducto",
    ),
    (
        "G46.81",
        r"\boil trading|trad(er|ing) of (crude )?(oil|petroleum|fuels)|fuel distribut(or|ion company)"
        r"|wholesale of (solid, liquid and gaseous )?fuels",
    ),
)
# Words for other divisions, added 2026-11-26 after the wave 1 results were seen (decisions.md).
# Each is a body describing its own main activity, not a topic it works on: "renewable energy
# investments" or "power engineering" place nothing. Mixed descriptions ("venture capital and
# advisory firm", "consulting and software as a service") match nothing or several groups, and
# stay unknown.
# Widened 2026-11-30 after the unmatched texts of all result waves were read (decisions.md):
# the same rule, more self-descriptions, in the languages of the lists. Coal is kept out of
# "mining company" so that a coal miner stays B05 and does not become two groups.
OTHER_WORDS = (
    (
        "64-66",
        r"venture capital fund|\bsicav\b|bank and securities licen[cs]es|management of state"
        r" funds|stock exchange operator"
        r"|\b(commercial|investment|retail|private|universal|cooperative|savings) bank\b"
        r"|\bbank(ing)? (group|services)\b|banking and (insurance|finance)"
        r"|\binsurance (company|group|provider|undertaking)|\b(re)?insurer\b|reinsurance"
        r"|asset manage(r|ment) (company|firm)|\binvestment (company|firm|manager)"
        r"|private equity (firm|fund|investor)|pension fund|banque (commerciale|d'investissement|privée)"
        r"|banco (comercial|de investimento|de inversión)|versicherungs(gruppe|unternehmen)"
        r"|compagnie d'assurance|companhia de seguros|коммерческий банк",
    ),
    ("holding", r"\bholding company\b|investment holding|société holding|holding (group|company)"),
    (
        "01-03",
        r"\b(agricultural|farming|forestry|fishing|aquaculture) (company|producer"
        r"|enterprise)|plantation company"
        r"|(pig|poultry|cattle|livestock) farming|egg production",
    ),
    (
        "07-08",
        r"(?<!coal )\bmining (company|group|corporation)|\b(gold|copper|iron ore|lithium"
        r"|tungsten|nickel|bauxite|precious metals?|diamond) (mining|miner|producer)"
        r"|mineração|minería",
    ),
    (
        "10-33",
        r"integrated steel|steel (maker|producer)s?\b|manufactur(er|ers|ing) of (\w+ ){0,2}"
        r"(turbines?|generators?|rail vehicles)"
        r"|\bmanufactur(er|ers|es|ing) (company|group|firm)|\b(car|auto|vehicle)\s?makers?"
        r"|automotive (manufacturer|company|group|supplier)|commercial vehicles? manufactur"
        r"|electronics manufactur|(aluminium|aluminum|cement|chemicals?|petrochemicals?"
        r"|fertili[sz]ers?|polymers?|plastics|glass|paper|textiles?|pharmaceuticals?)"
        r" (producer|manufacturer|maker|company|group)|food (company|producer|manufacturer"
        r"|processing company)|dairy (company|producer|cooperative)|poultry (producer"
        r"|processor|company)|meat (processing|processor|producer)|beverage (company"
        r"|producer)|brewer(y|ies)\b|(wind turbine|solar (panel|module)|battery)"
        r" (manufacturer|maker|producer)|green hydrogen (producer|production)"
        r"|food (packaging and )?processing company|protein company|food (companies|corporation)"
        r"|manufacture and sale of|petrochemical corporation|石油化工",
    ),
    (
        "36-39",
        r"water (supply company|and sewerage|and wastewater|services company)"
        r"|wastewater (treatment|services|company)|sewerage|waste (management|collection"
        r"|disposal|treatment) (company|services|operator)|recycling (company|operator)"
        r"|gestion des déchets"
        r"|traitement des eaux|gestione (dei )?rifiuti|servizio idrico|gestión de residuos"
        r"|abfallwirtschaft|wasserversorgung|abwasser"
        r"|fornitura di acqua",
    ),
    (
        "41-43",
        r"construction (company|group|firm|contractor)|civil engineering (contractor"
        r"|company)|engineering and construction|\bepc contractor|general contractor"
        r"|building contractor|construtora|construção civil|bâtiment et travaux publics"
        r"|\bbtp\b|impresa di costruzioni|constructora|bauunternehmen|строительн"
        r"|建设|建筑|建設|건설",
    ),
    (
        "45-47",
        r"\b(wholesale|retail) (company|chain|group|trade)|\bwholesaler\b|\bretailer\b"
        r"|trading (company|house)\b",
    ),
    (
        "49-53",
        r"railway (company|operator)|\brail operator|(urban|public) transport (operator"
        r"|company)|port (management|operator|authority)|shipping (company|line|group)"
        r"|\bairline\b|logistics (company|provider|group)|tanker (company|operator|fleet)"
        r"|expressway (company|operator)|toll road operator",
    ),
    (
        "55-56",
        r"hotel (group|company|chain)|hospitality (company|group)|catering (company"
        r"|services)",
    ),
    (
        "58-60",
        r"media (company|group)|publishing (house|company)|\bbroadcaster\b"
        r"|newspaper (publisher|company)",
    ),
    (
        "61-63",
        r"\bsoftware (company|developer|publisher)\b|transmission (and transfer )?of digital"
        r" signals|telecommunications? operator"
        r"|\bsoftware (provider|solutions company)|\bit (services|solutions) (company"
        r"|provider)|information technology (company|services)|cloud (computing|services)"
        r" provider|e-commerce (company|platform)|telecom(munications)? (company|provider"
        r"|group)|internet service provider|data cent(er|re) operator",
    ),
    (
        "68",
        r"real estate (company|developer|development|investment|group)|property developer"
        r"|property (company|management company)|imobiliária|immobilière|inmobiliaria",
    ),
    ("69.1", r"\blaw firm\b|\blegal practice\b|cabinet d'avocats|studio legale"),
    (
        "70.2",
        r"(management )?consult(ing|ancy) (firm|company|group)|management consultan"
        r"|société de conseil|empresa de consultoria|consultora",
    ),
    (
        "69-75",
        r"geotechnic(s|al studies)|engineering consultancy"
        r"|\b(accounting|audit(ing)?) firm|engineering (firm|company|services company)"
        r"|architect(ure|ural) (firm|practice)|bureau d'études"
        r"|studi d'ingegneria|engineering services\b|greenhouse gas verification|verification body"
        r"|creative (content )?agency|(advertising|marketing( communications)?) agency",
    ),
    (
        "77-82",
        r"\bevent services\b|organi[sz]ation of (conventions|trade shows)"
        r"|event (management|organi[sz]ing) company|recruitment (agency|company)"
        r"|organi[sz](e|es|ed) trade shows",
    ),
    ("86-88", r"healthcare (company|provider|group)|hospital (group|operator)"),
    (
        "94.1",
        r"business association|chamber of commerce|industry association"
        r"|employers'? (association|federation|organi[sz]ation)|trade association"
        r"|câmara de comércio|chambre de commerce|cámara de comercio|camera di commercio",
    ),
)


# The lists are read in tiers (2026-11-30, decisions.md): a group of companies that names a fossil or
# power activity beside others (a holding with power plants, a builder that runs gas pipelines) is
# placed by that activity, as before the lists were widened; "holding" counts only when nothing else
# is named. Words for several groups within one tier still give "unknown".
TIERS = (
    WORDS,
    tuple(w for w in OTHER_WORDS if w[0] != "holding"),
    tuple(w for w in OTHER_WORDS if w[0] == "holding"),
)


def from_text(texts: list[tuple[str, str]]) -> dict | None:
    """The group named by the stored text, as (text, source_url) pairs, from WORDS, then
    OTHER_WORDS, then "holding" (TIERS). None where no word matches; "unknown" where words in the
    first tier that matches point to more than one group."""
    hits: dict = {}
    for tier in TIERS:
        for text, url in texts:
            low = (text or "").lower()
            for key, pattern in tier:
                m = re.search(pattern, low)
                if m and key not in hits:
                    hits[key] = {"word": m.group(0), "quote": text, "source_url": url}
        if hits:
            break
    if not hits:
        return None
    if len(hits) > 1 and set(hits) <= {"D35.1", "D35.1R"}:
        # renewable words beside general power words: the source of the rest is not known
        hits = {"D35.1": hits["D35.1"]}
    if len(hits) > 1:
        return {
            "group": "unknown",
            "basis": "word match",
            "reason": "words for several groups: " + ", ".join(sorted(hits)),
            "confidence": "low",
            "word": "; ".join(h["word"] for h in hits.values()),
            "source_url": "",
            "quote": "",
        }
    key, h = next(iter(hits.items()))
    return {"group": key, "basis": "word match", "reason": "", "confidence": "low"} | h


def _texts(ev: dict) -> list[tuple[str, str]]:
    out = []
    act = ev.get("activity") or {}
    if act.get("text"):
        out.append((act["text"], act.get("source_url") or ""))
    out += [(e.get("quote") or "", e.get("source_url") or "") for e in ev.get("evidence") or []]
    return out


# An activity code quoted in the stored evidence, accepted only in a form a register prints: after
# the name of a classification ("SIC 64999", "NACE 35.11"), at the start of a quote followed by
# its title ("73.110 Activités des agences de publicité"), or bracketed with a national letter
# suffix ("Computer programming activities (62.01.Z)"). A bare number elsewhere is not read.
# SIC is read only as the five-digit UK SIC 2007 ("SIC 64999"); a four-digit SIC is the US
# system (SEC EDGAR "6021 National Commercial Banks"), which is not built on NACE, so is never read.
# Assumption, from the codes seen so far (64999 has the NACE 64.99 title): UK SIC 2007 adds a fifth
# digit to NACE Rev. 2. To confirm from a source before any formal output relies on it.
QUOTED_CODE = re.compile(
    r"\bsic\b[^0-9]{0,12}(\d{5})\b"
    r"|\b(?:nace|naf|ape|pkd|ateco|wz|caen|nkd|teáor|cnae|ekd)\b[^0-9]{0,12}(\d{2}\.?\d{2,3})"
    r"|^\s*(\d{2}\.\d{2,3})\s+[^\W\d]"
    r"|\((\d{2}\.\d{2}\.?[a-z])\)",
    re.I,
)
NACE_TEXT = (
    ROOT
    / "data/literature/unfccc-literature"
    / "processed"
    / "text"
    / "europa-ks-gq-24-007-en-n.json"
)
_TITLES: dict | None = None


def class_titles() -> dict:
    """NACE Rev. 2.1 class titles, lower case, to their codes, read from the library's text of the
    publication (structure, pp. 46-74). Empty if the text is not there."""
    global _TITLES
    if _TITLES is None:
        _TITLES = {}
        if NACE_TEXT.exists():
            for p in json.loads(NACE_TEXT.read_text()).get("pages") or []:
                if 46 <= p.get("page", 0) <= 74:
                    for b in p.get("blocks") or []:
                        m = re.fullmatch(
                            r"(\d{2}\.\d{2}) (.{4,120})", b if isinstance(b, str) else ""
                        )
                        if m:
                            _TITLES.setdefault(m.group(2).strip().lower(), m.group(1))
    return _TITLES


def from_quoted_code(texts: list[tuple[str, str]]) -> dict | None:
    """The group of an activity code, or of a NACE class title given whole, in the stored quotes
    (a register's activity line). The edition is not known, so fuel splits are not made."""
    found = {}
    for text, url in texts:
        t = (text or "").strip()
        m = QUOTED_CODE.search(t)
        code = next((g for g in m.groups() if g), "") if m else ""
        if not code:
            code = class_titles().get(t.rstrip(".").lower(), "")
        g = group_of_code(code) if code else "unknown"
        if g != "unknown":
            found.setdefault(g, {"code": code, "quote": t, "source_url": url})
    if len(found) != 1:
        return (
            None
            if not found
            else {
                "group": "unknown",
                "basis": "code in quote",
                "code": "",
                "reason": "quoted codes for several groups: " + ", ".join(sorted(found)),
                "confidence": "",
                "source_url": "",
                "quote": "",
                "word": "",
            }
        )
    g, h = next(iter(found.items()))
    return {
        "group": g,
        "basis": "code in quote",
        "reason": "",
        "confidence": "medium",
        "word": "",
    } | h


NACE_SYSTEMS = (
    "NACE",
    "NAF",
    "APE",
    "ATECO",
    "WZ",
    "PKD",
    "CAEN",
    "NKD",
    "TEÁOR",
    "CNAE",
    "EKD",
    "EMTAK",
    "TOL",
    "KAD",
    "CAE",
)


# Systems outside the EU that are not NACE (ISIC agrees with NACE only at two digits; Brazil's
# CNAE is built on ISIC, unlike the Iberian CNAE). Never read as NACE (non-EU wave A, 2026-11-29).
NOT_NACE = ("ISIC", "OKVED", "CNAE-BR", "NAICS")


def nace_based(code: dict) -> bool:
    """Whether a copied code is in a system built on NACE. A system not named is taken as one
    (registers in the EU print NACE without naming it); US SIC (four digits) and NAICS are not."""
    system = (code.get("system") or "").upper()
    if system in NOT_NACE:
        return False
    if "SIC" in system:
        return len(re.sub(r"\D", "", code.get("value") or "")) == 5
    return not system or any(n in system for n in NACE_SYSTEMS)


def sector(business_type: str, ev: dict, register: dict | None) -> dict:
    """The sector record of one business organisation from its stored evidence and register
    record, by the order in the module text."""
    ev_code = (ev.get("activity") or {}).get("code") or {}
    if register and register.get("activite_principale_naf25"):
        code, version = register["activite_principale_naf25"], "2.1"  # NAF 2025 = NACE 2.1
    elif register and register.get("activite_principale"):
        code, version = register["activite_principale"], ""
    else:
        code = ev_code.get("value") if nace_based(ev_code) else ""
        version = nace_version(f"{ev_code.get('system') or ''} {ev_code.get('version') or ''}")
    if code:
        src = register or ev_code
        g = group_of_code(code, version)
        if g != "unknown":
            return {
                "group": g,
                "basis": "register code",
                "code": code,
                "confidence": src.get("confidence", "high"),
                "reason": "",
                "source_url": src.get("source_url", ""),
                "quote": "",
                "word": "",
            }
    quoted = from_quoted_code(_texts(ev))
    if quoted and quoted["group"] != "unknown":
        return quoted
    if business_type in BY_TYPE:
        return {
            "group": BY_TYPE[business_type],
            "basis": "business type (C4)",
            "code": "",
            "confidence": "as the business type",
            "reason": "",
            "source_url": "",
            "quote": "",
            "word": "",
        }
    found = from_text(_texts(ev))
    if found:
        return {"code": ""} | found
    reason = (
        "no activity code, business type or activity word in the stored evidence"
        if ev
        else "no evidence record"
    )
    return {
        "group": "unknown",
        "basis": "",
        "code": "",
        "confidence": "",
        "reason": reason,
        "source_url": "",
        "quote": "",
        "word": "",
    }


# ---- fuels named ------------------------------------------------------------------------------
# A second record beside the sector, because the sector code often cannot say the fuel: 35.11 is
# fossil and nuclear together, 35.2 includes landfill gas (NACE 2.1 p. 222), 46.81 and 49.50 any
# fuel. Not a codebook label and not a fossil result: a description, for the charts and for the
# lead researcher. An organisation can name several fuels.
FUELS = ("coal", "oil", "gas", "oil or gas", "nuclear", "renewables")

# groups whose code fixes the fuel (NACE 2.1 titles: pp. 48, 51, 57; 19.20 "from crude petroleum",
# p. 134); every other group leaves it open
FUEL_OF_GROUP = {
    "B05": ("coal",),
    "B06.1": ("oil",),
    "B06.2": ("gas",),
    "B06": ("oil or gas",),
    "B09.1": ("oil or gas",),
    "C19.1": ("coal",),
    "C19.2": ("oil",),
    "D35.1R": ("renewables",),
}
# the classifier's tier 1 fuel (codebook F6)
FUEL_OF_TIER1 = {
    "coal_only": ("coal",),
    "oil_gas_petrochemicals": ("oil or gas",),
    "both": ("coal", "oil or gas"),
}

# Words that say the organisation runs the plant, mine, field or refinery, not that it talks about
# the fuel: "gas-fired power generation", "nuclear power plant", not "LNG Task Force" (a German
# agency) or "no policy on coal" (a fund). Low confidence, each with its quote, for a person.
_PLANT = r"(power )?(plants?|stations?|units?|generation|capacity|reactors?)"
FUEL_WORDS = (
    (
        "coal",
        rf"coal[- ]fired|(hard )?coal {_PLANT}|coal (mines?|mining|production)|lignite "
        r"(mines?|mining|power|plants?)|(braun)?kohlekraftwerke?|braunkohletagebau"
        r"|centrales? (à|au) charbon|mines? de charbon|centrali? a carbone"
        r"|centrales? de carbón|minas? de carbón",
    ),
    (
        "oil",
        r"oil[- ]fired|(?<!palm )(?<!olive )(?<!vegetable )(crude )?oil (production|"
        r"extraction|exploration|refining|fields?)|(?<!sugar )\brefiner(y|ies)\b|raffinerie[ns]?|raffineri[ae]|refinería|upstream oil"
        r"|erdölförderung|extraction de pétrole|estrazione di petrolio",
    ),
    (
        "gas",
        rf"gas[- ]fired|ccgt|(natural )?gas (power|turbine) {_PLANT}|natural gas (production|"
        r"extraction|supply|distribution|transmission|storage)|lng (terminals?|plants?|export)"
        r"|gaskraftwerke?|erdgasförderung|centrales? (à|au) gaz|centrali? a gas"
        r"|centrales? de ciclo combinado|distribution de gaz naturel",
    ),
    (
        "oil and gas",
        r"oil and gas (exploration|production|extraction|fields?|operations)"
        r"|erdöl- und erdgasförderung",
    ),
    (
        "nuclear",
        rf"nuclear {_PLANT}|nuclear power|atomkraftwerke?|kernkraftwerke?"
        r"|centrales? nucléaires?|centrali? nucleari|centrales? nucleares?",
    ),
    (
        "renewables",
        WORDS[[k for k, _ in WORDS].index("D35.1R")][1]
        + r"|(wind|solar|renewable) (power |energy )?(capacity|generation)",
    ),
)
# within the same sentence, before the word: the text says the opposite
NEGATION = re.compile(
    r"\b(no|not|never|without|excludes?|excluding|phas(e|ed|ing)[- ]out|"
    r"divest\w*|closed|kein\w*|aucune?|sans|nessun\w*|ningun\w*)\b"
)
# whose texts describe clients, members or investments, not own operations
NOT_OWN = set(BY_TYPE)


def fuels(
    business_type: str, ev: dict, group: str, tier_1_fuel: str = "", sec: dict | None = None
) -> list[dict]:
    """The fuels named for one business organisation: each {"fuel", "basis", "word", "quote",
    "source_url"}, at most one per fuel, the strongest basis first (code, then classifier,
    then words). A fuel read from the sector group keeps the basis of that group (`sec`, the
    result of sector()): a group found by words gives a fuel found by words, not by a code."""
    out: dict = {}
    sec = sec or {"basis": "register code"}
    for f in FUEL_OF_GROUP.get(group, ()):
        out[f] = {
            "fuel": f,
            "basis": sec["basis"],
            "word": sec.get("word") or group,
            "quote": sec.get("quote", ""),
            "source_url": sec.get("source_url", ""),
        }
    for f in FUEL_OF_TIER1.get(tier_1_fuel, ()):
        out.setdefault(
            f,
            {
                "fuel": f,
                "basis": "classifier (F6)",
                "word": tier_1_fuel,
                "quote": "",
                "source_url": "",
            },
        )
    if business_type not in NOT_OWN:
        for text, url in _texts(ev):
            for sent in re.split(r"(?<=[.;!?])\s+", text or ""):
                low = sent.lower()
                for key, pattern in FUEL_WORDS:
                    for m in re.finditer(pattern, low):
                        if NEGATION.search(low[: m.start()]):
                            continue
                        for f in ("oil", "gas") if key == "oil and gas" else (key,):
                            out.setdefault(
                                f,
                                {
                                    "fuel": f,
                                    "basis": "word match",
                                    "word": m.group(0),
                                    "quote": sent,
                                    "source_url": url,
                                },
                            )
                        break
    return [out[f] for f in FUELS if f in out]


COLUMNS = (
    "sector_group",
    "sector_basis",
    "sector_code",
    "sector_confidence",
    "sector_word",
    "sector_source",
    "sector_reason",
    "fuels_named",
    "fuels_basis",
    "fuels_quote",
    "fuels_source",
)


def columns(
    is_business: bool,
    business_type: str,
    ev: dict,
    register: dict | None,
    extra_text: str = "",
    tier_1_fuel: str = "",
) -> dict:
    """The sector and fuel columns of one row of the progress table: blank for an organisation
    that is not business. `extra_text` is stored text that is not in the evidence record (the
    country tests keep the evidence step's description of the body after its name)."""
    if not is_business:
        return dict.fromkeys(COLUMNS, "")
    ev = dict(ev)
    if extra_text:
        ev["evidence"] = list(ev.get("evidence") or []) + [{"quote": extra_text, "source_url": ""}]
    s = sector(business_type, ev, register)
    fs = fuels(business_type, ev, s["group"], tier_1_fuel, s)
    return {
        "sector_group": s["group"],
        "sector_basis": s["basis"],
        "sector_code": s["code"],
        "sector_confidence": s["confidence"],
        "sector_word": s.get("word", ""),
        "sector_source": s.get("source_url", ""),
        "sector_reason": s["reason"],
        "fuels_named": "; ".join(f["fuel"] for f in fs),
        "fuels_basis": "; ".join(f"{f['fuel']}: {f['basis']} ({f['word']})" for f in fs),
        "fuels_quote": " | ".join(f["quote"] for f in fs if f["quote"]),
        "fuels_source": " | ".join(f["source_url"] for f in fs if f["source_url"]),
    }


def columns_from_snapshot(entry: dict) -> dict:
    """The sector and fuel columns for an organisation whose wave folder is gone, from its entry
    in outputs/final/organisation_searches_PROVISIONAL.json. The sector columns are the ones
    stored there when the wave was on disk; the fuels are read again from the stored evidence
    quotes with the same words (the snapshot never kept them). Two things the snapshot does not
    hold are left out rather than guessed: the activity text, and the classifier's tier 1 fuel.
    Where the sector came from the business type (finance, consultancy, law firm ...), no fuel is
    read from words, as in fuels(): those texts describe clients, not own operations."""
    bs = entry.get("business_sector") or {}
    out = dict.fromkeys(COLUMNS, "") | {k: v for k, v in bs.items() if k in COLUMNS}
    if not bs:
        return out
    ev = {"evidence": entry.get("evidence") or []}
    basis = out["sector_basis"]
    not_own = next(iter(NOT_OWN)) if basis.startswith("business type") else ""
    fs = fuels(
        not_own,
        ev,
        out["sector_group"],
        "",
        {
            "basis": basis or "register code",
            "word": out["sector_word"],
            "source_url": out["sector_source"],
        },
    )
    return out | {
        "fuels_named": "; ".join(f["fuel"] for f in fs),
        "fuels_basis": "; ".join(f"{f['fuel']}: {f['basis']} ({f['word']})" for f in fs),
        "fuels_quote": " | ".join(f["quote"] for f in fs if f["quote"]),
        "fuels_source": " | ".join(f["source_url"] for f in fs if f["source_url"]),
    }


# ---- the French register --------------------------------------------------------------------

API = "https://recherche-entreprises.api.gouv.fr/search"
KEEP = (
    "siren",
    "nom_complet",
    "nom_raison_sociale",
    "sigle",
    "activite_principale",
    "activite_principale_naf25",
    "nature_juridique",
    "etat_administratif",
    "date_creation",
    "date_fermeture",
)


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().upper()
    return re.sub(r"[^A-Z0-9]+", " ", s).strip()


def _get(query: str) -> list[dict]:
    url = f"{API}?{urllib.parse.urlencode({'q': query, 'per_page': 10})}"
    req = urllib.request.Request(url, headers={"User-Agent": "research-client"})
    with urllib.request.urlopen(req, timeout=20) as fh:
        return [{k: r.get(k) for k in KEEP} for r in json.load(fh).get("results", [])]


# Legal forms and small words that do not tell two bodies apart (French, and the forms of the
# other countries' lists, since a name is often typed with its home form).
LEGAL = {
    "SA",
    "SAS",
    "SASU",
    "SARL",
    "EURL",
    "SCA",
    "SNC",
    "SE",
    "GIE",
    "SCOP",
    "GMBH",
    "AG",
    "KG",
    "SPA",
    "SRL",
    "LTD",
    "LIMITED",
    "PLC",
    "INC",
    "LLC",
    "BV",
    "NV",
    "GROUPE",
    "GROUP",
}
SMALL = {
    "DE",
    "DU",
    "DES",
    "LA",
    "LE",
    "LES",
    "D",
    "L",
    "ET",
    "EN",
    "THE",
    "OF",
    "AND",
    "FOR",
    "DI",
    "DEL",
    "DELLA",
    "Y",
    "UND",
    "DER",
    "DIE",
}


def variants(name: str) -> set[str]:
    """The forms under which a name may be written: as it stands; without what is in brackets;
    the bracketed part (usually the acronym); each part before or after a comma; without legal
    forms; and the initials of the main words (an acronym). Accents and punctuation are ignored."""
    parts = {name or ""}
    for m in re.finditer(r"\(([^)]*)\)", name or ""):
        parts.add(m.group(1))
    bare = re.sub(r"\([^)]*\)", " ", name or "")
    parts |= {bare} | set(bare.split(","))
    out = set()
    for p in parts:
        words = _norm(p).split()
        core = [w for w in words if w not in LEGAL]
        for form in (words, core):
            if form:
                out.add(" ".join(form))
        main = [w for w in core if w not in SMALL]
        if len(main) >= 2:
            out.add("".join(w[0] for w in main))
    return {v for v in out if len(v.replace(" ", "")) >= 2}


def _entry_forms(r: dict) -> set[str]:
    return set().union(
        *(variants(r.get(k) or "") for k in ("nom_raison_sociale", "nom_complet", "sigle"))
    )


def pick(names: list[str] | str, siren: str, results: list[dict]) -> tuple[dict | None, str]:
    """The register entry for this organisation, and why. By SIREN where known. Otherwise by
    name: accepted where exactly one active entry shares a form with any of the organisation's
    names (as written, as matched, in its own language), counting acronyms, bracketed parts,
    legal forms and accents as the same (decisions.md, 2026-11-26). Two or more such entries:
    never guessed."""
    if siren:
        hit = [r for r in results if r.get("siren") == siren]
        return (hit[0], "matched by SIREN") if hit else (None, "SIREN not found in register")
    ours = set().union(*(variants(n) for n in ([names] if isinstance(names, str) else names)))
    found = []
    for r in results:
        if r.get("etat_administratif") != "A":
            continue
        shared = ours & _entry_forms(r)
        if shared:
            found.append((r, sorted(shared, key=len)[-1]))
    if len(found) == 1:
        return found[0][0], f"matched by name ({found[0][1]}), one active entry"
    return None, (
        "no active entry with this name"
        if not found
        else f"could be several entities: {len(found)} active entries with this name"
    )


SIREN = re.compile(r"\b(\d{3}\s?\d{3}\s?\d{3})\b")


def siren_in(ev: dict) -> str:
    code = (ev.get("activity") or {}).get("register_id") or ""
    m = SIREN.search(code)
    return m.group(1).replace(" ", "") if m else ""


def lookup_fr(wave: int) -> None:
    """Look up every business organisation of the wave in the French register, and save what
    was found (or why not) in wave<n>/register/<case>.json."""
    folder = BASE / f"wave{wave}"
    out = folder / "register"
    out.mkdir(exist_ok=True)
    for path in sorted((folder / "classified").glob("*.json")):
        rec = json.loads(path.read_text())
        if rec["attributes"]["kind"]["label"] != "business_and_commercial":
            continue
        case = path.stem
        ev_path = folder / "evidence" / f"{case}.json"
        ev = json.loads(ev_path.read_text()) if ev_path.exists() else {}
        names = [
            n.get("name") if isinstance(n, dict) else n
            for n in (
                ev.get("matched_entity"),
                ev.get("name_native"),
                ev.get("name_as_written"),
                rec["name"],
            )
        ]
        names = list(dict.fromkeys(n for n in names if isinstance(n, str) and n.strip()))
        siren = siren_in(ev)
        queries = [siren] if siren else names[:3]  # only the name or SIREN leaves the machine
        results = list({r["siren"]: r for q in queries for r in _get(q)}.values())
        hit, why = pick(names, siren, results)
        rec_out = {
            "case": case,
            "register": "recherche-entreprises (INSEE SIRENE / RNE)",
            "query": queries,
            "accessed": date.today().isoformat(),
            "match": why,
            "candidates": len(results),
        }
        if hit:
            rec_out |= hit | {
                "source_url": f"https://annuaire-entreprises.data.gouv.fr/entreprise/"
                f"{hit['siren']}",
                "confidence": "high" if siren else "medium",
            }
        (out / f"{case}.json").write_text(json.dumps(rec_out, ensure_ascii=False, indent=1))
        print(case, why)


def register_record(folder: Path, case: str) -> dict | None:
    p = folder / "register" / f"{case}.json"
    if not p.exists():
        return None
    r = json.loads(p.read_text())
    return r if r.get("activite_principale") else None


if __name__ == "__main__":
    if sys.argv[1:2] == ["lookup-fr"]:
        lookup_fr(int(sys.argv[2]))
    else:
        sys.exit(__doc__)
