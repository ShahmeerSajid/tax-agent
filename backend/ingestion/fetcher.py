"""
This file is the first piece of the ingestion agent (Agent 1): it reads the
official pages listed in data/sources.yaml and turns each one into plain text.
It only fetches pages that are in that allowlist and on an allowed official
domain, it checks the site's robots.txt rules before every fetch, it waits a
few seconds between requests so it never puts load on a government site, and
it identifies itself with a clear User-Agent (for experiments, .env can give
chosen sources another label with SCRAPER_USER_AGENT and
SCRAPER_USER_AGENT_SOURCES; remove both lines to go back). The HTML is cleaned with
BeautifulSoup: scripts, styles, menus, headers and footers are removed, and the
remaining text (with table cells kept on their lines) is returned.

Sources in data/sources.yaml are year-independent templates: {year} and
{next_year} in labels, keys and row texts are filled in for the tax year being
checked, and a page whose address changes every year lists one address per
year (urls_by_year). load_sources(year) returns the concrete sources for one
year.

We need plain text because the next step sends the page to Gemini and asks it
to pull out specific numbers, such as the brackets. Working on text instead of
the page's HTML layout means a redesign of the page usually does not break
anything. This file never changes our data; it only reads pages. Run it with
python -m backend.ingestion.fetcher to fetch every source and print a short
summary (size, the years mentioned on the page, the first lines of text), so
you can see what the agent will be reading.
"""

import os
import re
import time
from pathlib import Path
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import httpx
import yaml
from bs4 import BeautifulSoup
from dotenv import load_dotenv

SOURCES_PATH = Path(__file__).parent.parent.parent / "data" / "sources.yaml"
TEMPLATE_FIELD_KEYS = ("key", "label", "same_line", "section", "section_end")
FIELD_KINDS = ("amount", "percent", "decimal")
DATA_FILE_NAMES = ("tax_parameters", "tax_credits")
REMOVED_TAGS = ["script", "style", "nav", "header", "footer", "noscript", "form"]
TIMEOUT_SECONDS = 30

load_dotenv()


# Fills the {year} and {next_year} placeholders in one piece of text, for
# example "{year} maximum pensionable earnings" -> "2027 maximum ...".
def _fill(text, year):
    return str(text).replace("{year}", str(year)).replace("{next_year}", str(year + 1))


# Turns one source template from sources.yaml into the concrete source for a
# tax year: picks the page address (url, or the year's entry in urls_by_year),
# fills {year} in field keys, labels and same_line, leaves out fields outside
# their from_year / to_year range, and adds tax_year. Returns None if the
# source has no page for that year.
def render_source(template, year):
    if "urls_by_year" in template:
        urls = {int(k): v for k, v in template["urls_by_year"].items()}
        url = urls.get(year)
    else:
        url = template.get("url")
    if not url:
        return None
    source = {k: v for k, v in template.items() if k not in ("url", "urls_by_year", "fields")}
    source.update({"url": url, "tax_year": year})
    if "fields" in template:
        source["fields"] = []
        for field in template["fields"]:
            if year < field.get("from_year", year) or year > field.get("to_year", year):
                continue
            filled = {k: _fill(v, year) if k in TEMPLATE_FIELD_KEYS else v for k, v in field.items()}
            source["fields"].append(filled)
    return source


