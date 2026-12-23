"""The list of runnable stages names real modules, and says plainly when an input is missing."""
import importlib.util

import pytest

from ti import cli as pipeline


@pytest.mark.parametrize("stage", pipeline.STAGES, ids=lambda s: s.name)
def test_every_stage_names_a_module_that_can_be_run(stage):
    spec = importlib.util.find_spec(stage.module)
    assert spec is not None, f"{stage.name} names {stage.module}, which does not exist"
    if spec.submodule_search_locations:      # a package runs through its __main__.py
        assert importlib.util.find_spec(spec.name + ".__main__") is not None
    else:
        assert '__name__ == "__main__"' in open(spec.origin).read()


def test_stage_names_are_unique():
    assert len(pipeline.BY_NAME) == len(pipeline.STAGES)


def test_a_stage_without_its_input_is_listed_as_not_ready_and_does_not_run(tmp_path, monkeypatch):
    (tmp_path / "data/processed").mkdir(parents=True)
    (tmp_path / "data/processed/delegates.csv").write_text("x")
    text = pipeline.listing(tmp_path)
    block = {b.split()[0]: b for b in text.strip().split("\n\n")}
    report, clean = block["report"], block["clean"]
    assert "ready; python -m ti.studies.unfccc_delegates.report.report_final" in report and "not ready" not in report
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
