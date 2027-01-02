# Technical requirements: Fossil interests and consensus decisions at COP31

Version 4, 2026-12-09. Draft, not approved. This is the companion to `proposal-v4.md` (Annex A). Version 4 follows the proposal's answer to an outside review (`docs/archived/reviews/proceedings-proposal-v3-outside-review-2026-12-09.md`): the model shortlist is withdrawn, so no model reads the negotiation record; a statement can hold several acts; the part-one delegation flag has four outcomes and is joined, for the Q2 comparison only, once part one has frozen and validated it (coding does not wait); agenda items are screened by code and short-listed by Gvantsa; validation is two samples of 100 paragraphs (with and without a coded act) plus a census of Bulletin passages on adoption; thresholds are the proposal's Annex C (decision 7). It was then aligned with the fixes made after the proposal's independent check (`docs/archived/reviews/proceedings-proposal-v4-review-2026-12-09.md`); the aligned text is unchecked. Version 3 aligned this document with the proposal after its independent check (`docs/archived/reviews/proceedings-proposal-v3-review-2026-12-09.md`): matching is against the adopted text, coders read every page, and thresholds were then the proposal's decision 9. These changes are unchecked. Version 2 added what now exists, the method choices with sources, and tests for each module. The modules not yet built wait for two approvals: Gvantsa's approval of the proposal, and Ramsey's approval of the access routes.

## 1. Purpose

The work builds one repeatable route from the public record of COP31 to five tables:

- documents
- changes between text versions
- recorded positions
- recorded objections and holding-up acts
- group statements (the delivering Party and the group chair)

Each row traces to a file, a page and an exact quote. Code does everything code can do. No model reads or labels the negotiation record; people assign every label (act, stance, objection, reflected), and code checks every quote.

## 2. What is built

There are four commands, under `unfccc/src/proceedings/`, run as `uv run python -I -m proceedings <command>`. Their tests are in `unfccc/tests/studies/unfccc_proceedings/test_proceedings.py`: 10 tests, all passing on 2026-12-09.

| Command | Does | Writes |
|---|---|---|
| `collect` | Reads the docs.unfccc.int index, downloads English files, skips files already held, refuses unsafe file names, logs every attempt | `data/raw/proceedings/unfccc-index/<date>/`, `unfccc-docs/<id>/en/`, `manifest.csv`; `data/processed/proceedings/documents.parquet` |
| `extract` | PDF and Word to text. Keeps the page number of each line and flags small type as a footnote | `lines.parquet`, `extract-problems.csv` |
| `segment` | Splits text into units: numbered paragraphs, options, bracketed passages, and unnumbered text. Counts brackets and checks that they balance | `segments.parquet` |
| `diff` | Groups each text's versions into a chain, aligns each version with the next, and labels each unit added, removed, modified or unchanged, with a similarity score and word counts | `version-chains.csv`, `changes.parquet` |

### Counts

These were recomputed with Python on 2026-12-09 from `unfccc/data/processed/proceedings/` and `data/raw/proceedings/manifest.csv`. They are provisional and cover English only.

- **Index:** 377 records, from the index dump of 2026-12-08. In scope (COP 31, CMA 8, CMP 21, SBI 65, SBSTA 65, SB 65): 179 records, 104 with files. June sessions (SBI 64, SBSTA 64): 118 records, 50 with files.
  - By type: 168 draft texts, 77 submissions, 47 draft decisions, 33 draft conclusions, 23 informal notes, and 29 others.
  - By session: SBI 64 (64), SBI 65 (62), SBSTA 64 (54), CMA 8 (50), COP 31 (46), SBSTA 65 (11), CMP 21 (7), CMA 6 (3) and SB 65 (3). The 77 submissions carry no session.
- **Downloads:** `manifest.csv` has 229 rows, all downloaded. An earlier draft reported 231 attempts with 2 refused as unsafe file names; no file now holds a record of those 2 refusals, so the figure is withdrawn. The other 148 records were not attempted: each is marked "unpublished" in the index and has no English file link. The index gives no reason. Many earlier versions of texts are therefore missing.
- **Lines:** 92,857 lines of text, from all 229 files. `extract-problems.csv` has 0 rows.
- **Units:** 10,335 in all.
  - 4,038 numbered paragraphs, 1,607 bracketed passages, 243 options and 4,447 unnumbered units.
  - 164 units have unbalanced brackets (recounted 2026-12-09).
  - 42 of the 229 documents have no numbered paragraph (recounted 2026-12-09).
