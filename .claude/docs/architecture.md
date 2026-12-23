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
src/ti/                 all code, one package
  layout.py             the one place a folder is named
  cli.py                the list of stages that can be run (`uv run ti list`, `uv run ti run <stage>`)
  tools/                shared by every study; knows no study
    library/            the literature libraries; one command line (cli.py), folder names in paths.py
      collect/          getting material in: fetch, crawl, openalex, codelinks, extract
      catalogue/        the status of every source: ledger, rank, screening, flow, views, quotes, open access
      search/           finding evidence: index, chunks, claims, multisearch, weaviate_load
    web/                everything that goes to the web: page fetch, the check that a quote is on
                        its page, and the one-pass look-up of a case (one_pass.py) with its model call
    libmap/             the source map
    charts.py           the chart style
  server/               read-only access for clients other than Claude Code
  studies/              one folder per study part, named as its documents are (docs/unfccc-delegates/)
    unfccc_delegates/   in the order the work runs:
      tables.py         the name of every table the study reads and writes, and the one way to read one
      prepare/          clean the participant lists, build the delegate and organisation tables
      rules/            what code decides from names, roles and stored evidence
      lookups/          this study's look-up prompt, fields and queues (one_pass.py), and their results
      report/           the report's tables and charts (report_final.py), group reports, earlier years
      validation/       the expert's sample, review sheets, accuracy
      proposal/         figures and the feasibility test behind the research proposal
    unfccc_proceedings/ the proceedings study
tests/                  the checks, in the same folders as the code they check
evals/                  how often the tools are right: look-ups, name rules, library search
                        (`uv run python -I evals/run.py`; counts in evals/results.md; nothing is paid for)
.github/                the checks GitHub runs on every change, and the form a change request is filled in on
notebooks/              worked analyses; not in git
.claude/                skills, agents, hooks (raw-file and eval safeguards, the look-up cap), templates/,
                        scripts/, skills/run-evals/ (tests of the assistant itself), and docs/
README.md               the guide for researchers
pyproject.toml          the one Python project for the whole workspace
```

## How the parts fit together

Who uses the workspace, what runs, and what it reads and writes. An arrow reads "uses" or "writes to".

The fuller design, with step-by-step diagrams of the library, each study and the shared tools, and the list of open items, is in [system-design.html](system-design.html); open it in a browser.

```mermaid
flowchart TB
    researcher([Researcher])
    other([Another client, for example Claude Desktop])

    subgraph assistant[".claude/: the assistant"]
        skills["skills: one per stage"]
        agents["agents: narrow helpers"]
        hooks["hooks: raw-file and eval safeguards"]
    end

    subgraph code["src/ti/: all code"]
        cli["cli.py: the list of stages"]
        server["server/: read-only access"]
        subgraph studies["studies/: one study's own code"]
            delegates["unfccc_delegates/"]
            proceedings["unfccc_proceedings/"]
        end
        subgraph tools["tools/: shared, knows no study"]
            library["library/: collect, catalogue, search"]
            web["web/: page fetch, quote check, one-pass look-up"]
            libmap["libmap/: the source map"]
            charts["charts.py: the chart style"]
        end
        layout["layout.py: every folder name"]
    end

    subgraph files["What is read and written"]
        docs[("docs/: plans, codebook, report, decision log")]
        raw[("data/raw/: as received, never edited")]
        work[("data/processed/: working tables")]
        results[("data/tables/ and data/output/: behind every number")]
        lit[("data/literature/: one library per study")]
    end

    internet{{"The web, and the model service"}}

    researcher --> skills
    skills --> agents
    skills --> cli
    hooks -. blocks edits .-> raw
    other --> server
    server -- reads only --> docs
    server -- searches with --> library
    cli --> studies
    cli --> library
    cli --> libmap
    delegates --> web
    delegates --> charts
    libmap --> library
    studies --> raw
    studies --> work
    studies --> results
    library --> lit
    web --> internet
    library --> internet
    agents --> internet
    code -.-> layout
