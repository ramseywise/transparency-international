from analysis.evidence_fixes import fix_fossil_search, fix_i7, fix_identity


def test_fossil_search_without_queries_becomes_not_searched():
    rec = {"fossil_search": {"queries": [], "result": "no mention found"}}
    assert fix_fossil_search(rec)
    assert rec["fossil_search"] == {"queries": [], "result": "not searched",
                                    "result_finder": "no mention found"}
    assert not fix_fossil_search(rec)  # idempotent


def test_fossil_search_with_queries_unchanged():
    rec = {"fossil_search": {"queries": ["x oil"], "result": "no mention found"}}
    assert not fix_fossil_search(rec)
    assert rec["fossil_search"]["result"] == "no mention found"


def test_fossil_search_null_result_fixed():
    rec = {"fossil_search": {"queries": [], "result": None}}
    assert fix_fossil_search(rec) and rec["fossil_search"]["result"] == "not searched"


def test_confident_on_news_alone_downgraded():
    rec = {"status": "confident", "status_reason": None,
           "evidence": [{"level": 4, "source_type": "independent", "source_url": "https://news.example/a"}]}
    assert fix_identity(rec)
    assert rec["status"] == "uncertain" and rec["status_reason"] == "match in doubt"
    assert rec["status_finder"] == "confident"
    assert not fix_identity(rec)


def test_confident_kept_for_own_site_encyclopaedia_register_or_level_3():
    for item in ({"level": 5, "source_type": "self-description", "source_url": "https://body.example"},
                 {"level": 5, "source_type": "independent", "source_url": "https://en.wikipedia.org/wiki/X"},
                 {"level": 4, "source_type": "registry", "source_url": "https://reg.example"},
                 {"level": 3, "source_type": "independent", "source_url": "https://x.example"}):
        rec = {"status": "confident", "evidence": [item]}
        assert not fix_identity(rec) and rec["status"] == "confident"


def test_other_statuses_untouched():
    rec = {"status": "abstained", "evidence": []}
    assert not fix_identity(rec) and rec["status"] == "abstained"


def test_i7_sets_listed_values_keeps_finder_values():
    rec = {"status": "abstained", "status_reason": "could be several entities"}
    assert fix_i7(rec, {"status_reason": "not an organisation"})
    assert rec["status_reason"] == "not an organisation"
    assert rec["status_reason_finder"] == "could be several entities"
    assert not fix_i7(rec, {"status_reason": "x"})  # idempotent
    assert not fix_i7({"status": "confident"}, None)
