"""Part two: collecting, reading, splitting and comparing session documents. No network: the
site is replaced by a small made-up index and made-up files."""

import csv
import gzip
import json

import httpx
import pandas as pd
import pymupdf
import pytest

from ti.studies.unfccc_proceedings import collect, diff, extract, segment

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


def test_the_four_steps_run_end_to_end(tmp_path, site):
    client, _ = site
    collect.collect(tmp_path, client=client, delay=0, day="2026-12-09")
    assert extract.run(tmp_path)["extracted"] == 2
    seg = segment.run(tmp_path)
    assert seg["documents"] == 2 and seg["by_kind"]["option"] == 2
    out = diff.run(tmp_path)
    assert out["version_pairs_compared"] == 1 and out["by_change"]["added"] == 1
    chains = pd.read_csv(tmp_path / "data/processed/proceedings/version-chains.csv")
    row77 = chains[chains["chain"] == 77].iloc[0]
    assert (row77["versions_in_index"], row77["versions_with_text"]) == (2, 2)
    assert chains[chains["chain"] == 78].iloc[0]["versions_withdrawn"] == 1
