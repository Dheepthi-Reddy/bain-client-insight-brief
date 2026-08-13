import zipfile
from io import BytesIO

from app.models import Article, InsightResponse
from app.services.pptx_service import build_brief_deck


def _slide_count(deck_bytes: bytes) -> int:
    zf = zipfile.ZipFile(BytesIO(deck_bytes))
    return len([n for n in zf.namelist() if n.startswith("ppt/slides/slide") and n.endswith(".xml")])


def test_build_brief_deck_produces_a_valid_pptx():
    brief = InsightResponse(
        company="Stripe",
        positive=["Raised funding"],
        negative=["Regulatory scrutiny"],
        urgent=[],
        top_three=["Funding round"],
        recommendations=["Ask about it"],
        sources=[Article(title="x", url="https://example.com", source="reuters.com")],
    )
    deck_bytes = build_brief_deck(brief)
    zf = zipfile.ZipFile(BytesIO(deck_bytes))
    assert zf.testzip() is None


def test_deck_has_one_slide_per_non_empty_section():
    brief = InsightResponse(
        company="Stripe",
        positive=["x"],
        negative=["x"],
        urgent=[],
        top_three=["x"],
        recommendations=["x"],
        sources=[Article(title="x", url="https://example.com", source="reuters.com")],
    )
    # Title + Top3 + Sentiment (positive/negative present) + Recommendations + Sources
    assert _slide_count(build_brief_deck(brief)) == 5


def test_deck_skips_slides_for_empty_sections():
    brief = InsightResponse(
        company="Empty Co",
        positive=[],
        negative=[],
        urgent=[],
        top_three=[],
        recommendations=[],
        sources=[],
    )
    # Only the title slide -- nothing else to show.
    assert _slide_count(build_brief_deck(brief)) == 1


def test_deck_with_unicode_content_does_not_crash():
    """Unlike the PDF exporter, python-pptx text is native UTF-8, so this
    should never hit the font-encoding crash the PDF exporter had."""
    brief = InsightResponse(
        company="Acme Muñoz & Co.",
        positive=["Raised €120M — a record"],
        negative=[],
        urgent=[],
        top_three=[],
        recommendations=[],
        sources=[],
    )
    deck_bytes = build_brief_deck(brief)
    assert deck_bytes[:2] == b"PK"
