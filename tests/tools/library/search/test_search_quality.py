"""Does search still find the right passage? An alarm for search breaking, not a quality bar.

The ranking itself is in evals/library.py (one place; `evals/run.py` reports it). Each question in
tests/fixtures/search-questions.json names the source that answers it and a phrase from the answering
passage, and may name the study library it is in ("library"; unfccc when absent). A question counts as
found when a passage from that source containing that phrase is among the first results.

Benchmark v1 is FROZEN: the 26 questions in that file, fixed by the checksum below. Questions are never
reworded or removed to make a result pass (a miss is information). A deliberate new version needs a row
in docs/unfccc-delegates/decisions.md and a new checksum and version here.

The gate. The floors are counts on benchmark v1 only: unfccc at least 18 of 23 in the first five and at
least 14 of 23 ranked first. Today (2026-12-23) the library scores 20 and 16 of 23, so the floors allow two
more misses on each. They are an alarm for search breaking (an index, an embedding or a fusion fault drops
many answers at once), not a bar for quality. Quality is read from the reported numbers and their 95%
intervals (`uv run python -I evals/run.py library`; with 23 questions one answer is 4.3 points and the
interval is wide). The floors are NOT to be re-set when the library grows: if growth alone pushes a result
under them, that is worth looking at, not tuning away. (They replace shares of 0.85 and 0.65, which sat one
question below the last measurement, so noise tripped them; the 0.65 had already been lowered once from
0.70 on 2026-12-23.) They apply only to a library with at least MIN_GATED questions: with fewer, one miss
moves the share by a third. eia (3 questions) is printed as its baseline, not gated.

The candidate questions (tests/fixtures/search-questions-candidates.json) are scored and printed here but
never gated until a person has reviewed them.

Known misses on 2026-11-24: the question asked in German, and the question asking for a definition.
Outside the first five on 2026-12-23: those two, and the question on who decides accreditation.
eia (2026-11-29, 3 questions): 1 first, 1 in the first five.

Skipped when the unfccc library has not been indexed (for example on a fresh copy);
questions for another library are left out when that library has no index.
"""

import hashlib
import json
import subprocess
import sys
from collections import defaultdict

import pytest
from evals.library import CANDIDATES, ranks

from ti import layout
from ti.tools.library import paths

# Questions without a "library" field are about the UNFCCC study's library.
WORKSPACE = layout.STUDY
ROOT = paths.library("unfccc", WORKSPACE)
QUESTIONS = layout.STUDY / "tests" / "fixtures" / "search-questions.json"
MIN_GATED = 10

BENCHMARK_VERSION = "v1"
BENCHMARK_SHA256 = "e38a715600338ac3913293cae95e177fc97a62438e40a6d34ce9693e87aec8a6"
# Floors, in questions, for the unfccc library on benchmark v1 (23 questions; 20 and 16 measured on 2026-12-23).
FLOOR_FIRST_FIVE = 18
FLOOR_FIRST = 14

needs_index = pytest.mark.skipif(
    not (ROOT / paths.VECTORS).exists() or not QUESTIONS.exists(),
    reason="the literature index has not been built",
)


def test_benchmark_v1_is_frozen():
    got = hashlib.sha256(QUESTIONS.read_bytes()).hexdigest()
    assert got == BENCHMARK_SHA256, (
        f"search-questions.json is benchmark {BENCHMARK_VERSION} and is frozen. Questions are never reworded "
        "or removed to make a result pass. A deliberate new version needs a row in "
        "docs/unfccc-delegates/decisions.md, then a new checksum and version in this test."
    )


def test_the_frozen_file_is_protected_from_agents(tmp_path):
    hook = layout.STUDY / ".claude" / "hooks" / "protect_evals.py"
    run = lambda rel, agent: subprocess.run(  # noqa: E731
        [sys.executable, str(hook)],
        capture_output=True,
        text=True,
        input=json.dumps(
            {
                "tool_input": {"file_path": str(tmp_path / rel)},
                **({"agent_id": "a1"} if agent else {}),
            }
        ),
    )
    assert run("tests/fixtures/search-questions.json", agent=True).returncode == 2
    assert run("tests/fixtures/search-questions.json", agent=False).returncode == 0
    assert run("tests/fixtures/search-questions-candidates.json", agent=True).returncode == 0


def test_candidate_questions_are_well_formed():
    if not CANDIDATES.exists():
        pytest.skip("no candidate file")
    qs = json.loads(CANDIDATES.read_text())
    assert qs and all({"q", "source", "phrase", "lang"} <= set(t) for t in qs)


@needs_index
def test_candidate_phrases_occur_in_their_source():
    import pandas as pd

    passages = {}
    for t in json.loads(CANDIDATES.read_text()):
        lib = t.get("library", "unfccc")
        if lib not in passages:
            f = paths.library(lib, WORKSPACE) / paths.PASSAGES
            if not f.exists():
                continue
            df = pd.read_parquet(f, columns=["source_id", "text"])
            passages[lib] = df.groupby("source_id")["text"].apply(list).to_dict()
        texts = passages[lib].get(t["source"], [])
        assert any(t["phrase"] in x for x in texts), (
            f"phrase not in any passage of {t['source']}: {t['phrase']}"
        )


@needs_index
def test_candidates_are_reported_not_gated():
    result = ranks(questions=CANDIDATES) if CANDIDATES.exists() else []
    for lib in sorted({t.get("library", "unfccc") for t, _ in result}):
        rs = [r for t, r in result if t.get("library", "unfccc") == lib]
        print(
            f"\ncandidates [{lib}, not gated]: {sum(r == 1 for r in rs)} of {len(rs)} first, "
            f"{sum(bool(r and r <= 5) for r in rs)} in the first five"
        )


@needs_index
def test_search_finds_the_answering_passage():
    by_library = defaultdict(list)
    for t, r in ranks():
        by_library[t.get("library", "unfccc")].append((t, r))
    assert by_library, "no questions"
    failures = []
    for lib, result in sorted(by_library.items()):
        first = sum(r == 1 for _, r in result)
        top5 = sum(bool(r and r <= 5) for _, r in result)
        missed = [t["q"] for t, r in result if not r or r > 5]
        n = len(result)
        gated = n >= MIN_GATED
        print(
            f"\nsearch quality, benchmark {BENCHMARK_VERSION} [{lib}{'' if gated else ', not gated'}]: "
            f"{first} of {n} first, {top5} of {n} in the first five; missed: {missed}"
        )
        if gated and top5 < FLOOR_FIRST_FIVE:
            failures.append(
                f"{lib}: only {top5} of {n} in the first five (floor {FLOOR_FIRST_FIVE}); missed: {missed}"
            )
        if gated and first < FLOOR_FIRST:
            failures.append(f"{lib}: only {first} of {n} ranked first (floor {FLOOR_FIRST})")
    assert not failures, "; ".join(failures)