- **Version chains:** 121 texts.
  - 75 have two or more versions in the index, but only 27 have two or more versions with text.
  - Those 27 give 40 version pairs.
- **Changes:** 2,097 unit comparisons: 685 removed, 531 modified, 457 unchanged and 424 added. Recounted; the diff has not been validated by eye.

### Added 2026-12-26 (draft, unchecked)

The code is now in `src/ti/studies/unfccc_proceedings/`, run as `uv run python -I -m ti.studies.unfccc_proceedings <command>`. The table and counts above are as they stood on 2026-12-09. Added since:

| Command | Added | Writes |
|---|---|---|
| `collect` | Checks the first bytes of each download against its file type and refuses a web page sent in place of a document; reports held files of the wrong type. Each manifest row names its source, the terms of use and the attribution. `--ods` is refused (see below) | new rows go to `data/raw/proceedings/manifest-2.csv` (the first manifest is left as it is); `data/processed/proceedings/downloads.csv` |
| `probe` | Asks, for records with no English file, whether the document's own page has one. Saves no document. The Official Document System is not asked | `route-probe.csv` |
| `group-statements` | Counts, per meeting and approved group, the coded Bulletin rows of the group (its own, or made on its behalf) and of its members speaking in their own name, with zeros; lists which Party delivered the group's statements. Stops when no coded rows exist, as now | `group-statements.csv`, `group-statements-delivered-by.csv` |
| `eyecheck` | Draws five version pairs at random (fixed seed) and lists their moved and renumbered units for a person to mark | `eye-check.xlsx` |
| `diff` | Two more labels: *moved* (the same unit at another place) and *renumbered* (the same words under another number). Follows each bracketed passage and option to the next version: still bracketed, lifted, lifted and reworded, deleted; still an option, kept, deleted. Counts the words in and out of brackets and the listed modal words and qualifiers. No strength score | `bracket-fates.parquet`; an Excel copy of each table |
| `groups` | Builds the table of negotiating groups and members from the lists held in the literature library, each row with its source and the date read, and checks each list against its expected count | `data/processed/reference/party-groups.csv` |

- **Terms of use not read.** The terms pages of unfccc.int (empty page) and the UN (403) could not be opened from this workspace on 2026-12-26. Each manifest row says "not read", not a guess. `unfccc.int/robots.txt` has no rule on documents or files.
- **Official Document System closed.** Its robots file (`documents.un.org/robots.txt`, read 2026-12-26) disallows `/api`, where this route's address is. The code does not ask it; its hit rate is unknown.
- **Documents' own pages measured, 2026-12-26 (provisional).** 144 records with a symbol and no English file; all 144 pages opened; none shows an English file or a time the index lacks. This route recovers nothing.
- **Word lists.** The modal words (shall, should, may) and qualifiers (as appropriate, national circumstances) were approved by Ramsey on 2026-12-26; the lead researcher's confirmation is not on record, and no codebook holds them yet. `bracket-fates.parquet` says so in each row.
- **Groups.** 15 groups, 451 rows on 2026-12-26 (provisional). Five lists (African Group, Arab Group, Group SUR, LLDC, Mountain Group) have no expected count checked against a source. The fifteen groups and these lists were approved for counting by Ramsey on 2026-12-26, in chat; the lead researcher's confirmation is not on record, and the five lists stay marked "list not verified". The Like-Minded Developing Countries have no list and are left out.
- **Diff, rerun 2026-12-26 (provisional).** 2,024 unit comparisons: 612 removed, 531 modified, 457 unchanged, 351 added, 64 moved, 9 renumbered. 898 brackets and options followed. No moved or renumbered pair has been checked by eye; a sheet of 19 units from five pairs is with Ramsey (`eye-check.xlsx`).

### Added 2027-01-02 (draft, unchecked)

