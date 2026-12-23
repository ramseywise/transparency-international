from ti.studies.unfccc_delegates.lookups.final_new_orgs import split_batch


def test_single_words_held_and_saved_keys_are_not_sent(tmp_path):
    rows = [
        {"key": k, "organisation": o}
        for k, o in [
            ("a", "Example Institute"),
            ("b", "ABC"),
            ("c", "Held Body"),
            ("d", "Saved Body"),
        ]
    ]
    (tmp_path / "d.json").write_text("{}")
    p = split_batch(rows, {"c"}, tmp_path)
    assert [r["key"] for r in p["todo"]] == ["a"]
    assert [r["key"] for r in p["one_word"]] == ["b"]
