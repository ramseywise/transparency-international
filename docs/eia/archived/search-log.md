# EIA search log

Working log of searches for the EIA library. Earlier parts of this log were removed on 2026-11-30 and are in git history.

## Round of 2026-12-26: Q1 sources and reference collection

**Question.** Q1: how and where corruption or undue political or industry influence enters EIA (`decisions.md`, 2026-11-29 and 2026-11-30).
**Scope.** Unchanged: any year, global, all source types, English plus languages the lead researcher reads.
**Stopping rule, decided before looking.** This is the skill default: references are followed one hop from the new sources, and the question stops when a round adds no new screened-in source.
**Client.** Claude Code, model Claude Opus 5.5. Asked by Ramsey.

### 1. Seeds: Ramsey's Q1 list and the reviewer's suggestions

- The list (`q1-download-list.md`, 84 rows): 49 rows were already in the ledger and 35 were new. Two rows were marked as duplicates (`elsevier-rf0080-8`, `elsevier-rf0180`).
- From the pasted reviewer assessment, 5 sources were added: Dougherty 2019, Owen 2019, the Miramar case in Taiwan 2021, the UNEP EIA training manual and IISD's scoping guidance. 5 others were already held: Williams & Dupuy 2017, Enríquez-de-Salamanca 2021, Morrison-Saunders et al. 2021, Sadler 1996 (the UNECE effectiveness study) and Wood et al. 2006, which has no full text.
- 2 rows were added for full texts of Murdoch papers whose stored file was a landing page.
- In total 42 rows were added, all screened in for Q1.
- Fetching gave 23 downloads, 31 failures and 1 row with no address. 7 more downloads gave only a landing page, an abstract or a script shell. Those rows stay in and their reason reads "no access".

### 2. Wider search with OpenAlex `related`, 25 results each, 2026-12-26

| Search terms | New to the ledger |
|---|---|
| corruption environmental impact assessment | 2 |
| environmental impact assessment consultants independence conflict of interest | 2 |
| environmental impact assessment scoping terms of reference proponent influence | 15 |
| environmental impact assessment baseline data manipulation falsification | 23 |
| environmental licensing political interference approval | 24 |
| environmental impact assessment significance judgement bias | 13 |
| financing environmental impact assessment proponent pays consultant | 14 |
| regulatory capture environmental licensing mining | 25 |

### 3. Screening

The pool was 340 candidates: 235 references from the new sources and 105 search hits. Tier 5 rows were excluded. Titles of references that showed only "CrossRef" were looked up in OpenAlex by DOI.

**Criterion.** A candidate was screened in if its title or citing text shows that it is about influence on one stage of EIA (scoping, baseline, consultants, significance, review, approval, monitoring), about weakening of EIA law, about capture of licensing, or about an anti-corruption tool for approvals. Background on EIA performance was also screened in. A candidate was kept in when unsure.

| Outcome | Count |
|---|---|
| Screened in | 70 (Q1 62, context 8) |
| Out: general theory, method or econometric reference | 146 |
| Out: search hit off topic | 71 |
| Out: local conflict, project impacts or general practice | 23 |
| Out: navigation, licence or profile link | 15 |
| Out: primary record or statistics table | 6 |
| Out: general anti-bribery or minerals policy | 5 |
| Out: duplicate of a source already held | 4 |

Most of the 146 general references come from two cross-country econometric papers (Xin et al. 2026 and the Frontiers 2025 paper on China).

Four screened-in papers were already in the ledger as reference-only rows with no address. Those rows are now marked as duplicates of the DOI rows: Enríquez-de-Salamanca 2018, Spiegel 2017, Fonseca 2017 and Hegmann 2019.

**Stopping rule.** Not met for Q1: this round added 70 screened-in sources. A second hop is not planned by default. Whether to follow the references of these 70 is for Ramsey and Gvantsa to decide after the downloads.

Nothing from step 3 is downloaded until the screened-in list is approved.

**Download and reading (2026-12-26, approved by Ramsey).** The fetch of the 70 returned 44 files and 26 failures. Of the 44 files, 20 were full texts, 20 were landing or bot-check pages (no access), and 4 were short pages. An open-access check (OpenAlex, DOI or title) covered all 107 sources still without a full text. It found legal free copies for 30. Fetching them gave 28 files, but only 2 were full texts, and both had already been read. The publishers block the automated downloader. 44 full texts from both batches were read into records (source-reader, sonnet). Ten of them turned out not to be about EIA. The 104 sources still without a full text, plus 3 full documents behind short pages we hold, are listed for Ramsey to download by hand in `~/Downloads/q1-manual-downloads.md`. The list has four groups: free copy online 32, paywalled articles 21, reports and pages 51, full documents 3. After `index`: 179 sources, 23,405 passages. 80 screened-in sources have no passages yet.

