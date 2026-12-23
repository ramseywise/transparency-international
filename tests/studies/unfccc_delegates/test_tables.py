"""The shared table names and reader: one place for every path, one way to read a table."""

from ti import layout
from ti.studies.unfccc_delegates import tables


def test_every_table_is_inside_the_data_folder_and_absolute():
    for p in (
        tables.RAW,
        tables.CLEANED,
        tables.ORGS_CLEANED,
        tables.ADMITTED,
        tables.WITH_REFERENCES,
        tables.WORKING,
        tables.EVIDENCE,
        tables.DELEGATES,
        tables.ORGANISATIONS,
    ):
        assert p.is_absolute()
        assert layout.STUDY / "data" in p.parents


def test_the_tables_that_name_people_are_all_listed():
    assert tables.DELEGATES in tables.NAMES_PEOPLE
    assert tables.ORGANISATIONS not in tables.NAMES_PEOPLE


def test_read_keeps_text_as_text_and_drops_the_byte_order_mark(tmp_path):
    f = tmp_path / "t.csv"
    f.write_bytes("\ufeffcode,name\n007,\n".encode())
    d = tables.read(f)
    assert list(d.columns) == ["code", "name"]
    assert d.loc[0, "code"] == "007"
    assert d["name"].isna().all()


def test_read_with_blanks_gives_empty_text_not_missing(tmp_path):
    f = tmp_path / "t.csv"
    f.write_text("code,name\n1,\n")
    assert tables.read(f, blanks=True).loc[0, "name"] == ""
