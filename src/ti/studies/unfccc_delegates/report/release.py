"""The release record of the COP31 report: the nine inputs behind one published version (rule 11).

    uv run ti run release -- write v27              write data/releases/unfccc-delegates/v27.json
    uv run ti run release -- show v27               print the nine inputs behind v27
    uv run ti run release -- verify v27             hash everything the record points to again
    uv run ti run release -- rebuild v27            build the tables again on a clean clone and compare
    uv run ti run release -- rebuild v27 --table kind_of_body.csv
    uv run ti run release -- audit                  where each input is recorded today; writes nothing

The nine, and where each is recorded (the record points to these; it copies none of them):

  1 source snapshot           the four UNFCCC participant lists in data/raw/cop-delegates, by checksum
  2 participant dataset       the cleaned delegate and organisation tables the report reads, by checksum
  3 approved proposal         docs/unfccc-delegates/research-proposal.md: checksum, the version it states,
                              and its row in the decision log (which says whether that version is approved)
  4 codebook version          codebook.md: checksum, the version its heading states, the version in its
                              labels block, and the versions the look-up records were made under
  5 classification run        the look-up record folders, each as one checksum, and the run log if there is one
  6 model and prompt          the models the records name, and the prompt file (the org-lookup agent)
  7 human validation sample   the expert's answers, once the first review round is back (issue 6)
  8 analysis code             the commit the tables were built at and whether that tree was clean, the
                              commit this record was written at, and the lock file of the Python packages
  9 report version            the report file, its PDF, the table manifest and the numbers file

`write` refuses a working tree with uncommitted changes, a report that states another version, tables that no
longer match their manifest, and a manifest that was itself written from a changed tree. What is not recorded
anywhere today is written into the record as "not recorded" with the reason; `audit` prints the same without
needing a clean tree. Nothing here changes a definition or a label.
"""

from __future__ import annotations

import json
import re
import sys
import tempfile
from collections import Counter
from pathlib import Path

from ti import layout
from ti.server import status
from ti.tools import manifest, release

STUDY = "unfccc-delegates"
RELEASES = layout.RELEASES / STUDY
ONE_PASS = "data/processed/one-pass"
RUN_LOG = "data/processed/lookup_runs.jsonl"
PROMPT = ".claude/agents/org-lookup.md"
EXPERT = "evals/cases/lookup_expert.csv"
SAMPLE = "data/processed/sample_references.csv"
_PY = ["uv", "run", "python", "-I", "-m"]
# The stages that write the report tables, in the order they are run. The manifest covers all three.
COMMANDS = [
    [*_PY, "ti.studies.unfccc_delegates.report.report_final"],
    [*_PY, "ti.studies.unfccc_delegates.report.over_time"],
    [*_PY, "ti.studies.unfccc_delegates.report.evidence_levels"],
]
# Files those stages read that the table manifest does not list as inputs. The record points to them too,
# or a clean clone could not build the tables.
ALSO_READ = (
    "data/processed/reference/bocc_expansion_companies_2026.csv",
    "data/processed/delegates_working.csv",
)
NINE = (
    "source_snapshot",
    "participant_dataset",
    "approved_proposal",
    "codebook_version",
    "classification_run",
    "model_and_prompt",
    "human_validation_sample",
    "analysis_code",
    "report_version",
)


def _bare(version: str) -> str:
    return version.lstrip("vV")


def _document(root: Path, rel: str) -> dict:
    """A milestone document: its checksum, the version it states and what the decision log says of it."""
    rows = status.document_status(root, layout.NAME)
    row = status._status_of(rows, rel)
    if row["status"] == "not recorded":
        # a row that names the file with a note after it ("`docs/.../report.md` (+ .pdf)"), or by its
        # folder before the documents moved
        named = [r for k, r in rows.items() if Path(k.split("`")[0].strip()).name == Path(rel).name]
        row = named[-1] if named else row
    stated = release.stated_version(root / rel)
    entry = row.get("version") or ""
    more = {}
    if stated and entry:
        more["log_names_this_version"] = bool(re.search(rf"\bv?{re.escape(stated)}\b", entry))
    return release.file(
        root,
        root / rel,
        states_version=stated,
        log_status=row["status"],
        log_entry=entry[:160],
        **more,
    )


