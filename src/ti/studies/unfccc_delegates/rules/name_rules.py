"""Organisation kind from the name alone, and search exclusion by role. PROVISIONAL.

A name is not evidence under the codebook (a type of body is not a full description), so every
label set here is an inference beside the empty strict label (rule 5), marked basis "name rule".
Only the kind is inferred. Sector and fossil link are never set from a name.

Confidence of a name rule is "medium" only for rule ids in STRONG (forms of the state whose name
leaves no doubt: ministry, embassy, parliament, presidency); every other rule is "low". The split
is set from agreement with classified records (decisions.md, 2026-11-27) and is PROPOSED for the
lead researcher. A name with an energy or commercial word (ENERGY) never gets "medium" and is
never excluded from the fossil search, whatever its kind: a ministry of petroleum may hold shares.

Rules are tried in order; a name that matches two kinds is left alone, except that a form of
the state (STRONG) wins over a civil-society word ("Ministry of Youth"). A legal form of a
share company (plc, JSC, S.p.A., PT ... Persero) lifts the block on bank, chamber and
association, unless the name says it is a public bank (development, promotional, export).
Agreement with classified records, revised 2026-11-27: 360 of 368.

Changed 2026-11-29 (codebook 0.20 and 0.21, Ramsey's answer): N-IGO now gives kind "other" (K5,
reason "intergovernmental body"); EU institutions are split out as N-EU and stay K1.

Added 2026-11-29 (codebook 0.19, Ramsey's instruction, made after seeing names, rule 9):
misspelt ministry and government words (N-PUB-TYPO), Portuguese state and municipal bodies
(N-PUB-LUSO), more intergovernmental acronyms (N-IGO), and company legal forms sarl, sas, gmbh,
pty, llc anywhere and "company" at the end (N-BUS; business even when state-owned). Changing
these rules changes next_step and so the rank-based slices of the wave route (removed 2026-12-23); the waves
already built are fixed by their inputs files, not by a rebuild.

Added 2026-11-29 (second batch, to cut "kind not yet known"; made after seeing the unknown names,
rule 9, PROVISIONAL, for the lead researcher to approve): "federal" no longer blocks (only
federation words do); a ministry beats a sector word and an intergovernmental word unless the
name ends in a company form; more ministry words and typos; N-PUB-LOCAL, N-PUB-ADMIN, N-PUB-AUTH,
N-PUB-AGENCY, N-PUB-CBANK (public); N-BUS-FORM2, N-BUS-SECTOR, N-BUS-ASSOC (business; a sector
word is the weakest evidence and gives way to any other kind); N-CSO-INGO (named international
NGOs, win over generic public or company words); more N-IGO bodies; religious bodies in N-CSO;
universidade/universiti/universitas in N-CSO-ACAD. Tried and dropped: a commercial-bank rule
(state-owned banks are classed public in the records; Example Bank stays open) and UNICEF
national committees (classified civil society). Agreement on the organisations the new rules
newly settle that also have a classified record: 85 of 85.

Added 2026-11-30 (third batch, the researcher's instruction, codebook 0.22; made after seeing the
names, rule 9, PROVISIONAL). Every word list holds the common acronyms and the same word in the
main languages of the sheet.
  N-IGO: other-language names of the UN, more UN bodies, energy bodies (OPEC/OPEP, GECF), climate
    funds (GCF, GEF, CIF), multilateral and regional banks (EIB, AIIB, BOAD...), regional bodies.
  N-CSO-ACAD: more university and faculty words. N-CSO: foundations in more languages, civil
    society, grassroots. N-CSO-WEAK: who a body serves (women, children, indigenous): counts only
    when no other rule matches ("UN Women" stays intergovernmental).
  N-RES (research body: institute, academy, research centre, think tank, observatory): NOT a kind.
    The classified records split these 54 civil society, 44 public, 5 business, and the codebook
    says K3 "whoever funds them": the name settles "not business" (left out of the fossil search
    unless ENERGY matches), the kind stays open for the lead researcher. About 5% are commercial
    research firms, which this misses.
  N-MED, N-DESC-MED: media in more languages. Media is K4 whoever owns it, so a media company
    moves from business to media; a ministry's press or information office stays the ministry.
  N-BUS-BANK: a commercial bank is business and is always searched (tier 3 covers banks). The
    rule dropped in the second batch is back with the cases that sank it taken out: central,
    reserve, development, promotional, export, national and state banks, a bank named for the
    delegation's country, and a bank's institute or foundation stay open.
  Agreement on the organisations the new rules newly settle that also have a classified record:
  50 of 52; the two (BDEAC, BOAD) are recorded public under a codebook older than 0.21, which
  makes them K5, as the rule does.

Added 2026-11-30 (fourth batch, Ramsey: "the rules have to have translations, spelling mistakes,
word order changes, abbreviations, acronyms"; made after reading a sample of the single-delegate
names, rule 9, PROVISIONAL). Kind only; never sector or fossil link.
  N-PUB-CORE: legislatures in Spanish and Portuguese (senado, congreso, asamblea, camara dos
    deputados), parlament*.
  N-BUS-CHAMBER: chambers of commerce, industry, trade or entrepreneurs in the main languages
    (business, K2). It wins over a country or "Republic" in the name.
  N-PUB: attorney general; "<authority|agency|commission|office> of/for <environment, statistics,
    meteorology, forestry, revenue, civil aviation>" (word order); EPA.
  Company forms: "& Associates" is a firm, not an association; "Companhia ..." at the start; the
    Turkish T.A.O.; a company form keeps a bank a commercial bank even with the country in its name.
  N-PUB-CBANK: "Bank of <the delegation's country>" (checked on the sheet 2026-11-30: every such
    name was a central bank, Bank of Ghana, Albania, Greece, Banque de France).
  N-IGO: UNFAO; the United Nations University is the UN, not a university.
  Abbreviations expanded before matching: min., dept., natl., intl., assn./assoc.
  Spelling mistakes: when no rule matches, a word of 7 or more letters one edit away from a rule
    word (two edits from 10 letters) is read as that word, once; the rule id gets "~typo" and the
    confidence is low.

Added 2026-12-01 (fifth batch, Ramsey: "go ahead with the non business rules"; made after reading
the never-searched names of unknown kind, rule 9, PROPOSED for the lead researcher). Kind only.
  N-CSO-UNION: unions of workers, staff or students (codebook B13), movements and campaigns; not
    when a business word is in the name (MEDEF, Syndicat des Energies Renouvelables are K2).
  N-CSO-PEOPLE: associations, councils and networks of students, women, doctors, lawyers,
    scientists (members are people, not firms: K3). Youth councils left open: two classified ones
    were public bodies.
  N-PUB-BUREAU: "<field> Bureau", bureaux of standards, development and reform commissions,
    autonomous regions, state committees, "<X> Province", first lady, climate envoy.
  N-BUS: "& Co.", "Co." at the end, "Co. KG", "SE", consultoria, consultores.
  Named international NGOs (N-CSO-INGO) and the two new CSO rules now settle a name with
    "council" or "network" in it (Natural Resources Defense Council).
  Agreement on the classified organisations they newly settle: 11 of 11. They settle 68 of the
  2,923 never-searched organisations of unknown kind (57 non-business, 11 business).
"""

