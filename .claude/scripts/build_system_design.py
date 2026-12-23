"""Write docs/system-design.html (the galactus design-system form).

Run from the workspace root: uv run python -I .claude/scripts/build_system_design.py
The page is generated: change this file, not the HTML.
"""
import sys
from html import escape as E

# ---------------------------------------------------------------- drawing
STATE = {"partial": "var(--partial)", "planned": "var(--planned)", "absent": "var(--absent)", "gate": "var(--gate)"}
BG = {"partial": "var(--partial-bg)", "planned": "var(--planned-bg)", "absent": "var(--absent-bg)", "gate": "var(--gate-bg)"}


class Fig:
    n = 0

    def __init__(self, h, aria):
        Fig.n += 1
        self.m = f"ar{Fig.n}"
        self.h, self.aria, self.o = h, aria, []

    def band(self, x, y, t):
        self.o.append(f'<text class="svg-band" x="{x}" y="{y}">{E(t)}</text>')

    def box(self, x, y, w, h, title, lines=(), kind="proc", state=None):
        col = STATE.get(state, "var(--ink)")
        dash = ' stroke-dasharray="5 3"' if state in ("partial", "planned", "absent") else ""
        fill = BG.get(state) or {"proc": "var(--surface-alt)", "data": "var(--accent-soft)", "store": "var(--store)"}[kind]
        if kind == "data":
            s = 9
            shape = f'<polygon points="{x+s},{y} {x+w},{y} {x+w-s},{y+h} {x},{y+h}" fill="{fill}" stroke="currentColor" stroke-width="1.2"{dash}/>'
        else:
            rx = 14 if kind == "store" else 4
            shape = f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="currentColor" stroke-width="1.2"{dash}/>'
        n = 1 + len(lines)
        y0 = y + h / 2 - (n - 1) * 8 + 4
        t = [f'<text class="svg-title" x="{x+w/2}" y="{y0:.0f}" text-anchor="middle">{E(title)}</text>']
        for i, ln in enumerate(lines):
            t.append(f'<text class="svg-label" x="{x+w/2}" y="{y0+17+i*15:.0f}" text-anchor="middle" opacity=".75">{E(ln)}</text>')
        self.o.append(f'<g color="{col}">{shape}{"".join(t)}</g>')

    def dia(self, cx, cy, w, h, lines, state=None):
        col = STATE.get(state, "var(--accent)")
        fill = BG.get(state, "var(--surface)")
        pts = f"{cx},{cy-h/2} {cx+w/2},{cy} {cx},{cy+h/2} {cx-w/2},{cy}"
        y0 = cy - (len(lines) - 1) * 7 + 4
        t = "".join(f'<text class="svg-label" x="{cx}" y="{y0+i*14:.0f}" text-anchor="middle">{E(ln)}</text>' for i, ln in enumerate(lines))
        self.o.append(f'<g color="{col}"><polygon points="{pts}" fill="{fill}" stroke="currentColor" stroke-width="1.4"/></g><g color="var(--ink)">{t}</g>')

    def arrow(self, pts, label=None, at=None, anchor="start", dash=False, state=None):
        col = STATE.get(state, "var(--ink-soft)")
        d = "M " + " L ".join(f"{x} {y}" for x, y in pts)
        da = ' stroke-dasharray="5 3"' if dash else ""
        s = f'<path d="{d}" fill="none" stroke="currentColor" stroke-width="1.3"{da} marker-end="url(#{self.m})"/>'
        if label:
            lx, ly = at
            s += f'<text class="svg-edge" x="{lx}" y="{ly}" text-anchor="{anchor}">{E(label)}</text>'
        self.o.append(f'<g color="{col}">{s}</g>')

    def legend(self, y, gate=False):
        self.box(20, y, 86, 22, "", kind="proc"); self.txt(114, y + 15, "a step (code)")
        self.box(215, y, 86, 22, "", kind="data"); self.txt(309, y + 15, "a file or table")
        self.box(420, y, 86, 22, "", kind="store"); self.txt(514, y + 15, "a folder")
        self.dia(640, y + 11, 50, 24, []); self.txt(672, y + 15, "a decision")
        if gate:
            self.box(770, y, 60, 22, "", state="gate"); self.txt(838, y + 15, "a person")

    def txt(self, x, y, t):
        self.o.append(f'<text class="svg-edge" x="{x}" y="{y}">{E(t)}</text>')

    def html(self, caption):
        return (f'<figure><div class="fig-scroll"><svg viewBox="0 0 940 {self.h}" role="img" aria-label="{E(self.aria)}">'
                f'<defs><marker id="{self.m}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
                f'<path d="M 0 0 L 10 5 L 0 10 z" fill="currentColor"/></marker></defs>{"".join(self.o)}</svg></div>'
                f"<figcaption>{caption}</figcaption></figure>")


PILL = {"built": ("p-built", "BUILT"), "partial": ("p-partial", "BUILT, NOT WIRED"), "planned": ("p-planned", "SPECIFIED"), "gap": ("p-absent", "GAP"),
        "covered": ("p-built", "COVERED"), "part": ("p-partial", "PARTIAL")}


def pill(s, d=None):
    c, t = PILL[s]
    p = f'<span class="pill {c}">{t}</span>'
    return p + (f' <a class="dnum" href="#d{d}">D{d}</a>' if d else "")


def table(head, rows, cls=""):
    h = "".join(f"<th>{c}</th>" for c in head)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f'<div class="tbl"><table class="{cls}"><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table></div>'


def plate(pid, num, title, tag, sub, fig, facts):
    return (f'<section class="plate" id="{pid}"><div class="plate-head"><span class="plate-num">{num}</span>'
            f'<h2 class="plate-title">{title}</h2><span class="plate-tag">{tag}</span></div><p class="plate-sub">{sub}</p>{fig}{facts}</section>')


c = lambda s: f"<code>{s}</code>"

# ---------------------------------------------------------------- C1 context
f = Fig(440, "Three kinds of people use the workspace: researchers ask and read through a read-only server, the lead researcher approves milestones, and the technical owner runs stages and changes code. The workspace downloads from UNFCCC, the open web and OpenAlex, calls the Anthropic API for look-ups, publishes code to GitHub, and can optionally load claims to Weaviate Cloud.")
f.band(20, 26, "PEOPLE")
f.box(20, 40, 220, 62, "Researchers", ["Claude Desktop · claude.ai", "experts, not programmers"])
f.box(360, 40, 220, 62, "Lead researcher", ["approves plan, proposal,", "codebook, report"], state="gate")
f.box(700, 40, 220, 62, "Technical owner", ["Claude Code in this repository"])
f.box(200, 180, 540, 110, "The research workspace", ["src/ti: shared tools · two studies with code · a read-only server", "data/ · docs/ · .claude/ (rules, skills, helpers, hooks)"], kind="store")
f.arrow([(130, 102), (300, 180)], "ask and read: 9 read-only tools", (60, 150))
f.arrow([(470, 102), (470, 180)], "approval, logged in decisions.md", (478, 146))
f.arrow([(810, 102), (640, 180)], "runs stages · changes code", (738, 150))
f.band(20, 338, "OUTSIDE")
xs = [20, 172, 324, 476, 628, 780]
names = [("UNFCCC", ["participant lists", "session documents"], None), ("The open web", ["organisation pages", "publications"], None),
         ("OpenAlex", ["scholarly catalogue", "no key"], None), ("Anthropic API", ["model · web search", "paid"], None),
         ("GitHub", ["code · raw lists", "public"], None), ("Weaviate Cloud", ["claims only", "optional"], "partial")]
for x, (t, l, s) in zip(xs, names):
    f.box(x, 350, 140, 70, t, l, state=s)
f.arrow([(200, 235), (90, 235), (90, 350)], "downloads", (96, 322))
f.arrow([(242, 290), (242, 350)], "fetched by code", (248, 322))
f.arrow([(394, 290), (394, 350)], "search words, DOIs", (400, 322))
f.arrow([(546, 290), (546, 350)], "one case at a time", (552, 322))
f.arrow([(698, 290), (698, 350)], "pushed by a person", (704, 308))
f.arrow([(740, 235), (850, 235), (850, 350)], "claims.jsonl", (856, 322), dash=True, state="partial")
C1 = plate("c1", "C1", "System context", "zoom: the whole workspace as one box",
           "Who uses the workspace, and what it reaches outside itself. Every outside arrow starts inside: nothing outside can write into the workspace.",
           f.html("<b>Researchers can read everything they need and change nothing.</b> Their only way in is the read-only server; every change to code, data or a document is made in this repository by the technical owner's session, and every milestone waits for a person. What leaves is narrow: a search sends only what is needed to find an organisation, OpenAlex gets search words or DOIs, and the optional Weaviate load carries published claims and quotes, never delegate data or full texts."),
           table(["Outside party", "What crosses", "Code", "State"], [
               ["UNFCCC", "On-site participant lists (xlsx, COP28 to COP31); the session-document index and its files", c("studies/unfccc_proceedings/collect.py") + "; lists are placed by hand in " + c("data/raw/cop-delegates/"), pill("built")],
               ["The open web", "Pages opened by code and saved with the date; a quote counts only if it is on the saved page", c("tools/web/pages.py") + ", " + c("tools/library/collect/"), pill("built")],
               ["OpenAlex", "Search words and DOIs under a generic client name; no key", c("tools/library/collect/openalex.py"), pill("built")],
               ["Anthropic API", "One organisation per call, with server web search and fetch (at most three of each)", c("tools/web/llm.py") + ", " + c("tools/web/one_pass.py"), pill("built")],
               ["GitHub", "Code, tests, documents, the raw participant lists; the checks ran for the first time on PR 2 and failed on one test that differs on Linux, fixed in this change", c(".github/workflows/ci.yml"), pill("partial", 5)],
               ["Weaviate Cloud", "Rows of " + c("processed/claims.jsonl") + " only; nothing is sent without " + c("send=True"), c("tools/library/search/weaviate_load.py"), pill("partial", 6)],
           ]))

# ---------------------------------------------------------------- C2 containers
f = Fig(540, "Three entry points sit on top: the ti command line, the Claude Code assistant and the read-only server. The command line and the assistant run the two studies; the studies use the shared tools and never the reverse; the tools read and write the data folders through one list of folder names; the server searches a library with the library tool and reads documents directly.")
f.band(20, 26, "ENTRY POINTS")
f.box(20, 38, 260, 58, "ti  (cli.py)", ["list · run <stage> · 12 stages"])
f.box(340, 38, 260, 58, "Claude Code assistant", ["15 skills · 9 helpers · 3 hooks"])
f.box(660, 38, 260, 58, "server/  (MCP)", ["9 tools, all read-only"])
f.band(20, 150, "STUDIES  (src/ti/studies/)")
f.box(20, 162, 330, 70, "unfccc_delegates", ["prepare · rules · lookups · assemble", "report · validation · proposal"])
f.box(380, 162, 250, 70, "unfccc_proceedings", ["collect · extract · segment · diff"])
f.box(660, 162, 140, 70, "eia", ["documents and", "library; no code"], state="absent")
f.band(20, 286, "SHARED TOOLS  (src/ti/)")
f.box(20, 298, 110, 70, "layout.py", ["folder names,", "held once"])
f.box(150, 298, 110, 70, "tools/charts.py", ["one look for", "every chart"])
f.box(280, 298, 130, 70, "tools/libmap", ["the source map", "of every library"])
f.box(430, 298, 210, 70, "tools/web", ["pages · page cache · llm", "one-pass look-up · codebook"])
f.box(660, 298, 200, 70, "tools/library", ["collect · catalogue · search"])
f.band(20, 422, "FILES")
for x, w, t, l, k in [(20, 130, "data/raw", ["never edited"], "store"), (162, 140, "data/processed", ["working tables"], "store"),
                      (314, 150, "data/tables", ["+ numbers.md"], "store"), (476, 130, "data/output", ["charts · groups"], "store"),
                      (618, 160, "data/literature", ["<study>-literature"], "store"), (790, 130, "docs/<study>", ["plan … report"], "store")]:
    f.box(x, 434, w, 66, t, l, kind=k)
