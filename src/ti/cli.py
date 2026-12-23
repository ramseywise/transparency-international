"""What can be run in this workspace, in order, and whether its input is here. The one place to look.

    uv run ti list                           every stage, what it reads and writes, ready or not
    uv run ti run report                     run one stage
    uv run ti run group -- --group EU        arguments after -- go to the stage
    uv run ti run library -- search "consensus rule" --library unfccc

A stage is a module with its own command line; this file only names it. A stage whose input is missing is
listed as "not ready" with the file it needs, so nobody has to find that out from a traceback.
Run from the workspace root.
"""
import runpy
import sys
from dataclasses import dataclass
from pathlib import Path

from ti import layout


@dataclass(frozen=True)
class Stage:
    name: str
    module: str
    does: str
    reads: tuple[str, ...]   # paths from the workspace root; all must exist for the stage to be ready
    writes: str
    sends: bool = False      # True: the stage calls a paid outside service (ask before running)
    args: tuple[str, ...] = ()   # fixed arguments put before the researcher's own


LIT = "data/literature/unfccc-literature"
# What the report reads (named here, so the shared manifest tool knows no study): the four published
# participant lists and the working tables.
MANIFEST_INPUTS = ("data/raw/cop-delegates", "data/processed/delegates.csv", "data/processed/delegates.parquet",
                   "data/processed/organisations.csv", "data/processed/organisations.parquet",
                   f"{LIT}/processed/tables/blocs-2026-12-09.csv")
STAGES = (
    Stage("clean", "ti.studies.unfccc_delegates.prepare.clean", "clean the participant list and build the organisation table",
          ("data/raw/cop-delegates",), "data/processed/"),
    Stage("lookup", "ti.studies.unfccc_delegates.lookups.one_pass", "look up organisations on the web, one pass each, quote checked by code",
          ("data/processed/one-pass", ".claude/agents/org-lookup.md"), "data/processed/one-pass/records/", sends=True),
    Stage("report", "ti.studies.unfccc_delegates.report.report_final", "every table, number and chart 1-12 of the COP31 report",
          ("data/processed/delegates.csv",), "data/tables/, data/numbers.md, data/output/charts/"),
    Stage("group", "ti.studies.unfccc_delegates.report.group_report", "report sections 5.3-5.7 for one group of delegations",
          ("data/processed/delegates.csv", f"{LIT}/processed/tables"), "data/output/groups/<group>/"),
    Stage("over-time", "ti.studies.unfccc_delegates.report.over_time", "fossil presence over COP28-COP31 (charts 13-15)",
          ("data/processed/earlier_cops",), "data/tables/over_time_*.csv, data/output/charts/"),
    Stage("eu-over-time", "ti.studies.unfccc_delegates.report.eu_over_time", "the EU over COP28-COP31, and the EU at COP30",
          ("data/processed/earlier_cops", "data/processed/delegates.csv"), "data/output/groups/"),
    Stage("carry-forward", "ti.studies.unfccc_delegates.report.carry_forward", "carry classified organisations into later years as suggestions",
          ("data/processed/delegates_working.csv",), "data/processed/carry-forward/"),
    Stage("manifest", "ti.tools.manifest", "record a checksum and row count of every table and number file (rule 6)",
          ("data/tables", "data/numbers.md"), "data/tables/manifest.json",
          args=("write", *(a for p in MANIFEST_INPUTS for a in ("--input", p)))),
    Stage("verify", "ti.tools.manifest", "check the tables and numbers against the manifest; exit 1 and list what differs",
          ("data/tables/manifest.json",), "nothing", args=("verify",)),
    Stage("proceedings", "ti.studies.unfccc_proceedings", "collect and segment the UNFCCC proceedings",
          ("data/raw/proceedings",), "data/processed/proceedings/"),
    Stage("library", "ti.tools.library", "build and search a study's source library (add --library <study>)",
          ("data/literature",), "data/literature/<study>-literature/"),
    Stage("map", "ti.tools.libmap", "draw the source map of every library", ("data/literature",), "a folder you name"),
)
BY_NAME = {s.name: s for s in STAGES}


def missing(stage: Stage, root: Path = layout.STUDY) -> list[str]:
    return [p for p in stage.reads if not (root / p).exists()]


def listing(root: Path = layout.STUDY) -> str:
    lines = []
    for s in STAGES:
        gone = missing(s, root)
        state = "ready" if not gone else "not ready: needs " + ", ".join(gone)
        lines += [f"{s.name:<14}{s.does}{'  [calls a paid service]' if s.sends else ''}",
                  f"{'':<14}reads {', '.join(s.reads)}; writes {s.writes}",
                  f"{'':<14}{state}; python -m {s.module}", ""]
    return "\n".join(lines)


def main(argv: list[str]) -> None:
    if not argv or argv[0] == "list":
        print(listing())
        return
    if argv[0] != "run" or len(argv) < 2 or argv[1] not in BY_NAME:
        raise SystemExit(f"usage: ti list | ti run <{'|'.join(BY_NAME)}> [-- arguments]")
    stage = BY_NAME[argv[1]]
    if gone := missing(stage):
        raise SystemExit(f"{stage.name} is not ready: missing {', '.join(gone)}")
    rest = argv[2:]
    sys.argv = [stage.module, *stage.args, *(rest[1:] if rest[:1] == ["--"] else rest)]
    runpy.run_module(stage.module, run_name="__main__", alter_sys=True)
    if stage.name == "report":   # rule 6: the run that wrote the tables records them
        sys.argv = ["ti.tools.manifest", *BY_NAME["manifest"].args]
        runpy.run_module("ti.tools.manifest", run_name="__main__", alter_sys=True)


def entry() -> None:
    main(sys.argv[1:])


if __name__ == "__main__":
    entry()
