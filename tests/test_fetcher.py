"""
These tests check the fetcher's safety rules and text cleaning without going
on the internet: the sources file loads, only official https domains are
allowed, HTML is turned into clean text with table rows kept on one line, and
the years on a page are counted. Run them with pytest tests/test_fetcher.py.
"""

from backend.ingestion.fetcher import html_to_text, is_allowed_domain, load_sources, years_mentioned

ALLOWED = ["canada.ca", "gc.ca", "revenuquebec.ca"]


# The real data/sources.yaml loads, and every source is on an allowed domain.
def test_sources_file_loads():
    sources, settings = load_sources()
    assert sources
    assert all(is_allowed_domain(s["url"], settings["allowed_domains"]) for s in sources)
    assert "ON" in sources[0]["jurisdictions"]


# Official https domains pass; look-alike domains and plain http are refused.
def test_allowed_domains():
    assert is_allowed_domain("https://www.canada.ca/en/page.html", ALLOWED)
    assert not is_allowed_domain("https://canada.ca.evil.com/page", ALLOWED)
    assert not is_allowed_domain("http://www.canada.ca/page", ALLOWED)


# Scripts and menus are removed, and each table row becomes one line.
def test_html_to_text_keeps_table_rows():
    html = """<html><body><nav>Menu</nav><script>x()</script><main>
      <h1>Rates for 2026</h1>
      <table><tr><th>Income</th><th>Rate</th></tr>
      <tr><td>$58,523 or less</td><td>14%</td></tr></table></main></body></html>"""
    text = html_to_text(html)
    assert "Menu" not in text and "x()" not in text
    assert "$58,523 or less | 14%" in text


# The most mentioned year comes first.
def test_years_mentioned():
    assert years_mentioned("2026 rates, 2026 brackets, compared with 2025")[0] == "2026"


# The other User-Agent is used only for the sources listed in .env.
def test_user_agent_only_for_chosen_sources(monkeypatch):
    from backend.ingestion.fetcher import user_agent_for
    settings = {"user_agent": "RatiosTaxBot"}
    monkeypatch.setenv("SCRAPER_USER_AGENT", "Mozilla/5.0")
    monkeypatch.setenv("SCRAPER_USER_AGENT_SOURCES", "revenu_quebec_brackets")
    assert user_agent_for({"id": "revenu_quebec_brackets"}, settings) == "Mozilla/5.0"
    assert user_agent_for({"id": "cra_brackets_current_year"}, settings) == "RatiosTaxBot"