import re
import unicodedata

PLACEHOLDER = {
    "",
    "-",
    "--",
    "n/a",
    "na",
    "none",
    "not applicable",
    "nil",
    "null",
    "x",
    ".",
    "n.a.",
    "/",
    "aucun",
    "aucune",
    "ninguno",
    "keine",
    "self",
    "individual",
    "independent",
    "self-employed",
    "freelance",
    "expert",
    "consultant",
    "private",
    "personal",
    "particulier",
    "independant",
    "personnel",
    "non applicable",
    "no aplica",
    "nao se aplica",
    "neant",
    "sans",
    "student",
    "students",
    "etudiant",
    "etudiante",
    "estudiante",
    "retired",
    "retraite",
    "unemployed",
}
# A description of a sector instead of an organisation: kind is plausible, the body is not named.
SECTOR_ONLY = (
    (
        "N-DESC-BUS",
        "business_and_commercial",
        r"^(le |the )?(secteur prive|prive|private sector|sector privado|settore privato|"
        r"privatsektor|business|industry|industrie)$",
    ),
    (
        "N-DESC-CSO",
        "civil_society_and_other_non_state",
        r"^(la |the )?(societe civile|civil society|sociedad civil|osc|oscs|ong|ngo|ngos|"
        r"non gouvernementale|organisation non gouvernementale|non-governmental organi[sz]ation|"
        r"academia|academic|research|youth|jeunesse)$",
    ),
    (
        "N-DESC-PUB",
        "public_sector",
        r"^(le |the )?(gouvernement|government|gobierno|public sector|secteur public|"
        r"administration|etat|state)$",
    ),
    (
        "N-DESC-MED",
        "media",
        r"^(la |le |les |the )?(media|medias|medios|midia|press|presse|prensa|imprensa|"
        r"journalist\w*|journalism|journalisme|periodismo|jornalismo)$",
    ),
)

