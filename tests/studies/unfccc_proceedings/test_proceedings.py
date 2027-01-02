"""Part two: collecting, reading, splitting and comparing session documents. No network: the
site is replaced by a small made-up index and made-up files."""

import csv
import gzip
import json

import httpx
import pandas as pd
import pymupdf
import pytest

from ti.studies.unfccc_proceedings import brackets, collect, diff, extract, segment

INDEX = {
    "dumpedAt": "2026-12-08T22:41:19+00:00",
    "documentMetadata": [
        {
            "id": 1,
            "title": "Finance text",
            "portal": "codoc",
            "symbol": "DT.X.1",
            "version": 1.0,
            "codocMainItemId": "77",
            "session": {"title": "COP 31"},
            "documentType": {"title": "draft text"},
            "bodies": [{"title": "COP"}],
            "publicationDate": "2026-11-10T10:00:00+00:00",
            "attachments": {"en": {"filename": "a v1.pdf"}, "fr": {"filename": "a_v1_F.pdf"}},
        },
        {
            "id": 2,
            "title": "Finance text",
            "portal": "codoc",
            "symbol": "DT.X.2",
            "version": 2.0,
            "codocMainItemId": "77",
            "session": {"title": "COP 31"},
            "documentType": {"title": "draft text"},
            "publicationDate": "2026-11-12T10:00:00+00:00",
            "attachments": {"en": {"filename": "a_v2.pdf"}},
        },
        {
            "id": 3,
            "title": "A submission",
            "portal": "ses",
            "organizationName": "Ghana",
            "submittingCountry": [{"title": "Ghana"}],
            "contactName": "A Person",
            "contactEmail": "a.person@example.org",
            "contactPhone": "+1 555",
            "submitterName": "A Person",
            "submissionOverview": "Written by A Person.",
            "attachments": {"en": {"filename": "../../escape.pdf"}},
        },
        {
            "id": 4,
            "title": "Withdrawn",
            "portal": "codoc",
            "unpublished": "2026-11-19T05:00:00+00:00",
            "codocMainItemId": "78",
            "attachments": {},
        },
    ],
}


def make_pdf(paragraphs: list[str]) -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    y = 72
    for p in paragraphs:
        page.insert_text((72, y), p, fontsize=10)
        y += 14
    page.insert_text((72, y + 20), "1 A footnote in small type.", fontsize=7)
    return doc.tobytes()


V1 = [
    "Draft text on finance",
    "1.",
    "The COP welcomes the report.",
    "2.",
    "Option 1 [The COP notes [with concern] the gap.]",
    "Option 2 [No text.]",
    "3.",
    "The COP requests the secretariat to report.",
]
V2 = [
    "Draft text on finance",
    "1.",
    "The COP welcomes the report.",
    "2.",
    "The COP notes the gap in funding.",
    "3.",
    "The COP requests the secretariat to report.",
    "4.",
    "The COP decides to continue next year.",
]


@pytest.fixture
def site():
    files = {
        "/documents/1/files/en/a%20v1.pdf": make_pdf(V1),
        "/documents/2/files/en/a_v2.pdf": make_pdf(V2),
    }
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.url.raw_path.decode())
        assert request.headers["user-agent"] == collect.USER_AGENT
        if request.url.path == "/documents/metadata/all":
            return httpx.Response(
                200, stream=httpx.ByteStream(gzip.compress(json.dumps(INDEX).encode()))
            )
        body = files.get(request.url.raw_path.decode())
        return httpx.Response(200, stream=httpx.ByteStream(body)) if body else httpx.Response(404)

    client = httpx.Client(
        transport=httpx.MockTransport(handler), headers={"User-Agent": collect.USER_AGENT}
    )
    return client, seen


def test_index_is_read_compressed_or_plain():
    raw = json.dumps(INDEX).encode()
    assert collect.read_index(raw) == collect.read_index(gzip.compress(raw)) == INDEX