f.arrow([(150, 96), (150, 162)], "runs a stage", (156, 132))
f.arrow([(470, 96), (470, 162)], "follows a skill, runs the code", (476, 132))
f.arrow([(200, 232), (200, 298)], "studies use tools; never the reverse", (206, 268))
f.arrow([(75, 368), (75, 434)], "every path named once", (81, 404))
f.arrow([(735, 368), (735, 434)], "builds and searches", (615, 404))
f.arrow([(820, 96), (820, 298)], "searches with", (814, 268), anchor="end")
f.arrow([(900, 96), (900, 434)], "reads text", (894, 404), anchor="end")
C2 = plate("c2", "C2", "Containers", "zoom: the parts inside the box",
           "Four layers. A layer uses only the layers below it. Two of those rules are checked by a test.",
           f.html("<b>Shared code never knows about a study, and no study knows about another.</b> " + c("tests/test_imports.py") + " fails if anything in " + c("tools/") + " or " + c("server/") + " imports a study, or one study imports another, so a study can be removed or added whole and its conclusions cannot leak into the next one (rule 13). What is <em>not</em> an arrow: the server has no line to " + c("data/raw") + ", " + c("data/processed") + " or to any study's code."),
           table(["Part", "What it is", "Checks", "State"], [
               [c("src/ti/cli.py"), "The " + c("ti") + " command: lists what can be run, in order, and whether its input is here; runs one stage", c("tests/test_cli.py"), pill("built")],
               [c("src/ti/layout.py"), "Every folder name, held once", c("tests/test_layout.py"), pill("built")],
               [c("src/ti/tools/library/"), "Build and search a study's source library (plates C3·1, C3·2)", c("tests/tools/library/"), pill("built")],
               [c("src/ti/tools/web/"), "Open pages, keep snapshots, look one case up, check its quote (plate P1)", c("tests/tools/web/"), pill("built")],
               [c("src/ti/tools/libmap/"), "One picture of every library: sources as dots, citation and similarity links", c("tests/tools/libmap/"), pill("built")],
               [c("src/ti/tools/charts.py"), "One palette and one style for every chart; no second axis by design", c("tests/tools/test_charts.py"), pill("built")],
               [c("src/ti/server/"), "Read-only MCP server for researchers' own clients (plate P2)", c("tests/server/"), pill("built")],
               [c("studies/unfccc_delegates/"), "Who attends: clean, classify, report, validate (plate C3·3). Five pairs of its folders import each other", c("tests/studies/unfccc_delegates/"), pill("built") + " " + '<a class="dnum" href="#d1">D1</a>'],
               [c("studies/unfccc_proceedings/"), "What the texts say: collect, extract, segment, compare versions (plate C3·4)", c("tests/studies/unfccc_proceedings/"), pill("built")],
               ["eia", "Brief, literature review, proposal and a library; no study code yet", "none", pill("gap", 9)],
           ]))

# ---------------------------------------------------------------- C2.1 lifecycle
f = Fig(400, "A study moves through twelve stages in order: brief, plan, sources, literature review, proposal, codebook, cleaning, classification, validation, draft report, independent check, approved report. Five gates, each opened only by a person, sit after the plan, the proposal, the codebook, the naming of fossil-linked organisations, and the report.")
X = [20, 176, 332, 488, 644, 800]
r1 = [("Brief", ["a question arrives"]), ("/plan-study", ["plan · requirements"]), ("/find-sources", ["the library"]),
      ("/literature-review", ["definitions compared"]), ("/research-proposal", ["for the lead"]), ("/codebook", ["rules · evidence"])]
r2 = [("/clean-data", ["profile · org table"]), ("/classify", ["rules, then look-up"]), ("/validate", ["expert sample"]),
      ("/draft-report", ["numbers from tables"]), ("/check-work", ["independent review"]), ("Approved report", ["version logged"])]
for x, (t, l) in zip(X, r1):
    f.box(x, 50, 130, 64, t, l)
for x, (t, l) in zip(X, r2):
    f.box(x, 206, 130, 64, t, l, state="gate" if t.startswith("Approved") else None)
for i in range(5):
    f.arrow([(X[i] + 130, 82), (X[i + 1], 82)])
    f.arrow([(X[i] + 130, 238), (X[i + 1], 238)])
f.arrow([(865, 114), (865, 160), (85, 160), (85, 206)])
for cx, cy, t in [(319, 82, "G1 plan"), (787, 82, "G2 proposal"), (475, 160, "G3 codebook"), (319, 238, "G4 fossil-linked names"), (787, 238, "G5 report")]:
    f.dia(cx, cy, 22, 22, [], state="gate")
    f.o.append(f'<g color="var(--gate)"><text class="svg-edge" x="{cx}" y="{cy-16 if cy==160 else cy-40}" text-anchor="middle">{t}</text></g>')
f.arrow([(709, 270), (709, 296), (553, 296), (553, 270)], "/revise-report", (592, 310))
f.box(20, 330, 900, 50, "What a gate writes: one row in the study's decisions.md with version, who, date", ["approval covers only the version reviewed · silence is not approval"], state="gate")
C21 = plate("c21", "C2.1", "Lifecycle and gates", "zoom: one study, start to finish",
            "The order every study follows, and the five points where it stops for a person (rule 7). Each stage is a skill; each gate is a decision the researcher owns.",
            f.html("<b>Code never opens a gate.</b> All five are opened by a named person and recorded by hand, which is why a classification can be rerun freely but a result naming an organisation as fossil-linked cannot reach a report on its own. The one gate code helps to hold is G4: a look-up result held for review is kept in its record and left out of every table until a person releases it. The other four rest on the log, not on a check."),
            table(["Gate", "Blocks", "Opened by", "Evidence it was opened", "Held by"], [
                ["G1 plan", "Building anything", "Lead researcher", "Row in " + c("decisions.md"), pill("part", 4)],
                ["G2 proposal", "The codebook and any classification", "Lead researcher", "Row in " + c("decisions.md"), pill("part", 4)],
                ["G3 codebook", "Classification", "Lead researcher", "Row with the codebook version; each record carries the version it used", pill("part", 4)],
                ["G4 fossil-linked names", "Naming an organisation as fossil-linked", "The study team", "Row per confirmation; " + c("held_for_review.json") + " keeps unreleased results out", pill("covered")],
                ["G5 report", "Calling a report finished", "Lead researcher, after " + c("/check-work"), "Row with the report version", pill("part", 4)],
            ]))

# ---------------------------------------------------------------- D1 data
f = Fig(410, "Raw files are cleaned by code into working tables, the report code turns those into the tables behind every number and into charts, and documents quote numbers from the tables and passages from the library. Code, tests, documents and the raw participant lists are in git; working tables, report tables, charts and the libraries stay on the machine.")
f.band(20, 26, "STUDY DATA")
f.box(20, 40, 190, 70, "data/raw/", ["lists · proceedings", "written once"], kind="store")
f.box(260, 40, 190, 70, "data/processed/", ["delegates · organisations", "look-ups · page cache"], kind="store")
f.box(500, 40, 190, 70, "data/tables/ + numbers.md", ["behind every report number"], kind="store")
f.box(740, 40, 180, 70, "data/output/", ["charts · group reports"], kind="store")
f.arrow([(210, 75), (260, 75)], "clean", (218, 68))
f.arrow([(450, 75), (500, 75)], "report", (456, 68))
f.arrow([(690, 75), (740, 75)], "charts", (696, 68))
f.band(20, 176, "LIBRARY AND DOCUMENTS")
f.box(20, 190, 190, 70, "<study>-literature/raw/", ["pdfs/<topic> · pages/<topic>", "written once"], kind="store")
f.box(260, 190, 190, 70, "<study>-literature/processed/", ["text → chunks → index", "records · claims"], kind="store")
f.box(500, 190, 190, 70, "docs/<study>-<part>/", ["review · proposal", "codebook · report"], kind="store")
f.box(740, 190, 180, 70, "decisions.md", ["versions · approvals", "every change, with reason"], state="gate")
f.arrow([(210, 225), (260, 225)], "extract", (214, 218))
f.arrow([(450, 225), (500, 225)], "quotes", (456, 218))
f.arrow([(690, 225), (740, 225)], "logged", (696, 218))
f.arrow([(595, 110), (595, 190)], "numbers, quoted from tables", (601, 154))
f.band(20, 318, "WHERE IT IS KEPT")
f.box(20, 332, 440, 56, "In git, public", ["src · tests · docs · data/raw/cop-delegates · proceedings manifest"])
f.box(480, 332, 440, 56, "On the machine only", ["data/processed · data/tables · data/output · data/literature"], state="absent")
DM = plate("data", "D1", "Where things live", "zoom: folders, not code",
           "This workspace has no database. Its data model is a set of folders with one rule each, and one direction of flow.",
           f.html("<b>A number in a report can always be walked back to a raw file.</b> Raw files are written once; everything to their right is made by code and can be made again. Rerunning the report stage on 2026-12-23 gave all 41 files in " + c("data/tables/") + " and " + c("data/numbers.md") + " byte for byte the same. The cost of the present split: the tables behind the report are not in git, so a reader of the public repository cannot yet check a number without the machine that holds them."),
           table(["Folder", "Rule", "Enforced by", "State"], [
               [c("data/raw/") + ", " + c("data/literature/*/raw/"), "Never edited (rule 1)", c(".claude/hooks/protect_raw.py") + ", before Edit and Write only", pill("part", 2)],
               [c("data/processed/"), "Made by code; originals sit beside inferred values (rule 5)", "the study's " + c("prepare/") + " code and its tests", pill("covered")],
               [c("data/tables/") + ", " + c("data/numbers.md"), "Every reported number comes from here (rule 6)", c("report/report_final.py") + "; rerun compared by checksum", pill("covered")],
               [c("data/literature/&lt;study&gt;-literature/"), "One library per study; nothing shared between studies (rule 13)", c("tools/library/paths.py"), pill("covered")],
               [c("docs/&lt;study&gt;-&lt;part&gt;/decisions.md"), "Every approval and every change to a definition, threshold or sample", "by hand", pill("part", 4)],
               ["git", "No file from " + c("data/processed") + ", " + c("data/literature") + ", " + c("notebooks") + " or " + c(".env") + " may be tracked", "a step in " + c("ci.yml"), pill("partial", 5)],
           ]))

# ---------------------------------------------------------------- C3.1 library collect
f = Fig(480, "Candidate sources come from three routes: the researcher's files and links, logged searches, and links found in sources already held. All enter one ledger, are ranked and screened; sources screened in are fetched once into read-only folders and extracted, and the links found in them return to the ledger as new candidates.")
f.box(20, 36, 170, 50, "Researcher's files, links", ["241"], kind="data")
f.box(20, 96, 170, 50, "Logged searches", ["OpenAlex · 359"], kind="data")
f.box(20, 156, 170, 50, "Links in held sources", ["21,130"], kind="data")
f.box(240, 86, 150, 70, "ledger.jsonl", ["every link ever seen", "23,500 identified"], kind="data")
for y in (61, 121, 181):
    f.arrow([(190, y), (240, 121)])
