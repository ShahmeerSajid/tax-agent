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


# A template is filled in for the requested year: {year} and {next_year} in
# keys, labels and same_line, and tax_year is added.
def test_render_source_fills_year():
    from backend.ingestion.fetcher import render_source
    template = {
        "id": "limits", "url": "https://www.canada.ca/x", "target": "parameters", "file": "tax_parameters",
        "fields": [{"key": "rrsp.dollar_limit_by_year.{next_year}", "label": "RRSP {next_year}", "kind": "amount", "same_line": "{next_year}"}],
    }
    source = render_source(template, 2027)
    assert source["tax_year"] == 2027
    assert source["fields"][0] == {"key": "rrsp.dollar_limit_by_year.2028", "label": "RRSP 2028", "kind": "amount", "same_line": "2028"}


# A page with one address per year is skipped for a year it does not list.
def test_render_source_urls_by_year():
    from backend.ingestion.fetcher import render_source
    template = {"id": "t4127", "urls_by_year": {2026: "https://www.canada.ca/2026.html"}, "target": "brackets", "jurisdictions": ["ON"]}
    assert render_source(template, 2026)["url"] == "https://www.canada.ca/2026.html"
    assert render_source(template, 2027) is None


# The real sources.yaml loads for several years, with the year filled in.
def test_sources_for_two_years():
    for year in (2026, 2027):
        sources, _ = load_sources(year)
        assert all(s["tax_year"] == year for s in sources)
        texts = [str(v) for s in sources for f in s.get("fields", []) for v in f.values()]
        assert texts and not any("{" in text for text in texts)
        cpp = next(s for s in sources if s["id"] == "cra_cpp_rates")
        assert all(str(year) in f["label"] for f in cpp["fields"])


# --year is read from a command line; a bad value is refused.
def test_year_from_args():
    import pytest
    from backend.years import year_from_args
    assert year_from_args(["x", "--year", "2027"]) == 2027
    assert year_from_args(["x"]) is None
    with pytest.raises(ValueError):
        year_from_args(["x", "--year", "soon"])


# A field with from_year is left out for earlier years.
def test_from_year():
    from backend.ingestion.fetcher import render_source
    template = {"id": "t", "url": "https://www.canada.ca/x", "target": "parameters", "file": "tax_credits",
                "fields": [{"key": "provinces.NL.bpa", "label": "NL", "kind": "amount", "from_year": 2027}]}
    assert render_source(template, 2026)["fields"] == []
    assert render_source(template, 2027)["fields"][0]["key"] == "provinces.NL.bpa"
