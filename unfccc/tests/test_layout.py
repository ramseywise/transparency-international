"""The study's folders are named once, in layout.py. These tests hold that the names point at
what is on disk, and that a document is found in its topic folder or, failing that, in docs/."""

import layout


def test_the_named_folders_exist():
    for folder in (layout.DELEGATES_DOCS, layout.PROCEEDINGS_DOCS):
        assert folder.is_dir(), folder


def test_the_report_and_what_code_writes_for_it_sit_in_one_topic_folder():
    for path in (layout.REPORT, layout.REPORT_TABLES, layout.REPORT_CHARTS, layout.REPORT_NUMBERS):
        assert path.relative_to(layout.DELEGATES_DOCS)


def test_a_document_is_found_in_its_topic_folder(tmp_path):
    (tmp_path / "docs/delegates").mkdir(parents=True)
    (tmp_path / "docs/delegates/codebook.md").write_text("x")
    assert layout.doc("codebook.md", tmp_path) == tmp_path / "docs/delegates/codebook.md"


def test_a_study_without_topic_folders_keeps_the_document_in_docs(tmp_path):
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs/codebook.md").write_text("x")
    assert layout.doc("codebook.md", tmp_path) == tmp_path / "docs/codebook.md"