f.box(440, 86, 140, 70, "rank · screen", ["catalogue/rank.py", "screening.json"])
f.arrow([(390, 121), (440, 121)])
f.dia(680, 121, 130, 80, ["screened in?"])
f.arrow([(580, 121), (615, 121)])
f.box(600, 196, 160, 52, "Excluded, with a reason", ["20,288"], kind="data")
f.arrow([(680, 161), (680, 196)], "no", (686, 182))
f.box(790, 86, 130, 70, "fetch", ["collect/fetch.py", "polite · logged"])
f.arrow([(745, 121), (790, 121)], "yes · 988", (742, 110))
f.dia(855, 300, 130, 80, ["file retrieved?"])
f.arrow([(855, 156), (855, 260)])
f.box(780, 378, 140, 52, "Not retrieved", ["584 · listed"], kind="data")
f.arrow([(855, 340), (855, 378)], "no", (861, 364))
f.box(330, 270, 260, 60, "raw/pdfs/<topic>/ · raw/pages/<topic>/", ["written once · checksummed"], kind="store")
f.arrow([(790, 300), (590, 300)], "yes · 404 held", (640, 292))
f.box(110, 270, 170, 60, "extract", ["collect/extract.py"])
f.arrow([(330, 300), (280, 300)])
f.arrow([(195, 270), (195, 232), (315, 232), (315, 156)], "links found become candidates", (200, 248))
f.box(110, 378, 170, 50, "processed/text/<id>.json", ["continues on plate C3·2"], kind="data")
f.arrow([(195, 330), (195, 378)])
f.legend(446)
L1 = plate("lib1", "C3·1", "The library: from a link to a held source", "zoom: tools/library, collect and catalogue",
           "How a source gets into a study's library. The counts are the unfccc library's own flow table (" + c("processed/flow.md") + ", written by the " + c("flow") + " command), so the picture is also its PRISMA flow.",
           f.html("<b>The crawler does not wander: nothing is downloaded until it has been screened.</b> A link found in a source is only a candidate with the sentence it sat in. That is why 23,500 links were seen and 988 sought, and why every exclusion has a reason on file. The 584 sources screened in but not retrieved are a list for a person (paywalls, manual downloads), not a silent loss; the 2,132 candidates not yet screened are counted as such."),
           table(["Step", "Command", "Code", "Writes", "State"], [
               ["Find candidates", c("crawl") + ", " + c("add") + ", " + c("related") + ", " + c("citations") + ", " + c("links"), c("collect/crawl.py") + ", " + c("openalex.py") + ", " + c("codelinks.py"), c("ledger.jsonl"), pill("built")],
               ["Rank and screen", c("rank") + ", " + c("screen"), c("catalogue/rank.py") + ", " + c("screening.py"), c("processed/screening.json"), pill("built")],
               ["Download", c("fetch"), c("collect/fetch.py"), c("raw/pdfs/") + ", " + c("raw/pages/") + ", " + c("fetch-log.jsonl"), pill("built")],
               ["Extract", c("extract"), c("collect/extract.py") + " (PyMuPDF, BeautifulSoup)", c("processed/text/&lt;id&gt;.json") + ": text by page or paragraph, metadata, every outgoing link", pill("built")],
               ["Report the flow", c("flow") + ", " + c("export") + ", " + c("openaccess") + ", " + c("public"), c("catalogue/flow.py") + ", " + c("views.py") + ", " + c("openaccess_report.py") + ", " + c("public.py"), c("flow.md") + ", " + c("catalogue.md") + ", " + c("open-access.md"), pill("built")],
           ]))

# ---------------------------------------------------------------- C3.2 library RAG
f = Fig(640, "Build: raw PDFs and pages are extracted to text, the text is split into passages of 60 to 220 words, and each passage gets a vector from a small model that runs on this machine. Ask: a question is ranked twice, by keyword and by meaning, the two rankings are fused, and the hits carry source and page. Read: for a cited source, passages are picked for a reader model, its record's quotes are checked against the full text by code, and checked records become claim chunks.")
f.band(20, 24, "BUILD  (again whenever the library changes)")
f.box(20, 36, 130, 62, "raw/pdfs · pages", ["read-only"], kind="store")
f.box(180, 36, 150, 62, "extract", ["PyMuPDF · BeautifulSoup"])
f.box(360, 36, 150, 62, "processed/text/", ["by page or paragraph"], kind="data")
f.box(540, 36, 150, 62, "split into passages", ["60 to 220 words"])
f.box(720, 36, 200, 62, "chunks/passages.parquet", ["50,433 passages · 393 sources"], kind="data")
for a, b in [(150, 180), (330, 360), (510, 540), (690, 720)]:
    f.arrow([(a, 67), (b, 67)])
f.box(720, 136, 200, 62, "embed, on this machine", ["multilingual MiniLM-L12-v2"])
f.arrow([(820, 98), (820, 136)])
f.box(470, 136, 200, 62, "index/vectors.npy + meta.json", ["one vector per passage"], kind="data")
f.arrow([(720, 167), (670, 167)])
f.band(20, 240, "ASK")
f.box(20, 270, 130, 62, "A question", ["any language"], kind="data")
f.box(200, 250, 180, 50, "keyword rank", ["BM25"])
f.box(200, 312, 180, 50, "meaning rank", ["cosine on the vectors"])
f.arrow([(150, 290), (200, 275)])
f.arrow([(150, 312), (200, 337)])
f.arrow([(520, 198), (520, 224), (290, 224), (290, 250)], "passages and vectors", (300, 218))
f.box(430, 270, 170, 62, "fuse the two rankings", ["sum of 1 / (60 + rank)"])
f.arrow([(380, 275), (430, 290)])
f.arrow([(380, 337), (430, 312)])
f.box(650, 270, 270, 62, "passages with source id and page", ["each can be quoted and checked"], kind="data")
f.arrow([(600, 301), (650, 301)])
f.box(650, 372, 270, 56, "used by", ["library search · server search_literature", "multisearch (libraries interleaved by rank)"])
f.arrow([(785, 332), (785, 372)])
f.band(20, 458, "READ AND CHECK  (only for a source that is cited)")
f.box(20, 490, 170, 62, "pick passages per field", ["chunks.py · BM25, no model"])
f.arrow([(105, 464), (105, 490)], "from processed/text/", (112, 480))
f.box(215, 490, 150, 62, "source-reader", ["a helper · sonnet"])
f.box(390, 490, 150, 62, "records/<id>.json", ["quotes with pages · 370"], kind="data")
f.arrow([(190, 521), (215, 521)])
f.arrow([(365, 521), (390, 521)])
f.dia(630, 521, 130, 84, ["every quote", "in the text?"])
f.arrow([(540, 521), (565, 521)])
f.box(540, 584, 180, 40, "fix or remove the quote", [], kind="proc")
f.arrow([(630, 563), (630, 584)], "no", (636, 578))
f.box(730, 490, 190, 62, "claims.jsonl", ["one cited claim per chunk"], kind="data")
f.arrow([(695, 521), (730, 521)], "yes", (700, 512))
f.box(740, 584, 180, 40, "Weaviate Cloud", [], state="partial")
f.arrow([(830, 552), (830, 584)], "optional", (836, 572), dash=True, state="partial")
L2 = plate("lib2", "C3·2", "The library: from a PDF to an answer", "zoom: tools/library, search",
           "The retrieval part. Three loops over the same extracted text: build the index, answer a question, and read a source into a record whose quotes are checked.",
           f.html("<b>No model writes an answer here, and nothing is sent anywhere to search.</b> Search returns passages, not prose: the embedding model runs on this machine, and the only language model in the picture is the reader that fills a reading record, whose every quote is then looked up in the source text by code with no model. A quote that is not found is a misquote or an invention and is fixed or removed. So what reaches a report from the library is always a passage with a page, never a paraphrase from memory (rule 2)."),
           table(["Step", "Command", "Code", "Setting or measure", "State"], [
               ["Split and index", c("index"), c("search/index.py"), "Passages of 60 to 220 words; model " + c("paraphrase-multilingual-MiniLM-L12-v2"), pill("built")],
               ["Search", c("search"), c("search/index.py") + ", " + c("search/multisearch.py"), "BM25 and cosine, fused by reciprocal rank (k = 60)", pill("built")],
               ["Search check", "none (a test)", c("tests/tools/library/search/test_search_quality.py"), "Benchmark v1: 23 questions, frozen by checksum; 16 ranked first, 20 in the first five. Fails below 14 and 18. A second set of 60 questions written before scoring is reported by slice with intervals, not gated: on its 47 unfccc questions the answer is in the first five for 15 (32%, interval 20 to 46%), against 87% on v1. Does not run on GitHub: the library is not in git; a small invented library (" + c("test_fixture_library.py") + ") checks the ranking code there", pill("part", 3)],
               ["Pick passages for a reader", c("chunks"), c("search/chunks.py"), "Same passages as the index, scored per field by keyword, up to a word budget; the record says which pages were read", pill("built")],
               ["Check quotes", c("check-quotes"), c("catalogue/quotes.py"), "ok, wrong page, or not found; no model", pill("built")],
               ["Claim chunks", c("claims"), c("search/claims.py"), "One chunk per definition, indicator, finding or limitation, each with its citation", pill("built")],
               ["Load to a hosted search", c("weaviate"), c("search/weaviate_load.py"), "Claims only; reports what it would send unless told to send", pill("partial", 6)],
               ["eia library", "same commands", "same code", "128 reading records. 3 frozen questions, too few to gate; 13 more in the ungated set, 6 answered in the first five", pill("part", 7)],
           ]))

# ---------------------------------------------------------------- C3.3 delegates
f = Fig(680, "The on-site participant lists are cleaned into a delegate table and an organisation table. Rules label what a name or role settles. A business with two or more delegates and no fossil result is looked up on the web once, unless its key is held; a result is used only if its quote is on the cited page, and a fossil-linked result only after a person confirms it. Labels are carried to the final list by match, the report code writes every table and number, and a stratified sample goes to an expert.")
f.band(20, 24, "PREPARE")
f.box(20, 36, 150, 60, "On-site lists", ["COP28 to COP31 · xlsx"], kind="data")
f.box(200, 36, 160, 60, "prepare.clean", ["stable row ids"])
f.box(390, 36, 170, 60, "delegates · organisations", ["originals kept"], kind="data")
f.box(590, 36, 150, 60, "prepare.orgs", ["spellings → one entity"])
f.box(770, 36, 150, 60, "proposed merges", ["a person reviews"], kind="data")
for a, b in [(170, 200), (360, 390), (560, 590), (740, 770)]:
    f.arrow([(a, 66), (b, 66)])
f.band(20, 138, "CLASSIFY")
f.box(20, 150, 190, 66, "rules/", ["name · role · sector", "not a body · not declared"])
f.arrow([(475, 96), (475, 122), (115, 122), (115, 150)], "organisation table", (300, 116))
f.dia(310, 183, 160, 96, ["business, no", "fossil result,", "≥ 2 delegates?"])
f.arrow([(210, 183), (230, 183)])
f.dia(480, 183, 120, 80, ["key held?"])
f.arrow([(390, 183), (420, 183)], "yes", (394, 175))
f.box(410, 262, 140, 44, "never sent", ["held_keys.json"], kind="data")
f.arrow([(480, 223), (480, 262)], "yes", (486, 248))
f.box(570, 150, 160, 66, "lookups.one_pass", ["one pass each", "tools/web · plate P1"])
f.arrow([(540, 183), (570, 183)], "no", (544, 175))
f.dia(830, 183, 150, 90, ["quote on the", "cited page?"])
f.arrow([(730, 183), (755, 183)])
f.box(760, 262, 140, 44, "kept in the record,", ["never used"], kind="data")
f.arrow([(830, 228), (830, 262)], "no", (836, 250))
f.band(20, 330, "CONFIRM AND CARRY")
f.dia(815, 372, 150, 84, ["fossil-linked?"])
f.arrow([(905, 183), (925, 183), (925, 372), (890, 372)], "yes", (908, 175))
f.box(560, 342, 160, 60, "A person confirms", ["rule 7 · decisions.md"], state="gate")
f.arrow([(740, 372), (720, 372)])
f.o.append('<g color="var(--ink-soft)"><text class="svg-edge" x="724" y="360">yes</text></g>')
f.box(330, 342, 190, 60, "prepare.final_list", ["labels carried by match,", "method and confidence beside"])
f.arrow([(560, 372), (520, 372)])
f.arrow([(815, 414), (815, 432), (480, 432), (480, 402)], "no", (821, 428))
f.arrow([(310, 231), (310, 372), (330, 372)], "no: the rule's label stands", (150, 300))
f.band(20, 458, "REPORT AND CHECK")
f.box(290, 470, 180, 60, "delegates.csv", ["one row per delegate"], kind="data")
f.arrow([(380, 402), (380, 470)])
f.box(500, 470, 160, 60, "report.report_final", ["every table and number"])
f.arrow([(470, 500), (500, 500)])
f.box(690, 470, 230, 60, "data/tables · numbers.md", ["same bytes on every rerun"], kind="data")
f.arrow([(660, 500), (690, 500)])
f.box(20, 470, 230, 60, "validation/", ["sample by stratum → expert", "→ accuracy with margins"])
f.arrow([(290, 500), (250, 500)])
f.box(500, 570, 420, 56, "report: group_report · over_time · eu_over_time · carry_forward", ["the same data and definitions, for one group or several years"])
f.arrow([(380, 530), (380, 598), (500, 598)])
f.box(20, 570, 230, 56, "proposal/", ["feasibility · numbers · charts"])
f.arrow([(135, 530), (135, 570)], "sample design", (141, 556))
f.legend(648, gate=True)
S1 = plate("st1", "C3·3", "Study: who attends (unfccc_delegates)", "zoom: one study's workflow",
           "The delegates study as a process flow, in the form of the extraction and classification flows (Fig. 5 and Fig. 8) of the UNFCCC attendance-data paper the study builds on (doi:10.1038/s41597-024-03978-7): inputs on the left, the tool at each step, a diamond wherever a case can leave the main line.",
           f.html("<b>A label reaches the report by one of two routes, and neither is a model's say-so.</b> Either a written rule settles it, or a web look-up does and code finds its quote on the page it cites. A result that fails the quote check stays in its record and is used nowhere; a fossil-linked result waits for a person even when the quote is there. What is deliberately <em>not</em> looked up: keys held by a person, and organisations with a single delegate, which are too small to move a number. The order shown is the order of dependence between folders, not one script; five pairs of folders still import each other in both directions."),
           table(["Folder", "Modules", "ti stage", "State"], [
               [c("prepare/"), "clean, orgs, org_merges, badges, admitted_ngos, bank_tables", c("clean"), pill("built")],
               [c("rules/"), "name_rules, role_rules, role_widened, sector, not_a_body, not_declared, outside_kinds, unknown_kinds, gap_fill", "none of its own", pill("built")],
               [c("lookups/"), "one_pass, open_lookups, open_call, search_lists, public_records, final_new_orgs and four more", c("lookup") + " (paid)", pill("built")],
               [c("assemble/"), "final_list, final_enrich, delegates_share: merge rule and look-up results into the delegate table", "none of its own", pill("built")],
               [c("report/"), "report_final, group_report, over_time, eu_over_time, earlier_years, carry_forward, evidence_levels, organisations_sheet, eu_cop30_lookup, eu_earlier_lookup", c("report") + ", " + c("group") + ", " + c("over-time") + ", " + c("eu-over-time") + ", " + c("carry-forward"), pill("built")],
               [c("validation/"), "sampling, stats, review_sheet, review_sheets, sample_references, role_widened_counts", "none of its own", pill("built")],
               [c("proposal/"), "feasibility, feasibility_results, proposal_numbers, proposal_charts, organisation_signals", "none of its own", pill("built")],
               ["Folder order", "prepare, rules, lookups, assemble, report, validation, proposal: each folder imports only from those before it. " + c("tests/test_imports.py") + " fails on any import the other way. The five two-way pairs were removed on 2026-12-23 with all 41 output files unchanged", "", pill("built")],
           ]))