def test_plan_keeps_english_and_refuses_a_path_as_a_file_name():
    items = collect.plan(INDEX["documentMetadata"])
    assert [(i["id"], i["status"]) for i in items] == [
        (1, "planned"),
        (2, "planned"),
        (3, "unsafe name"),
    ]
    assert items[0]["url"] == "https://docs.unfccc.int/documents/1/files/en/a%20v1.pdf"
    assert items[2]["url"] == "" and items[2]["path"] == ""
    assert len(collect.plan(INDEX["documentMetadata"], languages=("en", "fr"))) == 4


def test_collect_downloads_once_and_keeps_contact_details_out(tmp_path, site):
    client, seen = site
    first = collect.collect(tmp_path, client=client, delay=0, day="2026-12-09")
    assert (first["downloaded"], first["held"], first["unsafe name"], first["failed"]) == (
        2,
        0,
        1,
        0,
    )
    raw = tmp_path / "data/raw/proceedings"
    assert (raw / "unfccc-index/2026-12-09/all.json.gz").exists()
    assert (raw / "unfccc-docs/1/en/a v1.pdf").read_bytes().startswith(b"%PDF")
    assert not list(tmp_path.rglob("escape.pdf"))
    manifest = list(csv.DictReader((raw / "manifest.csv").open()))
    assert [m["status"] for m in manifest] == ["downloaded", "downloaded", "unsafe name"]
    assert len(manifest[0]["sha256"]) == 64

    docs = pd.read_parquet(tmp_path / "data/processed/proceedings/documents.parquet")
    assert len(docs) == 4 and docs.loc[docs["id"] == 3, "submitting_country"].item() == "Ghana"
    assert docs.loc[docs["id"] == 1, "file_en"].item() == "unfccc-docs/1/en/a v1.pdf"
    everything = docs.to_csv()
    assert (
        "Person" not in everything and "example.org" not in everything and "555" not in everything
    )
    assert not [c for c in docs.columns if "contact" in c.lower() or "submitter" in c.lower()]

    n = len(seen)
    second = collect.collect(tmp_path, client=client, delay=0, day="2026-12-09")
    assert (second["downloaded"], second["held"]) == (0, 2)
    assert len(seen) == n + 1  # only the index was asked for again


def test_a_failed_download_is_logged_not_saved(tmp_path):
    def handler(request):
        if request.url.path == "/documents/metadata/all":
            return httpx.Response(200, stream=httpx.ByteStream(json.dumps(INDEX).encode()))
        return httpx.Response(403)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    out = collect.collect(tmp_path, client=client, delay=0, day="2026-12-09")
    assert out["failed"] == 2 and out["downloaded"] == 0
    assert not (tmp_path / "data/raw/proceedings/unfccc-docs").exists()
    rows = list(csv.DictReader((tmp_path / "data/raw/proceedings/manifest.csv").open()))
    assert rows[0]["status"] == "failed: HTTP 403"


CHALLENGE = (
    b'<html><head><META NAME="robots" CONTENT="noindex,nofollow"><script '
    b'src="/_Incapsula_Resource?SWJIYLWA=1"></script></head><body>Request unsuccessful. '
    b"Incapsula incident ID: 0-0</body></html>"
)
RAW = "data/" + "raw/proceedings"


def serving(bodies, index=INDEX):
    """A client whose site answers 200 with the given body for every document address."""
    asked = []

    def handler(request):
        asked.append(str(request.url))
        if request.url.path == "/documents/metadata/all":
            return httpx.Response(200, stream=httpx.ByteStream(json.dumps(index).encode()))
        for part, body in bodies.items():
            if part in str(request.url):
                return httpx.Response(200, stream=httpx.ByteStream(body))
        return httpx.Response(404)

    return httpx.Client(transport=httpx.MockTransport(handler)), asked