# Legal forms of a share company, anywhere in the name. A state-owned company is still a company
# (K2, ownership recorded apart), so these also lift the members-or-owners block (a bank plc).
# Not "ltd", "limited" or "inc": charities use them too.
FORM = (
    r"(\b(plc|p\.l\.c\.?|sarl|s\.a\.r\.l\.?|sas|gmbh|pty|llc|pjsc|ojsc|cjsc|jsc|tbk|persero|berhad|ltda|s\.a\.b?\.?|"
    r"a\.s\.?|s\.?p\.?a\.?|aktiengesellschaft|sociedade anonima|sociedad anonima|"
    r"societe anonyme)(\W|$)|^pt\.? )"
)
# Business words that keep a union, movement or members' body from being read as civil society.
BUSINESS_WORDS = (
    r"^(?!.*\b(entreprises?|enterprises?|employers?|patronal\w*|business\w*|industr\w*|"
    r"companies|compagnies|energies|producteurs|producers|manufactur\w*|traders|"
    r"exporters|commerce|chamber)\b).*"
)
# (rule id, kind, pattern). Words are matched on a lower-cased, accent-free name.
RULES = (
    (
        "N-PUB-CORE",
        "public_sector",
        r"\b(ministr\w*|minist[eé]r\w*|bundesministerium|ministero|"
        r"ministerio|ministere|bakanligi|wizarat|vizarat|kementerian|kementrian|"
        r"ministarstv\w*|miniszteri\w*|"
        r"embass\w*|ambassade|embajada|ambasciata|botschaft|permanent mission|mission permanente|"
        r"mision permanente|high commission|consulate|consulat|"
        r"presiden\w*|cumhurbaskanligi|primature|prime minister|premier ministre|amiri diwan|"
        r"royal court|royal palace|national palace|palais (de la nation|presidentiel)|"
        r"office of the (president|prime minister|vice president)|"
        r"parliament\w*|national assembly|assemblee nationale|senat\w*|bundestag|congress|"
        r"house of representatives|house of (lords|commons)|chamber of deputies|"
        r"camara de diputados|chambre des deputes|"
        # fourth batch (2026-11-30): Spanish and Portuguese legislatures
        r"camara (dos|de) deputados|camara de senadores|camara de representantes|senado|"
        r"asamblea (nacional|legislativa)|assembleia (nacional|da republica)|congreso (nacional|de la (republica|union|nacion)|de los diputados|del estado)|congresso nacional|"
        r"parlament\w*|majlis|knesset|duma|sejm|riksdag|folketing|"
        r"storting|eduskunta|saeima|seimas|riigikogu|sovereignty council|council of ministers|"
        r"conseil des ministres|government|gouvernement|gobierno|governo|regierung|"
        r"cabinet office|state department|foreign office|federal chancellery|chancellery|"
        r"fcdo|desnz|defra)\b",
    ),
    # misspelt or shortened ministry and government words (2026-11-29)
    (
        "N-PUB-TYPO",
        "public_sector",
        r"\b(minstry|minitry|ministy|minisrty|goverment|"
        r"govermment|govt|gov|minsitry|minustry|minisry|ministey|ministtry|minisrtry|minisere|"
        r"minitere|min istry|minisitry)\b",
    ),
    # Portuguese state and municipal bodies (2026-11-29)
    (
        "N-PUB-LUSO",
        "public_sector",
        r"\b(assembleia legislativa|camara municipal|"
        r"tribunal de contas|prefeitura|secretaria (de|do|da) estado|governo do estado)\b",
    ),
    (
        "N-PUB",
        "public_sector",
        r"\b(republi[ckq]\w*|municipal\w*|city of|city council|"
        r"county|prefecture|governorate|province of|provincial government|regional government|"
        r"collectivite\w*|commune de|mairie|ayuntamiento|comune di|gemeinde|landkreis|"
        r"department of|departement|office of the|secretaria\w*|directorate|direction generale|"
        r"direccion general|federal office|bundesamt|umweltbundesamt|"
        r"(environment\w*|environmental protection|protection|regulatory|statistics|forestry|"
        r"meteorolog\w*|revenue|tax|civil aviation|space) (authority|agency|commission|office)|"
        r"environment authority|(national|state) (council|commission|committee|coordination|agency) "
        r"(on|for|of)? ?(climate|environment|sustainable|the environment)|"
        r"conseil national|coordination nationale|higher council|supreme council|"
        # a body "of the State Council" (China's cabinet, W12-0965; added 2026-11-30, rule 9 logged)
        r"of the state council|"
        r"forestry commission|meteorolog\w*|central bank|kingdom of|state of|"
        # fourth batch (2026-11-30): word order and acronyms
        r"attorney general|epa|(authority|agency|commission|office) (of|for|on) (the )?"
        r"[a-z ,&'-]{0,30}(environment\w*|meteorolog\w*|statistics|forestry|revenue|civil aviation)|"
        r"state agency|national agency|agence nationale|agencia nacional|"
        r"police|policia|polizei|gendarmerie|armed forces|army|navy|air force|ministry|court of|"
        r"tribunal|ombudsman|"
        # sub-national government
        r"house of assembly|state assembly|legislative assembly|provincial assembly|"
        r"state government|local government|district council|generalitat|junta de|xunta|"
        r"diputacion|prefeitura|governo do estado|gobierno (de|del|regional)|region de|"
        r"belediyesi|valiligi|pemerintah|"
        # agencies, authorities and services of the state
        r"(federal|national|state) [a-z ,&'-]{0,50}(agency|authority|commission|service|board|"
        r"directorate|inspectorate)|"
        r"(river|basin|development|management|electricity|water|road|transport|planning|"
        r"environment\w*|climate change|forest\w*|wildlife|disaster|petroleum|mineral\w*|"
        r"mining|nuclear|atomic|investment|export|maritime) "
        r"(authority|commission|agency|board|service)|"
        r"forest service|geological survey|baskanligi|mudurlugu|badan|dewan perwakilan|"
        r"agence (nationale|de|du|des|pour)|agencia (de|del|estatal|brasileira)|"
        r"programme national|national programme|office national|institut national|"
        r"instituto nacional)\b"
        # a Nigerian-style state named alone: "Lagos State"
        r"|^[a-z]+( [a-z]+)? state$",
    ),
    # local and regional government, other-language and Nigerian/Philippine-style forms (2026-11-29)
    (
        "N-PUB-LOCAL",
        "public_sector",
        r"\b(district (council|assembly|government|administration)|"
        r"metropolitan (city|municipality|government|assembly)|self-governing province|lcda|"
        r"local government area|lga|local council|town council|municipal council|provincial council|"
        r"mayor'?s? office|office of the mayor|governor'?s? office|office of the governor|"
        r"regional council|verkhovna rada|city hall|town hall|city government|"
        r"kommune|municipio|municipalite|ciudad de|rural municipality|"
        r"provincial administration|regional administration|county government|"
        # Colombia's regional environmental authorities, public by the 1991 Constitution
        # (art. 150.7) and Ley 99 de 1993 (W12-0105, added 2026-11-30, rule 9 logged)
        r"corporacion autonoma regional|corporaciones autonomas regionales)\b",
    ),
    # administrations, bureaux and national offices of the state (2026-11-29)
    (
        "N-PUB-ADMIN",
        "public_sector",
        r"\b((national|state|provincial|federal|general|regional) "
        r"(administration|bureau)|bureau of (statistics|meteorology)|"
        r"(national|state|federal|provincial) office|administration of|"
        # tax and customs services of a state (W12-0187, added 2026-11-30, rule 9 logged)
        r"(revenue|tax|taxation|customs) (service|administration|department)|"
        r"internal revenue)\b",
    ),
    # fifth batch (2026-12-01): bureaux, provinces, autonomous regions and committees of the state
    # Not a Russian or Central Asian "public organisation" (an NGO) in an autonomous region.
    (
        "N-PUB-BUREAU",
        "public_sector",
        r"^(?!.*\bpublic organi[sz]ation).*\b((energy|forestry|tourism|water|communications?|ecology|"
        r"environment\w*|plan|planning|statistics|land|agriculture|finance|health|education|transport|"
        r"registration services) bureau|bureaux? (of|for) (standards|statistics|meteorology)|"
        r"development and reform commission|autonomous region|state committee|"
        r"climate envoy|safety net|first lady|primera dama|premiere dame|preident'?s office)\b"
        r"|^[a-z]+( [a-z]+)? province$|^provincia (de |del )?[a-z]+",
    ),
    # regulators and authorities named by their field (2026-11-29)
    (
        "N-PUB-AUTH",
        "public_sector",
        r"\b(insurance|health|social|competition|communications|"
        r"telecommunications|financial services|financial|securities|pensions?|energy regulat\w*|"
        r"electricity regulat\w*|utilities) (authority|commission|regulator\w*|agency)\b",
    ),
    # government development-cooperation agencies of a state (2026-11-29)
    (
        "N-PUB-AGENCY",
        "public_sector",
        r"\b(jica|koica|usaid|norad|danida|sida|"
        r"japan international cooperation agency|korea international cooperation agency|"
        r"agence francaise de developpement|austrian development agency)\b",
    ),
    # central banks (2026-11-29)
    (
        "N-PUB-CBANK",
        "public_sector",
        r"\b(central bank|banco central|banque centrale|zentralbank|"
        r"reserve bank|banca d'italia|banco de espana|banco de portugal|bundesbank)\b",
    ),
    # more legal forms of companies (2026-11-29)
    # FOP/ФОП at the start: a Ukrainian sole trader, a registered business (W12-0344, added
    # 2026-11-30, rule 9 logged)
    (
        "N-BUS-FORM2",
        "business_and_commercial",
        r"(?<!\w)(^fop|^фоп|saog|saoc|fzco|fze|fzc|dmcc|ooo|zao|oao|doo|"
        r"d\.o\.o\.?|s\.r\.o\.?|t\.a\.o\.?|joint stock company|co\.?,? ?ltd\.?|pvt\.?|ltda\.?|s\.l\.|"
        r"sa de cv|s\.a\. de c\.v\.|sdn\.? bhd\.?)(?!\w)",
    ),
    # words that name a commercial sector (2026-11-29)
    (
        "N-BUS-SECTOR",
        "business_and_commercial",
        r"\b(airlines?|airways|telecom\w*|telekom|"
        r"insurance|insurers|seguros|assurances?|sigorta|law firm|advogados|abogados|avocats|"
        r"and partners|and associates|capital (partners|management|markets|advisors)|ventures|advisors|securities|asset management|"
        r"industries|industrias|technologies|systems|logistics|steel|cement|brewery|motors)\b|"
        # "& Partners" never matched: no word boundary before "&" (fixed 2026-11-30)
        r"(&|\+) ?(partners|associates)\b",
    ),
    # business and trade associations (2026-11-29)
    # Portuguese federacao/confederacao/associacao: Brazil's state industry federations (FIERGS,
    # FIEPA ...), W12-0230 and others (added 2026-11-30, rule 9 logged)
    (
        "N-BUS-ASSOC",
        "business_and_commercial",
        r"\b(associat\w*|associacao|confederation|confederacion|"
        r"confederacao|federation|federacao|"
        r"federacion|chamber|chambers|alliance|club)\b.*\b(industr\w*|manufactur\w*|business\w*|"
        r"employers?|enterprises?|mining|cement|commerce|commercial|shipowners|exporters|importers|"
        r"insurers|bankers|producers|retailers|builders|contractors|airlines)\b|"
        r"\b(industr\w*|manufactur\w*|business\w*|employers?|enterprises?|mining|cement|commerce|"
        r"shipowners|exporters|importers|insurers|bankers|producers|retailers|builders|contractors|"
        r"airlines) (associat\w*|confederation|confederacion|federation|federacion|chamber|alliance)\b",
    ),
    # chambers of commerce and industry: business (K2), fourth batch 2026-11-30
    (
        "N-BUS-CHAMBER",
        "business_and_commercial",
        r"\b(chambers? of (commerce|industry|"
        r"entrepreneurs|trade|mines)|camara (de |do |da )?comercio|chambre de commerce|"
        r"camera di commercio|handelskammer|ticaret (ve sanayi )?odasi|kamar dagang|"
        r"national chamber of entrepreneurs)\b",
    ),
    # EU institutions act as the government of a Party: K1 (codebook 0.21)
    (
        "N-EU",
        "public_sector",
        r"\b(european commission|council of the european|"
        r"european parliament|european environment agency|european union)\b",
    ),
    # intergovernmental bodies and multilateral development banks: K5 "other", reason
    # "intergovernmental body" (codebook 0.20 and 0.21; under 0.19 these gave K1)
    (
        "N-IGO",
        "other",
        r"\b(united nations|unep|undp|unfccc|unesco|unido|"
        r"unitar|unhcr|wmo|world meteorological|fao|ifad|ipcc|oecd|international energy agency|"
        r"irena|iaea|world health organi[sz]ation|"
        r"african union|"
        r"commonwealth secretariat|asean secretariat|league of arab states|"
        r"green climate fund|global environment facility|adaptation fund|"
        r"pnud|cedeao|ecowas|sprep|afdb|caricom|igad|"
        r"world bank|international monetary fund|imf|world trade organi[sz]ation|wto|"
        r"asian development bank|african development bank|"
        r"islamic development bank|inter-american development bank|"
        r"un-habitat|unhabitat|undrr|unctad|unece|unescap|escwa|eclac|uneca|unops|unfpa|"
        r"unodc|un women|un-women|wfp|world food programme|international labour organi[sz]ation|"
        r"international maritime organi[sz]ation|icao|international civil aviation|"
        r"international organi[sz]ation for migration|iom|east african community|"
        r"southern african development community|sadc|south asian association for regional|"
        r"pacific islands forum|pacific community|organi[sz]ation of american states|"
        r"organi[sz]ation of eastern caribbean|global green growth institute|gggi|interpol|"
        r"arab league|gulf cooperation council|association of southeast asian nations|"
        # third batch (2026-11-30): other-language names, acronyms, more bodies and banks
        r"onu|nations unies|naciones unidas|nacoes unidas|vereinte nationen|nazioni unite|"
        r"un women|un woman|un environment|un climate change|un global pulse|unu|"
        r"pnue|pnuma|omm|oms|cnuced|cbd secretariat|ipbes|itu|wipo|ompi|unwto|ilo|oit|international maritime organi[sz]ation|"
        r"opec|opep|oapec|gecf|gas exporting countries forum|international solar alliance|"
        r"global methane hub|gcf|gef|cif|climate investment funds|"
        r"european investment bank|eib|ebrd|european bank for reconstruction|aiib|"
        r"asian infrastructure investment bank|new development bank|isdb|caribbean development bank|"
        r"boad|bdeac|banque ouest africaine|banque africaine de developpement|bad|afreximbank|"
        r"african export-import bank|ecowas bank|ebid|uemoa|waemu|cemac|ceeac|eccas|cilss|comesa|"
        r"oif|francophonie|icimod|cgiar|cifor|icraf|world agroforestry|osce|nato|council of europe|"
        r"lake chad basin commission|nile basin initiative|mekong river commission|sica|"
        r"african climate policy centre|uneca|apec secretariat|^unicef$|"
        r"unfao|un-fao|un fao)\b",
    ),
    (
        "N-CSO-ACAD",
        "civil_society_and_other_non_state",
        r"\b(universit\w*|universidad|universite|"
        r"universita|universitat|universidade|universiti|universitas|universitet\w*|universiteit|"
        r"uniwersytet|univerzitet|univ|hochschule|college|polytechnic|polytechnique|politecnico|"
        r"politecnica|institute of technology|graduate school|faculty of|faculdade|facultad|faculte|"
        r"school of|ecole|escuela|daigaku)\b",
    ),
    # research bodies, academies and think tanks: K3 whoever funds them (codebook 3.1). A weak
    # word: it gives way to any other kind in the name (third batch, 2026-11-30)
    (
        "N-CSO-RES",
        "civil_society_and_other_non_state",
        r"\b(institutes?|institut|instituts|"
        r"instituto|institutos|istituto|instytut|enstitusu|institutt|research|recherche|"
        r"investigacion|investigacao|investigacoes|pesquisa|pesquisas|forschung\w*|ricerca|"
        r"academy|academies|academie|academia|akademi\w*|akademie|accademia|think[- ]?tank|"
        r"observator\w*|observatoire|observatorio|laborator\w*|laboratoire|"
        r"(cent(?:re|er)|centro|centre) (for|of|de|d'|des|du|for the|on) [a-z ,&'-]{0,40}"
        r"(stud\w*|research|polic\w*|scien\w*|estudios|estudos|etudes|recherche|investigacion)|"
        r"(policy|research|studies|study|strategic) (cent(?:re|er)|unit|group|hub|lab))\b",
    ),
    (
        "N-CSO",
        "civil_society_and_other_non_state",
        r"\b(foundation|fondation|fundacion|"
        r"fundacao|fundacio|fundatia|fondazione|fundacja|stiftung|stichting|fonden|vakfi|yayasan|"
        r"ngo|non-governmental|non gouvernementale|trade union|"
        r"youth|scouts|red cross|red crescent|wwf|greenpeace|friends of the earth|oxfam|"
        r"caritas|climate action network|ong|asbl|a\.s\.b\.l|non-profit|nonprofit|"
        r"not-for-profit|sans but lucratif|sin fines de lucro|sem fins lucrativos|"
        r"jeunes|jeunesse|jovenes|juventud|juventude|indigenous peoples?|pueblos indigenas|"
        r"povos indigenas|peuples autochtones|"
        r"church|churches|diocese|catholic|episcopal|baptist|methodist|synod|mosque|interfaith|"
        r"faith-based|buddhist|"
        # third batch (2026-11-30)
        r"save the children|ong\w? internacional|"
        r"civil society|societe civile|sociedad civil|sociedade civil|grassroots?)\b",
    ),
    # third batch: who a body serves, not what it is. Counts only when no other rule matches
    # ("UN Women", "National Commission of Indigenous Women" and "Association of Women
    # Employers" are not civil society)
    # fifth batch (2026-12-01): unions of workers or students (codebook B13), movements, campaigns
    # Not when a business word is in the name: French "syndicat" and "mouvement" also name
    # employers' bodies (MEDEF, SER), which are K2.
    (
        "N-CSO-UNION",
        "civil_society_and_other_non_state",
        BUSINESS_WORDS + r"\b((trade|labou?r|workers'?|employees'?|"
        r"staff|students'?|teachers'?|nurses'?) unions?|unions? of (public )?(and general )?"
        r"(employees|workers|students|teachers|professionals)|council of trade unions|union of public|"
        r"syndicats?|sindicato|sindicatos|gewerkschaft\w*|"
        r"(?<!resistance )movement|mouvement|movimiento|movimento|campaign|campagne|campana)\b",
    ),
    # fifth batch: associations, councils and networks of people, not firms (codebook K3)
    (
        "N-CSO-PEOPLE",
        "civil_society_and_other_non_state",
        BUSINESS_WORDS + r"\b(("
        r"students'?|women'?s?|medical|physicians'?|doctors'?|nurses'?|lawyers'?|scientists'?|"
        r"teachers'?|journalists'?|parliamentarians'?) (association|council|network|alliance|"
        r"coalition|forum|society)|(association|council|network|alliance|coalition) (of|for) "
        r"(students|women|parliamentarians|physicians|doctors|lawyers|scientists))\b",
    ),
    (
        "N-CSO-WEAK",
        "civil_society_and_other_non_state",
        r"\b(indigena|indigenas|indigenous|"
        r"autochtones?|women|womens|mulheres|mujeres|femmes|frauen|children|childrens|enfants|"
        r"ninos|criancas)\b",
    ),
    # well-known international NGOs and think tanks, named: they win over generic public or company
    # words in the name ("IIED Secretariat", "Climate Analytics GmbH"), 2026-11-29
    (
        "N-CSO-INGO",
        "civil_society_and_other_non_state",
        r"\b(world resources institute|iisd|iied|"
        r"climate analytics|iclei|350\.org|sierra club|natural resources defense council|nrdc|"
        r"environmental defense fund|conservation international|nature conservancy|care international|"
        r"world vision|actionaid|action aid|christian aid|practical action|germanwatch|"
        r"carbon market watch|transparency international|global witness|amnesty international|"
        r"human rights watch|third world network|health care without harm|earthjustice|clientearth|"
        r"center for international environmental law|wetlands international|birdlife)\b",
    ),
    (
        "N-BUS",
        "business_and_commercial",
        r"(\b(ltd|limited|plc|inc|llc|llp|corp|corporation|"
        r"gmbh|ag|s\.?a\.?s?|s\.?p\.?a\.?|s\.?r\.?l\.?|b\.?v\.?|n\.?v\.?|a/s|ab|oy|oyj|as|kft|"
        r"sp\. z o\.o\.|pty|pte|bhd|sdn bhd|co\.?,? ltd|holding\w*|group)\.?\s*$)|"
        r"\b(company|compagnie|companhia|compania)$|^(companhia|compania|compagnie)\b|"
        r"\b(sllc|consulting|consultants?|energy company|petroleum company|"
        r"oil (and|&) gas)\b|"
        + FORM
        +
        # fifth batch (2026-12-01): "& Co.", "Co." at the end, "& Co. KG", "SE"; Portuguese and
        # Spanish consultancies
        r"|(&|and) ?co\b|\bco\.$|\bco\.? ?kg\b|\bse$|\bconsultori\w*|\bconsultores\b",
    ),
    # commercial banks: business, always in the fossil search (tier 3, finance). Central, public,
    # development and export banks are taken out again in kind() (third batch, 2026-11-30)
    (
        "N-BUS-BANK",
        "business_and_commercial",
        r"\b(bank|banks|banco|bancos|banque|banques|banca|"
        r"bankasi|bankasy|bancorp|unibanco|sparkasse|caixa|caisse d'epargne|bbva|hsbc|"
        r"bnp paribas|societe generale|credit agricole|santander|citibank|citigroup|jpmorgan|"
        r"j\.p\. morgan|morgan stanley|goldman sachs|barclays|standard chartered|mufg|smbc|mizuho|"
        r"abn amro|rabobank|commerzbank|unicredit|intesa sanpaolo|nordea|scotiabank|stanbic|"
        r"ecobank|ziraat|natixis|nedbank|absa|first abu dhabi bank)\b",
    ),
    (
        "N-MED",
        "media",
        r"\b(broadcast\w*|television|televisao|televizyon|televisi|tv|tvbs|radio|"
        r"radiodiffusion|rundfunk|fernsehen|newspaper|news agency|press agency|agence de presse|"
        r"agencia de noticias|nachrichtenagentur|journal|magazine|media|medias|medien|medios|midia|"
        r"multimedia|press|presse|prensa|imprensa|stampa|news|noticias|nouvelles|nachrichten|"
        r"times|gazette|gazeta|tribune|herald|chronicle|telegraph|daily|weekly|podcast\w*|"
        r"documentar\w*|films?)\b",
    ),
)
STRONG = {"N-PUB-CORE"}
# A presidency's or ministry's own press office is the kind of its body, not media (codebook K4).
RESEARCH = "N-RES research body, public or civil society"
PRESS_OFFICE = re.compile(
    r"\b(ministr\w*|press (service|office|secretar\w*|department|unit)|"
    r"press and information|information (office|service|department)|"
    r"(communications?|media) (department|office|unit|division)|"
    r"(department|directorate|office|bureau|agency) (of|for) (media|information|press))\b"
)
# Banks that are public or central, or whose name alone cannot tell (Bank of China is commercial,
# Bank of England central): left for evidence, still searched (energy_remit).
NOT_COMMERCIAL_BANK = re.compile(
    r"\b(central|reserve|development|desenvolvimento|desarrollo|"
    r"developpement|cassa|depositi|promotional|export|import|"
    r"reconstruction|national bank|state bank|people'?s bank|land bank|"
    r"international cooperation|investment bank|negara|"
    r"food bank|blood bank|seed bank|gene bank|data ?bank|"
    r"knowledge bank|time bank|tree bank|world bank|fomento|"
    r"nederlandsche bank|bundesbank|nationalbank|riksbank|"
    r"banque de france|banca d'italia|banco de espana|"
    r"banco de portugal|bank of england|ngfs|institut\w*|instituto|foundation|fundacao|"
    r"fundacion|fondation)\b|"
    r"^(the )?(bank|banco|banque|banca) (of|de|du|do|da|d'|di|al)\b"
)
# Ministry acronyms, matched on the name as written (case kept): MINETE, MoENR, MoCC, MFA, GOK.
# Only these shapes: an all-capital M... acronym can as well be a company (MODEC), so no rule.
ACRONYM = re.compile(
    r"^(MIN[A-Z]{2,12}|Mo[A-Z][A-Za-z]{1,10}|MoFA|MOFA|MFA|OPM|GO[A-Z])"
    r"(\s+[A-Z][a-z]+)?\.?$"
)
# German and Austrian federal ministries: BMZ, BMUKN, BMLUK (Bundesministerium ...).
BM_ACRONYM = re.compile(r"^BM(?!W$)[A-Z]{1,6}$")
BM_COUNTRIES = {"germany", "austria"}
FORM_RE = re.compile(FORM)
FORM2_RE = re.compile(next(p for rid, _, p in RULES if rid == "N-BUS-FORM2"))
# A public development or promotional bank is public sector (K1) even as a company.
PUBLIC_BANK = re.compile(r"\b(development|cassa|depositi|promotional|export|reconstruction)\b")
# A plain legal ending that charities use too: counts against a ministry word only as a company.
LEGAL_END = re.compile(r"\b(ltd|limited|inc|llc|llp|corp|corporation|gmbh|plc)\.?\s*$")
# Rules that settle a name even when a members-or-owners word is in it.
LIFTS = {
    "N-IGO",
    "N-EU",
    "N-PUB-CBANK",
    "N-BUS-ASSOC",
    "N-PUB-LOCAL",
    "N-BUS-BANK",
    "N-MED",
    "N-BUS-CHAMBER",
    "N-CSO-INGO",
    "N-CSO-UNION",
    "N-CSO-PEOPLE",
}
# Councils and chambers that are organs of the state, not bodies of members.
PUBLIC_COUNCIL = re.compile(
    r"\b(national council|higher council|supreme council|"
    r"sovereignty council|council of ministers|chamber of deputies|"
    r"city council|county council|regional council|state council|district council|"
    r"local council|town council|municipal council|provincial council|"
    r"council of the european union|conseil (national|regional|"
    r"departemental|municipal|superieur|des ministres))\b"
)

