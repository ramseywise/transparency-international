# Search log: EIA library

The earlier search log was removed on 2026-11-30 (see `decisions.md`); git history holds it. This file starts again from the round below.

## Round of 2026-12-26: Q1 additions

**Asked by:** Ramsey, 2026-12-26: check the screened references for papers to add, and search for new ones, with Q1 as the focus (how corruption and undue influence enter EIA; more broadly, governance risks in environmental processes, mapped globally and for Peru and Indonesia).

**Question.** Q1 as above. Q2–Q4 only where a source also speaks to Q1.

**Scope.** Any year; global, with Peru and Indonesia given extra weight; English, Spanish and Indonesian; all source types, labelled (journal article, NGO report, official document, news).

**When to stop (proposed, not yet agreed).** The default rule: stop Q1 when one more round of searches, or one hop through the references of the sources added here, adds no new screened-in source. This round was run before the rule was agreed, so it counts as exploratory; the rule applies from the next round.

**Client and model.** Claude (claude.ai, cloud session), Claude Opus 5.5.

### What this environment could and could not do

- The private library (`data/literature/eia-literature/`, with the full ledger, PDFs and texts) is not in the repository and was not available here. The check below used the public copy, `data/public/literature/eia-literature/ledger.jsonl`, which holds the 944 sources screened in (816 not read, 128 read). Candidates not yet screened and those screened out are not in the public copy, so new finds could only be checked for duplicates against the 944.
- OpenAlex was blocked from this session, so citation searches (who cites the seeds) were not run. Searches were by web search only.
- Nothing was downloaded, screened in the ledger, read or indexed. Those steps need the private library: see "Next steps".

### Part 1: screened-in sources not yet read

Method: from the 816 screened in but not read, took every source tagged Q1 (90), plus those whose title or screening reason names a Q1 theme (corruption, capture, interference, lobbying, consultants, independence, rollback, streamlining, governance, Peru, Indonesia), 180 in all. Each was then judged by hand. Most of the 90 Q1 sources were never read because the download failed: Elsevier reference links are blocked by robots.txt, and many publisher pages returned HTTP 403.

Result, in `docs/eia/q1-candidates-2026-12-26.csv` (rows marked "existing"):

| Group | Count |
|---|---|
| Priority A (core to Q1) | 30 |
| Priority B (supporting) | 19 |
| Already read under another id: mark as duplicate | 2 |

Within priority A, 9 are open access with a working address (green, gold or repository copies). The rest need a manual find by DOI or title, or library access. Five pairs in the ledger are the same work under two ids (noted in the file); one id of each pair should be kept.

The other Q1-tagged sources were left as they are: mostly general EIA theory or method (alternatives, forecasting ethics, guidance effectiveness) that speak to Q1 only in passing.

### Part 2: new searches

All on 2026-12-26, web search, standard mode. Results are first-page hits only.

| # | Terms | Found (new, kept) |
|---|---|---|
| 1 | corruption environmental impact assessment bribery permits study | 2 |
| 2 | "proponent pays" EIA consultant conflict of interest independence | 3 |
| 3 | Indonesia AMDAL corruption environmental permit KPK study | 3 |
| 4 | Peru SENACE environmental impact study corruption mining Conga governance | 2 |
| 5 | regulatory capture environmental licensing agency political interference EIA article | 3 |
| 6 | China EIA fraud falsified environmental impact reports study | 1 |
| 7 | Indonesia Omnibus Law Job Creation AMDAL environmental approval weakening journal article | 3 |
| 8 | Peru Ley 30230 OEFA environmental regulation weakening mining investment EIA | 3 |
| 9 | corruption risk assessment environmental permitting licensing OECD UNODC guidance integrity | 4 |
| 10 | Kenya NEMA EIA corruption political interference study | 1 |
| 11 | India EIA Notification 2020 dilution post facto clearance political economy article | 1 |
| 12 | Brazil environmental licensing law 2025 "devastation bill" political influence agribusiness | 2 |
| 13 | Transparency International mining awards corruption risk assessment EIA Peru Indonesia | 3 |
| 14 | Proética corrupción evaluación de impacto ambiental Perú informe | (same as 4) |
| 15 | "environmental impact assessment" corruption empirical cross-country governance quality | 1 |
| 16 | commercial determinants social impact assessment mining consultant-led model | 1 |
| 17 | Indonesia EIA AMDAL consultants independence political economy | 2 |
| 18 | Peru EIA mining state capture regulators independence Conga Tía María | 1 |

Counts overlap; the list of 35 unique new sources (17 priority A, 18 priority B) is in the CSV (rows marked "new"). Already in the library and so not added: Williams and Dupuy (2016, 2017), the TI helpdesk answer on EPA independence (Zakaria 2024), and the OMICS article "Corruption and the Environment".

Where the gaps were: the core academic literature on corruption in EIA itself is still small (the searches kept returning Williams and Dupuy). What the searches added is mostly (a) risk-mapping tools and country risk assessments from TI and others, which fit the "mapping risks" aim; (b) Peru and Indonesia material, much of it NGO, legal or local-journal work; (c) the rollback literature (Brazil, India, Indonesia, Peru), which is about undue influence on the rules rather than on single decisions.

Not yet found and worth a manual look: TI Indonesia's own MACRA country report; KPK's studies under the national movement on natural resources (GNP-SDA); Gecko Project and Mongabay "Indonesia for Sale" investigations; Peru Defensoría del Pueblo reports on EIA and conflict.

### Next steps (need the private library, on the machine that holds it)

1. Researcher approves the screening (the CSV), with any changes.
2. Record each approved item: `screen in <id> --question Q1 --reason "..."` for existing ids; `fetch <url>` or `add` for new ones.
3. Retry the open-access copies; list the rest as "no access" for Gvantsa or a library.
4. `chunks`, `source-reader`, `index`, search-quality test, `flow`, as in `/find-sources`.

### Download attempt, 2026-12-26 (later the same day)

Ramsey approved the download. It could not be done from the cloud session (no private library, not linked to Ramsey's computer, publisher sites blocked). Links for every source are in `docs/eia/q1-download-list.md`; the full screened-in list is `docs/eia/screened-list.csv`. Both were made from the public ledger and the candidate CSV by a one-off script that was not kept in the repository.
