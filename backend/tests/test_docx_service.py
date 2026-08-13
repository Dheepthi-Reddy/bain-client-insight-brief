import zipfile
from io import BytesIO

from app.models import Article, InsightResponse
from app.services.docx_service import build_brief_docx


def test_build_brief_docx_produces_a_valid_document():
    brief = InsightResponse(
        company="Stripe",
        positive=["Raised a €120M round"],
        negative=[],
        urgent=[],
        top_three=["Funding round"],
        recommendations=[],
        sources=[Article(title="x", url="https://example.com", source="reuters.com")],
    )
    docx_bytes = build_brief_docx(brief)
    zf = zipfile.ZipFile(BytesIO(docx_bytes))
    assert zf.testzip() is None
    assert "word/document.xml" in zf.namelist()


def test_build_brief_docx_with_empty_sections_does_not_crash():
    brief = InsightResponse(
        company="Empty Co",
        positive=[],
        negative=[],
        urgent=[],
        top_three=[],
        recommendations=[],
        sources=[],
    )
    docx_bytes = build_brief_docx(brief)
    assert docx_bytes[:2] == b"PK"


def test_docx_hyperlinks_point_at_the_real_source_url():
    brief = InsightResponse(
        company="Stripe",
        positive=[],
        negative=[],
        urgent=[],
        top_three=[],
        recommendations=[],
        sources=[Article(title="Report", url="https://example.com/report", source="reuters.com")],
    )
    docx_bytes = build_brief_docx(brief)
    zf = zipfile.ZipFile(BytesIO(docx_bytes))
    rels = zf.read("word/_rels/document.xml.rels").decode("utf-8")
    assert "https://example.com/report" in rels