Asked for by Ramsey on 2027-01-02 (decision log, same date, which also holds the word lists). All four are code; no model reads the texts. Every count is provisional: the comparison has not passed its eye check, and the lists are not in a codebook.

| Command | Added | Writes |
|---|---|---|
| `eyecheck-all` | Every unit of the five drawn version pairs, whatever its label, with a column for a pairing the code missed. This is the sheet the 90 per cent test is made on (proposal, Annex C.2) | `eye-check-all.xlsx` |
| `eyecheck-score`, `eyecheck-all-score` | Counts a person's marks on the two sheets. False moves (a moved or renumbered unit marked "no") are given only when every such unit is marked; the share of agreement, on the sheet with every unit, only when every unit is marked, against the 90 per cent mark of Annex C.2. "No", "unsure" and a missed pairing all count as disagreement. `eyecheck` and `eyecheck-all` now refuse to draw over a sheet that holds marks | `eye-check-score.json`, `eye-check-all-score.json` |
| `wording` | For each unit that changed wording: whether listed words moved down or up a list (directive verbs, modals, nouns), whether a qualifier came in or went out, whether years or numbered sessions moved later or earlier, and whether the unit names renewables or fossil terms. Candidates for a person to mark; "for or against" is the person's column | `wording-shifts.parquet`, `wording-shifts.xlsx` |
| `survival` | Follows each unit from its first version until it is removed or the last version held, and each bracket and option until it is lifted, kept or deleted. Kaplan-Meier table by kind and by topic (energy, other), in version steps | `survival-spells.parquet`, `survival-table.csv` |
| `eu` | One row per EU delegation (the EU and its 27 member states): Party and overflow badges, delegates by fossil tier from the report table, submissions held, coded statements ("not coded" until the Bulletin is coded) | `eu-delegations.csv` |

- **Eye check.** 392 units in the five pairs: 128 modified, 117 removed, 65 unchanged, 63 added, 17 moved, 2 renumbered. None marked. Scored 2027-01-02 (`eyecheck-score`, `eyecheck-all-score`): 0 of 19 and 0 of 392 marked, so no count of false moves and no share of agreement yet.
- **Wording, run 2027-01-02.** 595 units stand in both versions with other words. 36 are candidates (20 weaker, 12 stronger, 4 mixed) and 14 have a date that moved (9 later, 5 earlier). 29 units name an energy term, in five texts; one of them is a candidate (weaker).
- **Survival, run 2027-01-02.** 1,245 units, 561 brackets, 166 options. 318 spells could be watched for more than one step. Energy: 21 units (12 removed), 6 brackets (all deleted), 6 options (4 deleted).
- **EU, run 2027-01-02.** 28 delegations, 1,283 Party and 2,195 overflow badges; 50 delegates with a tier 1 or tier 2 organisation (2 Party, 48 overflow), in 10 delegations. One submission for the EU and one by a member state alone.
- **Known faults.** Footnote text that runs into a paragraph can bring a listed word in or out (seen in a sample of 12 candidates). "renewable" also matches a term of office ("renewable for a further five years"). Neither is corrected: the lists stay as logged until a person has marked the sheet.

### Added 2027-01-02, second part: the Bulletin step (draft, unchecked)

| Step | What it does | Output |
|---|---|---|
| `enb` | Splits the 11 saved Bulletin issues into paragraphs and sentences; flags in each sentence the Parties, groups and observer constituencies named in capitals, words of three fixed lists (delay, oppose, insist), the energy topic, and which of the five texts with energy units the heading names. Codes nothing | `enb-sources.csv`, `enb-passages.parquet`, `enb-flags.xlsx` (for a person's marks), `enb-actors.csv`, `enb-text-steps.csv`, `enb-unresolved.csv` |

- The rules, what was changed after the issues were opened, the counts of the run and the known faults are in `decisions.md` (two rows of 2027-01-02).
- `enb-actors.csv` sets beside each Party its delegation's fossil-tier counts from the part one report table, and beside each approved group the sum over its members. Two counts side by side; no claim that one explains the other.
- `enb-text-steps.csv` shows what was reported on a text between two of its versions. It does not show who wrote a change: the texts carry no author.
- Not built: the source sheet's address column (the issues print only the meeting's page), people's coding (`enb-coded.csv`), the two-coder test.