def test_a_challenge_page_is_refused_not_saved_as_the_document(tmp_path):
    client, asked = serving({"/files/en/": CHALLENGE})
    out = collect.collect(tmp_path, client=client, delay=0, day="2026-12-09")
    assert (out["refused_wrong_type"], out["downloaded"], out["failed"]) == (2, 0, 0)
    raw = tmp_path / RAW
    assert not (raw / "unfccc-docs").exists(), "the challenge page was saved"
    rows = list(csv.DictReader((raw / "manifest.csv").open()))
    assert rows[0]["status"] == "refused: not a pdf file (a web page)" and rows[0]["sha256"] == ""
    # nothing was saved, so the next run asks again
    n = len(asked)
    collect.collect(tmp_path, client=client, delay=0, day="2026-12-10")
    assert len(asked) == n + 3


def test_a_challenge_page_already_held_is_reported_and_not_passed_on(tmp_path):
    bad = tmp_path / RAW / "unfccc-docs/1/en/a v1.pdf"
    bad.parent.mkdir(parents=True)
    bad.write_bytes(CHALLENGE)
    client, _ = serving({"/files/en/": make_pdf(V2)})
    out = collect.collect(tmp_path, client=client, delay=0, day="2026-12-09")
    assert out["held_wrong_type"] == ["unfccc-docs/1/en/a v1.pdf"]
    assert bad.read_bytes() == CHALLENGE  # a raw file is never changed
    docs = pd.read_parquet(tmp_path / "data/processed/proceedings/documents.parquet")
    assert docs.loc[docs["id"] == 1, "file_en"].item() == ""


def test_the_type_check_goes_by_the_file_name():
    assert collect.wrong_type(b"%PDF-1.7", "a.pdf") == ""
    assert collect.wrong_type(b"\xef\xbb\xbf\n%PDF-1.4", "a.PDF") == ""
    assert collect.wrong_type(b"PK\x03\x04rest", "a.docx") == ""
    assert (
        collect.wrong_type(b"%PDF-1.7", "a.docx")
        == "refused: not a docx file (another kind of file)"
    )
    assert (
        collect.wrong_type(b"  <!DOCTYPE html>", "a.odt") == "refused: not a odt file (a web page)"
    )
    assert collect.wrong_type(b"anything", "a.odt") == ""


WITH_SYMBOLS = {
    "dumpedAt": "2026-12-08T22:41:19+00:00",
    "documentMetadata": [
        {"id": 5, "symbol": "FCCC/CP/2026/L.1", "attachments": {}},
        {"id": 6, "symbol": "FCCC/CP/2026/L.2", "attachments": {"fr": {"filename": "f.pdf"}}},
        {"id": 7, "symbol": "", "attachments": {}},
        {"id": 8, "symbol": "FCCC/CP/2026/L.3", "attachments": {"en": {"filename": "e.pdf"}}},
    ],
}


def test_the_second_route_is_off_unless_asked_for_and_names_its_source(tmp_path):
    client, asked = serving({"L.1": make_pdf(V1), "/files/en/": make_pdf(V2)}, WITH_SYMBOLS)
    collect.collect(tmp_path, client=client, delay=0, day="2026-12-09")
    assert not [u for u in asked if "documents.un.org" in u]

    out = collect.collect(tmp_path, client=client, delay=0, day="2026-12-09", ods=True)
    assert (out["downloaded"], out["failed"], out["held"]) == (1, 1, 1)
    assert "https://documents.un.org/api/symbol/access?s=FCCC%2FCP%2F2026%2FL.1&l=en&t=pdf" in asked
    raw = tmp_path / RAW
    assert (raw / "ods/5/en/FCCC_CP_2026_L.1.pdf").read_bytes().startswith(b"%PDF")
    rows = list(csv.DictReader((raw / "manifest.csv").open()))
    assert [(r["id"], r["source"]) for r in rows] == [
        ("8", "unfccc-index"),
        ("5", "ods"),
        ("6", "ods"),
    ]
    assert all(r["terms"].startswith("not read") and r["attribution"] for r in rows)
    docs = pd.read_parquet(tmp_path / "data/processed/proceedings/documents.parquet")
    assert docs.loc[docs["id"] == 5, "file_en"].item() == "ods/5/en/FCCC_CP_2026_L.1.pdf"


