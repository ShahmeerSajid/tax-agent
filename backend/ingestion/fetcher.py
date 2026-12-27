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
REMOVED_TAGS = ["script", "style", "nav", "header", "footer", "noscript", "form"]
TIMEOUT_SECONDS = 30

load_dotenv()


# Reads data/sources.yaml and returns (list of sources, settings). Raises an
# error if two sources share an id, so every proposal can name its source, if
# a jurisdiction code is not text (YAML turns an unquoted ON into true), or if
# a parameters source is badly written.
def load_sources(path=SOURCES_PATH):
    with open(path) as f:
        data = yaml.safe_load(f)
    sources, settings = data["sources"], data["settings"]
    ids = [s["id"] for s in sources]
    if len(ids) != len(set(ids)):
        raise ValueError("Every source in sources.yaml needs a unique id")
    for source in sources:
        _check_parameter_source(source)
        codes = source.get("jurisdictions", [])
        if not all(isinstance(code, str) for code in codes):
            raise ValueError(
                f"{source['id']}: every jurisdiction code must be in quotes in sources.yaml "
                "(YAML reads a bare ON as true)"
            )
    return sources, settings


# For a "parameters" source, checks that the data file is known and that each
# field has a key, a label, a kind of amount or percent, and that same_line
# (if given) is text. Raises ValueError with the source id otherwise.
def _check_parameter_source(source):
    if source.get("target") != "parameters":
        return
    if source.get("file") not in ("tax_parameters", "tax_credits"):
        raise ValueError(f"{source['id']}: file must be tax_parameters or tax_credits")
    for field in source.get("fields", []):
        if not {"key", "label", "kind"} <= set(field):
            raise ValueError(f"{source['id']}: every field needs key, label and kind")
        if field["kind"] not in ("amount", "percent"):
            raise ValueError(f"{source['id']}: {field['key']} kind must be amount or percent")
        if "same_line" in field and not isinstance(field["same_line"], str):
            raise ValueError(f"{source['id']}: {field['key']} same_line must be in quotes")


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


# Fetches every source, waiting between requests, and returns a dictionary of
# source id -> clean text. A source that fails is reported in errors and
# skipped; the others still run.
def fetch_all():
    sources, settings = load_sources()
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


# Command-line check: fetches all sources and prints a short summary of each.
def main():
    pages, errors = fetch_all()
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
