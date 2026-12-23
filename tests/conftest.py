import pytest


@pytest.fixture(autouse=True)
def _no_writes_to_the_real_page_cache(tmp_path, monkeypatch):
    """Point the study-wide page cache at a temporary folder for every test, so a test page
    never lands in data/processed/pages/."""
    from ti.tools.web import page_cache

    monkeypatch.setattr(page_cache, "PAGES", tmp_path / "shared-pages")


PUBLIC_ADDRESS = [(2, 1, 6, "", ("93.184.216.34", 0))]


@pytest.fixture(autouse=True)
def _no_name_lookups(monkeypatch):
    """Tests never ask the network where a host is: every name resolves to one public address."""
    from ti.tools.web import pages

    monkeypatch.setattr(pages, "RESOLVE", lambda host, port: PUBLIC_ADDRESS)