# Words that make the kind depend on members or owners (a business association is business,
# K2; a public bank is public sector): left for evidence unless a core public rule matched.
BLOCK = re.compile(
    r"\b(associat(?!es\b)\w*|federa(?:tions?|cao|coes|cion|ciones|zione|tie)|federacja|chamber|council|"
    r"bank|banque|banca|banco|cassa|"
    r"global compact|union des|alliance|network|club|cooperative)\b"
)
# Energy, extraction or commercial remit: the body may itself be fossil-linked, so it is never
# excluded from the fossil search and never gets more than "low".
ENERGY = re.compile(
    r"\b(energ\w*|oil|gas|petrol\w*|coal|carbon|mining|mineral\w*|hydrocarbon\w*|"
    r"electric\w*|power|fuel\w*|utilit\w*|nuclear|atomic|investment|fund|"
    r"port|airport|airline|aviation|shipping|maritime|industr\w*|trade|"
    r"commerce|export|enterprise|company|state-owned|petroleo|petrolier|opec|opep|"
    # oil, gas and coal companies named outright (third batch, 2026-11-30)
    r"cnpc|petrochina|sinopec|cnooc|chn energy|petrobras|aramco|adnoc|pemex|"
    r"petronas|pertamina|ecopetrol|equinor|eni|shell|bp|totalenergies|exxon\w*|"
    r"chevron|conocophillips|gazprom|rosneft|lukoil|novatek|kazmunaigas|"
    r"kazmunaygas|socar|qatarenergy|nnpc|sonatrach|sonangol|ongc|coal india|"
    r"kpc|knpc|bapco|enoc|tpao|botas|petroperu|ypf|pdvsa|woodside|santos|glencore|"
    r"repsol|omv|wintershall|uniper|rwe|engie|enel|edf)\b"
)
# Banks are tier 3 finance (codebook B19): searched whatever kind the name gives, except central
# banks (third batch, 2026-11-30).
BANK = re.compile(next(p for rid, _, p in RULES if rid == "N-BUS-BANK"))
CENTRAL_BANK = re.compile(
    next(p for rid, _, p in RULES if rid == "N-PUB-CBANK")
    + r"|\b(bank negara|reserve bank|monetary authority)\b"
)
# Roles whose holder is at the meeting to serve the delegation, not for an employer's interest.
ROLE = re.compile(
    r"\b(interpret\w*|translat\w*|traduct\w*|dolmetsch\w*|journalist\w*|"
    r"reporter|photograph\w*|camera\w*|videograph\w*|cameraman|"
    r"security officer|bodyguard|close protection|aide[- ]de[- ]camp|"
    r"protocol\w*|driver|chauffeur|physician|doctor|medical|nurse)\b"
)