def _records(root: Path) -> tuple[list[dict], Counter, Counter, list[str]]:
    """The look-up record folders as pointers, and what their records say of model and codebook."""
    base = root / ONE_PASS
    folders = sorted(p for p in base.glob("records*") if p.is_dir()) if base.is_dir() else []
    models: Counter = Counter()
    codebooks: Counter = Counter()
    dates: list[str] = []
    out = []
    for f in folders:
        for p in f.glob("*.json"):
            r = json.loads(p.read_text(encoding="utf-8"))
            models[f"{r.get('model') or 'not stated'} via {r.get('client') or 'not stated'}"] += 1
            codebooks[str(r.get("codebook_version") or "not stated")] += 1
            if r.get("date"):
                dates.append(str(r["date"]))
        out.append(release.folder(root, f))
    return out, models, codebooks, sorted(dates)


def gather(root: Path, version: str, commit: str, m: dict) -> dict[str, dict]:
    """The nine inputs as they are recorded now. `m` is the table manifest."""
    built = m.get("code_commit") or {}
    ins = [release.file(root, root / rel) for rel in sorted(m.get("inputs", {}))]
    ins += [
        release.file(root, root / rel, role="read by a table stage, not listed in the manifest")
        for rel in ALSO_READ
        if rel not in m.get("inputs", {})
    ]
    raw = [p for p in ins if p["path"].startswith("data/raw/")]
    rest = [p for p in ins if not p["path"].startswith("data/raw/")]
    folders, models, codebooks, dates = _records(root)
    codebook = root / layout.DELEGATES_DOCS.relative_to(layout.STUDY) / "codebook.md"
    proposal = "docs/unfccc-delegates/research-proposal.md"
    report = layout.REPORT.relative_to(layout.STUDY).as_posix()
    log = root / RUN_LOG
    run_log = (
        release.file(root, log, lines=len(log.read_text(encoding="utf-8").splitlines()))
        if log.is_file()
        else release.not_recorded(
            "no run log on file: these look-ups ran through helpers in Claude Code, which write "
            "no run line. Each record carries its own model, client, date and codebook version.",
            path=RUN_LOG,
        )
    )
    expert = root / EXPERT
    validation = (
        [release.file(root, expert)]
        if expert.is_file()
        else [
            release.not_recorded(
                "no expert answers on file: the first human review round has not been run (issue 6)",
                path=EXPERT,
            )
        ]
    )
    if (root / SAMPLE).is_file():
        validation.append(release.file(root, root / SAMPLE, role="reference sample, no answers"))
    prop = _document(root, proposal)
    return dict(
        zip(
            NINE,
            (
                release.item(
                    raw or [release.not_recorded("the manifest lists no raw file")],
                    "the participant lists as the UNFCCC published them; never edited (rule 1)",
                ),
                release.item(rest or [release.not_recorded("the manifest lists no working table")]),
                release.item(
                    [prop],
                    ""
                    if prop.get("log_status") == "approved" and prop.get("log_names_this_version")
                    else "the decision log does not record this version as approved",
                ),
                release.item(
                    [
                        release.file(
                            root,
                            codebook,
                            states_version=release.stated_version(codebook),
                            labels_block_version=manifest.codebook_version(codebook),
                            versions_in_records=", ".join(
                                f"{v} ({n})" for v, n in codebooks.most_common()
                            ),
                        )
                    ],
                    "the codebook is not frozen: each record keeps the version it was made under "
                    "(decision of 2026-12-03)",
                ),
                release.item(
                    [
                        *(
                            folders
                            or [release.not_recorded("no look-up records here", path=ONE_PASS)]
                        ),
                        run_log,
                    ],
                    f"records dated {dates[0]} to {dates[-1]}" if dates else "",
                ),
                release.item(
                    [
                        {"id": "models named in the records", "models": dict(models.most_common())}
                        if models
                        else release.not_recorded("no record names a model"),
                        release.file(root, root / PROMPT, role="prompt in force at this commit"),
                        release.not_recorded(
                            "no record names the version of the prompt it was made with; it can be "
                            "found only from the record's date and the git history of the prompt file"
                        ),
                    ]
                ),
                release.item(validation),
                release.item(
                    [
                        {
                            "id": "tables built at commit",
                            "commit": built.get("hash"),
                            "tree_clean": built.get("dirty") is False,
                        },
                        {"id": "record written at commit", "commit": commit, "tree_clean": True},
                        release.file(root, root / "uv.lock", role="Python packages"),
                    ]
                ),
                release.item(
                    [
                        _document(root, report),
                        release.file(root, (root / report).with_suffix(".pdf")),
                        release.file(
                            root,
                            manifest.path_of(root / "data/tables"),
                            tables=len(m.get("outputs", {})),
                            written=m.get("generated_at"),
                        ),
                    ],
                    f"asked for as {version}",
                ),
            ),
            strict=True,
        )
    )


