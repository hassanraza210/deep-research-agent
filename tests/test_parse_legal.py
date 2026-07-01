"""Sanity tests for the legal-text parser. Run: pytest -q"""

from ingestion.parse_legal import parse_regulation

SAMPLE = """REGULATION (EU) 2024/1689

Whereas:

(1) The purpose of this Regulation is to improve the functioning of the internal market.

(2) This Regulation should be applied in accordance with the values of the Union.

HAS ADOPTED THIS REGULATION:

Article 1
Subject matter

1. The purpose of this Regulation is to improve the functioning of the internal market.

Article 6
Classification rules for high-risk AI systems

1. An AI system shall be considered high-risk where both conditions are met.

ANNEX I
List of legislation
"""


def _by_id(chunks):
    return {c.id: c for c in chunks}


def test_recitals_extracted():
    chunks = parse_regulation(SAMPLE, "ai_act", "http://x")
    ids = _by_id(chunks)
    assert "ai_act::rec::1" in ids
    assert "ai_act::rec::2" in ids
    assert "internal market" in ids["ai_act::rec::1"].text


def test_articles_and_titles():
    chunks = parse_regulation(SAMPLE, "ai_act", "http://x")
    ids = _by_id(chunks)
    assert ids["ai_act::art::1"].title == "Subject matter"
    assert ids["ai_act::art::6"].title == "Classification rules for high-risk AI systems"


def test_annex_is_excluded():
    chunks = parse_regulation(SAMPLE, "ai_act", "http://x")
    assert all("List of legislation" not in c.text for c in chunks)


def test_every_chunk_has_provenance():
    chunks = parse_regulation(SAMPLE, "ai_act", "http://x")
    for c in chunks:
        assert c.regulation == "ai_act"
        assert c.source_url == "http://x"
        assert c.text.strip()