# Reads data/sources.yaml and returns (list of sources for one tax year,
# settings). With no year, the default year is used. Sources without a page
# for that year are left out. Raises an error if two sources share an id (so
# every proposal can name its source), if a jurisdiction code is not text
# (YAML turns an unquoted ON into true), or if a parameters source is badly
# written.
def load_sources(year=None, path=SOURCES_PATH):
    from backend.years import default_year

    year = default_year() if year is None else year
    with open(path) as f:
        data = yaml.safe_load(f)
    templates, settings = data["sources"], data["settings"]
    ids = [s["id"] for s in templates]
    if len(ids) != len(set(ids)):
        raise ValueError("Every source in sources.yaml needs a unique id")
    sources = []
    for template in templates:
        if "tax_year" in template:
            raise ValueError(f"{template['id']}: remove tax_year; the year now comes from the command (--year)")
        if "url" not in template and "urls_by_year" not in template:
            raise ValueError(f"{template['id']}: needs url or urls_by_year")
        _check_parameter_source(template)
        codes = template.get("jurisdictions", [])
        if not all(isinstance(code, str) for code in codes):
            raise ValueError(
                f"{template['id']}: every jurisdiction code must be in quotes in sources.yaml "
                "(YAML reads a bare ON as true)"
            )
        source = render_source(template, year)
        if source is not None:
            sources.append(source)
    return sources, settings


# For a "parameters" source, checks that the data file is known (for the
# source, or a field's own "file") and that each field has a key, a label and
# a kind of amount, percent or decimal, and that same_line, section and
# section_end (if given) are text. Raises ValueError with the source id
# otherwise.
def _check_parameter_source(source):
    if source.get("target") != "parameters":
        return
    if source.get("file") not in DATA_FILE_NAMES:
        raise ValueError(f"{source['id']}: file must be tax_parameters or tax_credits")
    for field in source.get("fields", []):
        if not {"key", "label", "kind"} <= set(field):
            raise ValueError(f"{source['id']}: every field needs key, label and kind")
        if field["kind"] not in FIELD_KINDS:
            raise ValueError(f"{source['id']}: {field['key']} kind must be amount, percent or decimal")
        if field.get("file", source["file"]) not in DATA_FILE_NAMES:
            raise ValueError(f"{source['id']}: {field['key']} file must be tax_parameters or tax_credits")
        for name in ("same_line", "section", "section_end"):
            if name in field and not isinstance(field[name], str):
                raise ValueError(f"{source['id']}: {field['key']} {name} must be in quotes")
        for name in ("from_year", "to_year"):
            if name in field and (isinstance(field[name], bool) or not isinstance(field[name], int)):
                raise ValueError(f"{source['id']}: {field['key']} {name} must be a year such as 2027")


# Checks that a link uses https and belongs to one of the allowed official
# domains (for example canada.ca or a subdomain of it).
def is_allowed_domain(url, allowed_domains):
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    if parsed.scheme != "https":
        return False
    return any(host == d or host.endswith("." + d) for d in allowed_domains)


# Reads the site's robots.txt and returns (allowed, reason). allowed is True
# if the given User-Agent may fetch the page. If robots.txt cannot be read,
# allowed is False (safe side) and reason says why, so a blocked robots.txt is
# not confused with a rule that forbids us.
def robots_allows(url, agent, client):
    parsed = urlparse(url)
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    try:
        response = client.get(robots_url, headers={"User-Agent": agent})
    except httpx.HTTPError as error:
        return False, f"could not read robots.txt ({error})"
    if response.status_code == 404:
        return True, ""
    if response.status_code != 200:
        return False, f"could not read robots.txt (HTTP {response.status_code})"
    parser = RobotFileParser()
    parser.parse(response.text.splitlines())
    if parser.can_fetch(agent, url):
        return True, ""
    return False, "robots.txt does not allow fetching this page"


# Turns a page's HTML into clean text: removes scripts, menus, headers and
# footers, keeps the main content if the page marks it, puts table cells on
# one line separated by " | ", and drops empty lines.
def html_to_text(html):
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(REMOVED_TAGS):
        tag.decompose()
    main = soup.find("main") or soup.body or soup
    for row in main.find_all("tr"):
        cells = [c.get_text(" ", strip=True) for c in row.find_all(["th", "td"])]
        row.replace_with(soup.new_string("\n" + " | ".join(cells) + "\n"))
    text = main.get_text("\n")
    lines = [re.sub(r"\s+", " ", line).strip() for line in text.splitlines()]
    return "\n".join(line for line in lines if line)