def test_a_manifest_with_the_earlier_columns_is_left_as_it_is(tmp_path, site):
    raw = tmp_path / RAW
    raw.mkdir(parents=True)
    old = (
        "id,language,filename,url,date,status,bytes,sha256,path\n"
        "9,en,old.pdf,https://docs.unfccc.int/documents/9/files/en/old.pdf,2026-12-01,downloaded,"
        "10,abc,unfccc-docs/9/en/old.pdf\n"
    )
    (raw / "manifest.csv").write_text(old, encoding="utf-8")
    client, _ = site
    collect.collect(tmp_path, client=client, delay=0, day="2026-12-09")
    assert (raw / "manifest.csv").read_text(encoding="utf-8") == old
    assert collect._header(raw / "manifest-2.csv") == collect.MANIFEST_COLUMNS
    every = pd.read_csv(tmp_path / "data/processed/proceedings/downloads.csv")
    assert list(every["id"]) == [9, 1, 2, 3]
    assert list(every["source"].fillna("")) == ["unfccc-index", "unfccc-index", "unfccc-index", ""]
    assert every.loc[0, "attribution"] == collect.SOURCES["unfccc-index"]["attribution"]


def test_the_probe_counts_both_routes_and_saves_no_document(tmp_path):
    page = b"<!doctype html><html><a href='/documents/5/files/en/x.pdf'>English</a></html>"
    client, asked = serving(
        {"s=FCCC%2FCP%2F2026%2FL.1": make_pdf(V1), "L.2": CHALLENGE, "/documents/5": page},
        WITH_SYMBOLS,
    )
    index = tmp_path / "index.json"
    index.write_text(json.dumps(WITH_SYMBOLS), encoding="utf-8")
    out = collect.probe(
        tmp_path, client=client, delay=0, index_file=index, day="2026-12-09", ods=True
    )
    assert out["records_with_a_symbol_and_no_english_file"] == 2
    assert (out["ods_returned_a_pdf"], out["ods_hit_rate"]) == (1, 0.5)
    assert (out["landing_pages_opened"], out["landing_pages_with_an_english_file"]) == (1, 1)
    assert len(asked) == 4 and not (tmp_path / "data" / "raw").exists()
    rows = pd.read_csv(tmp_path / "data/processed/proceedings/route-probe.csv")
    assert list(rows.columns) == collect.PROBE_COLUMNS and list(rows["ods_status"]) == [200, 200]
    assert list(rows["ods_is_pdf"]) == [True, False]


def test_the_official_document_system_is_not_asked_unless_told_to(tmp_path):
    """Its robots file forbids automated access to the route's address (read 2026-12-26)."""
    from ti.studies.unfccc_proceedings import __main__ as cli

    client, asked = serving({"/documents/5": b"<!doctype html><html></html>"}, WITH_SYMBOLS)
    index = tmp_path / "index.json"
    index.write_text(json.dumps(WITH_SYMBOLS), encoding="utf-8")
    out = collect.probe(tmp_path, client=client, delay=0, index_file=index, day="2026-12-09")
    assert len(asked) == 2 and not any("documents.un.org" in str(u) for u in asked)
    assert out["ods_hit_rate"] is None and out["ods"].startswith("not asked")
    rows = pd.read_csv(tmp_path / "data/processed/proceedings/route-probe.csv")
    assert rows["ods_status"].isna().all() and rows["ods_is_pdf"].isna().all()  # not "no file"
    with pytest.raises(SystemExit, match="robots.txt"):
        cli.main(["collect", "--ods", "--study", str(tmp_path)])


def test_extract_flags_footnotes_and_keeps_the_page():
    lines = extract.pdf_lines(make_pdf(V1))
    assert [ln["text"] for ln in lines if not ln["small"]] == V1
    assert [ln["text"] for ln in lines if ln["small"]] == ["1 A footnote in small type."]
    assert {ln["page"] for ln in lines} == {1}


def as_lines(texts):
    return [{"page": 1, "text": t, "small": False} for t in texts]