```

Two rules in the picture are checked by `tests/test_imports.py`: nothing in `tools/` or `server/` uses a study's code, and no study uses another study's code. The server reads documents directly and searches a library with the same code as the `library` command.

Inside the delegates study the folders do not yet run in one direction. A solid arrow is the intended direction of use; a dotted arrow goes against it.

```mermaid
flowchart LR
    tables["tables.py"]
    prepare["prepare/"]
    rules["rules/"]
    lookups["lookups/"]
    report["report/"]
    validation["validation/"]
    proposal["proposal/"]

    prepare --> tables
    rules --> prepare
    lookups --> rules
    lookups --> prepare
    report --> lookups
    report --> rules
    report --> prepare
    validation --> report
    validation --> prepare
    validation --> rules
    proposal --> validation
    proposal --> prepare

    prepare -.-> rules
    prepare -.-> lookups
    rules -.-> lookups
    rules -.-> validation
    lookups -.-> report
```

The dotted arrows have two causes. `prepare/` holds both the first cleaning (`clean`, `orgs`) and the last assembly of the delegate table (`final_list`, `final_enrich`, `delegates_share`), which needs the rules and the look-up results. `rules/` holds both rules that read only a name and rules that read stored look-up records (`gap_fill`, `outside_kinds`). Splitting each in two would remove three of the five. The other two are the EU look-up queues in `lookups/`, which are built from `report/` tables, and one rule (`role_widened`) that is counted from a `validation/` review sheet which itself applies the rule. See "What is not here yet".

## Shared and study-specific

The line between the two is the most important thing in the layout.

| Shared: one copy, used by every study | Study-specific |
|---|---|
| `src/ti/tools/` (`library/`, `web/`, `libmap/`), `src/ti/server/` and their tests | `docs/<study>-<part>/`: brief, plan, technical requirements, codebook, proposal, report, decision log |
| `.claude/skills/`, `.claude/agents/`, `.claude/skills/run-evals/` | `data/raw/`, `data/processed/`, `data/tables/`, `data/output/` |
| `.claude/templates/` | `src/ti/studies/<study>_<part>/` (`unfccc_delegates/`, `unfccc_proceedings/`): code for one study's data |
| `.claude/docs/` and `CLAUDE.md` | `data/literature/<study>-literature/`: ledger, raw files, text, index, reading records |

A change on the left affects every study: it needs tests and a logged reason (`CLAUDE.md` rule 14). Definitions, thresholds, classifications and conclusions live only on the right, and do not move between studies without review and approval (rule 13).

## Looking organisations up

One route: one web look-up per case, with the quote checked in code. The general part is `src/ti/tools/web/one_pass.py` (the API call, the quote check, one record per case, held keys, the run log). A study supplies only what is its own, in a small module beside its other code: the prompt (an agent file in `.claude/agents/`), how a case is put to the model, and the fields and values a reply may hold. The unfccc delegates study's is `src/ti/studies/unfccc_delegates/lookups/one_pass.py`. A new study copies that shape; it does not copy the unfccc fields (rule 13).

## A study's documents

One file per document, overwritten at each revision. `docs/<study>-<part>/decisions.md` is the record of what is approved, and of each version; everything else may be a draft. Every reported number comes from `data/tables/` or `data/output/`, which code writes.

## The literature library

Each study has its own library in `data/literature/<study>-literature/`, for example `data/literature/unfccc-literature/`; the tools that build it are shared, in `src/ti/tools/library/` (checks in `tests/tools/library/`). A library is that study's knowledge base: its screening decisions and topics are not inherited by another study (rule 13). Each library holds a ledger of every source considered (`ledger.jsonl`), the record of every download (`fetch-log.jsonl`), downloaded files in `raw/pdfs/<topic>/` and `raw/pages/<topic>/` (read-only; one folder per topic of the study), and everything made from them in `processed/`: `text/`, then `chunks/` (the text cut into passages), then `index/` (one vector per passage), plus a reading record per source that was read (`records/`). Every source screened in is cut into passages and indexed, so all of it can be searched by keyword and by meaning; a reading record, with checked quotes and pages, is made only for a source that is cited. `processed/catalogue.md` lists every source screened in by topic and by read, to read or no file yet; `ti.tools.library export` rebuilds it and moves each new download into its topic folder. Every path is defined once, in `src/ti/tools/library/paths.py`. Chunks and index are kept per study, not in one shared database, so a study's search never returns another study's sources and a study can be removed whole. The tools are run as `uv run python -I -m ti.tools.library <command>`. Sources found in references become candidates; they are ranked and screened before anything is downloaded.

## The source map

`src/ti/tools/libmap/` draws one picture of every study's library, published as a claude.ai artifact (the "TI Knowledge Base") for the lead researchers. Each dot is an indexed source with a reading record (`--all-indexed` also draws sources not yet read); lines are citation links (from the ledger's `found_via`) and each source's 3 closest texts, always within one study. The page can show all studies or one, grouped by study, research question, source type or library topic. Clicking a source opens its reading record (what it asks, method, findings with pages, data, limitations, terms) and a link to read it: a free PDF when OpenAlex lists a legal open-access copy (the ledger's `open_access`), otherwise its DOI or web page; a repository copy comes before the publisher's PDF, and a DOI or address recorded with notes is cleaned into a working link. The page is public, so it never links the library's own PDF copies. A study adds its name, question labels and named library topics in `data/literature/<study>-literature/map.json`; library topics are the assistant's provisional groupings by text similarity, not research decisions, and a source indexed after they were named is placed in the nearest topic and marked. `uv run python -I -m ti.tools.libmap build --out <folder>` writes `graph.json` and `index.html`, which are published together to the same artifact link; `libmap topics <study>` drafts clusters to name a new study's topics.

## The assistant's own parts

- **Skills** (`.claude/skills/`): the written steps for each stage, run as `/commands` in Claude Code.
- **Agents** (`.claude/agents/`): narrow workers with a fixed model: reading one source, researching one organisation, checking citations, recomputing numbers, reviewing methods.
- **Safeguard** (`.claude/hooks/protect_raw.py`): blocks any edit to an existing raw file or downloaded source.
- **Safeguard on the tests** (`.claude/hooks/protect_evals.py`): blocks an agent from editing the eval cases, the planted answers, the scorer or their fingerprints. It covers the editing tools, not shell commands, and does not stop reading.
- **Evals** (`.claude/skills/run-evals/`): cases with planted errors for each agent, a scorer, and checks that `CLAUDE.md`, the skills and the agents agree with each other.

These work in Claude Code only.

## The MCP server

`src/ti/server/` has two files that matter:

- `workspace.py`: plain functions that read the workspace. The limits are here: only text documents in a study's own folders under `docs/`, and search of a study's library; never the rest of `data/`; nothing that writes.
- `server.py`: the nine tools a client sees, each marked read-only, and the short instructions sent to a client when it connects.

`.claude/docs/client-setup.md` says how to connect a client and what is deliberately left out.

## What is not here yet

- **Most of the data, in git.** The workspace is a public git repository; what is published is Ramsey's decision. In git: the code, the documents, the UNFCCC participant lists as published (`data/raw/cop-delegates/`) and the list of where each proceedings document came from. Not in git: everything else in `data/` (working tables, the literature libraries, and the tables and charts, which wait for approval) and the notebooks. `.gitignore` gives the reason for each, and `data/README.md` says what a fresh copy lacks.
- **Tools that write through MCP.** Proposed, not built.
- **One direction of use inside the delegates study.** Five pairs of folders use each other (the dotted arrows above). Nothing is wrong in the results: the modules load and the tests pass. The cost is that a change in one folder can break another that looks earlier in the order. The fix is to split `prepare/` and `rules/` in two and move the EU look-up queues and the `role_widened` count, which changes module names in the skills, tests and documents.
