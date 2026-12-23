"""The list of runnable stages names real modules, and says plainly when an input is missing."""

import importlib.util
from pathlib import Path

import pytest

from ti import cli as pipeline


@pytest.mark.parametrize("stage", pipeline.STAGES, ids=lambda s: s.name)
def test_every_stage_names_a_module_that_can_be_run(stage):
    spec = importlib.util.find_spec(stage.module)
    assert spec is not None, f"{stage.name} names {stage.module}, which does not exist"
    if spec.submodule_search_locations:  # a package runs through its __main__.py
        assert importlib.util.find_spec(spec.name + ".__main__") is not None
    else:
        assert '__name__ == "__main__"' in Path(spec.origin).read_text()


def test_stage_names_are_unique():
    assert len(pipeline.BY_NAME) == len(pipeline.STAGES)


def test_a_stage_without_its_input_is_listed_as_not_ready_and_does_not_run(tmp_path, monkeypatch):
    (tmp_path / "data/processed").mkdir(parents=True)
    (tmp_path / "data/processed/delegates.csv").write_text("x")
    text = pipeline.listing(tmp_path)
    block = {b.split()[0]: b for b in text.strip().split("\n\n")}
    report, clean = block["report"], block["clean"]
    assert (
        "ready; python -m ti.studies.unfccc_delegates.report.report_final" in report
        and "not ready" not in report
    )
    assert "not ready: needs data/raw/cop-delegates" in clean

    monkeypatch.setattr(pipeline.layout, "STUDY", tmp_path)
    monkeypatch.setattr(pipeline, "missing", lambda s, root=tmp_path: ["data/raw/cop-delegates"])
    with pytest.raises(SystemExit, match="not ready"):
        pipeline.main(["run", "clean"])


def test_an_unknown_stage_gets_the_list_of_names():
    with pytest.raises(SystemExit, match="clean\\|lookup"):
        pipeline.main(["run", "nothing"])


def test_the_stage_that_spends_money_is_marked():
    assert [s.name for s in pipeline.STAGES if s.sends] == ["lookup"]
    assert "[calls a paid service]" in pipeline.listing()


# ---- the contract of each stage (plan step 7) ----


def test_only_the_stage_that_downloads_a_raw_folder_may_write_into_it():
    for s in pipeline.STAGES:
        raw = [w for w in s.writes if w.startswith("data/raw")]
        assert raw == (
            [pipeline.DOWNLOADS_RAW[s.name]] if s.name in pipeline.DOWNLOADS_RAW else []
        ), s.name
    assert not any(
        w.startswith("data/raw/cop-delegates") for s in pipeline.STAGES for w in s.writes
    )


def test_a_paid_stage_is_a_network_stage_and_no_stage_writes_documents():
    for s in pipeline.STAGES:
        assert s.network or not s.sends, s.name
        assert all(w.startswith("data/") for w in s.writes), s.name  # never docs/, src/ or .claude/
        assert all(r.startswith(("data/", ".claude/agents/")) for r in s.reads), s.name
        assert s.writes or s.writes_elsewhere or s.name == "verify", (
            s.name
        )  # every stage says where it writes


def test_a_stage_that_stays_on_this_computer_opens_no_connection_in_its_own_module():
    """A static check of the stage's own file (not of everything it imports): the words that open a connection."""
    import importlib.util
    from pathlib import Path

    for s in pipeline.STAGES:
        if s.network:
            continue
        spec = importlib.util.find_spec(s.module)
        files = (
            [Path(spec.origin)]
            if not spec.submodule_search_locations
            else [f for d in spec.submodule_search_locations for f in Path(d).glob("*.py")]
        )
        for f in files:
            text = f.read_text()
            for word in ("httpx", "pages.client(", "make_client(", "urlopen(", "requests."):
                assert word not in text, (
                    f"{s.name} says it stays on this computer, but {f.name} has {word}"
                )


def test_a_plan_says_what_would_be_touched_and_runs_nothing(tmp_path, monkeypatch, capsys):
    (tmp_path / "data/processed/one-pass").mkdir(parents=True)
    text = pipeline.plan(pipeline.BY_NAME["lookup"], tmp_path)
    assert "reads   data/processed/one-pass  (here)" in text
    assert "reads   .claude/agents/org-lookup.md  (missing)" in text
    assert "writes  data/processed/one-pass/records  (new)" in text
    assert (
        "calls a paid service: ask before running" in text
        and "not ready: needs .claude/agents/org-lookup.md" in text
    )
    assert "stays on this computer" in pipeline.plan(pipeline.BY_NAME["report"], tmp_path)
    assert "writes  nothing" in pipeline.plan(pipeline.BY_NAME["verify"], tmp_path)
    monkeypatch.setattr(
        pipeline.runpy, "run_module", lambda *a, **k: pytest.fail("a plan ran a stage")
    )
    pipeline.main(["plan"])
    out = capsys.readouterr().out
    assert all(f"{s.name}: " in out for s in pipeline.STAGES)
    pipeline.main(["plan", "clean"])
    assert capsys.readouterr().out.startswith("clean: ")
    assert sorted(p.name for p in tmp_path.rglob("*")) == [
        "data",
        "one-pass",
        "processed",
    ]  # nothing written