def test_segment_paragraphs_options_and_brackets():
    rows = segment.segment(as_lines(V1) + [{"page": 1, "text": "1 A footnote.", "small": True}])
    top = [(r["kind"], r["label"]) for r in rows if r["kind"] != "bracket"]
    assert top == [
        ("unnumbered", ""),
        ("paragraph", "1"),
        ("paragraph", "2"),
        ("option", "2 / Option 1"),
        ("option", "2 / Option 2"),
        ("paragraph", "3"),
    ]
    opt1 = next(r for r in rows if r["label"] == "2 / Option 1")
    assert opt1["n_brackets"] == 2 and opt1["balanced"]
    inner = [r for r in rows if r["kind"] == "bracket" and r["parent"] == opt1["seg"]]
    assert [(b["depth"], b["text"]) for b in inner] == [
        (1, "The COP notes [with concern] the gap."),
        (2, "with concern"),
    ]
    assert opt1["parent"] == next(r["seg"] for r in rows if r["label"] == "2")
    assert "footnote" not in " ".join(r["text"] for r in rows)


def test_segment_same_line_numbers_and_unbalanced_brackets():
    rows = segment.segment(
        as_lines(
            [
                "12 bis. [Urges Parties to act",
                "in 2026 and beyond.",
                "FCCC/CP/2026/L.5",
                "3",
                "13. Decides to meet again.",
            ]
        )
    )
    assert [(r["label"], r["text"]) for r in rows] == [
        ("12 bis", "[Urges Parties to act in 2026 and beyond."),
        ("13", "Decides to meet again."),
    ]
    assert rows[0]["balanced"] is False


def test_a_year_at_the_start_of_a_line_is_not_a_paragraph():
    rows = segment.segment(
        as_lines(
            [
                "1.",
                "The SBI noted the reports due by 31 December",
                "2026. the secretariat will follow up.",
            ]
        )
    )
    assert [r["label"] for r in rows] == ["1"]


def test_align_finds_modified_added_removed():
    old = [r for r in segment.segment(as_lines(V1)) if r["kind"] != "bracket"]
    new = [r for r in segment.segment(as_lines(V2)) if r["kind"] != "bracket"]
    rows = diff.align(old, new)
    got = [(r["change"], r["from_label"], r["to_label"]) for r in rows]
    assert ("unchanged", "1", "1") in got and ("unchanged", "3", "3") in got
    assert ("added", "", "4") in got
    assert ("removed", "2 / Option 2", "") in got
    mod = next(r for r in rows if r["change"] == "modified" and r["from_label"] == "2 / Option 1")
    assert mod["to_label"] == "2" and mod["from_brackets"] == 2 and mod["to_brackets"] == 0
    assert "with concern" in mod["words_removed"] and "in funding." in mod["words_added"]


def units(texts):
    return [r for r in segment.segment(as_lines(texts)) if r["kind"] != "bracket"]


def test_a_paragraph_that_changes_place_is_moved_not_removed_and_added():
    first = "The COP welcomes the report of the Standing Committee on Finance."
    second = "The COP requests the secretariat to prepare a synthesis report by June."
    third = "The COP decides to convene a workshop on adaptation finance next year."
    old = units(["1.", first, "2.", second, "3.", third])
    # paragraph 3 now stands first, with one word changed; the other two follow in their old order
    new = units(["1.", third.replace("next year", "in 2027"), "2.", first, "3.", second])
    rows = diff.align(old, new)
    got = {(r["change"], r["from_label"], r["to_label"]) for r in rows}
    assert got == {("unchanged", "1", "2"), ("unchanged", "2", "3"), ("moved", "3", "1")}
    moved = next(r for r in rows if r["change"] == "moved")
    assert moved["words_removed"] == "next year." and moved["words_added"] == "in 2027."
    assert (moved["from_seg"], moved["to_seg"]) == (old[2]["seg"], new[0]["seg"])