def _manifest(root: Path) -> dict:
    p = manifest.path_of(root / "data/tables")
    if not p.is_file():
        raise release.Refused("there is no table manifest: run `uv run ti run report` first")
    return json.loads(p.read_text(encoding="utf-8"))


def make(root: Path, version: str) -> dict:
    """The record for `version`, or Refused. Nothing is written here."""
    commit = release.clean_commit(root)
    report = root / layout.REPORT.relative_to(layout.STUDY)
    stated = release.stated_version(report)
    if stated != _bare(version):
        raise release.Refused(
            f"the report file states version {stated or 'none'}, not {_bare(version)}: nothing written"
        )
    m = _manifest(root)
    if diffs := manifest.verify(root, root / "data/tables", root / "data/numbers.md"):
        raise release.Refused(
            "the tables no longer match their manifest; run `uv run ti run report` again:\n  "
            + "\n  ".join(diffs)
        )
    if (m.get("code_commit") or {}).get("dirty") is not False:
        raise release.Refused(
            "the tables were built from a tree with uncommitted changes (the manifest says so), so no "
            "commit is the code that made them. Run `uv run ti run report` on the committed tree, "
            "then write the record."
        )
    inputs = gather(root, version, commit, m)
    plan = {
        "commit": m["code_commit"]["hash"],
        "commands": COMMANDS,
        "manifest": "data/tables/manifest.json",
        "inputs": sorted({*m.get("inputs", {}), *ALSO_READ}),
    }
    return release.build(STUDY, version, commit, inputs, plan)


def audit(root: Path) -> str:
    """Where each of the nine is recorded today, from the files as they are. Writes nothing and needs no
    clean tree; it is not a release record and names no report version as released."""
    m = _manifest(root)
    head = manifest._git(root, "rev-parse", "HEAD") or "no git history"
    stated = release.stated_version(root / layout.REPORT.relative_to(layout.STUDY)) or "none"
    record = release.build(STUDY, f"v{stated} (audit, not a release)", head, {}, {})
    record["inputs"] = gather(root, f"v{stated}", head, m)
    text = release.show(record).replace("Not yet rebuilt from this record.", "").rstrip()
    built = m.get("code_commit") or {}
    if built.get("dirty") is not False:
        text += (
            f"\nThe tables on file were built at commit {built.get('hash')} from a tree with "
            "uncommitted changes: a release record would be refused until the report is run again."
        )
    return text


def main(argv: list[str], root: Path = layout.STUDY, folder: Path | None = None) -> int:
    folder = folder or root / RELEASES.relative_to(layout.STUDY)
    commands = ("write", "show", "verify", "rebuild")
    try:
        if argv == ["audit"]:
            print(audit(root))
            return 0
        if len(argv) < 2 or argv[0] not in commands:
            raise release.Refused((__doc__ or "").split("\n\nThe nine")[0])
        command, version = argv[0], argv[1]
        if command == "write":
            p = release.write(make(root, version), folder)
            print(f"release record written: {release.name(root, p)}\n")
            print(release.show(release.read(folder, version)))
            return 0
        record = release.read(folder, version)
        if command == "show":
            print(release.show(record))
            return 0
        if command == "verify":
            if diffs := release.verify(root, record):
                print(f"{len(diffs)} difference(s) from the release record:")
                print("\n".join(f"  {d}" for d in diffs))
                return 1
            print("every file the record points to is unchanged")
            return 0
        only = tuple(argv[i + 1] for i, a in enumerate(argv[:-1]) if a == "--table")
        with tempfile.TemporaryDirectory(prefix="ti-rebuild-") as tmp:
            result = release.rebuild(root, record, Path(tmp), only)
        record["rebuilds"].append(result)
        release.write(record, folder)
        print(
            f"rebuilt at commit {result['commit']}: {result['identical']} of {result['compared']} "
            "table file(s) identical"
        )
        for label in ("differing", "missing"):
            if result[label]:
                print(f"  {label}: {', '.join(result[label])}")
        return 0 if result["identical"] == result["compared"] else 1
    except release.Refused as e:
        print(e)
        return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
