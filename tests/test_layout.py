"""The study's folders are named once, in layout.py. These tests hold that the names point at
what is on disk, and that a document is found in its topic folder or, failing that, in docs/."""

from ti import layout


def test_the_named_folders_exist():
    for folder in (layout.DELEGATES_DOCS, layout.PROCEEDINGS_DOCS):
        assert folder.is_dir(), folder


def test_the_report_sits_with_the_documents_and_what_code_writes_sits_in_the_study():
    assert layout.REPORT.relative_to(layout.DELEGATES_DOCS)
    for path in (
        layout.REPORT_TABLES,
        layout.REPORT_CHARTS,
        layout.REPORT_NUMBERS,
        layout.GROUP_REPORTS,
    ):
        assert path.relative_to(layout.STUDY / "data")


def test_a_document_is_found_in_the_workspace_docs_folder(tmp_path):
    study = tmp_path / "study"
    (tmp_path / "docs/study-delegates").mkdir(parents=True)
    (tmp_path / "docs/study-delegates/codebook.md").write_text("x")
    assert layout.doc("codebook.md", study) == tmp_path / "docs/study-delegates/codebook.md"


def test_a_document_is_found_in_its_topic_folder(tmp_path):
    (tmp_path / "docs/delegates").mkdir(parents=True)
    (tmp_path / "docs/delegates/codebook.md").write_text("x")
    assert layout.doc("codebook.md", tmp_path) == tmp_path / "docs/delegates/codebook.md"


def test_a_study_without_topic_folders_keeps_the_document_in_docs(tmp_path):
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs/codebook.md").write_text("x")
    assert layout.doc("codebook.md", tmp_path) == tmp_path / "docs/codebook.md"