# ---------------------------------------------------------------- C3.4 proceedings
f = Fig(440, "The UNFCCC session-document index is downloaded with the files it lists into a raw folder with a manifest. Each PDF becomes lines of text with their page; lines become paragraphs, options and bracketed passages; versions of the same text are lined up in order and each unit is marked unchanged, modified, added or removed.")
f.box(20, 40, 150, 62, "UNFCCC index", ["the document list"], kind="data")
f.box(200, 40, 130, 62, "collect", ["index and files"])
f.box(360, 40, 200, 62, "raw/proceedings/", ["index by date · files", "manifest.csv"], kind="store")
f.box(590, 40, 130, 62, "extract", ["PyMuPDF · font size"])
f.box(750, 40, 170, 62, "lines.parquet", ["92,857 lines · paged"], kind="data")
for a, b in [(170, 200), (330, 360), (560, 590), (720, 750)]:
    f.arrow([(a, 71), (b, 71)])
f.box(170, 150, 190, 56, "documents.parquet", ["377 · public fields"], kind="data")
f.arrow([(265, 102), (265, 150)])
f.box(570, 150, 170, 56, "extract-problems.csv", ["files that did not read"], kind="data")
f.arrow([(655, 102), (655, 150)])
f.box(750, 250, 170, 62, "segment", ["paragraphs · options", "brackets, with depth"])
f.arrow([(835, 102), (835, 250)], "footnotes left out", (828, 140), anchor="end")
f.box(530, 250, 190, 62, "segments.parquet", ["10,335 units"], kind="data")
f.arrow([(750, 281), (720, 281)])
f.box(370, 250, 130, 62, "diff", ["versions in order"])
f.arrow([(530, 281), (500, 281)])
f.dia(270, 281, 140, 88, ["two units", "≥ 0.5 alike?"])
f.arrow([(370, 281), (340, 281)])
f.box(20, 250, 150, 62, "changes.parquet", ["2,097 unit pairs"], kind="data")
f.arrow([(200, 281), (170, 281)], "yes: modified", (128, 240), anchor="start")
f.arrow([(270, 325), (270, 352), (95, 352), (95, 312)], "no: added or removed", (106, 366))
f.legend(404)
S2 = plate("st2", "C3·4", "Study: what the texts say (unfccc_proceedings)", "zoom: one study's workflow",
           "The proceedings study in the same process-flow form. Four commands, run in this order: " + c("collect") + ", " + c("extract") + ", " + c("segment") + ", " + c("diff") + ".",
           f.html("<b>Nothing is thrown away on the way from a PDF to a list of changes.</b> Every line keeps its raw text and its page, a footnote is flagged and not deleted, a file that would not read is listed, and a bracket that does not close is marked unbalanced, so any reported change can be traced to the page of the version it came from. There is no model anywhere in this flow: what counts as a paragraph, an option or a change is decided by written rules, and one threshold (two units at least 0.5 alike are the same unit, modified)."),
           table(["Step", "Code", "Writes", "Rows today", "State"], [
               [c("collect"), c("collect.py"), c("raw/proceedings/") + " (index, files, " + c("manifest.csv") + "), " + c("documents.parquet") + " with public fields only", "377 records", pill("built")],
               [c("extract"), c("extract.py"), c("lines.parquet") + ": page, line, text, raw text, font size, small", "92,857 lines", pill("built")],
               [c("segment"), c("segment.py"), c("segments.parquet") + ": kind, label, paragraph, parent, depth, balanced, page", "10,335 units", pill("built")],
               [c("diff"), c("diff.py"), c("changes.parquet") + ", " + c("version-chains.csv"), "2,097 unit pairs", pill("built")],
               ["The third study, eia", "none", "brief, literature review, proposal; a library with 128 reading records", "", pill("gap", 9)],
           ]))

# ---------------------------------------------------------------- P1 web
f = Fig(450, "One case is sent to the model only if its key is not held. The model searches and fetches at most three times each and must answer in JSON; a refusal or a reply without JSON saves nothing and the case runs again. A saved record is then checked by code, which re-opens the cited page through one page cache and tests that the quote is on it.")
f.box(20, 40, 140, 62, "One case", ["the least needed", "to find it"], kind="data")
f.dia(240, 71, 120, 80, ["key held?"])
f.arrow([(160, 71), (180, 71)])
f.box(175, 150, 130, 44, "not sent", ["until released"], kind="data")
f.arrow([(240, 111), (240, 150)], "yes", (246, 136))
f.box(330, 40, 170, 62, "ask: one API call", ["web search + fetch,", "at most 3 of each"])
f.arrow([(300, 71), (330, 71)], "no", (304, 63))
f.dia(590, 71, 140, 88, ["JSON reply,", "no refusal?"])
f.arrow([(500, 71), (520, 71)])
f.box(520, 150, 140, 44, "NoAnswer", ["nothing saved"], kind="data")
f.arrow([(590, 115), (590, 150)], "no", (596, 138))
f.box(690, 40, 230, 62, "clean · write", ["codebook fields and values only", "one JSON: model, date, version"])
f.arrow([(660, 71), (690, 71)], "yes", (662, 63))
f.box(690, 150, 190, 44, "run log: one line per run", ["commit · model · cost"], kind="data")
f.arrow([(760, 102), (760, 150)])
f.box(700, 250, 220, 62, "check: re-open the cited page", ["by code, not the model"])
f.arrow([(900, 102), (900, 250)])
f.box(450, 250, 210, 62, "data/processed/pages/", ["one cache · fetched date kept"], kind="store")
f.arrow([(700, 281), (660, 281)], "saved copy first", (664, 244), anchor="start")
f.dia(330, 281, 150, 90, ["quote on", "the page?"])
f.arrow([(450, 281), (405, 281)])
f.box(20, 250, 170, 62, "ON_PAGE", ["the result may be used"], kind="data")
f.arrow([(255, 281), (190, 281)], "yes", (232, 273))
f.box(220, 356, 220, 44, "NOT_ON_PAGE · NOT_OPENED", ["kept, never used"], kind="data")
f.arrow([(330, 326), (330, 356)], "no", (336, 346))
f.legend(416)
P1 = plate("p1", "P1", "Web look-up tools", "zoom: tools/web",
           "The shared tool behind every web look-up. A study supplies its prompt, its allowed fields and its folders; this supplies what is the same for every study.",
           f.html("<b>The model proposes a quote; code decides whether it exists.</b> The page is opened by code, saved with the date it was opened, and the quote is searched in that saved text, so the same page answers the same way on a rerun and the access date of a quote never moves. A page that cannot be opened is its own outcome (" + c("NOT_OPENED") + "), kept apart from a quote that is missing: absence of evidence is not recorded as evidence of absence (rule 4)."),
           table(["Module", "What it does", "Checks", "State"], [
               [c("pages.py"), "Opens a page, keeps its text as the snapshot, chooses the part a model reads (the opening and the paragraphs naming the organisation); the quote check uses the whole text", c("tests/tools/web/"), pill("built")],
               [c("page_cache.py"), "One page cache for a study, " + c("data/processed/pages/") + "; earlier waves keep their own copies so an old check reads what it read then", c("tests/tools/web/"), pill("built")],
               [c("lookup.py"), "ask (one call with web search and fetch) and check (the quote against the saved page)", c("tests/tools/web/"), pill("built")],
               [c("records.py"), "One record per case, written whole or not at all (temporary file, read back, moved in); load; held keys", c("tests/tools/web/"), pill("built")],
               [c("runs.py"), "run_all (an error saves nothing), the named outcome of each case, the run log with a count of each outcome", c("tests/tools/web/"), pill("built")],
               [c("one_pass.py"), "The old import path: re-exports the three above", c("tests/tools/web/"), pill("built")],
               [c("llm.py"), "Calls to the model, single or as a batch at half the price; records model, tokens and cost; uses the model the helper's file pins", c("tests/tools/web/"), pill("built")],
               [c("codebook.py"), "Reads the list of labels a result may hold from the codebook's own JSON block, so a reply is checked without reading the prose", c("tests/tools/web/"), pill("built")],
           ]))

# ---------------------------------------------------------------- P2 server
f = Fig(390, "A researcher's own client connects to the server, which offers nine read-only tools in three groups. The guide tools read the workspace rules and skills, the study tools read a study's text documents and decision log, and the library tools search a study's library and return a reading record. No tool reaches raw data, working tables or anything that writes.")
f.box(20, 130, 170, 70, "A researcher's client", ["Claude Desktop · claude.ai", "no code on their side"])
f.box(230, 36, 330, 262, "", [], kind="store")
f.o.append('<g color="var(--ink)"><text class="svg-title" x="395" y="58" text-anchor="middle">server.py · 9 tools, each marked read-only</text></g>')
f.box(245, 72, 300, 64, "Guide", ["get_operating_guide · list_skills", "get_skill"])
f.box(245, 146, 300, 64, "Studies", ["list_studies · get_study", "get_decisions · search_research"])
f.box(245, 220, 300, 64, "Library", ["search_literature · get_evidence"])
f.arrow([(190, 165), (230, 165)], "MCP", (198, 157))
f.box(650, 72, 270, 64, ".claude/", ["CLAUDE.md · docs · skills"], kind="store")
f.box(650, 146, 270, 64, "docs/<study>-<part>/", ["text documents · decisions.md"], kind="store")
f.box(650, 220, 270, 64, "a study's library", ["search index · reading records"], kind="store")
f.arrow([(545, 104), (650, 104)], "reads", (580, 96))
f.arrow([(545, 178), (650, 178)], "reads, searches", (556, 170))
f.arrow([(545, 252), (650, 252)], "tools/library", (562, 244))
f.box(650, 318, 270, 52, "data/raw · data/processed · any write", ["no tool reaches these"], state="absent")
P2 = plate("p2", "P2", "The read-only server", "zoom: src/ti/server",
           "How a researcher reaches the workspace from their own client, with nothing installed and nothing they can break.",
           f.html("<b>The missing arrow is the design.</b> No tool leads to the participant data, the working tables or the look-up records, and no tool writes, so a researcher's client can quote the plan, the codebook, the decision log and the library but cannot print a list of names or change a file. Search of a library goes through the same code as the " + c("library") + " command, loaded only when a search is asked for, so the server and the command line can never disagree about a result."),
           table(["Tool", "Returns", "Code", "State"], [
               [c("get_operating_guide") + ", " + c("list_skills") + ", " + c("get_skill"), "The rules of the workspace and the stage instructions", c("server.py") + ", " + c("workspace.py"), pill("built")],
               [c("list_studies") + ", " + c("get_study"), "The studies and their documents", c("workspace.py"), pill("built")],
               [c("get_decisions") + ", " + c("search_research"), "Rows of a decision log; text found in a study's documents", c("workspace.py"), pill("built")],
               [c("search_literature") + ", " + c("get_evidence"), "Passages with source and page; one source's reading record", c("workspace.py") + " → " + c("ti.tools.library"), pill("built")],
               ["The contract", "Nine tool names, their parameters, the fields of every answer and the wording of a refusal are pinned. 14 ways of asking for a file outside " + c("docs/") + ", " + c(".claude/") + " and the library are tried on every tool. Every literature hit carries its library, rank and both scores", c("tests/server/test_contract.py"), pill("built")],
               ["Study discovery", "Studies come from the written list (" + c("layout.STUDY_PARTS") + "); a folder not on it stands alone. The answer still differs in shape between one library and all", c("policy.py"), pill("built", 18)],
           ]))