COMPILED = tuple((rid, kind, re.compile(p)) for rid, kind, p in RULES)
DESC = tuple((rid, kind, re.compile(p)) for rid, kind, p in SECTOR_ONLY)
# A job description instead of an organisation ("Expert on Energy and Climate", "Advisor"):
# no body is named, so no kind; the row goes to the person search for its employer (N-DESC-ROLE,
# Ramsey 2026-11-29). Only when no word in the name could be a body's name.
ROLE_DESC = re.compile(
    r"^(?:(?:[a-z-]+ ){0,3}(?:expert|advis[eo]r|consultant|volunteer|liai?son|freelancer?)"
    r"(?: (?:on|in|for) [a-z ,&-]+)?"
    r"|(?:head|director|manager) of (?:communications?|public relations|marketing|finance|"
    r"strategy|sustainability|operations|external affairs|government affairs|policy)"
    r"(?: and [a-z ]+)?)$"
)
BODY_WORD = re.compile(
    r"\b(office|ministry|bureau|agency|bank|network|commission|chambers?|company|ltd|group|"
    r"institute|university|cent(?:re|er)|council|department|directorate|authority|foundation|"
    r"programme|program|project|association|federation|organi[sz]ation|corporation|un|"
    r"undp|unep|fao|giz|usaid|embassy|government|union|society)\b"
)