### Added 2027-01-02, third part: "tripling" narrowed, and a first report step (draft, unchecked)

| Step | What it does | Output |
|---|---|---|
| `report` | Counts the tables of the steps above, draws them with the shared chart helper and copies exact Bulletin sentences with issue, day and page. Two reports: one general, one for the EU and its member states. Python only | `data/output/proceedings/general/` and `data/output/proceedings/eu/`: `report.md`, `charts/` (PNG, SVG, CSV), `tables/` (CSV, with `numbers.csv` for every number in the text) |

- **"tripling" is off the renewables word list** (Ramsey, 2027-01-02; `decisions.md`). It matched "tripling adaptation finance". The counts above this block are from before the change. After it: 20 changed units name an energy term (was 29), in four texts (was five: the adaptation goal text held only "tripling adaptation finance" and is no longer followed in the Bulletin step); still one candidate (weaker). Survival, energy: 14 units (was 21), 6 brackets, 6 options. Bulletin: 50 energy sentences (was 85), 23 naming an actor (was 43), 14 of them in the daily issues; 140 sentences naming an actor under a heading of the four texts (34 with an oppose word, 79 insist, 0 delay); 211 rows on `enb-flags.xlsx`; 9 version steps.
- The reports are in `data/`, so they are not tracked and not published: they quote the Bulletin. This is a first step towards 3.5, not 3.5: there is no codebook, nothing in them has been marked by a person, and `/check-work` has not been run.

### Added 2027-01-02, fourth part: themes, energy sentences by speaker, evidence ladder (draft, unchecked)

- **Themes for the other agenda items.** `report.THEMES` sorts an item heading by the first word list it hits (Article 6, loss and damage, finance, technology, adaptation, science and review, process). The Bulletin's own section names change between issues, so they are not used. A theme is drawn only with more than 5 sentences; the rest are folded into "Other items". The list was written after the headings had been read.
- **Energy sentences by speaker.** The 14 daily sentences that name a speaker and hold a renewables or fossil term, by the word lists they hit. It counts words, not sides: one sentence against targeting fossil fuels hits an insisting word.
- **Evidence ladder.** Both reports now say which of six kinds of claim (presence, representation, position, participation, correspondence, influence) the work reaches: the first two. Version steps with no daily report between their dates are counted (5 of 9) and called unknown.
- **Coding sheet.** `tables/energy-sentences-to-code.csv`: the 14 sentences with empty columns for a person. The position list on it is a proposal; no part-two codebook exists.
- 88 tests pass in `tests/studies/unfccc_proceedings`.

### Added 2027-01-02, fifth part: episodes (draft, unchecked)

