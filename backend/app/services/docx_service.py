from io import BytesIO

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor

from app.models import InsightResponse


_ACCENT = RGBColor(0xCB, 0x20, 0x26)  
_MUTED = RGBColor(0x6B, 0x65, 0x58)
_POSITIVE = RGBColor(0x2F, 0x7A, 0x4F)
_NEGATIVE = RGBColor(0xB2, 0x3B, 0x3B)
_URGENT = RGBColor(0xB8, 0x72, 0x0F)


def build_brief_docx(brief: InsightResponse) -> bytes:
    doc = Document()

    mark_p = doc.add_paragraph()
    mark_run = mark_p.add_run("BAIN & COMPANY")
    mark_run.bold = True
    mark_run.font.size = Pt(12)
    mark_run.font.color.rgb = _ACCENT

    doc.add_heading(brief.company, level=1)

    subtitle = doc.add_paragraph()
    subtitle_run = subtitle.add_run("Client Insight Brief")
    subtitle_run.font.color.rgb = _MUTED
    subtitle_run.font.size = Pt(11)

    _bullet_section(doc, "Top 3 Insights", brief.top_three, numbered=True)
    _bullet_section(doc, "Positive", brief.positive, heading_color=_POSITIVE)
    _bullet_section(doc, "Negative", brief.negative, heading_color=_NEGATIVE)
    _bullet_section(doc, "Immediate Attention Needed", brief.urgent, heading_color=_URGENT)
    _bullet_section(doc, "Recommendations", brief.recommendations, heading_color=_ACCENT)

    if brief.sources:
        doc.add_heading(f"Sources ({len(brief.sources)})", level=2)
        for article in brief.sources:
            p = doc.add_paragraph(style="List Number")
            label = article.title
            if article.source:
                label += f"  ({article.source})"
            p.add_run(label)
            link_p = doc.add_paragraph()
            link_p.paragraph_format.left_indent = Pt(18)
            _add_hyperlink(link_p, article.url, article.url)

    buf = BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _bullet_section(
    doc: Document,
    heading: str,
    items: list[str],
    numbered: bool = False,
    heading_color: RGBColor | None = None,
) -> None:
    if not items:
        return
    h = doc.add_heading(heading, level=2)
    if heading_color is not None:
        for run in h.runs:
            run.font.color.rgb = heading_color
    style = "List Number" if numbered else "List Bullet"
    for item in items:
        doc.add_paragraph(item, style=style)


def _add_hyperlink(paragraph, url: str, text: str) -> None:

    part = paragraph.part
    r_id = part.relate_to(
        url,
        "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink",
        is_external=True,
    )

    hyperlink = OxmlElement("w:hyperlink")
    hyperlink.set(qn("r:id"), r_id)

    run_element = OxmlElement("w:r")
    run_props = OxmlElement("w:rPr")

    color = OxmlElement("w:color")
    color.set(qn("w:val"), "0563C1")
    run_props.append(color)

    underline = OxmlElement("w:u")
    underline.set(qn("w:val"), "single")
    run_props.append(underline)

    run_element.append(run_props)
    text_element = OxmlElement("w:t")
    text_element.text = text
    run_element.append(text_element)
    hyperlink.append(run_element)

    paragraph._p.append(hyperlink)
