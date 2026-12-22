# Architecture

What is in the workspace and what each part is for.

```
CLAUDE.md               the entry point: the rules for every task
docs/<study>-<part>/    what people read: brief, proposal, codebook, report and the decision log
                        (today: unfccc-delegates/, unfccc-proceedings/, eia/)
data/                   what code reads and writes; not in git
  raw/                  files as received; never edited
  processed/            working tables (name people; never served, never published)
  tables/               the table behind every number in the report
  output/               the report's charts, and the group reports
  literature/<study>-literature/   each study's source library
src/                    all code
  layout.py             the one place a folder is named
  pipeline.py           the list of stages that can be run (`python -m pipeline list`)
  rag/ web/ libmap/     shared tools: the libraries, web search and page fetch, the source map
  research_mcp/         read-only access for clients other than Claude Code
  lookup/               shared look-up helpers: the model call, the page cache, the codebook reader
  cleaning/ analysis/   the unfccc delegates study: cleaning, the look-up (analysis/one_pass.py),
                        the report's tables and charts (analysis/report_final.py)
  proceedings/          the unfccc proceedings study
tests/                  the checks for everything in src/
notebooks/              worked analyses; not in git
.claude/                skills, agents, hooks (raw-file and eval safeguards, the look-up cap), templates/,
                        scripts/, skills/run-evals/ (tests of the assistant itself), and docs/
README.md               the guide for researchers
pyproject.toml          the one Python project for the whole workspace
```

## Shared and study-specific

The line between the two is the most important thing in the layout.

| Shared: one copy, used by every study | Study-specific |
|---|---|
| `src/rag/`, `src/web/`, `src/research_mcp/`, `src/libmap/`, `src/lookup/` and their tests | `docs/<study>-<part>/`: brief, plan, technical requirements, codebook, proposal, report, decision log |
| `.claude/skills/`, `.claude/agents/`, `.claude/skills/run-evals/` | `data/raw/`, `data/processed/`, `data/tables/`, `data/output/` |
| `.claude/templates/` | `src/cleaning/`, `src/analysis/`, `src/proceedings/`: code for one study's data |
| `.claude/docs/` and `CLAUDE.md` | `data/literature/<study>-literature/`: ledger, raw files, text, index, reading records |

A change on the left affects every study: it needs tests and a logged reason (`CLAUDE.md` rule 14). Definitions, thresholds, classifications and conclusions live only on the right, and do not move between studies without review and approval (rule 13).

## A study's documents

One file per document, overwritten at each revision. `docs/<study>-<part>/decisions.md` is the record of what is approved, and of each version; everything else may be a draft. Every reported number comes from `data/tables/` or `data/output/`, which code writes.

## The literature library

Each study has its own library in `data/literature/<study>-literature/`, for example `data/literature/unfccc-literature/`; the tools that build it are shared, in `src/rag/` (checks in `tests/`). A library is that study's knowledge base: its screening decisions and topics are not inherited by another study (rule 13). Each library holds a ledger of every source considered (`ledger.jsonl`), the record of every download (`fetch-log.jsonl`), downloaded files in `raw/pdfs/<topic>/` and `raw/pages/<topic>/` (read-only; one folder per topic of the study), and everything made from them in `processed/`: `text/`, then `chunks/` (the text cut into passages), then `index/` (one vector per passage), plus a reading record per source that was read (`records/`). Every source screened in is cut into passages and indexed, so all of it can be searched by keyword and by meaning; a reading record, with checked quotes and pages, is made only for a source that is cited. `processed/catalogue.md` lists every source screened in by topic and by read, to read or no file yet; `rag export` rebuilds it and moves each new download into its topic folder. Every path is defined once, in `src/rag/paths.py`. Chunks and index are kept per study, not in one shared database, so a study's search never returns another study's sources and a study can be removed whole. The tools are run as `uv run python -I -m rag <command>`. Sources found in references become candidates; they are ranked and screened before anything is downloaded.

## The source map

`src/libmap/` draws one picture of every study's library, published as a claude.ai artifact (the "TI Knowledge Base") for the lead researchers. Each dot is an indexed source with a reading record (`--all-indexed` also draws sources not yet read); lines are citation links (from the ledger's `found_via`) and each source's 3 closest texts, always within one study. The page can show all studies or one, grouped by study, research question, source type or library topic. Clicking a source opens its reading record (what it asks, method, findings with pages, data, limitations, terms) and a link to read it: a free PDF when OpenAlex lists a legal open-access copy (the ledger's `open_access`), otherwise its DOI or web page; a repository copy comes before the publisher's PDF, and a DOI or address recorded with notes is cleaned into a working link. The page is public, so it never links the library's own PDF copies. A study adds its name, question labels and named library topics in `data/literature/<study>-literature/map.json`; library topics are the assistant's provisional groupings by text similarity, not research decisions, and a source indexed after they were named is placed in the nearest topic and marked. `uv run python -I -m libmap build --out <folder>` writes `graph.json` and `index.html`, which are published together to the same artifact link; `libmap topics <study>` drafts clusters to name a new study's topics.

## The assistant's own parts

- **Skills** (`.claude/skills/`): the written steps for each stage, run as `/commands` in Claude Code.
- **Agents** (`.claude/agents/`): narrow workers with a fixed model: reading one source, researching one organisation, checking citations, recomputing numbers, reviewing methods.
- **Safeguard** (`.claude/hooks/protect_raw.py`): blocks any edit to an existing raw file or downloaded source.
- **Safeguard on the tests** (`.claude/hooks/protect_evals.py`): blocks an agent from editing the eval cases, the planted answers, the scorer or their fingerprints. It covers the editing tools, not shell commands, and does not stop reading.
- **Evals** (`.claude/skills/run-evals/`): cases with planted errors for each agent, a scorer, and checks that `CLAUDE.md`, the skills and the agents agree with each other.

These work in Claude Code only.

## The MCP server

`src/research_mcp/` has two files that matter:

- `workspace.py`: plain functions that read the workspace. The limits are here: only text documents in a study's `docs/`, `report/` and `outputs/` folders; never `data/`; nothing that writes.
- `server.py`: the seven tools a client sees, each marked read-only, and the short instructions sent to a client when it connects.

`.claude/docs/client-setup.md` says how to connect a client and what is deliberately left out.

## What is not here yet

- **Version control.** The workspace is a public git repository. What is published is Ramsey's decision. The literature library, with its downloaded files and search index, is in git (`literature/README.md`, "What is in git"); a study's `data/`, notebooks and outputs are not.
- **Tools that write through MCP.** Proposed, not built.
- **A `studies/` folder.** Studies sit at the top level. Moving them would change every path in the skills, tests and documents for no gain in function; it can be done later if the number of studies makes the top level crowded.