# Where UNICEF has a National Committee (an independent NGO, classed civil society in the
# records: UNICEF Finland, UNICEF Hungary, Unicef Australia). Source: unicef.org/where-we-work/
# national-committees, accessed 2026-11-30, "The following locations are home to UNICEF National
# Committees:" (32 listed). Lower case, matched as part of the delegation name.
UNICEF_NATCOM = (
    "andorra",
    "australia",
    "austria",
    "belgium",
    "canada",
    "czech",
    "czechia",
    "denmark",
    "finland",
    "france",
    "germany",
    "hong kong",
    "hungary",
    "iceland",
    "ireland",
    "israel",
    "italy",
    "japan",
    "korea",
    "luxembourg",
    "luxemburg",
    "netherlands",
    "new zealand",
    "norway",
    "poland",
    "portugal",
    "slovakia",
    "slovenia",
    "spain",
    "sweden",
    "switzerland",
    "liechtenstein",
    "turkiye",
    "turkey",
    "united kingdom",
    "uk",
    "united states",
)


def unicef_country_office(s: str, d: str) -> bool:
    """'UNICEF Iraq', 'UNICEF Greece Country Office': a UNICEF office (K5, intergovernmental),
    only where the delegation has no National Committee and the name does not say committee.
    W12-0464 and W12-1164, added 2026-11-30, rule 9 logged."""
    if not d or not re.match(r"^unicef\b", s) or re.search(r"committee|comite|komitee", s):
        return False
    return not any(re.search(rf"\b{w}\b", d) for w in UNICEF_NATCOM)


