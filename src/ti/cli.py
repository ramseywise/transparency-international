"""What can be run in this workspace, in order, and whether its input is here. The one place to look.

    uv run ti list                           every stage, what it reads and writes, ready or not
    uv run ti plan                           what each stage would read, write and reach; runs nothing
    uv run ti plan lookup                    the same for one stage
    uv run ti run report                     run one stage
    uv run ti run group -- --group EU        arguments after -- go to the stage
    uv run ti run library -- search "consensus rule" --library unfccc

A stage is a module with its own command line; this file only names it and states its contract: what it
reads, where it writes, whether it reaches the network and whether that costs money. A stage whose input is
missing is listed as "not ready" with the file it needs, so nobody has to find that out from a traceback.
The contract is checked by tests/test_cli.py (no stage writes into the raw lists, a paid stage is a network
stage, a stage that says it stays on this computer opens no connection in its own module).
Run from the workspace root.
"""

import runpy
import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from ti import layout
from ti.tools import runlog


@dataclass(frozen=True)
class Stage:
    name: str
    module: str
    does: str
    reads: tuple[
        str, ...
    ]  # paths from the workspace root; all must exist for the stage to be ready
    writes: tuple[str, ...]  # paths from the workspace root: the only places the stage writes
    network: bool = False  # True: the stage opens a connection to an outside service
    sends: bool = False  # True: the stage calls a paid outside service (ask before running)
    args: tuple[str, ...] = ()  # fixed arguments put before the researcher's own
    writes_elsewhere: str = ""  # for a stage that writes where the researcher says


LIT = "data/literature/unfccc-literature"
# What the report reads (named here, so the shared manifest tool knows no study): the four published
# participant lists and the working tables.
MANIFEST_INPUTS = (
    "data/raw/cop-delegates",
    "data/processed/delegates.csv",
    "data/processed/delegates.parquet",
    "data/processed/organisations.csv",
    "data/processed/organisations.parquet",
    f"{LIT}/processed/tables/blocs-2026-12-09.csv",
)
# Raw folders are written once, by the stage that downloads them, and never edited (rule 1). Only a stage
# named here may list a raw folder among its writes.
DOWNLOADS_RAW = {"proceedings": "data/raw/proceedings"}
STAGES = (
    Stage(
        "clean",
        "ti.studies.unfccc_delegates.prepare.clean",
        "clean the participant list and build the organisation table",
        ("data/raw/cop-delegates",),
        ("data/processed",),
    ),
    Stage(
        "lookup",
        "ti.studies.unfccc_delegates.lookups.one_pass",
        "look up organisations on the web, one pass each, quote checked by code",
        ("data/processed/one-pass", ".claude/agents/org-lookup.md"),
        (
            "data/processed/one-pass/records",
            "data/processed/pages",
            "data/processed/lookup_runs.jsonl",
            "data/processed/one-pass/traces",
        ),
        network=True,
        sends=True,
    ),
    Stage(
        "report",
        "ti.studies.unfccc_delegates.report.report_final",
        "every table, number and chart 1-12 of the COP31 report",
        ("data/processed/delegates.csv",),
        ("data/tables", "data/numbers.md", "data/output/charts"),
    ),
    Stage(
        "group",
        "ti.studies.unfccc_delegates.report.group_report",
        "report sections 5.3-5.7 for one group of delegations",
        ("data/processed/delegates.csv", f"{LIT}/processed/tables"),
        ("data/output/groups",),
    ),
    Stage(
        "over-time",
        "ti.studies.unfccc_delegates.report.over_time",
        "fossil presence over COP28-COP31 (charts 13-15)",
        ("data/processed/earlier_cops",),
        ("data/tables", "data/output/charts"),
    ),
    Stage(
        "eu-over-time",
        "ti.studies.unfccc_delegates.report.eu_over_time",
        "the EU over COP28-COP31, and the EU at COP30",
        ("data/processed/earlier_cops", "data/processed/delegates.csv"),
        ("data/output/groups",),
    ),
    Stage(
        "carry-forward",
        "ti.studies.unfccc_delegates.report.carry_forward",
        "carry classified organisations into later years as suggestions",
        ("data/processed/delegates_working.csv",),
        ("data/processed/carry-forward", "data/processed/pages"),
        network=True,
    ),  # its re-check opens the pages on file again; no paid call
    Stage(
        "manifest",
        "ti.tools.manifest",
        "record a checksum and row count of every table and number file (rule 6)",
        ("data/tables", "data/numbers.md"),
        ("data/tables/manifest.json",),
        args=("write", *(a for p in MANIFEST_INPUTS for a in ("--input", p))),
    ),
    Stage(
        "verify",
        "ti.tools.manifest",
        "check the tables and numbers against the manifest; exit 1 and list what differs",
        ("data/tables/manifest.json",),
        (),
        args=("verify",),
    ),
    Stage(
        "release",
        "ti.studies.unfccc_delegates.report.release",
        "the nine inputs behind one report version: write, show, verify, rebuild, audit (rule 11)",
        ("data/tables/manifest.json",),
        ("data/releases/unfccc-delegates",),
    ),
    Stage(
        "proceedings",
        "ti.studies.unfccc_proceedings",
        "collect and segment the UNFCCC proceedings",
        ("data/raw/proceedings",),
        ("data/raw/proceedings", "data/processed/proceedings"),
        network=True,
    ),
    Stage(
        "library",
        "ti.tools.library",
        "build and search a study's source library (add --library <study>)",
        ("data/literature",),
        ("data/literature", "data/public/literature"),
        network=True,
    ),
    Stage(
        "map",
        "ti.tools.libmap",
        "draw the source map of every library",
        ("data/literature",),
        (),
        writes_elsewhere="a folder you name",
    ),
)
BY_NAME = {s.name: s for s in STAGES}