# ---------------------------------------------------------------- P3 guardrails
f = Fig(350, "A tool call by the assistant passes three hooks before it runs: one blocks changes to existing raw files, one stops the 201st look-up helper in a session, one stops a helper editing the eval cases. A change then meets local lint and tests and, once pushed, the same checks on GitHub with a check for private data. A shell command that writes to a raw folder is refused by pattern; a checksum test notices afterwards what the pattern misses.")
f.box(20, 100, 120, 70, "A tool call", ["Edit · Write", "Agent"])
f.box(180, 80, 230, 110, "3 hooks, before the call", ["protect_raw: raw files", "cap_lookups: 201st helper", "protect_evals: eval cases"])
f.box(450, 100, 110, 70, "Working tree", ["the change"], kind="store")
f.box(600, 100, 140, 70, "Local checks", ["ruff F, I, E9", "pytest · pre-commit"])
f.box(780, 100, 140, 70, "CI on GitHub", ["lint · tests", "no private data"], state="partial")
f.arrow([(140, 135), (180, 135)])
f.arrow([(410, 135), (450, 135)])
f.arrow([(560, 135), (600, 135)])
f.arrow([(740, 135), (780, 135)], "push", (746, 127), dash=True, state="partial")
f.box(20, 250, 390, 56, "A shell command", ["protect_raw refuses a write to a raw folder"], state="partial")
f.arrow([(410, 278), (505, 278), (505, 170)], "a pattern; tests notice later", (416, 296), dash=True, state="partial")
f.box(600, 250, 320, 56, "evals/run.py · /run-evals", ["planted errors scored · evals/results.md"])
f.arrow([(670, 170), (670, 250)], "after changing a helper, a skill or CLAUDE.md", (676, 216))
P3 = plate("p3", "P3", "Guardrails around the assistant", "zoom: .claude, tests, CI",
           "What stands between an instruction and a changed file. Rules written in " + c("CLAUDE.md") + " are promises; this plate shows which of them something actually enforces.",
           f.html("<b>A rule in CLAUDE.md is policy; a hook prevents; a test detects.</b> The table says which of the three each guard is. Hooks stop an edit to a raw file, a runaway look-up session and a helper rewriting its own test before anything happens. A hook reads a command line and can be evaded, so it is not a security boundary: the checksum tests are what make a changed raw file or a changed benchmark visible, after the fact. The GitHub checks ran for the first time on PR 2 and were red when it was merged; the cause is fixed here, and nothing yet stops a merge while they are red."),
           table(["Guard", "Stops", "Does not cover", "State"], [
               [c(".claude/hooks/protect_raw.py") + " (prevents)", "Edit or Write to an existing file under a raw folder; a shell command that redirects into, removes, moves, copies over or edits in place a raw file", "A write hidden in a variable, a script or " + c("xargs") + "; new files", pill("part", 2)],
               [c("tests/test_raw_unchanged.py") + " (detects)", "Any of the 5 raw files in git that differs from its stored checksum; any library raw file that differs from its line in " + c("fetch-log.jsonl") + " (666 files checked)", "Raw files with no line in the log are compared with a baseline taken on 2026-12-23 (" + c("processed/raw-checksums.json") + "), so a change before that day is not seen; " + c("make lock-raw") + " makes all of them read-only on disk", pill("part", 2)],
               [c("ti run manifest") + ", " + c("ti run verify") + " (detects)", "A table, " + c("numbers.md") + " or a recorded input that no longer matches what the report stage wrote: commit, codebook version, 9 input and 41 output checksums. A declared input that is missing stops the manifest from being written. It is an integrity record of the report's tables, not a record of how each value was derived", "The manifest is in " + c("data/tables/") + ", which is not in git", pill("part", 11)],
               [c(".claude/hooks/cap_lookups.py"), "The 201st look-up helper in one session (larger runs go through code)", "Helpers started from a workflow script", pill("built")],
               [c(".claude/hooks/protect_evals.py"), "A helper changing the eval cases, the scorer or the planted answers", "Shell commands; reading", pill("built")],
               [c("tests/"), "1,175 pass on 2026-12-23, 13 skipped, 1 expected failure", "Checks that need the library are skipped where it is absent", pill("built")],
               [c("Makefile") + ", " + c(".pre-commit-config.yaml"), "Style (ruff E, W, F, I, B, UP, SIM; no findings on 2026-12-23) and formatting (ruff format), on GitHub too", "One-letter names (E741) are not checked, on purpose; types in 43 of 131 files", pill("part", 8)],
               [c(".github/workflows/ci.yml"), "The same lint and tests, and any tracked file from the private folders", "Red on PR 2 and on main (one test, Linux floating point); merging is not blocked by a red check", pill("partial", 5)],
               [c("evals/") + ", " + c("/run-evals"), "A helper that no longer catches planted errors; skills and rules that disagree", "Run by hand", pill("built")],
               ["15 skills, 9 helpers", "Stage instructions, and helpers each pinned to a model in its own file", "", pill("built")],
           ]))

# ---------------------------------------------------------------- E1 evidence chain
f = Fig(330, "Five kinds of record form a chain. A source is a saved page or PDF. Evidence is an exact quote with its place and date. An assessment is a proposed label with its method and confidence. A decision is a person's approval, logged. A finding is a number in a table that a report quotes. Two parallel chains are drawn: one for a web look-up, one for the literature library.")
f.band(20, 26, "THE CHAIN")
X5 = [20, 204, 388, 572, 756]
heads = [("Source", ["what was read"], None), ("Evidence", ["quote · place · date"], None), ("Assessment", ["label · confidence"], None),
         ("Decision", ["a person, a version"], "gate"), ("Finding", ["a number in a table"], None)]
for x, (t, l, s) in zip(X5, heads, strict=True):
    f.box(x, 40, 164, 54, t, l, state=s)
for i in range(4):
    f.arrow([(X5[i] + 164, 67), (X5[i + 1], 67)])
f.band(20, 132, "A WEB LOOK-UP")
row1 = [("data/processed/pages/", ["saved copy · first date"], "store"), ("one-pass/<key>.json", ["url · quote · ON_PAGE"], "data"),
        ("the same record", ["kind · sector · tier", "model · codebook"], "data"), ("decisions.md", ["held_for_review.json", "until confirmed"], "gate"),
        ("data/tables/", ["numbers.md · manifest"], "data")]
row2 = [("raw/pdfs · raw/pages", ["checksum in fetch-log"], "store"), ("records/<id>.json", ["quotes with pages"], "data"),
        ("claims.jsonl", ["a cited claim per chunk"], "data"), ("decisions.md", ["review · codebook", "versions approved"], "gate"),
        ("docs/<study>/", ["review, codebook, report"], "store")]
for y, row in ((146, row1), (246, row2)):
    for x, (t, l, k) in zip(X5, row, strict=True):
        f.box(x, y, 164, 60, t, l, kind=k if k != "gate" else "proc", state="gate" if k == "gate" else None)
    for i in range(4):
        f.arrow([(X5[i] + 164, y + 30), (X5[i + 1], y + 30)])
f.band(20, 232, "THE LIBRARY")
E1 = plate("ev", "D2", "The evidence chain", "zoom: records, not code",
           "The same five kinds of record sit behind every result, whichever study made it. This plate names the file that holds each, so a published number can be walked back to the page it rests on.",
           f.html("<b>Every link is a file, and each file names the one before it.</b> A table row comes from a record; the record carries its URL, its quote and the codebook version; the quote was found by code in a saved copy with a date. What the chain cannot yet do is run forwards: if a source is withdrawn or a quote is later found wrong, nothing lists the findings that rested on it."),
           table(["Question", "Answered by", "State"], [
               ["Which evidence supports this classification?", "The look-up record: URL, exact quote, and the check result " + c("ON_PAGE") + " / " + c("NOT_ON_PAGE") + " / " + c("NOT_OPENED"), pill("built")],
               ["Which method and codebook version produced it?", "Model, date and codebook version in each record; rule number and method column in the delegate table", pill("built")],
               ["Who approved it?", "A row in " + c("decisions.md") + "; for a fossil-linked result, the key leaves " + c("held_for_review.json") + " only then", pill("covered")],
               ["Which tables did a report version use?", c("data/tables/manifest.json") + ": commit, codebook version, input and output checksums, row counts. Written by the report stage, checked by " + c("ti run verify") + ". The report document does not yet cite a manifest", pill("partial", 11)],
               ["What changes if a piece of evidence is withdrawn?", "Not answerable by code. The record can be found by its key and the report rerun, but nothing walks from a source to the findings that used it", pill("gap", 12)],
           ]))

# ---------------------------------------------------------------- P5 threats
f = Fig(410, "What leaves this machine and where it goes. Participant rows, look-up records, working tables and held keys are never sent. A look-up sends one organisation name and its delegation to the model API. Page fetches send a URL. The literature search sends search words and DOIs to OpenAlex. The embedding model is downloaded once and run locally. The read-only server sends documents, decisions and library passages to a researcher's client. Git sends code, documents and the public raw lists to GitHub. Weaviate would receive cited claims and is not in use.")
f.band(20, 26, "THIS MACHINE")
f.band(560, 26, "OUTSIDE")
f.box(20, 36, 300, 350, "", kind="store")
f.box(40, 56, 260, 130, "Never sent", ["participant rows", "look-up records · working tables", "held keys · person-search results", "data/tables"])
f.box(40, 226, 260, 140, "Leaves, only as labelled", ["one organisation per call", "search words · URLs", "documents and library text", "code and the public raw lists"])
OUT = [("Anthropic API", "look-ups · 3 searches, 3 fetches at most", "organisation name + delegation", None),
       ("The open web", "organisation pages · publications", "a URL · a generic client name", None),
       ("OpenAlex", "scholarly catalogue · no key", "search words · DOIs", None),
       ("Hugging Face", "embedding model, then run locally", "nothing · model fetched once", None),
       ("A researcher's client", "Claude Desktop · claude.ai, via the server", "documents · decisions · passages", None),
       ("GitHub, public", "on a person's push", "code · documents · raw lists", None),
       ("Weaviate Cloud", "optional · not loaded", "cited claims", "partial")]
for i, (t, sub, lab, st) in enumerate(OUT):
    y = 36 + i * 50
    f.box(560, y, 360, 40, t, [sub], state=st)
    f.arrow([(320, y + 20), (560, y + 20)], lab, (332, y + 13), dash=bool(st), state=st)
