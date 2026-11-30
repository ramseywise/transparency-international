from analysis import all_progress as A
from analysis import wave_progress as W


def test_unrun_organisations_never_enter_the_pooled_view(monkeypatch):
    fake = {1: [{"kind": "public_sector", "codebook": "0.16"}, {"kind": "not_run", "codebook": ""}],
            3: [{"kind": "not_run", "codebook": ""}]}
    monkeypatch.setattr(A, "country_test_rows", lambda: [])
    monkeypatch.setattr(A, "waves", lambda: [1, 3])
    monkeypatch.setattr(W, "rows", lambda n: fake[n])
    monkeypatch.setattr(W, "run_label", lambda n, rows: f"Wave {n}")
    out = A.all_rows()
    assert [r["kind"] for r in out] == ["public_sector"]
    assert {r["run"] for r in out} == {"Wave 1"}           # a wave with nothing classified is absent
