# Numbers used in the EIA proposal (v1 and v2)

Every number in `eia/docs/proposal-v1.md` is listed here with where it came from. Counted 2026-11-30, Claude Code, model Claude Sonnet 5.5. Exploratory: none of these are results of the study.

## Library (Annex B and section 3.1)

Source: `eia/literature/ledger.jsonl`, `eia/literature/processed/records/`, `eia/literature/processed/index/`.

```
uv run python -I - <<'EOF'
import json, collections
rows = [json.loads(l) for l in open('eia/literature/ledger.jsonl')]
print(len(rows), collections.Counter(r.get('status') for r in rows))
print(collections.Counter(str(r.get('tier')) for r in rows if r.get('status') == 'in'))
EOF
```

| Number | Meaning |
|---|---|
| 3,698 | rows in the ledger (every item ever found) |
| 1,480 | candidate: found as a link or reference, not yet screened |
| 1,274 | out: screened out |
| 816 | in: screened in, not yet read |
| 128 | read: read into a reading record |
| 1,480 + 1,274 + 816 + 128 = 3,698 | the boxes add up |
| 37 / 261 / 429 / 89 | the 816 "in" by relevance tier: tier 1 primary / tier 2 core / tier 5 low signal / no tier. 37 + 261 + 429 + 89 = 816. Tiers 3 and 4 are empty among the "in" rows (Annex B) |
| 60 of 816; 4 of 37 | "in" rows with a saved file (`file` field set): all, and tier 1. 33 of the 37 tier-1 items need a copy first |
| 7 (tier 2: 4, tier 5: 3) | "in" rows whose `title` or `context` matches `peru\|indonesia\|amdal\|senace\|\bkpk\b` (case-insensitive): the unread country items. Replaces the earlier "three" |
| 42 | documents supplied by the lead researcher that seeded the library (decisions.md, rows of 2026-11-29) |
| 128 | reading records in `processed/records/` (one per read source) |
| 16,054 | passages in the search index (decisions.md, row of 2026-11-30 on integration) |

Peer review, years and questions of the 128 records are counted from each record's citation and question fields (the ledger's own peer-review field is mostly empty):

| Field | Counts | Sum |
|---|---|---|
| Peer reviewed | yes 38, no 32, unknown 58 | 128 |
| Year | 2020 or later 60; 2010–19 39; 2000–09 10; before 2000 5; unknown (no year in the citation) 14 | 128 |
| Question tagged (a record can carry several) | Q1 100, Q2 106, Q3 107, Q4 32 | not additive |

## Cost estimate (section 7)

**Prices** (Anthropic list prices as cached in the `claude-api` skill on 2026-11-03), dollars per million tokens:

| Model | Input | Output | Cache read | Cache write |
|---|---|---|---|---|
| Claude Sonnet 5.5 | 2 | 10 | 0.10 | 2.50 |
| Claude Opus 5.5 | 4 | 20 | 0.20 | 5.00 |

**Measured use per run.** Averages over this session's helper runs, from the transcripts in `~/.claude/projects/-Users-ramsey-wise-workspace-transparency-international/ad58cf1b-7e5b-4cfa-be49-431032a66205/subagents/`. Each model reply is counted once by its message id (the transcripts repeat a reply's usage for every content block; the earlier version of this file counted those repeats and roughly doubled the figures). Fork runs (7) are excluded.

```
uv run python -I <scratchpad>/costs.py ~/.claude/projects/-Users-ramsey-wise-workspace-transparency-international/ad58cf1b-7e5b-4cfa-be49-431032a66205/subagents
```

| Task (agent, model) | Runs | Input | Output | Cache read | Cache write | Cost per run |
|---|---|---|---|---|---|---|
| Read one source into a record (`source-reader`, Sonnet 5.5) | 86 | 10 | 4,209 | 115,574 | 31,429 | $0.1322 |
| Check the citations of one document (`citation-checker`, Sonnet 5.5) | 5 | 107 | 27,607 | 3,079,129 | 212,187 | $1.1147 |
| Sort open questions (`decision-triage`, Opus 5.5) | 4 | 11 | 6,796 | 99,944 | 27,206 | $0.2920 |
| Review methods (`methods-reviewer`, Opus 5.5) | 1 | 16 | 23,420 | 353,946 | 63,407 | $0.8563 |
| Recompute numbers (`numbers-checker`, Sonnet 5.5) | 1 | 62 | 22,392 | 1,334,432 | 66,494 | $0.5237 |

Formula: (input × in + output × out + cache read × cr + cache write × cw) / 1,000,000. Example, source-reader: (10×2 + 4,209×10 + 115,574×0.10 + 31,429×2.50) / 1e6 = $0.1322.

**Estimate** (provisional). Row totals are rounded to the cent; the core total is the sum of the rounded rows.

| Task | Count | Per run | Total |
|---|---|---|---|
| A. Read the priority unread sources (7 country items + up to 5 on measuring corruption) | 12 | $0.1322 | $1.59 |
| B. Propose claims from the country documents (one run per document) | 40–80 | $0.1322 | $5.29–$10.58 |
| C. Citation checks of the claims table and the paper | 4 | $1.1147 | $4.46 |
| D. Question sorting (2) and methods review (2) | 2 + 2 | $0.2920, $0.8563 | $2.30 |
| Core total (A–D) | | | $13.64–$18.93 |
| With a margin of half again (× 1.5) | | | $20.46–$28.40 |
| Option E. Read the 37 tier-1 sources | 37 | $0.1322 | $4.89 (× 1.5 = $7.34) |
| Option F. Read all 816 screened-in sources | 816 | $0.1322 | $107.88 (× 1.5 = $161.82, from the rounded total as in the other rows) |

Not included: the main working session, documents much longer than those read so far, web searches, and making copies of sources. Searches, downloads, text extraction, the claims table and the comparison tables are done by code and cost no model time. Prices may change; the estimate uses 2026-11-03 prices.

## Proposal version 2 (30 November 2026)

| Number | Where | Source |
|---|---|---|
| 128 read sources, 816 screened-in unread | 1, 3.1, Annex B | unchanged from the ledger counts above |
| About 20 to 30 interviews in Peru, at least three per group, six groups | 1, 6.6, 8, decision 10 | the study's design choice, not a measurement; comparable studies held 18 and 22 (endnotes in 6.6) |
| 18 decisions: 9 before the pilot, 5 before the interviews, 2 before the final draft, 2 before publication (9 + 5 + 2 + 2 = 18) | 1, 9 | count of the list in section 9 |
| Second coding: fresh documents, three per country; blind sample of at least 60 claims; threshold set in advance (proposed kappa 0.6) | 6.4, decision 7 | the study's design choice, not a measurement |
| Annex D (ethics protocol) | Annex D | no numbers |
| Model cost unchanged (core USD 13.64–18.93; 20.46–28.40 with margin) | 1, 7 | cost table above; interview material is not given to the model, so no row is added. Fieldwork cost not estimated |
| Figures quoted from sources in section 3 and Annex C | 3, Annex C | the cited reading record and page in each endnote or bracket; not study outputs |
| 128 records by year: 60 from 2020 or later, 14 give no year | 3.1 | year field of the reading records |
| Unread among screened-in after the reading round: tier 3 has 5 items (4 read, 1 screened out), tier 4 has 8 (all screened out) | Annex B | ledger tiers and status |
| About 15 of the 31 sources read in the latest reading round turned out to be landing pages, abstracts or bot-check pages | Annex C, Limits | approximate count from that round's reading records, as in the literature review; not recounted for v2 |
