from analysis import person_search as PS
from analysis import person_search_unresolved as PU


def test_prompt_gives_listed_org_as_a_clue_and_keeps_the_rules():
    p = PU.prompt_text()
    assert "listed_org" in p and "never as the answer" in p
    assert "gave no organisation" not in p and "Türkiye is the host country" not in p
    # the rest of the main prompt (output columns, acceptance rules) is unchanged
    tail = PS.PROMPT[PS.PROMPT.index("INPUT columns"):].replace(
        "| department | delegation", "| department | listed_org | delegation")
    assert p.endswith(tail)
    p.format(conf=PS.CONFERENCE, cols=",".join(PS.COLS))


def test_batch_ids_match_the_import_pattern():
    assert PS.ROW_ID.match("U01-07")