P5 = plate("p5", "P5", "What can go wrong, and what leaves the machine", "zoom: the boundary",
           "The workspace reads pages and PDFs written by the organisations it studies, and sends questions to outside services. This plate is the threat model: what each service receives, and for each way the system could be misled, what stops it today and what does not.",
           f.html("<b>Read-only is not the same as harmless, and a quote on the page is not the same as a quote that supports the label.</b> The first is why the server's reach is drawn here: it writes nothing, but whatever it can read reaches the researcher's model provider. The second is the largest remaining risk: code proves the quoted words are on the saved page, not that they justify the label, so a self-describing or slanted page can still steer a result. Only the expert validation sample measures that."),
           table(["Threat", "How it would happen here", "What holds today", "What is left", "State"], [
               ["Instructions hidden in a page or PDF", "A fetched page or a library source tells the model to label, ignore or reveal something",
                "A look-up call has two tools, search and fetch, and no access to files or a shell. The reply is cut to the codebook's fields and values. The reading helper can only read. A quote not found by code is never used",
                "The label can still be pushed within the allowed values with a real quote; a reading record can be slanted", pill("part", 13)],
               ["Data sent where it should not go", "Participant data, held organisations or unpublished findings in a prompt, a search or a server reply",
                "The look-up prompt is the organisation and its delegation, nothing else. Held keys are filtered before any call. The server opens " + c(".claude/") + ", " + c("docs/") + " and the library only; contract tests try to walk out of them",
                "Documents under " + c("docs/") + " reach the researcher's provider by design, drafts included", pill("covered")],
               ["The assistant goes round a guard", "A shell command, a script or a helper does what Edit and Write are stopped from doing",
                "A hook before shell commands that write to a raw folder; raw files read-only on disk; a test compares every tracked raw file with its stored checksum; the frozen search questions are checksummed",
                "A pattern on a command line can be evaded; the tests are the backstop, and they notice afterwards", pill("part", 2)],
               ["Evidence that is real but wrong", "A stale, self-interested or altered page gives a quote that is truly on the page",
                "The page is saved with its first-opened date and the quote is checked against that copy. The codebook orders evidence by level. The validation sample scores labels against an expert",
                "Support is not checked per record, only measured on a sample", pill("part", 13)],
               ["Dependencies, secrets and history", "A changed package, a committed key, or private files in a public repository",
                c("uv.lock") + "; dependabot; gitleaks and an " + c(".env") + " block before commit; a check on GitHub that no file from the private folders is tracked",
                "Library files removed by PR 2 are still in earlier public commits", pill("part", 14)],
               ["A result used before a person approved it", "A fossil-linked label, or an unapproved codebook or report version, reaches a published number",
                c("held_for_review.json") + " keeps unconfirmed fossil-linked results out of the tables. The manifest records which codebook version the tables were made with",
                "Plan, proposal, codebook and report approvals are rows written by hand; no check compares a document's version with the log", pill("part", 4)],
           ]))

# ---------------------------------------------------------------- P4 semantics
f = Fig(330, "Two separate sets of states. A run has execution states: a case is held or queued, then asked; a refusal or error saves nothing and the case is simply asked again; an answer is saved once. A record has research states: unchecked, then quote on page, not on page or not opened; a fossil-linked result waits for a person and is confirmed or rejected; a confirmed or non-fossil result is used. A failed run never changes a record's research state.")
f.band(20, 26, "EXECUTION STATE · one attempt, can always be repeated")
f.box(20, 44, 120, 46, "held", ["held_keys.json"], kind="store")
f.box(200, 44, 120, 46, "queued", [], kind="store")
f.box(380, 44, 120, 46, "asked", [], kind="store")
f.box(560, 44, 140, 46, "failed", ["nothing saved"], kind="store")
f.box(780, 44, 140, 46, "saved", ["one JSON per key"], kind="store")
f.arrow([(140, 67), (200, 67)], "released", (146, 59), state="gate")
f.arrow([(320, 67), (380, 67)], "sent", (336, 59))
f.arrow([(500, 67), (560, 67)], "refusal", (506, 59))
f.arrow([(630, 90), (630, 112), (260, 112), (260, 90)], "asked again on the next run", (380, 126))
f.arrow([(440, 44), (440, 30), (850, 30), (850, 44)], "a JSON reply", (600, 24))
f.band(20, 148, "RESEARCH STATE · what is known about the organisation; only code or a person moves it")
f.box(20, 200, 120, 46, "unchecked", ["a saved record"], kind="store")
f.box(200, 180, 130, 40, "quote on page", [], kind="store")
f.box(200, 232, 130, 40, "not on page", ["never used"], kind="store")
f.box(200, 284, 130, 40, "not opened", ["never used"], kind="store")
f.arrow([(140, 215), (200, 200)], "code", (150, 198))
f.arrow([(140, 228), (200, 250)])
f.arrow([(110, 246), (110, 304), (200, 304)])
f.box(420, 180, 160, 40, "awaiting a person", ["held_for_review.json"], state="gate")
f.box(680, 180, 110, 40, "confirmed", [], state="gate")
f.box(680, 250, 110, 40, "rejected", ["kept, not used"], state="gate")
f.box(840, 215, 80, 40, "used", [], kind="store")
f.arrow([(330, 200), (420, 200)], "fossil-linked", (336, 192))
f.arrow([(580, 200), (680, 200)], "decisions.md", (590, 192), state="gate")
f.arrow([(540, 220), (540, 270), (680, 270)], "", None, state="gate")
f.arrow([(790, 200), (840, 225)])
f.arrow([(265, 180), (265, 166), (880, 166), (880, 215)], "not fossil-linked: used as it is", (640, 160))
P4 = plate("p4", "P4", "What holds between the parts", "zoom: rules no single part owns",
           "The questions a part-by-part picture leaves out: what happens on a rerun, on a failure, on two runs at once. Each is answered or said to be left open.",
           f.html("<b>A failed attempt says nothing about the organisation.</b> The two rows are kept apart on purpose: a refusal or an error saves nothing and the case is asked again, so the research state of an organisation changes only when code checks a quote or a person confirms a result. A rerun therefore cannot change what a person already saw: a raw download is written once, a record is one file per key, a saved page keeps its first date, and the report gives the same bytes from the same input."),
           table(["Concern", "How it is handled", "State"], [
               ["Lifecycle", "Stages and gates on plate <a href=\"#c21\">C2.1</a>; execution and research states above. Only a person moves a case out of held or into confirmed, and writes the row in " + c("decisions.md"), pill("covered")],
               ["Repeating a step", "Raw downloads are never overwritten (checksum in " + c("fetch-log.jsonl") + "); one record per key; the page cache returns the saved copy; a Weaviate load uses a fixed identifier per chunk; the report rerun is byte-identical, and " + c("ti run verify") + " checks it against the manifest", pill("covered")],
               ["Two runs at once", "Deliberately left open. One person works in the tree at a time; files are not locked; git is where two people's work meets. " + c("run_all") + " runs several cases at a time and saves nothing on an error", pill("part", 10)],
               ["Failures", "Refusal or no JSON: nothing saved, the case runs again. Quote not on the page, or page not opened: kept, never used, and kept apart from each other. A library that cannot be searched is named in the result. A source that would not read is listed. No index on the machine: the search check is skipped, not passed", pill("covered")],
               ["Waiting on something outside", "There is no live channel. The only deferred work is a batch of model calls, collected by the code that sent it; nothing depends on a window being open", pill("covered")],
               ["Tables versus loose files", "What is counted is a table (parquet, csv) written by code. What is evidence is one JSON file per case or per source. What is decided is prose in " + c("decisions.md") + ", found by search", pill("covered")],
           ]))

# ---------------------------------------------------------------- delta
DROWS = [
    (1, "Folders of the delegates study imported each other in five pairs", "built", "", '<a href="#st1">C3·3</a>', "Closed 2026-12-23. Order: prepare, rules, lookups, assemble, report, validation, proposal, held by tests/test_imports.py. Three modules moved to a new assemble/ folder, two queues to report/, one runner to validation/. 41 output files byte-identical"),
    (2, "Raw files: a shell command can still get past the hook", "partial", "", '<a href="#p3">P3</a>, <a href="#p5">P5</a>', "The hook now reads shell commands, a test compares checksums, and make lock-raw removes write permission. Left: the pattern can be evaded; raw files outside the fetch log have a checksum only since 2026-12-23"),
    (3, "Search does much worse on new questions than on its own check", "partial", "D", '<a href="#lib2">C3·2</a>', "Benchmark v1: 20 of 23 in the first five. 47 new paraphrased questions, not yet reviewed by a person: 15 (32%) in the first five. Either the new questions are too hard or ambiguous, or v1 flatters the search; a person should read the misses before step 6. The library is not in git, so that test is skipped on GitHub. Built 2026-12-23: a small library of 10 invented texts with 14 questions of its own (tests/fixtures/search-library/) runs everywhere, with the keyword ranking and with stand-in vectors, so a break in the ranking code is caught on GitHub; its floors guard against regression and say nothing about search quality. Compared on the frozen 23 on 2026-12-23 (library compare; search-compare-2026-12-23.csv in the library's tables; provisional, a small set, nothing tuned from it): answer ranked first, in the first five, mean reciprocal rank: keyword only 14, 19, 0.68; meaning only 10, 18, 0.57; fused as search does 16, 20, 0.76"),
    (4, "Approvals and logged changes are held by instruction, not by a check", "partial", "", '<a href="#c21">C2.1</a>', "Rules 7, 9 and 12. Built 2026-12-23: a test (tests/test_milestone_versions.py) requires that the version each plan, proposal and codebook states has a row in its study's status table; it found three documents with no row, now added as drafts, not approved. It checks that a row exists, not that anyone approved. Still open, and marked as such in the test: the codebook's heading says 0.26 and the log records 0.22 and 0.23. Rules 9 and 12 still rest on instruction"),
    (5, "GitHub checks are red, and a red check does not block a merge", "partial", "", '<a href="#p3">P3</a>, <a href="#c1">C1</a>', "First ran on PR 2: 1 failed, 994 passed. The failing test is fixed in this change. A branch rule requiring the check is a repository setting"),
    (6, "Hosted search of claims (Weaviate) is written, with no record here of a load", "partial", "", '<a href="#lib2">C3·2</a>', "Needs a cluster address and key in the environment, and a decision to send"),
    (7, "The eia library has 3 frozen check questions; the check needs 10 to gate", "partial", "", '<a href="#lib2">C3·2</a>', "13 eia questions are now in the ungated set. Freezing them as benchmark v2 is a decision, to be made before anyone tunes the search against them"),
    (8, "Types are checked in part of the code only", "partial", "", '<a href="#p3">P3</a>', "Built 2026-12-23: one formatting pass (ruff format, about 180 files; the guards and the eval harness left as written); the style findings under the full rule set brought from 175 to none, with one rule (E741, one-letter names, 49 places, none a defect) switched off for a stated reason; both run on GitHub, in the Makefile and before a commit. mypy checks all of src/ti except 43 modules listed in pyproject.toml (88 of 131 files; 11 before). Left: the 169 type errors in those 43 modules"),
    (9, "The eia study has no code", "gap", "", '<a href="#c2">C2</a>, <a href="#st2">C3·4</a>', "Not a fault: nothing is asked of it yet. When it starts, it starts from the template in .claude/templates/ as studies/eia_&lt;part&gt;/"),
    (10, "Two runs at once are not guarded", "gap", "", '<a href="#p4">P4</a>', "Left open on purpose while one person runs the code. Revisit if a second person runs look-ups. The run log assumes one writer"),
    (11, "A report does not cite the manifest it was made from", "partial", "", '<a href="#ev">D2</a>', "The manifest exists and ti run verify checks it. Left: print its commit and codebook version in the report, and decide whether data/tables/ is published"),
    (12, "Nothing walks from a source to the findings that used it", "partial", "", '<a href="#ev">D2</a>', "A look-up record reads as five parts (what ran, the check, what was proposed, what a person decided, what may be published). one_pass source &lt;url&gt; lists the records in use that rest on a page, and, built 2026-12-23, one_pass finding &lt;column&gt; &lt;value&gt; lists the records in use behind one label of the final list (counts and keys, no names). Left: the report's tables do not carry the keys themselves, and a label that rests on a rule or a published list has no record to list"),
    (13, "A quote on the page is not proof that it supports the label", "partial", "", '<a href="#p5">P5</a>', "Measured only by the expert validation sample. A planted-instruction test page for the look-up and the reading helper would test the rest"),
    (14, "Files removed from the repository are still in its public history", "gap", "D", '<a href="#p5">P5</a>', "About 540 saved web pages, source PDFs and ledgers under old library paths, in commits before PR 2. No such file is tracked now. Removing them means rewriting history and a forced push: the owner's decision"),
    (15, "The look-up queue has no input table", "partial", "D", '<a href="#st1">C3·3</a>', "Fixed on 2026-12-23: one_pass run and save read each delegation and organisation from the working table, so the command-line look-up starts again (dry run: 1 to look up, nothing sent). Still open: one_pass queue and never-searched stop with a message, because the table they ranked from (outputs/final/organisations_PROVISIONAL.csv) is no longer written and the rule that replaces it is a sample definition; search_lists.py and validation/review_sheets.py stop the same way. Step 1; the rest waits for the decision below"),
    (16, "A look-up record was written straight to its final file, and every error looked alike", "built", "", '<a href="#p1">P1</a>, <a href="#p4">P4</a>', "Closed 2026-12-23. A record is written to a temporary file beside its place, read back, then moved in; a failed write leaves no file and is its own outcome. Each case ends in one named outcome: completed, quote not on page, page not opened, nothing to check, no answer, could not save, provider error, held, already saved, not in table; the run log counts each. Stored records are unchanged"),
    (17, "The page fetcher checked the address as written, not what it resolves to", "built", "", '<a href="#p1">P1</a>, <a href="#p5">P5</a>', "Closed 2026-12-23. Private addresses written as numbers, local names and the final redirect are refused, size is capped at 5 MB, and a public name that resolves to a private address is refused before and after the fetch"),
    (18, "The server finds studies by splitting folder names", "built", "", '<a href="#p2">P2</a>', "The server is split by job (policy, status, decisions, reader, search; workspace.py re-exports the old names) with tool names and answers unchanged. The list of studies and their parts is written once, in layout.STUDY_PARTS. Since 2026-12-23 a folder not on the list is a study of its own under its whole name and is never joined to another by the name before its first hyphen"),
]
drows = "".join(f'<tr id="d{n}"><td class="dnum">D{n}</td><td>{t}</td><td>{pill(s)}</td><td>{need}</td><td>{where}</td><td>{note}</td></tr>' for n, t, s, need, where, note in DROWS)
DELTA_Q = ('<div class="tbl"><table><thead><tr><th>No.</th><th>What is open</th><th>State</th><th>Needs first</th><th>Plate</th><th>Note</th></tr></thead>'
           f"<tbody>{drows}</tbody></table></div>")