def is_role_description(name) -> bool:
    s = norm(name).strip(" .")
    return bool(ROLE_DESC.match(s)) and not BODY_WORD.search(s)


def norm(name) -> str:
    s = unicodedata.normalize("NFKD", str(name if name is not None else ""))
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = s.replace("ı", "i")
    return re.sub(r"\s+", " ", s).strip().lower()


def is_placeholder(name) -> bool:
    s = norm(name).strip(" .")
    return s in PLACEHOLDER or s == "nan"


def is_place(name, delegation) -> bool:
    """The delegation's own country written as the organisation ('Egypt', 'KENYA')."""
    s, d = norm(name).strip(" ."), norm(delegation)
    if not s or not d:
        return False
    d = re.sub(r"\s*\(.*\)$", "", d)
    return s == d or s in {f"government of {d}", f"republic of {d}", f"gov {d}"}


# Abbreviations written out before matching (fourth batch, 2026-11-30).
ABBREV = (
    (re.compile(r"\bmin\.? of\b"), "ministry of"),
    (re.compile(r"\bdept\b\.?"), "department"),
    (re.compile(r"\bnatl\b\.?"), "national"),
    (re.compile(r"\bintl\b\.?"), "international"),
    (re.compile(r"\b(assn|assoc)\b\.?"), "association"),
)
# Rule words a misspelt word may be read as (fourth batch, 2026-11-30): only when no rule
# matched, only words of 7 or more letters, and only when one rule word is that close.
TYPO_WORDS = (
    "ministry",
    "government",
    "environment",
    "environmental",
    "protection",
    "meteorological",
    "legislativa",
    "assembleia",
    "authority",
    "agency",
    "university",
    "foundation",
    "association",
    "federation",
    "parliament",
    "commission",
    "department",
    "directorate",
    "international",
    "national",
    "organisation",
    "organization",
    "institute",
    "corporation",
    "company",
    "limited",
    "chamber",
    "commerce",
    "industry",
    "embassy",
    "municipality",
    "municipal",
    "secretaria",
    "prefeitura",
    "republic",
    "presidency",
    "ministerio",
    "ministere",
    "universidad",
    "universidade",
    "fundacion",
    "fundacao",
    "fondation",
    "television",
    "newspaper",
    "broadcasting",
    "consulting",
    "consultants",
    "technologies",
    "industries",
    "insurance",
    "telecom",
)
# Correctly spelt words close to a rule word: never "corrected" (whole-sheet check 2026-11-30:
# "cooperation" read as "corporation" made 47 ministry and agency rows business).
REAL_WORDS = frozenset(
    (
        "cooperation",
        "cooperations",
        "cooperative",
        "cooperatives",
        "industrial",
        "industriel",
        "industrielle",
        "industriale",
        "secretaire",
    )
)


def expand(s: str) -> str:
    for p, full in ABBREV:
        s = p.sub(full, s)
    return s


def _distance(a: str, b: str) -> int:
    """Edit distance counting a swap of two neighbouring letters as one edit."""
    d = [[i + j if i * j == 0 else 0 for j in range(len(b) + 1)] for i in range(len(a) + 1)]
    for i in range(1, len(a) + 1):
        for j in range(1, len(b) + 1):
            d[i][j] = min(
                d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + (a[i - 1] != b[j - 1])
            )
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                d[i][j] = min(d[i][j], d[i - 2][j - 2] + 1)
    return d[len(a)][len(b)]


def correct_typos(s: str) -> str:
    """Each word of 7+ letters that is one edit (two from 10 letters) from exactly one rule word
    is replaced by it; other words are kept."""
    out = []
    for w in s.split(" "):
        core = re.sub(r"[^a-z]", "", w)
        if len(core) >= 7 and core not in TYPO_WORDS and core not in REAL_WORDS:
            limit = 2 if len(core) >= 10 else 1
            near = [
                k
                for k in TYPO_WORDS
                if abs(len(k) - len(core)) <= limit and _distance(core, k) <= limit
            ]
            if len(near) == 1:
                w = near[0]
        out.append(w)
    return " ".join(out)


def kind(name, delegation: str = "") -> tuple[str, str]:
    """(kind, rule id), or ("", reason) when no single rule applies. A name no rule matches is
    tried once more with its misspelt rule words corrected (rule id ends "~typo")."""
    k, rid = _kind(name, delegation)
    if k or rid != "name gives no kind":
        return k, rid
    fixed = correct_typos(expand(norm(name)))
    if fixed == expand(norm(name)):
        return k, rid
    k2, rid2 = _kind(fixed, delegation)
    return (k2, rid2 + "~typo") if k2 else (k, rid)


