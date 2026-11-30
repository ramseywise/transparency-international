"""The classifier's extract of the codebook: word for word, the right sections, kept current."""
import pytest

from analysis import codebook_extract as ce

DOC = """# Codebook\n\n**Version:** 9.9, today.\n\n## 1. Purpose\nwhy\n\n## 2. Order\nrule A\n
## 9. Open\nquestions\n\n## 10. Labels\n```json\n{}\n```\n\n## Change log\nold\n"""


def test_keeps_rule_sections_word_for_word_and_drops_the_rest(monkeypatch):
    monkeypatch.setattr(ce, "KEEP", ("2", "10"))
    out = ce.build(DOC)
    assert "## 2. Order\nrule A\n" in out and "## 10. Labels\n```json\n{}\n```\n" in out
    assert "Codebook 9.9" in out
    assert "why" not in out and "questions" not in out and "old" not in out


def test_real_codebook_has_every_kept_section():
    _, parts = ce.sections(ce.SOURCE.read_text())
    assert set(ce.KEEP) <= set(parts)


def test_extract_is_current():
    """Fails when docs/codebook.md changed and the extract (kept out of git) was not remade."""
    if not ce.OUT.exists():
        pytest.skip("extract not made in this copy")
    assert ce.is_current(), "run: PYTHONPATH=unfccc/src uv run python -I -m analysis.codebook_extract"