**Hand downloads ingested (2026-12-26, Ramsey).** Ramsey downloaded the manual list by hand and put the files in `data/literature/eia-literature/`. 40 were added to the library as full texts; a second copy of MACRA was not added. They sit at the top of the library folder, not in `raw/`, because the assistant cannot write to `raw/`. Their links added 1,088 new reference candidates to the ledger, which are **not yet screened**. All 40 were read into records (source-reader, sonnet). Reader notes to check: the "UNEP EIA Training Resource Manual" file is a different 2004 UNEP report (Abaza, Bisset and Sadler); the CBO file holds only the introduction; one Chile paper is in Spanish; the Climate Atlas author in the metadata should be Michael Nest. 11 ledger rows had a stray `title_extracted` field that broke the schema; it was removed. After `index`: 212 sources read; the search check passed (6 of 6). `flow`: 6,212 sources, 3,606 not yet screened, 1,375 excluded, 1,055 screened in, 212 read.

**Shared copies (2026-12-26).** 69 of the 73 new PDFs (40 hand downloads, 33 fetched by the assistant) are in the Q1 Drive folder. Four were too big for the connector (over 9 MB) and must be uploaded by hand. The screened-in list, with "In Library" or "No access" for each source, is `docs/eia/source-candidates-eia.csv` (1,055 rows; 73 marked as added on 2026-12-26) and a Google Sheet copy in the Additional sources folder. The TI Knowledge Base artifact was rebuilt from the library (eia: 202 sources drawn; 10 read sources have no passages to draw).

**Second hop: references of the hand downloads (2026-12-26, requested by Ramsey).** The search plan said a second hop was not planned by default. Ramsey asked for one: the 1,088 references found in the 40 hand downloads and 33 fetched files were screened for Q1. Two were already read, which left 1,086 to screen. Titles for 225 DOI-only references were looked up in OpenAlex. The criterion was the one in section 3 above, and a candidate was kept in when unsure; about 70 of those kept in are marked "unsure" in their reason. Tier 5 rows were screened this time, not excluded, because 379 of them are reference-list entries.

| Outcome | Count |
|---|---|
| Screened in | 224 (Q1 190, context 34) |
| Out: other field (ecology, science, other policy) | 361 |
| Out: local conflict, project impacts or general practice | 162 |
| Out: primary record or statistics table | 154 |
| Out: navigation, licence or profile link | 107 |
| Out: corruption or climate case not about EIA or approvals | 28 |
| Out: general theory, method or econometric reference | 23 |
| Out: duplicate of a source already held or screened in | 14 |
| Out: news not about EIA | 11 |
| Out: general anti-bribery or minerals policy | 2 |

By tier, in/out: tier 1 0/5, tier 2 41/199, tier 3 7/28, tier 4 0/11, tier 5 176/619. Most of those screened in are about EIA performance and report quality (from four EIA-quality papers), and about the weakening of licensing law in Brazil, India, Indonesia and Canada. Some reasons say a candidate "may duplicate a held copy" (the two TI Global Corruption Reports). After screening: 1,279 screened in for the library as a whole. Nothing has been downloaded; the list waits for Ramsey's approval.

**Re-tag of the second hop (2026-12-26, approved by Ramsey).** The second-hop items about EIA performance, report quality, review, monitoring and stages were moved from Q1 to Q2, and those about participation, NGOs and communities to Q3. The definitions are in `decisions.md`: Q2 is effectiveness and report quality, and Q3 is participation and agency independence. Q1 keeps corruption, political or industry influence on decisions, capture, and the weakening of EIA law. Where both apply an item has both tags. Result for the 190 items first tagged Q1: Q1 44, Q1+Q2 10, Q1+Q3 1, Q2 125, Q2+Q3 1, Q3 9. Only the question tag changed (146 ledger rows).

## Round of 2026-12-26 (b): targeted Q1 search on corruption inside EIA

**Why.** After the re-tag, direct evidence on bribery, fraud or capture *inside* the EIA process is thin. Most Q1 material is about political influence on approvals and the weakening of law.
**Question.** Q1, narrowed for this round to corruption *inside* the EIA process: bribery of officials or reviewers, falsified or fraudulent EIA reports, capture of consultants or agencies, and corruption in environmental inspection and permits.
**Decided before looking.** OpenAlex `related`, 25 results each, 1990 onwards, eight new searches (not the section 2 terms). Then web searches for grey literature from TI, U4, OECD, the World Bank, NRGI and Global Witness, with up to ten results each. The criterion for screening in is that the item is about corruption or capture at one stage of EIA, permitting or environmental inspection, or measures how much there is. General papers on corruption and the environment (e.g. cross-country pollution regressions) are out. Stopping rule: the skill default. One round, followed by one hop through the references of what is read, only if Ramsey asks.

