from ti.studies.unfccc_delegates.prepare import raw_manifest as M


def test_the_manifest_lists_each_file_and_notices_a_change(tmp_path):
    (tmp_path / "a.xlsx").write_bytes(b"one")
    (tmp_path / ".DS_Store").write_bytes(b"x")
    out = M.write(tmp_path)
    assert [r["filename"] for r in out] == ["a.xlsx"] and out[0]["bytes"] == 3
    assert out[0]["url"] == "not recorded"          # unknown, not guessed
    assert M.changed(tmp_path) == []
    (tmp_path / "a.xlsx").write_bytes(b"two")
    (tmp_path / "b.xlsx").write_bytes(b"new")
    assert M.changed(tmp_path) == ["a.xlsx", "b.xlsx"]


def test_a_url_filled_in_by_hand_survives_a_rewrite(tmp_path):
    (tmp_path / "a.xlsx").write_bytes(b"one")
    M.write(tmp_path)
    f = tmp_path / M.NAME
    f.write_text(f.read_text().replace("not recorded", "https://unfccc.int/x"))
    assert M.write(tmp_path)[0]["url"] == "https://unfccc.int/x"
