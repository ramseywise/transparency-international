# Flow of sources - unfccc

Written by `rag flow` from the ledger and the reading records. Each source is counted once, under its first route of identification.

## Flow (PRISMA 2020 shape)

| Stage | n |
|---|---:|
| Identified: supplied by the researcher | 202 |
| Identified: logged searches | 361 |
| Identified: links in held sources | 20031 |
| Identified: other | 725 |
| Identified, all routes | 21319 |
| Duplicates removed | 91 |
| Not yet screened | 0 |
| Screened | 21228 |
| Excluded at screening | 20306 |
| Sought (screened in) | 922 |
| Not retrieved | 577 |
| Held, not yet read | 29 |
| Read (reading record) | 316 |

### Reasons for exclusion

| Reason | n |
|---|---:|
| not screened individually | 11339 |
| off topic | 4556 |
| navigation or non-source link | 1269 |
| news item, not a study | 686 |
| cannot identify the work | 410 |
| excluded by rule 2026-12-22 | 298 |
| duplicate | 261 |
| navigation, citation chrome, or unrelated to study | 183 |
| other reasons | 1304 |

### Why sources were not retrieved

| Reason | n |
|---|---:|
| not downloaded | 445 |
| download failed | 125 |
| no web address | 7 |

### Diagram

```mermaid
flowchart TD
  I0["Identified: supplied by the researcher (n = 202)"] --> D
  I1["Identified: logged searches (n = 361)"] --> D
  I2["Identified: links in held sources (n = 20031)"] --> D
  I3["Identified: other (n = 725)"] --> D
  D["After duplicates removed (n = 21228)"] --> S
  D --> W["Not yet screened (n = 0)"]
  S["Screened (n = 21228)"] --> X["Excluded (n = 20306)"]
  S --> G["Sought (n = 922)"]
  G --> N["Not retrieved (n = 577)"]
  G --> H["Held, not yet read (n = 29)"]
  G --> R["Read (n = 316)"]
```

## Search saturation

Sample coverage: 0.33 (101 of 122 relevant sources were found by one search only). Advisory: the stopping rule in the search log decides.

| Search | Found | Screened in | Found by no other search |
|---|---:|---:|---:|
| business non-state actors national delegations climate conference COP | 25 | 14 | 10 |
| climate obstruction fossil fuel industry Europe lobbying | 25 | 14 | 12 |
| G77 coalition climate negotiations cohesion | 15 | 11 | 3 |
| LLM annotation reliability human coders political science | 25 | 10 | 10 |
| fossil fuel lobbyists UNFCCC climate negotiations delegations | 25 | 9 | 4 |
| delegation size composition UNFCCC climate negotiations participants | 25 | 8 | 4 |
| bargaining success climate change negotiations UNFCCC | 15 | 7 | 3 |
| measuring interest group access lobbying European Union business | 25 | 7 | 7 |
| obstruction blocking UNFCCC negotiations Saudi Arabia | 15 | 7 | 4 |
| Earth Negotiations Bulletin text analysis coding | 15 | 6 | 4 |
| consensus decision-making UNFCCC rules of procedure voting | 15 | 6 | 4 |
| negotiating coalitions climate change regime AOSIS Arab Group | 15 | 6 | 2 |
| text reuse draft negotiating text treaty influence | 15 | 6 | 6 |
| conflict of interest UNFCCC observers polluting industry | 25 | 5 | 2 |
| corporate capture climate negotiations fossil fuel industry influence | 25 | 5 | 5 |
| fossil fuel phase-out transition away COP28 negotiations | 15 | 5 | 5 |
| large language models text classification validation social science | 25 | 5 | 5 |
| state-owned oil companies delegations climate negotiations | 25 | 5 | 2 |
| Like-Minded Developing Countries climate negotiations | 15 | 4 | 1 |
| negotiating positions UNFCCC salience preferences dataset | 15 | 4 | 3 |
| oil exporting countries response measures UNFCCC | 15 | 3 | 1 |
| classifying organisations by sector using language models accuracy | 25 | 2 | 2 |
| fossil fuel financing banks asset managers classification database | 25 | 1 | 1 |
| fossil fuel producing states climate negotiations positions | 15 | 1 | 1 |