def where(stage: Stage) -> str:
    return ", ".join(stage.writes) or stage.writes_elsewhere or "nothing"


def reach(stage: Stage) -> str:
    if stage.sends:
        return "reaches the network and calls a paid service: ask before running"
    return "reaches the network, no paid call" if stage.network else "stays on this computer"


def plan(stage: Stage, root: Path = layout.STUDY) -> str:
    """What running the stage would touch. Nothing is run, opened or written."""

    def here(p):
        return "here" if (root / p).exists() else "missing"

    gone = missing(stage, root)
    lines = [
        f"{stage.name}: {stage.does}",
        *(f"  reads   {p}  ({here(p)})" for p in stage.reads),
        *(
            f"  writes  {p}  ({'replaces or adds to what is there' if (root / p).exists() else 'new'})"
            for p in stage.writes
        ),
    ]
    if not stage.writes:
        lines.append(f"  writes  {where(stage)}")
    lines += [
        f"  {reach(stage)}",
        f"  would run: python -m {' '.join([stage.module, *stage.args])}",
        "  ready" if not gone else "  not ready: needs " + ", ".join(gone),
    ]
    return "\n".join(lines)


def missing(stage: Stage, root: Path = layout.STUDY) -> list[str]:
    return [p for p in stage.reads if not (root / p).exists()]


def listing(root: Path = layout.STUDY) -> str:
    lines = []
    for s in STAGES:
        gone = missing(s, root)
        state = "ready" if not gone else "not ready: needs " + ", ".join(gone)
        lines += [
            f"{s.name:<14}{s.does}{'  [calls a paid service]' if s.sends else ''}",
            f"{'':<14}reads {', '.join(s.reads)}; writes {where(s)}; {reach(s)}",
            f"{'':<14}{state}; python -m {s.module}",
            "",
        ]
    return "\n".join(lines)


def main(argv: list[str]) -> None:
    if not argv or argv[0] == "list":
        print(listing())
        return
    if argv[0] == "plan" and (len(argv) == 1 or argv[1] in BY_NAME):
        print("\n\n".join(plan(s) for s in (STAGES if len(argv) == 1 else (BY_NAME[argv[1]],))))
        return
    if argv[0] != "run" or len(argv) < 2 or argv[1] not in BY_NAME:
        raise SystemExit(
            f"usage: ti list | ti plan [stage] | ti run <{'|'.join(BY_NAME)}> [-- arguments]"
        )
    stage = BY_NAME[argv[1]]
    if gone := missing(stage):
        raise SystemExit(f"{stage.name} is not ready: missing {', '.join(gone)}")
    rest = argv[2:]
    sys.argv = [stage.module, *stage.args, *(rest[1:] if rest[:1] == ["--"] else rest)]
    # one run id for everything this command does; the lines go to a private, untracked file
    runlog.start(f"ti run {stage.name}", to=layout.DATA / "run-log" / f"{date.today()}.jsonl")
    with runlog.step(runlog.TOOL, f"stage:{stage.name}"):
        runpy.run_module(stage.module, run_name="__main__", alter_sys=True)
    if stage.name == "report":  # rule 6: the run that wrote the tables records them
        sys.argv = ["ti.tools.manifest", *BY_NAME["manifest"].args]
        runpy.run_module("ti.tools.manifest", run_name="__main__", alter_sys=True)


def entry() -> None:
    main(sys.argv[1:])


if __name__ == "__main__":
    entry()
