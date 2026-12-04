from analysis import all_progress as A
from analysis import wave_progress as W


def test_unrun_organisations_never_enter_the_pooled_view(monkeypatch):
    fake = {1: [{"kind": "public_sector", "codebook": "0.16"}, {"kind": "not_run", "codebook": ""}],
            3: [{"kind": "not_run", "codebook": ""}]}
    monkeypatch.setattr(A, "country_test_rows", lambda: [])
    monkeypatch.setattr(A, "waves", lambda: [1, 3])
    monkeypatch.setattr(W, "rows", lambda n: fake[n])
    monkeypatch.setattr(W, "run_label", lambda n, rows: f"Wave {n}")
    monkeypatch.setattr(A, "deleted_wave_rows", lambda: [])
    out = A.all_rows()
    assert [r["kind"] for r in out] == ["public_sector"]
    assert {r["run"] for r in out} == {"Wave 1"}           # a wave with nothing classified is absent


def test_deleted_wave_organisations_join_the_pooled_view_once(monkeypatch):
    """A wave whose folder is gone from disk still contributes its snapshot-only rows to
    all_rows(), each labelled so it is clearly not a live result (decisions.md row 347)."""
    deleted = [{"case": "W6-001", "kind": "unknown", "run": "Wave 6 (deleted folder, snapshot only)"}]
    monkeypatch.setattr(A, "country_test_rows", lambda: [])
    monkeypatch.setattr(A, "waves", lambda: [])
    monkeypatch.setattr(A, "deleted_wave_rows", lambda: deleted)
    out = A.all_rows()
    assert out == deleted


def test_deleted_wave_rows_reuses_only_kind_and_fossil(monkeypatch, tmp_path):
    """Per rule 3, a deleted wave's tiers/business_type/sector columns are left unknown rather
    than guessed from the snapshot; only kind and the fossil result are trusted enough to reuse."""
    snapshot = tmp_path / "snapshot.json"
    snapshot.write_text(__import__("json").dumps({"organisations": [
        {"case": "W9-001", "wave": 9, "kind": {"label": "business and commercial"},
         "fossil": {"result": "tier"}, "codebook_version": "0.18",
         "matched_entity": "Acme Oil", "delegations": ["Testland"]},
    ]}))
    monkeypatch.setattr(A, "SNAPSHOT", snapshot)
    monkeypatch.setattr(A, "waves", lambda: [1])      # wave 9 is not on disk
    monkeypatch.setattr(A, "_org_counts", lambda: {})
    out = A.deleted_wave_rows()
    assert len(out) == 1
    row = out[0]
    assert row["kind"] == "business_and_commercial"
    assert row["fossil"] == "tier:established"
    assert row["tiers_strict"] == "" and row["business_type"] == ""
    assert "not reconstructed" in row["fossil_unknown_reason"]


def test_country_test_rows_falls_back_when_the_folder_is_gone(monkeypatch, tmp_path):
    """A country-test folder deleted from disk (2026-12-03) falls back to the published
    organisation table rather than crashing all_progress.main(); unlike a deleted wave, the
    snapshot never held these cases, so only kind_final/fossil_final are trusted."""
    org_table = tmp_path / "organisations_PROVISIONAL.csv"
    org_table.write_text(
        "delegation,case,organisation,codebook_version,delegates,party,overflow,"
        "kind_final,fossil_final\n"
        "Germany,DE-001,BMUKN,0.23,73,47,26,public_sector,\n"
        "France,FR-001,Other,0.23,5,5,0,business_and_commercial,tier\n")
    monkeypatch.setattr(A, "ORG_TABLE", org_table)
    out = A.deleted_country_test_rows("Germany")
    assert len(out) == 1
    row = out[0]
    assert row["case"] == "DE-001" and row["kind"] == "public_sector"
    assert row["fossil"] == "unknown"
    assert row["delegates"] == 73
    assert "not reconstructed" in row["fossil_unknown_reason"]


def test_country_test_rows_uses_live_folder_when_present(monkeypatch):
    """A country-test folder still on disk is read normally; the fallback is never consulted."""
    monkeypatch.setattr(A, "COUNTRY_TESTS", ())
    monkeypatch.setattr(A, "deleted_country_test_rows", lambda c: [{"should": "not run"}])
    assert A.country_test_rows() == []