def test_the_same_words_under_another_number_are_renumbered():
    first = "The COP welcomes the report of the Standing Committee on Finance."
    second = "The COP requests the secretariat to prepare a synthesis report by June."
    rows = diff.align(units(["1.", first, "2.", second]), units(["1.", second, "2.", first]))
    assert sorted(r["change"] for r in rows) == ["renumbered", "unchanged"]
    assert all(r["words_removed"] == "" for r in rows)


def test_unlike_leftovers_stay_removed_and_added():
    rows = diff.align(
        units(["1.", "The COP welcomes the report."]),
        units(["1.", "Parties shall submit national plans by 2030."]),
    )
    assert sorted(r["change"] for r in rows) == ["added", "removed"]


def test_each_bracket_has_a_fate_in_the_next_version():
    old = (
        "Parties [shall] [should] report [as appropriate] on [new and additional] finance "
        "[in the light of national circumstances]."
    )
    new = "Parties shall report [as appropriate] on new and scaled-up finance."
    got = {b["text"]: b for b in brackets.bracket_fates(old, new)}
    assert got["shall"]["fate"] == "lifted"
    assert got["should"]["fate"] == "deleted"
    assert got["as appropriate"]["fate"] == "still bracketed"
    assert got["new and additional"]["fate"] == "lifted and reworded"
    assert (got["new and additional"]["words"], got["new and additional"]["words_kept"]) == (3, 2)
    assert got["in the light of national circumstances"]["fate"] == "deleted"
    assert {b["fate"] for b in brackets.bracket_fates(old, None)} == {"deleted"}


def test_nested_brackets_are_numbered_as_the_segments_are():
    text = "The COP [notes [with concern] the gap] and [decides]."
    rows = segment.segment(as_lines(["1.", text]))
    by_label = {r["label"]: r["text"] for r in rows if r["kind"] == "bracket"}
    fates = brackets.fates(units(["1.", text]), units(["1.", text]), [])
    assert fates and all(f["fate"] == "deleted" for f in fates)  # nothing paired: nothing kept
    assert {f["label"]: f["text"] for f in fates} == by_label


def test_the_bracket_table_reports_words_not_strength():
    old, new = units(V1), units(V2)
    rows = brackets.fates(old, new, diff.align(old, new))
    got = {r["label"]: r for r in rows}
    assert got["2 / Option 1"]["fate"] == "kept" and got["2 / Option 1"]["to_label"] == "2"
    assert got["2 / Option 2"]["fate"] == "deleted"
    assert got["2 / Option 1 / [1]"]["fate"] == "lifted and reworded"
    assert got["2 / Option 1 / [2]"]["fate"] == "deleted"
    assert set(rows[0]) == set(brackets.COLUMNS)
    assert not [c for c in brackets.COLUMNS if "strength" in c or "score" in c]
    assert brackets.MATCH == diff.MATCH


def test_modals_and_qualifiers_are_counted_as_whole_words():
    text = "Parties shall, as appropriate, and [may] report; the marshall mayor shall not."
    assert brackets.counts(text, brackets.MODALS) == "shall 2; may 1"
    assert brackets.counts(text, brackets.QUALIFIERS) == "as appropriate 1"


def test_a_bracket_is_held_since_the_first_version_that_carries_it_without_a_gap(tmp_path):
    out = tmp_path / "data/processed/proceedings"
    out.mkdir(parents=True)
    texts = {
        1: "Parties [shall] report.",
        2: "Parties [shall] report [annually].",
        3: "Parties [shall] report [annually] to the COP.",
        4: "Parties shall report annually to the COP.",
    }
    pd.DataFrame(
        [
            {
                "id": i,
                "codocMainItemId": "9",
                "version": float(i),
                "publicationDate": f"2026-11-1{i}",
                "symbol": f"DT.{i}",
                "title": "t",
                "session": "COP 31",
                "unpublished": None,
            }
            for i in texts
        ]
    ).to_parquet(out / "documents.parquet", index=False)
    rows = [{"id": i, **r} for i, t in texts.items() for r in segment.segment(as_lines(["1.", t]))]
    pd.DataFrame(rows, columns=segment.COLUMNS).to_parquet(out / "segments.parquet", index=False)
    diff.run(tmp_path)
    bf = pd.read_parquet(out / "bracket-fates.parquet")
    last = bf[bf["from_id"] == 3].set_index("text")
    assert last.loc["shall", "held_since_id"] == 1 and last.loc["annually", "held_since_id"] == 2
    assert set(last["fate"]) == {"lifted"}
    assert set(bf["word_lists"]) == {brackets.LISTS_STATUS}