# Fetches one source page after the safety checks (allowlist domain,
# robots.txt, and no redirect to another site) and returns its clean text.
# Raises ValueError with a clear reason if the page may not or could not be read.
def fetch_source_text(source, settings, client):
    url = source["url"]
    agent = user_agent_for(source, settings)
    if not is_allowed_domain(url, settings["allowed_domains"]):
        raise ValueError(f"{source['id']}: {url} is not on an allowed official domain")
    allowed, reason = robots_allows(url, agent, client)
    if not allowed:
        raise ValueError(f"{source['id']}: {reason}")
    response = client.get(url, headers={"User-Agent": agent})
    if not is_allowed_domain(str(response.url), settings["allowed_domains"]):
        raise ValueError(f"{source['id']}: the page redirected outside the allowed domains")
    if response.status_code != 200:
        raise ValueError(f"{source['id']}: page returned HTTP {response.status_code}")
    return html_to_text(response.text)


# Returns the four-digit years (2000 to 2099) mentioned on a page, most
# frequent first, so we can see which tax year the page is about.
def years_mentioned(text):
    counts = {}
    for year in re.findall(r"\b20\d\d\b", text):
        counts[year] = counts.get(year, 0) + 1
    return sorted(counts, key=counts.get, reverse=True)


# Returns the User-Agent to send for one source. Normally the honest
# RatiosTaxBot label from sources.yaml. For experiments, .env can set
# SCRAPER_USER_AGENT (another label) and SCRAPER_USER_AGENT_SOURCES (a
# comma-separated list of source ids that should use it); only those sources
# get the other label. Remove both lines from .env to go back.
def user_agent_for(source, settings):
    override = os.environ.get("SCRAPER_USER_AGENT", "").strip()
    chosen = {s.strip() for s in os.environ.get("SCRAPER_USER_AGENT_SOURCES", "").split(",") if s.strip()}
    if override and source["id"] in chosen:
        return override
    return settings["user_agent"]


# Fetches every source for one tax year (the default year when none is
# given), waiting between requests, and returns a dictionary of source id ->
# clean text. A source that fails is reported in errors and
# skipped; the others still run.
def fetch_all(year=None):
    sources, settings = load_sources(year)
    pages, errors = {}, {}
    with httpx.Client(timeout=TIMEOUT_SECONDS, follow_redirects=True) as client:
        for index, source in enumerate(sources):
            if index:
                time.sleep(settings["seconds_between_requests"])
            try:
                pages[source["id"]] = fetch_source_text(source, settings, client)
            except (ValueError, httpx.HTTPError) as error:
                errors[source["id"]] = str(error)
    return pages, errors


# Saves each page's clean text to data/pages/<source id>_<year>.txt, so the
# exact text the agents read can be inspected (used to set up new fields).
def save_pages(pages, year):
    folder = SOURCES_PATH.parent / "pages"
    folder.mkdir(exist_ok=True)
    for source_id, text in pages.items():
        path = folder / f"{source_id}_{year}.txt"
        path.write_text(text)
        print(f"saved {path}")


# Command-line check: fetches all sources (for --year, or the default year)
# and prints a short summary of each. With --save it also writes each page's
# text to data/pages/.
def main():
    import sys

    from backend.years import default_year, year_from_args

    year = year_from_args(sys.argv) or default_year()
    pages, errors = fetch_all(year)
    if "--save" in sys.argv:
        save_pages(pages, year)
    for source_id, text in pages.items():
        print(f"\n[{source_id}] {len(text):,} characters")
        print(f"  years mentioned (most first): {years_mentioned(text)[:5]}")
        print("  first lines:")
        for line in text.splitlines()[:5]:
            print(f"    {line[:100]}")
    for source_id, reason in errors.items():
        print(f"\n[{source_id}] FAILED: {reason}")


if __name__ == "__main__":
    main()
