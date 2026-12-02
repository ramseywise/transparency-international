import json

import pandas as pd

from analysis import business_gap_wave as B
from analysis import non_eu_waves as NE


def _final(rows):
    base = {"delegation": "X", "organisation": "", "party": "1", "overflow": "0", "delegates": "1",
            "org_kind": "business_and_commercial", "org_kind_rule": "N-BUS", "case": "",
            "next_step": NE.SECTOR}
    return pd.DataFrame([base | r for r in rows])


def test_queue_takes_unsearched_businesses_not_in_earlier_waves(tmp_path):
    (tmp_path / "wave12").mkdir()
    (tmp_path / "wave12" / "inputs.json").write_text(json.dumps(
        [{"name": "Acme Ltd", "other_spellings": ["ACME LTD."], "nominated_by": ["X"]}]))
    keys = B.queued_keys(base=tmp_path)  # wave13 missing: skipped
    f = _final([
        {"organisation": "Beta Corp", "delegates": "1"},
        {"organisation": "Gamma SA", "delegates": "3"},
        {"organisation": "Acme Ltd"},                              # in wave 12
        {"organisation": "Acme Ltd", "delegation": "Y"},           # same name, other delegation
        {"organisation": "Delta LLC", "case": "W9-0001"},          # already searched
        {"organisation": "Ministry", "org_kind": "public_sector"},  # not business
        {"organisation": "Privé", "next_step": "person search: employer"},  # description
    ])
    q = B.queue(f, keys)
    assert list(zip(q["delegation"], q["organisation"])) == [
        ("X", "Gamma SA"), ("X", "Beta Corp"), ("Y", "Acme Ltd")]