| Search (round b, 2026-12-26) | Matches | New to the ledger |
|---|---|---|
| bribery environmental impact assessment approval | 11,038 | 18 |
| fraudulent environmental impact assessment report falsified | 6,001 | 23 |
| environmental impact assessment agency fraud China | 38,914 | 23 |
| corruption environmental clearance India | 8,508 | 22 |
| corruption environmental inspection enforcement bribes | 5,481 | 23 |
| corruption environmental permits licensing | 42,856 | 19 |
| state capture extractive industries licensing environmental | 123,723 | 23 |
| environmental consultants capture proponent dependence | 7,035 | 24 |
| web: U4 corruption in EIA | 10 results | 2 (others held or read) |
| web: TI corruption, permits, EIA bribery | 10 | 1 |
| web: OECD / World Bank corruption risks in environmental licensing | 10 | 0 (OECD extractive typology held) |
| web: Global Witness / NRGI bribery in mining permits and EIA | 18 | 1 |

**Screening, round b.** Of 180 new candidates, 24 were screened in (20 from OpenAlex, 4 from the web): Q1 21, Q1+Q3 2, Q2 1. Out: 155 not about corruption in EIA, permits or inspection (most OpenAlex hits were on financial, food or corporate fraud, or general anti-bribery law); 1 duplicate. Most of those screened in are about corrupt environmental and mining permits in Indonesia, bribery in environmental inspection, and forest permits. Grey literature added: a TI Helpdesk brief on EPA independence and bribery of assessors, a U4 note naming EIA as a corruption risk in environmental aid, a WWF TNRC paper on bribery to buy EIA outcomes, and a Global Witness case of mining without an EIA. **Stopping rule:** not met, since the round added screened-in sources. But the OpenAlex searches mostly returned off-topic work, which suggests the academic literature on corruption inside EIA is small. `flow`: 6,391 sources, 2,519 not yet screened, 2,378 excluded, 1,303 screened in, 212 read. Download not yet approved. `source-candidates-eia.csv` was rebuilt (1,303 rows).

**Download of the 78 genuinely Q1 sources (2026-12-26, approved by Ramsey).** Five were duplicates of texts already held and were marked out. 73 were fetched. Full texts were obtained for 16 of them: 8 directly (4 of them short news items); 3 through a second copy of the same paper found on another site; 5 through an open-access copy found by OpenAlex. Each second copy is its own ledger row, with a reason naming the source it is the full text of. One more open-access copy (of ijel-40211) is a scanned PDF with no text, so it is not usable. The other 56 could not be downloaded: robots.txt blocks (TI case-atlas pages, Elsevier reference links, journal sites), HTTP 403 or 503, JS-rendered pages, or an image. They stay screened in with the failure as their reason, and are listed for manual download in four groups: free copy online 7, journal DOI 10, reports and pages 13, known only from a reference list 26. The 16 full texts were read with `chunks` and the `source-reader` agent.

**Hand downloads, round 2 (2026-12-26).** Ramsey downloaded papers from the manual list. 12 files were added with `add`, as status `in` with reason "supplied by the researcher". 10 match rows on the manual list. For three of these the text held is not the published version: Sewer of Progress is an 85-page MIT Press preview, not the whole book; "Abate, bribe or quit" is the SSRN working paper; ijel-66110 is a scanned PDF with no text. Two papers were not on the manual list: Chen et al. 2023 (Sustainability) and Enrici and Hubacek 2018 (Ecology and Society). They were added as researcher-supplied, question Q1, and are pending Ramsey's confirmation. Three duplicate copies were skipped: a second GCR 2011, a second MACRA report, and a second copy of Owen 2019. The 11 files with text were read with `chunks` and the `source-reader` agent. ijel-66110, like ijel-40211, needs OCR before it can be read. `index`: 252 sources, 32,625 passages. The search-quality test passed (6 passed). `flow`: 7,679 sources, 3,789 not yet screened, 2,378 excluded, 1,315 screened in, 239 read. The 12 PDFs were uploaded to the Drive Q1 folder. `source-candidates-eia.csv` was rebuilt (1,315 rows) and uploaded as a new Sheet; the earlier Sheet was renamed "superseded". The TI Knowledge Base artifact was rebuilt and republished (version 1798306431-10ac).