def frames(root):
    """Every table the four steps write, with the columns that record when it was made left out."""
    out = {}
    for f in sorted((root / "data/processed/proceedings").iterdir()):
        # the spreadsheets are copies; downloads.csv is the log of attempts, which grows by design
        if f.suffix == ".xlsx" or f.name == "downloads.csv":
            continue
        df = pd.read_parquet(f) if f.suffix == ".parquet" else pd.read_csv(f)
        out[f.name] = df.drop(columns=[c for c in ("index_date", "date") if c in df.columns])
    return out


def test_running_the_four_steps_twice_gives_the_same_tables(tmp_path, site):
    client, _ = site

    def run(day):
        collect.collect(tmp_path, client=client, delay=0, day=day)
        extract.run(tmp_path)
        segment.run(tmp_path)
        diff.run(tmp_path)
        return frames(tmp_path)

    first, second = run("2026-12-09"), run("2026-12-10")
    assert set(first) == set(second) and len(first) >= 5
    for name, df in first.items():
        pd.testing.assert_frame_equal(df, second[name], obj=name)
    seg = first["segments.parquet"]
    assert not seg.duplicated(["id", "seg"]).any(), "a unit id is used twice"
    assert seg["seg"].gt(0).all()
    ch = first["changes.parquet"]
    assert set(zip(ch["from_id"], ch["from_seg"], strict=True)) - {(1, 0)} <= set(
        zip(seg["id"], seg["seg"], strict=True)
    )


def test_the_four_steps_run_end_to_end(tmp_path, site):
    client, _ = site
    collect.collect(tmp_path, client=client, delay=0, day="2026-12-09")
    assert extract.run(tmp_path)["extracted"] == 2
    seg = segment.run(tmp_path)
    assert seg["documents"] == 2 and seg["by_kind"]["option"] == 2
    out = diff.run(tmp_path)
    assert out["version_pairs_compared"] == 1 and out["by_change"]["added"] == 1
    # option 2, its bracket and "[with concern]" are gone; option 1 was kept and its bracket lifted
    assert out["by_fate"] == {"deleted": 3, "kept": 1, "lifted and reworded": 1}
    # the reader's copy holds the same rows as the table of record
    folder = tmp_path / "data/processed/proceedings"
    assert out["reader_copies"] == ["bracket-fates.xlsx", "changes.xlsx", "version-chains.xlsx"]
    copy = pd.read_excel(folder / "bracket-fates.xlsx", keep_default_na=False)
    table = pd.read_parquet(folder / "bracket-fates.parquet")
    assert list(copy.columns) == list(table.columns)
    assert list(copy["text"]) == list(table["text"]) and list(copy["fate"]) == list(table["fate"])
    chains = pd.read_csv(tmp_path / "data/processed/proceedings/version-chains.csv")
    row77 = chains[chains["chain"] == 77].iloc[0]
    assert (row77["versions_in_index"], row77["versions_with_text"]) == (2, 2)
    assert chains[chains["chain"] == 78].iloc[0]["versions_withdrawn"] == 1