def _kind(name, delegation: str = "") -> tuple[str, str]:
    if is_placeholder(name):
        return "", "no organisation given"
    if delegation and is_place(name, delegation):
        return "public_sector", "N-PLACE"
    s = expand(norm(name))
    d = norm(delegation)
    dc = re.sub(r"\s*\(.*\)$", "", d)
    if dc and re.match(
        rf"^(the )?(bank|banque|banco|banca) (of|de|du|do|da|d') ?(the )?"
        rf"{re.escape(dc)}$",
        s,
    ):
        # "Bank of Ghana", "Banque de France": the country's central bank (fourth batch)
        return "public_sector", "N-PUB-CBANK"
    for rid, k, p in DESC:
        if p.search(s):
            return k, rid
    if is_role_description(name):
        return "", "N-DESC-ROLE"
    if ACRONYM.match(str(name).strip()) or (
        norm(delegation) in BM_COUNTRIES and BM_ACRONYM.match(str(name).strip())
    ):
        return "public_sector", "N-PUB-ACR"
    if re.search(r"\b(global compact|pacte mondial|pacto (mundial|global)|globaler pakt)\b", s):
        return "", "name depends on members or owners"
    if unicef_country_office(s, norm(delegation)):
        return "other", "N-IGO-UNICEF"
    hits = {(rid, k) for rid, k, p in COMPILED if p.search(s)}
    if any(r != "N-CSO-WEAK" for r, _ in hits):
        hits = {h for h in hits if h[0] != "N-CSO-WEAK"}
    if any(r == "N-BUS-CHAMBER" for r, _ in hits):
        # "Chamber of Commerce and Industry of the Kyrgyz Republic": business, not the republic
        hits = {h for h in hits if not h[0].startswith("N-PUB") or h[0] in STRONG}
    if any(r == "N-IGO" for r, _ in hits):
        hits = {h for h in hits if h[0] != "N-CSO-ACAD"}  # United Nations University
    company = bool(FORM_RE.search(s) and not PUBLIC_BANK.search(s))
    if FORM2_RE.search(s):
        company = True
    if any(r == "N-BUS-BANK" for r, _ in hits) and (
        NOT_COMMERCIAL_BANK.search(s)
        or (d and not company and re.search(rf"\b{re.escape(d)}\b", s))
        or any(r in {"N-PUB-CBANK", "N-IGO", "N-EU"} for r, _ in hits)
    ):
        # central, public, development or national banks, and "Bank Indonesia": not this rule.
        # A company form keeps a bank named for its country commercial (Vakiflar Bankasi T.A.O.)
        hits = {h for h in hits if h[0] != "N-BUS-BANK"}
    if any(r == "N-MED" for r, _ in hits) and (
        PRESS_OFFICE.search(s) or any(r in STRONG for r, _ in hits)
    ):
        hits = {h for h in hits if h[0] != "N-MED"}  # a ministry's press office is the ministry
    if (
        BLOCK.search(PUBLIC_COUNCIL.sub("", s))
        and not company
        and not any(r in STRONG or r in LIFTS for r, _ in hits)
    ):
        return "", "name depends on members or owners"
    if any(r in STRONG for r, _ in hits) and all(
        k == "public_sector" or r == "N-CSO" for r, k in hits
    ):
        hits = {h for h in hits if h[1] == "public_sector"}  # "Ministry of Youth": a ministry
    if any(r in STRONG for r, _ in hits):
        # a ministry of the East African Community is a ministry; of Oil and Gas, too (unless a
        # legal form says it is a company)
        hits = {h for h in hits if h[0] != "N-IGO"}
        if not (company or LEGAL_END.search(s)):
            hits = {h for h in hits if not h[0].startswith("N-BUS")}
    if any(r == "N-CSO-INGO" for r, _ in hits):
        # a named international NGO: its own name outranks generic public or company words
        hits = {
            h for h in hits if h[0] == "N-CSO-INGO" or h[1] == "civil_society_and_other_non_state"
        }
    elif company and not any(r in STRONG for r, _ in hits):
        # "... Manufacturing Co., Ltd., Quyang County": a legal form makes it a company
        hits = {h for h in hits if not h[0].startswith("N-PUB") and h[0] != "N-IGO"} or hits
    if any(r == "N-MED" for r, _ in hits) and not any(
        r in {"N-IGO", "N-EU", "N-CSO-INGO"} for r, _ in hits
    ):
        # media is K4 whoever owns it: a state broadcaster or a company's newspaper stays media
        hits = {h for h in hits if h[0] == "N-MED"}
    if any(r == "N-CSO-RES" for r, _ in hits) and (
        company or any(r != "N-CSO-RES" for r, _ in hits)
    ):
        # a research word is weak: "Instituto Nacional de ..." is public, a company's institute a company
        hits = {h for h in hits if h[0] != "N-CSO-RES"}
        if company and not hits:
            return "", "name matches several kinds"
    if hits and all(r == "N-CSO-RES" for r, _ in hits):
        # The classified records split state research institutes between K1 and K3 (54 civil
        # society, 44 public, 5 business of 103): the name settles "not business", not the kind.
        return "", RESEARCH
    if (
        any(r == "N-BUS-SECTOR" for r, _ in hits)
        and any(k != "business_and_commercial" for _, k in hits)
        and not company
    ):
        # a sector word is the weakest evidence: a university, authority or broadcaster stays that
        hits = {h for h in hits if h[0] != "N-BUS-SECTOR"}
    if any(r == "N-IGO" for r, _ in hits) and not company:
        hits = {h for h in hits if h[0] != "N-BUS"}  # "World Bank Group"
    if any(r == "N-IGO" for r, _ in hits) and not any(r in STRONG for r, _ in hits):
        # "IGAD Secretariat": the intergovernmental body wins over the generic public-body words
        hits = {h for h in hits if h[0] == "N-IGO" or not h[0].startswith("N-PUB")}
    kinds = {k for _, k in hits}
    if len(kinds) == 1:
        rids = [r for r, _ in hits]
        return kinds.pop(), next((r for r in rids if r in STRONG), sorted(rids)[0])
    return "", "name matches several kinds" if kinds else "name gives no kind"


def confidence(rule_id: str, name) -> str:
    if rule_id in STRONG and not ENERGY.search(norm(name)):
        return "medium"
    return "low"


def energy_remit(name) -> bool:
    s = norm(name)
    return bool(ENERGY.search(s) or (BANK.search(s) and not CENTRAL_BANK.search(s)))


def role_excluded(title) -> bool:
    return bool(ROLE.search(norm(title)))
