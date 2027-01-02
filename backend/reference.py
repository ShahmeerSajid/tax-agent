"""
This file answers two kinds of questions without any calculation: "what is the
official figure for X" and "is this source link trustworthy". The first,
verified_parameters(), returns the figures stored in
data/tax_parameters_2026.json (RRSP limits, TFSA limits, CPP, CPP2, EI, the
capital gains inclusion rate and the Ontario surtax and Health Premium rules) exactly as stored, with the official pages they
came from. The second, verify_source(), checks a link against two things: an
allowlist of official government domains, and the list of source links that are
actually stored in our rules and parameters.

We need this because of two rules of the project: the AI must never invent a
tax figure, and it must never invent a citation. When Gemini wants to cite a
page or quote a limit, it can call these tools and get the stored answer, or
learn that the link is not one we hold. Verification here is honest about its
reach: it does not open the web page, so "official domain" means the address
belongs to an official site, and "stored source" means we recorded that exact
page when we read the figures. It never says the page content was re-checked.
"""

from urllib.parse import urlparse

from backend.common import get_parameters, get_rules

OFFICIAL_DOMAINS = ("canada.ca", "gc.ca", "revenuquebec.ca")
TOPICS = ("rrsp", "tfsa", "cpp", "ei", "capital_gains", "ontario")


# Puts a link into one standard form (scheme, lower-case host, path without a
# trailing slash) so two spellings of the same page compare as equal.
def _normalize(url):
    parsed = urlparse(url.strip())
    return f"{parsed.scheme}://{parsed.netloc.lower()}{parsed.path.rstrip('/')}"


# Collects every source link stored in our data files (brackets, parameters
# and credits). Returns a dict keyed by the link in standard form; each entry
# holds the link exactly as stored and what it was used for.
def _source_entries():
    entries = {}

    def add(url, label):
        entry = entries.setdefault(_normalize(url), {"url": url.strip(), "used_for": []})
        entry["used_for"].append(label)

    rules = get_rules()
    for code, j in rules["jurisdictions"].items():
        add(j["source_url"], f"brackets:{code}")
    params = get_parameters()
    for topic in TOPICS:
        for url in params[topic]["source_urls"]:
            add(url, f"parameters:{topic}")
    from backend.credits import load_credits

    credits = load_credits()
    for url in credits["federal"]["source_urls"]:
        add(url, "credits:federal")
    for code, entry in credits["provinces"].items():
        add(entry["source_url"], f"credits:{code}")
    return entries


# Builds a lookup of every stored source link (in standard form) and what
# each link was used for.
def _stored_sources():
    return {key: entry["used_for"] for key, entry in _source_entries().items()}


# Lists every official page the project's figures were read from, each with
# what it was used for, so the AI can give real links instead of recalling
# them. An optional topic word (such as "ei", "brackets" or "ON") keeps only
# the matching pages.
def list_sources(topic=None):
    word = topic.strip().lower() if isinstance(topic, str) and topic.strip() else None
    sources = [
        {"url": entry["url"], "used_for": entry["used_for"]}
        for entry in _source_entries().values()
        if word is None or any(word in label.lower() for label in entry["used_for"])
    ]
    return {
        "result_type": "reference",
        "count": len(sources),
        "sources": [item["url"] for item in sources],
        "pages": sources,
        "note": "These are the official pages the stored figures were read from. Only these can be cited.",
    }


# Works out the employer's yearly maximums from the stored figures, so the AI
# never has to multiply. The employer pays the same CPP and CPP2 as the
# employee, and 1.4 times the employee's EI premium (the stored
# employer_multiplier). Only the topics asked for are included.
def employer_maximums(data):
    employer = {}
    if "cpp" in data:
        cpp = data["cpp"]
        employer["cpp_max_employer_contribution"] = cpp["employee_max"]
        employer["cpp2_max_employer_contribution"] = cpp["cpp2_employee_max"]
    if "ei" in data:
        ei = data["ei"]
        multiplier = ei["employer_multiplier"]
        employer["ei_max_employer_premium_outside_quebec"] = round(ei["max_premium_outside_quebec"] * multiplier, 2)
        employer["ei_max_employer_premium_quebec"] = round(ei["max_premium_quebec"] * multiplier, 2)
    return employer


# Returns the stored verified figures for one topic (rrsp, tfsa, cpp, ei,
# capital_gains, ontario) or for all of them, exactly as stored, with the note,
# for one tax year (default: the current year). For CPP and EI it also returns
# the employer's yearly maximums, worked out in Python by employer_maximums.
def verified_parameters(topic, tax_year=None):
    key = topic.strip().lower() if isinstance(topic, str) else ""
    params = get_parameters(tax_year)
    if key == "all":
        data = {t: params[t] for t in TOPICS}
    elif key in TOPICS:
        data = {key: params[key]}
    else:
        raise ValueError("Topic must be one of: rrsp, tfsa, cpp, ei, capital_gains, ontario, all")
    result = {
        "result_type": "reference",
        "tax_year": params["tax_year"],
        "parameters": data,
        "note": params["note"],
    }
    employer = employer_maximums(data)
    if employer:
        result["employer_maximums"] = employer
        result["employer_note"] = (
            "Employer maximums are worked out from the stored figures: the employer pays the same "
            "CPP and CPP2 as the employee, and the EI premium times the employer multiplier."
        )
    return result


# Checks one link: is it on an official government domain, and is it one of
# the pages we stored? Returns a status and what the page was used for. It
# never opens the page.
def verify_source(url):
    if not isinstance(url, str) or not url.strip():
        raise ValueError("A URL is required")
    parsed = urlparse(url.strip())
    host = (parsed.hostname or "").lower()
    if parsed.scheme != "https" or not host:
        raise ValueError("The URL must start with https://")
    official = any(host == d or host.endswith("." + d) for d in OFFICIAL_DOMAINS)
    stored = _stored_sources().get(_normalize(url))
    if stored:
        status = "stored_source"
        message = "This exact page is one of the sources recorded in our rules or parameters."
    elif official:
        status = "official_domain_not_stored"
        message = (
            "The address belongs to an official government domain, but this page is not one "
            "we recorded. Do not cite it for a figure unless the figure came from a tool."
        )
    else:
        status = "not_official"
        message = "The address is not on the allowlist of official domains. Do not cite it as an official source."
    return {
        "result_type": "reference",
        "url": url.strip(),
        "status": status,
        "is_official_domain": official,
        "is_stored_source": bool(stored),
        "used_for": stored or [],
        "message": message,
        "page_content_checked": False,
    }