- `episodes.py`: for each version step of the four energy texts, the units with a renewables or fossil term and what became of them; the Bulletin sentences naming a speaker between the two dates; and each speaker's delegation (delegates and documented tier 1 and 2 links, Party and overflow badges; a group is the sum over its approved members; no approved list means unknown). A step is an episode when a unit was removed or added, or reworded in words that hold an energy term.
- Reads, besides the proceedings tables: `data/processed/delegates.csv` (state and badge only), `data/tables/energy_by_delegation_badge.csv`, `data/processed/reference/party-groups.csv` (approved lists).
- The report step writes, in both report folders: `episodes.csv`, `episode-units.csv`, `episode-sentences.csv` (with empty columns for a person's mark), `episode-speakers.csv`, and two charts. No side (for or against) is decided by code.
- Tests: `tests/studies/unfccc_proceedings/test_episodes.py` (7).

### Not checked

- `/check-work` has not been run on this code or on these numbers.
- No version pair has yet been compared by eye against the output of `diff`.

## 3. Modules still to build

| Module | Waits for | By |
|---|---|---|
| `enb` | Ramsey: Bulletin access | code, with people coding |
| `positions` | Gvantsa: proposal; then the codebook | people code; code checks quotes |
| `match` | `positions`; Gvantsa: proposal | code shortlists; a person picks |
| `group-statements` | Gvantsa: proposal; which groups count | code, from coded rows and session documents |
| `report` | all of the above | code only |

### 3.1 `enb`: Bulletin reports supplied by hand

**Access.** The Earth Negotiations Bulletin site refuses automated requests and reserves rights against text mining (`decisions.md`, 2026-12-09). This workspace does not fetch it and does not work around the refusal. The module is therefore built for reports that a person has saved by hand.

**Input.** A folder, `data/raw/proceedings/enb-reports/`, holds the reports as saved, one file per daily issue (11 PDFs on 2026-12-09). A sheet, `enb-sources.csv`, records for each file:

- the issue
- the date
- the address
- who saved it
- when it was saved

**Code.** It splits each report into paragraphs, with the page or paragraph number, and flags the Party and group names it finds. It does not code anything.

**Coding.** People code the reports into `enb-coded.csv`. Each row has:

- the source paragraph
- the actor (a Party or a group)
- on behalf of whom, where the statement says so
- the agenda item and the paragraph referred to
- the act (position, objection or holding-up act) and, for a position, the stance and the direction, using codebook values
- the session type
- the exact quote
- who assigned the label (`assigned_by`): a coder code such as `person:C1`, or `rule:<name>` for a label set by a written rule. No initials and no names. Code refuses a table with a label that has no such entry, or any other entry (added 2026-12-26)
- the date

Until 2027-01-02 no model read the Bulletin. On that day Ramsey confirmed for TI that code and the model may read the 11 saved issues (`decisions.md`); the publisher (IISD) has not been asked, and the lead researcher's confirmation is not on record. The site is still not fetched.

**Counting rules (written 2026-12-26; approved by Ramsey the same day, in chat; the lead researcher's confirmation is not on record; for the `enb` codebook).** They are written before any coding starts (rule 9). Rules 1 and 2 are the practice reported for Castro et al. 2025, taken from the project's issue list and not yet checked against that codebook.

1. **Which issues are coded.** Daily reports only. Curtain-raisers are dropped. The end-of-meeting summary is dropped where daily reports exist.
2. **Shares per meeting.** Any comparison across meetings uses each actor's share of the coded acts in that meeting, not counts, because the Bulletin's length varies from meeting to meeting.
3. **Ties counted once.** "A agrees with B" and "B agrees with A" in the same source paragraph are one tie.
4. **A full grid.** The summary of `enb-coded.csv` has a row for every meeting and every actor, with zero where nothing was coded. A meeting with no coded act has no share.

The Bulletin is a summary. A share measures how visible an actor is in that summary, not speaking time. Rules 2 to 4 are built and tested in `coding.py` (`enb_grid`, `ties`); the column names are a draft until the codebook fixes them.

**Why this design.**

- **Precedent.** Flisnes (2019) coded 171 daily Bulletin reports into seven obstruction tactics fixed in advance, and coded only reports that name Parties (handle-2611866, p. 21 and p. 24). Closed sessions name no Party, so the count is an undercount: "as no informal sessions or closed meetings are considered, the amount of obstructions can therefore be expected to be higher" (p. 39).
- **Reliability.** No second coder is reported in the pages read. Its author says interpretation "weakens the reliability of the thesis as interpretations relies upon the observer" (p. 26). Its remedy was to list every observation with its date and session so that others can trace it. No check between coders is reported in the pages read.
- **What we add.** We keep that traceability. We also add a second coder on the two-coder test items and report agreement per act as raw agreement, Cohen's kappa and Krippendorff's alpha before the full coding starts (kappa is unstable for rare categories, so all three are shown). Later, two samples of 100 source paragraphs each, one with a coded act and one without, are drawn by code with a fixed seed and coded blind by an expert (proposal, 6.7 and Annex C). This goes beyond the precedent; it is not taken from it.

### 3.2 `positions`

The input is one document at a time: a submission, a group statement, or a coded Bulletin row (people code the Bulletin; see 3.1). People code each act into a fixed schema, one row per act; a statement that holds several acts gives several rows with the same statement id (proposal, 4.1):

- actor (Party or group) and on behalf of whom
- agenda item
- act: position (stance support, oppose, propose, reserve or interpret; direction change or status quo), objection, or holding-up act; this is the same vocabulary as the proposal, section 4
- source type (submission or statement, Bulletin, other observer report, UNFCCC document), which sets what the source is authoritative for (proposal, 4.2); an objection found only in a corroborating outlet is marked `single_source`
- quote
- page
- session type (open, informal consultation where the daily programme lists one, or unknown)

Code rejects any row whose quote is not found in the source, with the same normalising quote check as `src/rag/quotes.py`.

**No model shortlist.** Version 3 allowed a model to set the coders' reading order. It is withdrawn (proposal, section 7): coders read every page in any case, and the shortlist added a test and a threshold for little gain. No model call is made in this module.

**Fossil-interest measures.** They are joined after coding closes, and coders never see them. The delegation flag comes from part one with four values (`confirmed`, `no_link_after_assessment`, `no_business_listed`, `unknown`), for Party badges and separately for overflow badges; `unknown` is never recoded to either of the middle two. Two alternative flags are extra columns, run as checks: at least three fossil-linked delegates on Party badges, and fossil-linked delegates as a share of Party badges (proposal, Annex C.6). The join refuses to run until part one's flag file is registered with its checksum and validation result (proposal, decision 3); coding does not wait for it. For Q2 the unit is the Party: `report` gives the median Party rate per 100 statements with its range for each group, and a bootstrap interval over Parties only where each group holds at least ten Parties. The state measure is fossil rents as a share of GDP, kept as a number, with bands and the three sensitivity measures as extra columns (proposal, 4.4).

### 3.3 `match`

For each position, code ranks the paragraphs of the adopted text on the same agenda item by text similarity (proposal, 6.4). A person reads the position and the candidates, picks one paragraph or answers "none", in which case code ranks the paragraphs of all adopted texts, and codes the position reflected, not reflected or cannot be told under the rule in the proposal, section 4. The adopted texts are not yet held (section 8, question 2).

Code then adds one fact from `changes.parquet`: whether the wording the position asked for was already in an earlier version before the statement date, came in after it, or never appeared. This dates the position against the text; it does not attribute the change. Where the version chain is incomplete, the field is "not dated".

The output is a candidate link, labelled as **textual overlap**, never as influence. The literature is direct on this point:

- **Similarity is not influence.** "The similarity of two texts does not mean that one text influenced the other" (doi-10-1093-jiel-jgac044, p. 9). Even verbatim reuse "still does not mean that negotiators, in fact, copied from a model text. The text similarity could result from the influence of a third text" (p. 10). That study adds context to separate influence from similarity, and so will we: dates, the submitting Party, and observer accounts.
- **A count of reuse measures quantity, not real influence.** A count of reused clauses "solely provides information of quantity, not necessarily the real-life influence of the State or treaty in question" (doi-10-1093-jiel-jgad029, p. 9). Credit can go to the wrong author when the text came from outside the set: "treaty points may be misattributed to the first identified author, rather than the true author of the clause language" (p. 10). A similarity threshold also loses small wording changes that matter: "some minor linguistic changes that may represent larger legal innovations are lost" (p. 9).
- **Copied wording may not carry the same meaning.** "Reproducing past language alone may not be enough to ensure the replication of a desired interpretation or meaning" (doi-10-1093-ejil-chad024, p. 25). That article measures reuse from the drafters' own citations, not by comparing texts, so it supports this caution rather than the method.

**Design consequences.**

- Similarity only ranks the candidate paragraphs.
- Every link carries its similarity score and its rank in the list; no confidence score is computed.
- Absent wording in the final text is recorded as "no textual trace", not as "no influence".
- The share of "none" answers is reported, and on the two-coder test items code checks how often the paragraph a person picked was in the top five.

### 3.4 `group-statements`

This module counts, per group and session, the statements made on the group's behalf in opening and closing plenaries. It records which Party delivers each statement and, separately, which Party chairs the group, from the session documents. A statement made "on behalf of" a group is the group's and is not spread to its members (proposal, section 4). The input is the coded Bulletin rows and the session documents; Gvantsa decides the groups. Neither cue is called leadership.

**Built 2026-12-26.** For every meeting and approved group the module reports two actors: the group, and "members of <group> individually", which pools the rows its members made in their own name. A Party in several groups counts under each, so the pooled rows are not added up across groups. It was tested on invented rows; no Bulletin row has been coded yet. The chair, and the cut to opening and closing plenaries, are not built.

**Why this proxy.** Chan (2013) identifies coalitions as "those that speak as a group during these plenary sessions" (doi-10-5287-ora-ero6e0oo6, p. 18).

**Its limits, stated by the author.** "This formal criterion admittedly does not capture the informal fluidity of the negotiating process, where often just a handful of countries may be heavily active on a particular issue" (p. 18). On who delivers a group's statements, the author calls it "one indication (although far from conclusive) of the balance of influence within the group" (p. 236).

The same thesis notes that a group chair can press members towards a common line: in 1997 the chair "applied intense pressure and persuasion to get the AOSIS and petroleum- exporting countries take a middle ground for the sake of the unity of the group" (p. 156).

**Use.** The count is reported as a proxy for visible group activity, never as a measure of influence inside a group. This module works at the level of Parties and groups and records no individual.

### 3.5 `report`

The `report` module is Python only. It rebuilds `unfccc/outputs/proceedings/` from `data/processed/proceedings/` with one command. The outputs are:

- the table behind every reported number
- one `numbers.md`
- the charts, made with the `dataviz` skill

Exploratory numbers are labelled provisional.

## 4. Data protection

- **Contact details stay in raw.** UNFCCC submission records carry `contactName`, `contactEmail`, `contactPhone` and `submitter*` fields. These stay in `data/raw/proceedings/`. `collect.public_record` copies only fields on an allow-list into `documents.parquet`, and a test checks that no contact field reaches it.
- **Not in git.** `unfccc/data/` and `unfccc/outputs/` are kept out of git, and the repository is public.
- **No lists of names.** The study works at the level of Parties, groups and organisations. Bulletin reports and session documents can name delegates, but `enb` and `positions` record the actor as a Party or group only. No report or chat reply lists people.
- **Provisional names file.** `outputs/final/delegates_with_names_PROVISIONAL.csv` from part one is not read or joined.
- **Web search.** A search sends only what is needed to find an organisation, and nothing about the user.

## 5. Tests and acceptance checks

Every module has unit tests on small fixture files, and one end-to-end test runs on a fixture site. A module is accepted when all of the following hold.

| Module | Unit tests | Accepted when |
|---|---|---|
| `collect` | done: compressed and plain index; English only; unsafe name refused; downloads once; contact fields dropped; failed download logged, not saved | every attempt, including a refusal, has a manifest or log row; a second run downloads nothing |
| `extract` | done: page kept, footnotes flagged | every downloaded file has lines or a row in `extract-problems.csv`; a sample of 10 pages matches the PDF by eye |
| `segment` | done: paragraphs, options, brackets; repeated numbers; unbalanced brackets; a year at the start of a line is not a paragraph | the 42 documents with no numbered paragraph and the 164 unbalanced units are reviewed by a person and explained |
| `diff` | done: modified, added and removed found | 5 version pairs, drawn by code with a fixed seed, are compared by eye; at least 90% of changes agree |
| `enb` | to do: splitting; finding Party and group names; source sheet complete | two-coder test items double-coded, with raw agreement, kappa and alpha per act; every coded quote found in its file |
| `positions` | to do: schema; quote check rejects an invented quote | two-coder agreement reported separately for actor, act type, stance and paragraph; the quote rejection rate is reported; the fossil-interest join fails without a registered part-one flag |
| `match` | to do: candidates from the agenda item's adopted text first, then all adopted texts after a "none"; "none" allowed; "not dated" where the chain is incomplete | two-coder agreement on reflected, once the adopted texts are held; expert check of "reflected" in validation |
| `group-statements` | built 2026-12-26, tested on invented rows: counts per group and meeting, the group beside its members individually; the delivering Party. To do: the chair; the cut to plenaries | counts reproduce from `enb-coded.csv` and the session documents |
| `report` | to do: rebuild from a clean folder | `numbers-checker` reproduces every number in `numbers.md` |

The agreement thresholds for `enb`, `positions` and `match` and the validation pass marks are fixed in the codebook before the pilot (proposal, Annex C, decision 7).

## 6. Reproducibility and provenance

Every processed row carries the fields needed to trace it back:

- **Every row:** `id` (the UNFCCC document id), and the source file path relative to `data/raw/proceedings/`.
- **Lines and units:** `page`, plus `seg` and `label` for segments.
- **Downloads:** `index_date`, and the manifest's address, date, status, sha256 and bytes.
- **Coded rows:** `quote`, `page`, `codebook_version`, `coded_by` (initials) and `coded_on`. People code every row, so these rows carry no model fields.
- **Matches:** `similarity`, `candidate_rank` and `dated` (before, after, never, not dated).

Raw files are never edited. The index is re-downloaded on a new date and each copy is kept. Each run of a command records its date and code version (`git rev-parse HEAD`) in a run log beside its output.

## 7. Limits of this environment

- **Earth Negotiations Bulletin.** It is not fetched. Code and the model may read the 11 issues saved by hand (Ramsey, 2027-01-02); no other issue. People can read, quote and code it.
- **Adopted decisions.** `unfccc.int/decisions` refused automated reading and is not fetched. The adopted texts must be supplied by hand or taken from the session report once it is posted.
- **Publisher refusals.** When a publisher refuses with a 403, that refusal is not worked around.
- **No speech data.** There are no audio or webcast transcripts, so none are used. Closed and informal sessions leave no attributed record, so absence there is "unknown", not "no position". The proxy for closed sessions is the informal consultations listed in the daily programme.
- **English only.** Versions published only in another language are missed.
- **Unpublished versions.** 148 index records are marked unpublished and have no English file, so many version chains are incomplete. The reason is not given.
- **No unchecked results.** Every result is unchecked until `/check-work` has run on it.

## 8. Open questions

### For Ramsey (technical)

1. **Bulletin access.** The proposal has people code the Bulletin and no model read it. Is permission from the publisher (IISD) still wanted, for example to keep copies or quote at length? And have the 11 saved issues already been read by anyone who may code? The proposal says they stay unread until the short list is approved.
2. **Adopted decisions.** They are not held. Download them by hand now, or wait for the session report?
3. **Part one's validation.** The Q2 comparison waits for part one's flag to be frozen and validated (proposal, decision 3). By what date?
4. **Clean-up.** The clean-up from version 1, section 11 is still open: archive the modules nothing calls, and compress then delete the snapshot folders in `outputs/`, which cannot be recovered. Each step needs your explicit word.
5. **Language.** Collect French and Spanish files for texts that have no English version?
6. **Other routes to missing texts** (added 2026-12-26). Answered 2026-12-26: the documents' own pages hold none of the 144, and the Official Document System forbids automated access, so both routes are closed. Still open: who reads the two sites' terms of use in a browser, which could not be opened from here?

### For Gvantsa (research)

All research decisions are in the proposal, section 9 (ten, eight before the pilot). Those that shape the modules here:

1. **Scope** (decision 6). Are the June sessions (SBI and SBSTA 64) and the 77 submissions in scope, or only COP31, CMA 8, CMP 21, SBI 65, SBSTA 65 and SB 65?
2. **Groups** (decision 6). Which groups count for `group-statements`? Ramsey approved the fifteen groups on 2026-12-26; her confirmation, and a list for the Like-Minded Developing Countries, are open.
3. **Main evidence** (decision 5). One attributed source, with two-source confirmation as a check, or two independent sources?
4. **Thresholds** (decision 7, Annex C). Agreement, validation, trace and the rate floor.
5. **Fossil-interest measures and the part-one gate** (decisions 2 and 3).
6. **Agenda items** (decision 4). Code produces the screening table; she approves the short list.
7. **The Castro et al. 2025 dataset** (decided 2026-12-26, Ramsey: "dont request the dataset, approve the counting rules and bracketed texts"). It is not requested. COP31 and any comparison rest on our own collection. For her to confirm.
8. **Counting rules for the Bulletin** (section 3.1). Approved by Ramsey, 2026-12-26. For her to confirm before coding starts.
9. **Words counted in bracketed text.** The lists (shall, should, may; as appropriate, national circumstances) were approved by Ramsey, 2026-12-26. For her to confirm when the codebook is written. They are counted, never scored.