DECISIONS = table(["Decision", "Blocks", "Who decides"], [
    ["Whether to rewrite the public repository's history. Files removed by PR 2 (about 540 saved web pages, source PDFs, ledgers) are still in earlier commits", '<a class="dnum" href="#d14">D14</a>. Nothing in the code; it is an exposure, and a rewrite cannot be undone', "The technical owner"],
    ["Which table replaces " + c("outputs/final/organisations_PROVISIONAL.csv") + " as the look-up queue's input", '<a class="dnum" href="#d15">D15</a>', "The technical owner, with the lead researcher if the organisation list differs"],
    ["Which codebook version is current: the heading says 0.26, the label block the code reads says 0.23", "What the manifest and each new record are stamped with", "The lead researcher"],
    ["Publish " + c("data/tables/") + " and " + c("data/numbers.md") + " in git, so a public reader can check a report number", "Outside reproducibility (plate <a href=\"#data\">D1</a>)", "The lead researcher and the technical owner"],
    ["Whether the search check's thresholds follow the library as it grows, or stay fixed. Set as counts on a frozen set of 23 on 2026-12-23 (first five 18, ranked first 14); the next questions are who reviews the 60 ungated questions, and whether 32% on them is the search or the questions", '<a class="dnum" href="#d3">D3</a>', "The technical owner"],
])
SEQ = table(["Step", "What", "Why first or later", "Closes", "State"], [
    ["1", "Paths and safe writes: name the organisation table the look-up reads; path tests; look-up records written to a temporary file and then moved into place", "A demonstrated defect, and the smallest change", '<a class="dnum" href="#d15">D15</a>, <a class="dnum" href="#d16">D16</a>', pill("part", 15)],
    ["2", "The search index is replaced whole or not at all: passages and vectors are made beside the old ones and moved in together, with a marker written first and cleared last, so a build that stops between the two moves is refused by search and reported by the server; the index records its dimensions, passage size and file checksums; a search also refuses an index whose two halves differ in length", "A failed rebuild could leave new passages with old vectors", "", pill("built")],
    ["3", "Typed records for a look-up: what ran, what the quote check found, what was proposed, what a person decided, what may be published, as five separate fields. Old records still read", "Tests before any function moves", '<a class="dnum" href="#d12">D12</a>, <a class="dnum" href="#d16">D16</a>', pill("built")],
    ["4", "Split the two " + c("one_pass.py") + " files by job (keys, queue, schema, records, workflow, command line), old import paths kept as thin wrappers", "Only after step 3 pins the behaviour", "", pill("built")],
    ["5", "A written list of studies (" + c("layout.STUDY_PARTS") + ") and a server split into policy, status, decision log, reader and search. Tool names and answers unchanged", "The contract tests added here are the safety net", '<a class="dnum" href="#d18">D18</a>', pill("built")],
    ["6", "Search split into chunking, embedding, keyword ranking, fusion and storage; keyword-only, meaning-only and fused compared on the frozen set, with rank measures", "The frozen benchmark and the ungated set added here come first", '<a class="dnum" href="#d3">D3</a>, <a class="dnum" href="#d7">D7</a>', pill("built")],
    ["7", "Stage contracts (reads, writes, network, paid) with a dry-run plan; style, format and type checks on GitHub (types in 88 of 131 files); a made-up end-to-end run with no paid call; address checks on fetched pages", "Last: it hardens what the earlier steps settle", '<a class="dnum" href="#d8">D8</a>, <a class="dnum" href="#d17">D17</a>', pill("part", 8)],
])
SEQ_NOTE = ("<p>The order follows an outside review of 2026-12-23. Its rule: <b>models propose, code verifies, researchers decide</b>, and no step changes a definition, a threshold, a codebook category or an approval rule. "
            "One change per step, each with before and after, tests, and a statement that the 41 output files are unchanged. Not planned: a database, services, a workflow framework, a plug-in system, or a move of " + c("src/ti") + " into domain, application and infrastructure packages; the dependency direction is kept by " + c("tests/test_imports.py") + " instead.</p>")
RULES = [
    (1, "Raw files never change", "part", 2, '<a href="#p3">P3</a>: prevented by a hook (Edit, Write, shell); detected by a checksum test'),
    (2, "Nothing without traceable evidence", "covered", None, '<a href="#p1">P1</a>, <a href="#lib2">C3·2</a>: both quote checks are code'),
    (3, "Unknown beats a guess", "covered", None, '<a href="#p1">P1</a>: the label list carries unknown and its reasons'),
    (4, "Absence of evidence is not evidence of absence", "covered", None, '<a href="#p1">P1</a>: not opened, not on page and a negative label are three outcomes'),
    (5, "Inferred values sit beside the original", "covered", None, '<a href="#st1">C3·3</a>: rule labels and carried labels in their own columns, with method and confidence'),
    (6, "Every reported number is reproducible", "covered", None, '<a href="#data">D1</a>: detected by ti run verify against the manifest; 41 files identical on 2026-12-23'),
    (7, "Stop for approval", "part", 4, '<a href="#c21">C2.1</a>: five gates; one helped by code'),
    (8, "People: organisation level only", "part", 4, '<a href="#p2">P2</a>: no tool reaches participant data; <a href="#st2">C3·4</a>: public fields only. Replies and reports rest on instruction'),
    (9, "Decide before you look", "part", 4, "The decision log, by hand"),
    (10, "Web pages and documents are data, not instructions", "part", 13, '<a href="#p1">P1</a>: replies cut to the codebook\'s fields; otherwise instruction'),
    (11, "Record how each result was made", "covered", None, '<a href="#p1">P1</a>: model, date and codebook version in each record; a line per run'),
    (12, "A second pair of eyes", "part", 4, "The check-work skill; run by hand"),
    (13, "Reuse the process, not the conclusions", "covered", None, '<a href="#c2">C2</a>: detected by an import test; one library per study'),
    (14, "Shared tools change only with tests", "part", 5, '<a href="#p3">P3</a>: tests run on GitHub; a red result does not block a merge'),
    (15, "New studies start from the template", "part", 9, c(".claude/templates/project-template") + " exists; not yet used for a third study"),
]
COVER = table(["Rule", "In CLAUDE.md", "Held", "Where"], [[f"{n}", t, pill(s, d), w] for n, t, s, d, w in RULES])

# ---------------------------------------------------------------- overview
TOC = [("c1", "C1", "System context", "who uses it, what it reaches"), ("c2", "C2", "Containers", "the four layers of src/ti and the files"),
       ("c21", "C2.1", "Lifecycle and gates", "a study from brief to approved report"), ("data", "D1", "Where things live", "folders, rules, git"), ("ev", "D2", "The evidence chain", "source to finding, file by file"),
       ("lib1", "C3·1", "Library: link to held source", "collect, screen, fetch, extract"), ("lib2", "C3·2", "Library: PDF to answer", "passages, index, search, checked records"),
       ("st1", "C3·3", "Study: who attends", "the delegates workflow"), ("st2", "C3·4", "Study: what the texts say", "the proceedings workflow"),
       ("p1", "P1", "Web look-up tools", "ask, record, check the quote"), ("p2", "P2", "The read-only server", "nine tools and what they cannot reach"),
       ("p3", "P3", "Guardrails", "hooks, tests, CI, evals"), ("p4", "P4", "What holds between the parts", "reruns, failures, two kinds of state"), ("p5", "P5", "Threats and the boundary", "what leaves, what could mislead"),
       ("delta", "Δ", "Open items", "eighteen rows, five decisions, seven steps, fifteen rules")]
toc = "".join(f'<a href="#{i}"><span class="t-num">{n}</span> <span class="t-name">{t}</span><span class="t-desc">{d}</span></a>' for i, n, t, d in TOC)
ncov = sum(1 for r in RULES if r[2] == 'covered'); nb = sum(1 for r in DROWS if r[2] == "partial"); ng = sum(1 for r in DROWS if r[2] == "gap")
OVERVIEW = f"""
<div class="lede">
<p class="kicker">Design of record · read from the tree on 2026-12-23 · branch <code>hardening/enforcement-evaluation-design</code></p>
<h1>How the research workspace is built</h1>
<p>One repository holds three things that are usually kept apart: a <b>library</b> that turns PDFs and web pages into searchable, quotable passages; <b>studies</b>, each with its own workflow from raw data to a report; and the <b>tools around them</b> for web look-ups, a read-only server for researchers, and the checks that keep the assistant honest.</p>
<p>The design has one idea running through it: <b>a model may propose, but code or a person decides.</b> A quote counts only if code finds it on the page. A number counts only if code wrote it to a table. A milestone counts only if a person approved that version.</p>
</div>
<div class="cards">
<div class="card"><span class="big">{Fig.n}</span><span>diagrams, each with the claim it makes</span></div>
<div class="card"><span class="big">2 + 1</span><span>studies with code, and one with documents and a library only</span></div>
<div class="card"><span class="big">{nb} + {ng}</span><span>items built but not connected, and gaps, all listed under Open items</span></div>
<div class="card"><span class="big">{ncov} of 15</span><span>workspace rules held by code or a test; the rest partly, or by instruction</span></div>
</div>
<h3>How to read it</h3>
<p>Each tab is one distance from the system. <b>Architecture</b> shows the whole and its layers. <b>Library and studies</b> follows the library and each study step by step, as process flows. <b>Shared tools</b> covers the tools every study shares. <b>Open items</b> is the list of what is not built or not connected; every mark that is not {pill("built")} links to a row there.</p>
<p class="states">{pill("built")} code exists and is tested &nbsp; {pill("partial")} code exists, not connected &nbsp; {pill("planned")} designed, not written (none today) &nbsp; {pill("gap")} named, not designed. In the rule tables, {pill("covered")} and {pill("part")} say how firmly a rule is held.</p>
<h3>Contents</h3>
<nav class="toc" aria-label="Contents">{toc}</nav>
"""

