from analysis import fossil_unknown_rules as F


def row(**kw):
    base = {"kind_final": "business_and_commercial", "fossil_final": "unknown",
            "sector_final": "unknown", "org_onepass_sector": "", "org_fossil_proposed": ""}
    return {**base, **kw}


def result(**kw):
    return F.propose(row(**kw))[0]


def test_nothing_described_stays_unknown():
    assert result() == F.UNKNOWN
    assert result(org_onepass_sector="unknown") == F.UNKNOWN


def test_earlier_candidates_are_kept():
    assert result(org_fossil_proposed="none found") == F.NEITHER
    got = F.propose(row(org_fossil_proposed="tier: tier_1 (candidate)",
                        org_fossil_proposed_rule="R-T1"))
    assert got == (F.CANDIDATE, "1 earlier rule R-T1")


def test_a_fossil_sector_group_is_never_neither():
    for g in ("B06", "B06.1", "C19", "H49.5", "D35.2"):
        assert result(sector_final=g, org_onepass_sector="management consulting") == F.CONFIRM, g


def test_professional_services_and_finance_have_their_own_line():
    assert result(org_onepass_sector="law firm") == F.PROFESSIONAL
    assert result(sector_final="70.2") == F.PROFESSIONAL
    assert result(org_onepass_sector="commercial bank") == F.FINANCE
    assert result(sector_final="64-66") == F.FINANCE


def test_fossil_words_in_the_text_go_to_confirm_before_anything_else():
    assert result(org_onepass_sector="consulting for oil and gas companies") == F.CONFIRM
    assert result(sector_final="70.2", org_onepass_sector="petrochemicals") == F.CONFIRM
    assert result(org_onepass_sector="electricity generation") == F.POWER


def test_other_groups():
    assert result(org_onepass_sector="solar panel installer") == F.RENEWABLE
    assert result(org_onepass_sector="cement manufacturer") == F.INDUSTRY
    assert result(org_onepass_sector="chamber of commerce") == F.ASSOC
    assert result(org_onepass_sector="software development") == F.NEITHER
    assert result(sector_final="61-63") == F.NEITHER
    assert result(sector_final="holding") == F.CONFIRM


def test_every_result_has_a_line():
    for r in (F.NEITHER, F.PROFESSIONAL, F.FINANCE, F.ASSOC, F.INDUSTRY, F.RENEWABLE,
              F.CONFIRM, F.POWER, F.GRID, F.CANDIDATE, F.UNKNOWN):
        assert r in F.LINE


def test_activity_group_only_where_the_sector_is_unknown():
    assert F.activity_group(row(org_onepass_sector="law firm")).startswith("professional")
    assert F.activity_group(row(sector_final="69.1", org_onepass_sector="law firm")) == ""
    assert F.activity_group(row()) == ""


def test_only_businesses_with_the_strict_label_unknown_are_read():
    rows = [row(), row(kind_final="media"), row(fossil_final="none found")]
    assert len(F.unknown_businesses(rows)) == 1


def test_a_second_lookup_with_a_checked_quote_comes_first():
    r = row(org_onepass_sector="law firm")
    assert F.propose(r, {"fossil": "tier_1"}) == (F.CANDIDATE, "0 second look-up: tier_1")
    assert F.propose(r, {"fossil": "none_found"})[0] == F.NEITHER
    assert F.propose(r, {"fossil": "unknown"})[0] == F.PROFESSIONAL


def test_only_second_lookups_with_the_quote_on_the_page_are_read(tmp_path):
    import json
    for k, check in (("a", "quote on page"), ("b", "quote not on page"), ("c", "")):
        (tmp_path / f"{k}.json").write_text(json.dumps({"key": k, "check": check}))
    assert set(F.second_lookups(str(tmp_path / "*.json"))) == {"a"}


def test_strict_lines():
    assert F.strict_line("one pass: none found") == "evidence of neither"
    assert F.strict_line("tier: tier_2A") == "fossil tier (strict label)"
    assert F.strict_line("outside model: tier_1 (unverified)") == "tier from an outside model, unverified"