def test_the_eye_check_sheet_holds_only_moved_and_renumbered_units_and_no_answers():
    import pandas as pd

    from ti.studies.unfccc_proceedings import diff

    rows = [
        {
            "from_id": i,
            "to_id": i + 100,
            "from_symbol": f"S/{i}",
            "to_symbol": f"S/{i}/Rev.1",
            "from_version": 1.0,
            "to_version": 2.0,
            "change": change,
            "similarity": 0.9,
            "from_seg": seg,
            "from_label": "1",
            "to_label": "2",
            "from_text": "a",
            "to_text": "a",
        }
        for i in range(8)
        for seg, change in enumerate(["moved", "renumbered", "modified"])
    ] + [{"from_id": 99, "to_id": 199, "change": "modified", "from_seg": 0}]
    changes = pd.DataFrame(rows)
    sheet = diff.eye_check(changes)
    assert set(sheet["change"]) == {"moved", "renumbered"}
    assert sheet[["from_id", "to_id"]].drop_duplicates().shape[0] == diff.EYE_PAIRS
    assert 99 not in set(sheet["from_id"])  # a pair with no such unit is never drawn
    assert (sheet[list(diff.EYE_COLUMNS)] == "").all().all()
    assert sheet.equals(diff.eye_check(changes))  # the same draw each time


def _eye_sheet(changes, answers, missed=None):
    import pandas as pd

    from ti.studies.unfccc_proceedings import diff

    sheet = pd.DataFrame({"change": changes, diff.EYE_COLUMNS[0]: answers, "note": ""})
    if missed is not None:
        sheet[diff.EYE_MISSED] = missed
    return sheet


def test_false_moves_are_counted_only_when_every_moved_unit_is_marked():
    from ti.studies.unfccc_proceedings import diff

    done = diff.eye_check_score(
        _eye_sheet(["moved", "moved", "renumbered", "moved"], ["yes", " No ", "yes", "unsure"])
    )
    assert (done["false_moves"], done["moves_unsure"], done["status"]) == (1, 1, "complete")
    assert "agreement" not in done  # the 90 per cent test is made on the other sheet

    part = diff.eye_check_score(_eye_sheet(["moved", "moved"], ["no", ""]))
    assert part["false_moves"] is None and part["status"] == "part marked: 1 of 2"
    empty = diff.eye_check_score(_eye_sheet(["moved"], [None]))
    assert empty["false_moves"] is None and empty["status"] == "not marked"


def test_agreement_counts_no_unsure_and_a_missed_pairing_as_disagreement():
    import pytest

    from ti.studies.unfccc_proceedings import diff

    changes = ["moved"] + ["modified"] * 9
    nine = diff.eye_check_score(_eye_sheet(changes, ["no"] + ["yes"] * 9, [""] * 10))
    assert (nine["agree"], nine["agreement"], nine["passes"]) == (9, 0.9, True)
    assert nine["false_moves"] == 1
    missed = diff.eye_check_score(_eye_sheet(changes, ["no"] + ["yes"] * 9, [""] * 9 + ["para 4"]))
    assert (missed["agree"], missed["missed_pairings"], missed["passes"]) == (8, 1, False)
    unsure = diff.eye_check_score(_eye_sheet(changes, ["yes"] * 8 + ["unsure"] * 2, [""] * 10))
    assert unsure["passes"] is False
    part = diff.eye_check_score(_eye_sheet(changes, ["yes"] * 9 + [""], [""] * 10))
    assert part["agreement"] is None and part["passes"] is None
    with pytest.raises(ValueError, match="maybe"):
        diff.eye_check_score(_eye_sheet(["moved"], ["maybe"]))


def test_a_marked_eye_check_sheet_is_scored_from_the_file_and_never_drawn_over(tmp_path):
    import json

    import pandas as pd
    import pytest

    from ti.studies.unfccc_proceedings import diff
    from ti.tools import readercopy

    folder = tmp_path / "data" / "processed" / "proceedings"
    folder.mkdir(parents=True)
    readercopy.write(_eye_sheet(["moved", "renumbered"], ["yes", "no"]), folder / "eye-check.xlsx")
    out = diff.eye_check_score_run(tmp_path)
    assert out["false_moves"] == 1
    assert json.loads((folder / "eye-check-score.json").read_text())["false_moves"] == 1
    with pytest.raises(SystemExit, match="2 marked"):
        diff.eye_check_run(tmp_path)
    assert pd.read_excel(folder / "eye-check.xlsx", dtype=str)[diff.EYE_COLUMNS[0]].tolist() == [
        "yes",
        "no",
    ]
