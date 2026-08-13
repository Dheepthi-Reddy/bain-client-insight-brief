from app.models import Article, InsightResponse
from app.services.pdf_service import _pdf_safe, build_brief_pdf


def test_pdf_safe_converts_currency_symbols():
    assert _pdf_safe("Raised €120M") == "Raised EUR120M"


def test_pdf_safe_converts_smart_quotes_and_dashes():
    assert _pdf_safe("It’s a “big” deal — really") == 'It\'s a "big" deal -- really'


def test_pdf_safe_never_raises_on_arbitrary_unicode():
    """The whole point of this function: no input should ever crash PDF
    generation, whatever character shows up in an LLM response or a
    scraped headline."""
    _pdf_safe("日本語 emoji 🎉 Ñoño Москва")


def test_pdf_safe_preserves_western_accented_characters():
    # latin-1 covers these natively -- no need to strip them.
    assert _pdf_safe("Muñoz") == "Muñoz"


def test_build_brief_pdf_with_unicode_content_does_not_crash():
    """
    Regression test for a real production bug: a live '€' in a headline
    crashed both the download and email endpoints with a 500
    (UnicodeEncodeError from fpdf2's latin-1-only core font).
    """
    brief = InsightResponse(
        company="Acme Muñoz & Co.",
        positive=["Raised €120M in new funding — a record for the sector…"],
        negative=['Regulators flagged “compliance gaps” (£ exposure)'],
        urgent=[],
        top_three=["€120M raise"],
        recommendations=[],
        sources=[Article(title="Report", url="https://example.com", source="reuters.com")],
    )
    pdf_bytes = build_brief_pdf(brief)
    assert pdf_bytes[:4] == b"%PDF"


def test_build_brief_pdf_with_empty_sections_does_not_crash():
    brief = InsightResponse(
        company="Empty Co",
        positive=[],
        negative=[],
        urgent=[],
        top_three=[],
        recommendations=[],
        sources=[],
    )
    pdf_bytes = build_brief_pdf(brief)
    assert pdf_bytes[:4] == b"%PDF"
