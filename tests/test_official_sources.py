"""
Tests for list_sources, the logic behind the list_official_sources tool. It
must return the stored official pages exactly as stored (so the answer check
accepts the links), and every link it returns must pass verify_source as a
stored source. Run with: python -m pytest -q tests/test_official_sources.py
"""

from backend.reference import list_sources, verify_source


# With no topic, every stored page is listed, each once.
def test_lists_all_pages_once():
    result = list_sources()
    assert result["count"] == len(result["sources"]) > 0
    assert len(set(result["sources"])) == len(result["sources"])


# Every listed link is one the source check accepts as stored.
def test_every_link_is_a_stored_source():
    for url in list_sources()["sources"]:
        assert verify_source(url)["status"] == "stored_source"


# A topic word keeps only the matching pages.
def test_topic_filter():
    pages = list_sources("ei")["pages"]
    assert pages and all(any("ei" in label for label in page["used_for"]) for page in pages)


# A topic that matches nothing returns an empty list, not an error.
def test_unknown_topic_is_empty():
    assert list_sources("no-such-topic")["count"] == 0