CSS = """
:root{--ink:#16202B;--ink-soft:#3D4A58;--ink-faint:#66727F;--bg:#FAFBFC;--surface:#FFFFFF;--surface-alt:#F3F5F8;--rule:#D5DBE2;--rule-soft:#E7EBEF;
--accent:#0B6480;--accent-soft:#DFF0F5;--store:#FBF4E2;--gate:#8A2C6B;--gate-bg:#F7E6F1;
--built:#1B7F5C;--built-bg:#E2F1EA;--partial:#A34509;--partial-bg:#FDE6D2;--planned:#1B2F79;--planned-bg:#E4E9FB;--absent:#66707C;--absent-bg:#E9ECEF;
--radius:14px;--shadow:0 1px 2px rgba(22,32,43,.05),0 6px 20px rgba(22,32,43,.05);--heading-font:"Source Serif 4"}
@media (prefers-color-scheme:dark){:root{--ink:#E8EDF2;--ink-soft:#BCC6D1;--ink-faint:#8F9BA8;--bg:#10161C;--surface:#182029;--surface-alt:#1F2933;--rule:#33404D;--rule-soft:#27323D;
--accent:#6CC3DC;--accent-soft:#17323B;--store:#33301F;--gate:#E49ACB;--gate-bg:#3A2233;
--built:#6FD0A8;--built-bg:#173A2D;--partial:#F3A56B;--partial-bg:#40260F;--planned:#9FB2FF;--planned-bg:#1D2750;--absent:#A3ADB8;--absent-bg:#2A333D;--shadow:none}}
*{box-sizing:border-box}html{scroll-behavior:smooth}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.6 Inter,-apple-system,"Segoe UI",Roboto,sans-serif}
@media (prefers-reduced-motion:reduce){html{scroll-behavior:auto}}
.wrap{max-width:1040px;margin:0 auto;padding:0 24px 80px}
header.top{padding:26px 0 0}.brand{font:600 12px/1 "IBM Plex Mono",ui-monospace,Menlo,monospace;letter-spacing:.1em;color:var(--ink-faint);text-transform:uppercase}
.tabs{position:sticky;top:0;z-index:5;display:flex;gap:4px;flex-wrap:wrap;background:var(--bg);border-bottom:1px solid var(--rule);padding:12px 0 0;margin:14px 0 40px}
.tabs a{padding:10px 14px;text-decoration:none;color:var(--ink-soft);font-size:.92rem;font-weight:500;border-bottom:2px solid transparent;border-radius:8px 8px 0 0}
.tabs a[aria-selected=true]{color:var(--ink);border-bottom-color:var(--accent)}.tabs a:hover{background:var(--accent-soft)}
.tab-mark{font:600 10.5px "IBM Plex Mono",ui-monospace,Menlo,monospace;color:var(--accent);margin-right:8px}
:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.tab-panel{display:none}.tab-panel.is-active{display:block}
h1{font:500 clamp(1.9rem,4.4vw,2.7rem)/1.15 var(--heading-font),Georgia,serif;letter-spacing:-.015em;margin:.2em 0 .5em}
h3{font:600 .8rem/1 Inter,sans-serif;letter-spacing:.1em;text-transform:uppercase;color:var(--ink-faint);margin:44px 0 12px}
.lede p{max-width:70ch;font-size:1.05rem}.kicker{font:500 12px "IBM Plex Mono",ui-monospace,Menlo,monospace!important;color:var(--ink-faint)}
p{max-width:74ch}.states{font-size:.85rem;color:var(--ink-soft);line-height:2.3}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:14px;margin:30px 0}
.card{background:var(--surface);border:1px solid var(--rule);border-radius:var(--radius);padding:18px;font-size:.86rem;color:var(--ink-soft);box-shadow:var(--shadow)}
.card .big{display:block;font:500 1.9rem/1.1 var(--heading-font),Georgia,serif;color:var(--ink);margin-bottom:6px}
.plate{margin-bottom:76px;scroll-margin-top:92px}
.plate-head{display:flex;align-items:baseline;gap:16px;border-bottom:1px solid var(--ink);padding-bottom:10px;margin-bottom:10px;flex-wrap:wrap}
.plate-num{font:600 12px "IBM Plex Mono",ui-monospace,Menlo,monospace;letter-spacing:.08em;color:var(--accent);padding:3px 8px;background:var(--accent-soft);border-radius:6px;flex:none}
h2.plate-title{font:500 clamp(1.4rem,3vw,1.85rem)/1.2 var(--heading-font),Georgia,serif;letter-spacing:-.012em;margin:0;flex:1}
.plate-tag{font:11px "IBM Plex Mono",ui-monospace,Menlo,monospace;color:var(--ink-faint);flex:none}
.plate-sub{color:var(--ink-faint);font-size:.935rem;margin:0 0 30px;max-width:74ch}
figure{margin:0 0 28px;background:var(--surface);border:1px solid var(--rule);border-radius:var(--radius);box-shadow:var(--shadow);overflow:hidden}
.fig-scroll{overflow-x:auto;padding:26px 24px 8px}figure svg{display:block;width:100%;min-width:760px;height:auto}
figcaption{font-size:.875rem;color:var(--ink-soft);padding:14px 24px 18px;border-top:1px solid var(--rule-soft);background:var(--surface-alt)}
figcaption b{color:var(--ink);font-weight:600}
.svg-title{font-family:Inter,-apple-system,"Segoe UI",sans-serif;font-size:12.5px;font-weight:600;fill:currentColor}
.svg-label{font-family:"IBM Plex Mono",ui-monospace,Menlo,monospace;font-size:10.5px;fill:currentColor}
.svg-edge{font-family:"IBM Plex Mono",ui-monospace,Menlo,monospace;font-size:9.5px;fill:currentColor;opacity:.8}
.svg-band{font-family:Inter,sans-serif;font-size:10px;font-weight:600;letter-spacing:.12em;fill:currentColor;opacity:.5}
.tbl{overflow-x:auto;border:1px solid var(--rule);border-radius:var(--radius);background:var(--surface)}
table{border-collapse:collapse;width:100%;font-size:.84rem}th,td{text-align:left;vertical-align:top;padding:10px 14px;border-bottom:1px solid var(--rule-soft)}
th{font:600 .7rem Inter,sans-serif;letter-spacing:.08em;text-transform:uppercase;color:var(--ink-faint);background:var(--surface-alt);white-space:nowrap}
tr:last-child td{border-bottom:0}tr[id]{scroll-margin-top:92px}tr:target{background:var(--accent-soft)}
code{font:.82em "IBM Plex Mono",ui-monospace,Menlo,monospace;background:var(--surface-alt);padding:1px 5px;border-radius:4px;overflow-wrap:anywhere}
a{color:var(--accent)}.dnum{font:600 11px "IBM Plex Mono",ui-monospace,Menlo,monospace;white-space:nowrap}
.pill{display:inline-block;font-family:"IBM Plex Mono",ui-monospace,Menlo,monospace;font-size:10px;font-weight:500;letter-spacing:.05em;padding:4px 10px;border-radius:100px;white-space:nowrap}
.p-built{background:var(--built-bg);color:var(--built)}.p-partial{background:var(--partial-bg);color:var(--partial)}
.p-planned{background:var(--planned-bg);color:var(--planned)}.p-absent{background:var(--absent-bg);color:var(--absent)}
.toc{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:4px}
.toc a{display:block;padding:10px 12px;border-radius:8px;text-decoration:none;color:var(--ink)}
.toc a:hover,.toc a:focus-visible{background:var(--accent-soft)}
.toc .t-num{font:11px "IBM Plex Mono",ui-monospace,Menlo,monospace;color:var(--accent)}.toc .t-name{font-size:.9rem;font-weight:500}
.toc .t-desc{font-size:.78rem;color:var(--ink-faint);display:block;margin-top:2px}
footer{margin-top:60px;padding-top:20px;border-top:1px solid var(--rule);font-size:.8rem;color:var(--ink-faint)}footer p{max-width:86ch}
"""

JS = """
(function () {
  var TAB_OF = {c1:'architecture',c2:'architecture',c21:'architecture',data:'architecture',ev:'architecture',p5:'platform',lib1:'components',lib2:'components',st1:'components',st2:'components',
    p1:'platform',p2:'platform',p3:'platform',p4:'platform',queue:'delta',decisions:'delta',rules:'delta'};
  for (var i = 1; i <= 40; i++) TAB_OF['d' + i] = 'delta';
  var tabs = document.querySelectorAll('.tabs a[data-tab]');
  var panels = document.querySelectorAll('.tab-panel');
  function show(name) {
    panels.forEach(function (p) { p.classList.toggle('is-active', p.id === 'tab-' + name); });
    tabs.forEach(function (t) { t.setAttribute('aria-selected', String(t.dataset.tab === name)); });
  }
  function route() {
    var h = decodeURIComponent(location.hash.replace('#', ''));
    var anchor = null, tab;
    if (h && document.getElementById('tab-' + h)) { tab = h; }
    else if (h && TAB_OF[h]) { tab = TAB_OF[h]; anchor = h; }
    else { tab = 'overview'; }
    show(tab);
    if (anchor) { requestAnimationFrame(function () { var el = document.getElementById(anchor); if (el) el.scrollIntoView({ block: 'start' }); }); }
    else { window.scrollTo(0, 0); }
  }
  window.addEventListener('hashchange', route);
  route();
})();
"""

HTML = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Research workspace: system design</title><style>{CSS}</style></head><body><div class="wrap">
<header class="top"><div class="brand">Research workspace · system design</div></header>
<nav class="tabs" role="tablist" aria-label="Sections">
<a href="#overview" role="tab" data-tab="overview" aria-selected="true"><span class="tab-mark">◈</span>Overview</a>
<a href="#architecture" role="tab" data-tab="architecture" aria-selected="false"><span class="tab-mark">C1–C2</span>Architecture</a>
<a href="#components" role="tab" data-tab="components" aria-selected="false"><span class="tab-mark">C3</span>Library and studies</a>
<a href="#platform" role="tab" data-tab="platform" aria-selected="false"><span class="tab-mark">P</span>Shared tools</a>
<a href="#delta" role="tab" data-tab="delta" aria-selected="false"><span class="tab-mark">Δ</span>Open items</a>
</nav>
<main>
<div class="tab-panel is-active" id="tab-overview" role="tabpanel">{OVERVIEW}</div>
<div class="tab-panel" id="tab-architecture" role="tabpanel">{C1}{C2}{C21}{DM}{E1}</div>
<div class="tab-panel" id="tab-components" role="tabpanel">{L1}{L2}{S1}{S2}</div>
<div class="tab-panel" id="tab-platform" role="tabpanel">{P1}{P2}{P3}{P4}{P5}</div>
<div class="tab-panel" id="tab-delta" role="tabpanel">
<h1>Open items</h1>
<p>What is not built, or built and not connected. Numbers are fixed: a row is never renumbered, only added. This table is the only list of them; nothing else in the repository uses these numbers.</p>
<h3 id="queue">Build queue</h3>{DELTA_Q}
<h3 id="decisions">Decisions waiting for a person</h3>{DECISIONS}
<h3 id="sequence">Refactoring sequence</h3>{SEQ_NOTE}{SEQ}
<h3 id="rules">The fifteen rules, and what holds each</h3>
<p>The workspace has no separate requirements document, so the rules in <code>CLAUDE.md</code> stand in for one. "Covered" means code or a test holds the rule; "partial" means part of it rests on instruction and the log.</p>{COVER}
</div>
</main>
<footer>
<p><b>Sources.</b> Read from the working tree on 2026-12-23: <code>src/ti/</code> (module summaries, imports, settings), <code>.claude/</code> (hooks, settings, skills, helpers), <code>tests/</code>, <code>.github/workflows/ci.yml</code>, <code>.gitignore</code>, the unfccc library's <code>processed/flow.md</code> and index, and the row counts of <code>data/processed/proceedings/</code>. Test and table results are from runs on the same day. The study flows follow the form of the process-flow figures in the UNFCCC attendance-data paper (doi:10.1038/s41597-024-03978-7), known here from its text and captions, not from the images.</p>
<p><b>What this page is not.</b> It follows the galactus design-system form, adapted: there is no product requirements document or <code>.claude/specs/</code> folder here, so the rules of <code>CLAUDE.md</code> are the requirements and the open-items table is its own register. It describes how the workspace is built, not what any study found. It has not been through an independent check.</p>
<p><b>Keeping it true.</b> A build state is a claim about a file. Before citing one, open the file named in the row; when code moves, change the row in the same change. Counts (sources, passages, tests) go stale first: reread them from <code>flow.md</code>, the index and <code>uv run pytest -q</code>.</p>
</footer></div><script>{JS}</script></body></html>"""

OUT_FILE = sys.argv[1] if len(sys.argv) > 1 else "docs/system-design.html"
open(OUT_FILE, "w").write(HTML)
print(len(HTML), "bytes;", Fig.n, "figures")
