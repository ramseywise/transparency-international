import pandas as pd

from analysis import non_eu_waves as W

K, S = W.KIND, W.SECTOR
RAW = pd.DataFrame([
    {"sheet": "Parties", "Nominated by": "Chad", "Home organization": "Beta Farms",
     "Functional title": "Gas Engineer", "Department": ""},
    {"sheet": "Parties", "Nominated by": "Chad", "Home organization": "Gamma Network",
     "Functional title": "Coordinator", "Department": "Youth"}])


def _orgs() -> pd.DataFrame:
    rows = []

    def add(name, step, n=1, kind="", country="Kenya"):
        rows.append({"Nominated by": country, "home_organization": name, "n_delegates": n,
                     "next_step": step, "org_kind": kind, "org_id": ""})

    add("EU body", K, n=999, country="France")                # EU: never in a wave
    for i in range(500):                                       # KIND 1-500: A, B, C
        add(f"k{i:03d}", K, n=1000 - i)
    for i in range(100):                                       # SECTOR businesses 1-100: A, B
        add(f"s{i:03d}", S, n=1000 - i, kind=W.BUSINESS)
    add("Energy Regulator", S, n=2000, kind="public_sector")   # typed non-business: none, even on top
    add("Big Co", S, n=5, kind=W.BUSINESS)                     # rest of SECTOR, business: D
    add("Ministry of Energy", S, n=5, kind="public_sector")    # rest of SECTOR, typed: none
    add("Two Delegates Ltd", K, n=2)                           # rest of KIND, 2+: D
    add("Alpha Trading", K, country="Chad")                    # 1 delegate, no word
    add("Zeta Oil", K, country="Togo")                         # 1 delegate, fossil word: first
    add("Beta Farms", K, country="Chad")                    # fossil word in title only: group 1
    add("Gamma Network", K, country="Chad")                 # no signal: group 3, F
    add("Ministry of Health", "excluded from search: non-business kind", kind="public_sector")
    return pd.DataFrame(rows)


def test_waves_a_to_c_take_the_top_of_each_queue():
    o = _orgs()
    w = W.assign(o, RAW)
    by = lambda letter: set(o.loc[w[w == letter].index, "home_organization"])
    assert by("A") == {f"k{i:03d}" for i in range(100)} | {f"s{i:03d}" for i in range(50)}
    assert by("B") == {f"k{i:03d}" for i in range(100, 250)} | {f"s{i:03d}" for i in range(50, 100)}
    assert by("C") == {f"k{i:03d}" for i in range(250, 500)}


def test_d_takes_business_and_multi_delegate_rest():
    o = _orgs()
    w = W.assign(o, RAW)
    assert set(o.loc[w[w == "D"].index, "home_organization"]) == {"Big Co", "Two Delegates Ltd"}


def test_typed_non_business_and_eu_rows_are_in_no_wave():
    o = _orgs()
    w = W.assign(o, RAW)
    assert "EU body" not in set(o.loc[w.index, "home_organization"])
    for name in ("Energy Regulator", "Ministry of Energy", "Ministry of Health"):
        idx = o.index[o["home_organization"] == name][0]
        assert w[idx] == ""


def test_e_takes_groups_1_and_2_and_f_takes_group_3():
    o = _orgs()
    e = list(W.ordered(o, "E", RAW)["home_organization"])
    f = list(W.ordered(o, "F", RAW)["home_organization"])
    assert e == ["Beta Farms", "Zeta Oil", "Alpha Trading"]   # group 1, then 2; delegation, name
    assert f == ["Gamma Network"]


def test_relevance_groups():
    assert W.relevance("NNPC Upstream") == 1                  # acronym: search priority only
    assert W.relevance("Kenya Power Company") == 1            # energy and commercial
    assert W.relevance("Ministry of Finance", "Oil and Gas Unit") == 1
    assert W.relevance("Kenya Power") == 2                    # energy alone
    assert W.relevance("Centenary Bank") == 2
    assert W.relevance("Youth Climate Network", "Coordinator") == 3
    assert W.relevance("Cooperative Society") == 3            # "co" is a word, not a prefix


def test_counts_cover_every_non_eu_row_once():
    o = _orgs()
    c = W.counts(o, RAW)
    in_waves = sum(c[k]["total"] for k in W.WAVE_NUMBER)
    assert in_waves + sum(c["not_in_a_wave"].values()) == c["non_eu"] == len(o) - 1
    assert c["D"] == {"total": 2, "kind_queue": 1, "sector_queue": 1, "business": 1,
                      "kind_2plus": 1}


def test_inputs_count_every_list_column_from_the_parties_rows():
    o = _orgs()
    raw = pd.DataFrame([
        {"sheet": s, "Nominated by": "Kenya", "Home organization": h, "Functional title": "",
         "Department": "Energy", "Relation": "", "Type of home organization": "Business",
         "Funding source": "", "Type of funding source": ""}
        for s, h in (("Parties", "Two Delegates Ltd"), ("Parties", "two delegates ltd "),
                     ("Party overflow", "Two Delegates Ltd"))])
    row = next(r for r in W.inputs(o, pd.concat([raw, RAW]).fillna(""), "D") if r["name"] == "Two Delegates Ltd")
    cols = row["list_context"]["columns"]
    assert row["list_context"]["delegates"] == 2                    # Parties rows only
    assert row["list_context"]["badges"] == {"party": 2}
    assert cols["Home organization"] == {"two delegates ltd": 2}   # never "(blank)"
    assert cols["Type of home organization"] == {"business": 2}
    assert row["other_spellings"] == ["two delegates ltd "]
    assert row["party"] == row["delegates"] == 2 and row["overflow"] == 0


def test_fossil_word_is_narrower_than_commercial_words():
    assert W.fossil_word("National Petroleum Corporation")
    assert W.fossil_word("Kenya Power")
    assert not W.fossil_word("Export Trading Company")
