import json

from lookup import page_cache
from lookup.run import Study


def test_choose_keeps_an_old_waves_own_cache_and_gives_new_work_the_shared_one(tmp_path):
    shared = tmp_path / "pages"
    new, old = tmp_path / "wave20", tmp_path / "wave3"
    (old / "pages").mkdir(parents=True)
    assert page_cache.choose(new, shared) == shared
    assert page_cache.choose(old, shared) == old / "pages"
    assert page_cache.choose(new) == page_cache.PAGES != page_cache.STUDY / "data/processed/pages"


def test_merge_copies_and_never_overwrites(tmp_path):
    src, into = tmp_path / "old", tmp_path / "shared"
    src.mkdir(), into.mkdir()
    (src / "a.json").write_text(json.dumps({"fetched": "2026-11-01"}))
    (src / "b.json").write_text(json.dumps({"fetched": "2026-11-01"}))
    (into / "b.json").write_text(json.dumps({"fetched": "2026-12-01"}))
    out = page_cache.merge(src, into)
    assert (out["copied"], out["already_there"]) == (1, 1)
    assert json.loads((into / "b.json").read_text())["fetched"] == "2026-12-01"
    assert (src / "a.json").exists()                                  # the old copy stays


def test_lookup_study_reads_the_shared_cache_unless_it_has_its_own(tmp_path):
    s = Study(tmp_path)
    assert s.pages == tmp_path / "data" / "processed" / "pages"
    (s.cache / "pages").mkdir(parents=True)
    assert s.pages == s.cache / "pages"


def test_run_log_line_carries_the_code_version(tmp_path, monkeypatch):
    from lookup import run
    monkeypatch.setattr(run, "git_commit", lambda where: "abc1234")
    s = Study(tmp_path)
    run.log_run(s, {"step": "evidence"})
    line = json.loads(s.runs.read_text().splitlines()[-1])
    assert line["org_id"] == "_run" and line["git_commit"] == "abc1234"
