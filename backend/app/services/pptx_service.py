from io import BytesIO

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

from app.models import InsightResponse

_INK = RGBColor(0x14, 0x21, 0x3D)
_MUTED = RGBColor(0x6B, 0x65, 0x58)
_PAPER = RGBColor(0xF7, 0xF5, 0xF0)
_LINE = RGBColor(0xE2, 0xDD, 0xD2)
_ACCENT = RGBColor(0xCB, 0x20, 0x26)  
_POSITIVE = RGBColor(0x2F, 0x7A, 0x4F)
_NEGATIVE = RGBColor(0xB2, 0x3B, 0x3B)
_URGENT = RGBColor(0xB8, 0x72, 0x0F)

_SLIDE_W = Inches(13.333)
_SLIDE_H = Inches(7.5)
_MARGIN = Inches(0.7)
_CONTENT_W = _SLIDE_W - (2 * _MARGIN)


def build_brief_deck(brief: InsightResponse) -> bytes:
    prs = Presentation()
    prs.slide_width = _SLIDE_W
    prs.slide_height = _SLIDE_H
    blank_layout = prs.slide_layouts[6]  

    _title_slide(prs.slides.add_slide(blank_layout), brief.company)

    if brief.top_three:
        _bullet_slide(
            prs.slides.add_slide(blank_layout),
            "Top 3 Insights",
            brief.top_three,
            numbered=True,
        )

    if brief.positive or brief.negative or brief.urgent:
        _sentiment_slide(prs.slides.add_slide(blank_layout), brief)

    if brief.recommendations:
        _bullet_slide(
            prs.slides.add_slide(blank_layout),
            "Recommendations",
            brief.recommendations,
            accent=_ACCENT,
        )

    if brief.sources:
        _sources_slide(prs.slides.add_slide(blank_layout), brief.sources)

    buf = BytesIO()
    prs.save(buf)
    return buf.getvalue()


def _page_header(slide, label: str) -> None:

    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE,0, 0, _SLIDE_W, Inches(0.12))  
    bar.fill.solid()
    bar.fill.fore_color.rgb = _ACCENT
    bar.line.fill.background()

    mark = _textbox(slide, _SLIDE_W - Inches(3.2), Inches(0.25), Inches(2.7), Inches(0.4))
    p = mark.paragraphs[0]
    p.alignment = PP_ALIGN.RIGHT
    run = p.add_run()
    run.text = "BAIN & COMPANY"
    run.font.size = Pt(11)
    run.font.bold = True
    run.font.color.rgb = _ACCENT

    title = _textbox(slide, _MARGIN, Inches(0.55), _CONTENT_W, Inches(0.8))
    run = title.paragraphs[0].add_run()
    run.text = label
    run.font.size = Pt(26)
    run.font.bold = True
    run.font.color.rgb = _INK


def _title_slide(slide, company: str) -> None:
    bg = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE,0, 0, _SLIDE_W, _SLIDE_H)
    bg.fill.solid()
    bg.fill.fore_color.rgb = _PAPER
    bg.line.fill.background()
    bg.shadow.inherit = False

    mark = _textbox(slide, _MARGIN, Inches(2.5), Inches(6), Inches(0.6))
    run = mark.paragraphs[0].add_run()
    run.text = "BAIN & COMPANY"
    run.font.size = Pt(20)
    run.font.bold = True
    run.font.color.rgb = _ACCENT

    rule = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE,_MARGIN, Inches(3.05), Inches(2.4), Pt(3))
    rule.fill.solid()
    rule.fill.fore_color.rgb = _ACCENT
    rule.line.fill.background()

    title = _textbox(slide, _MARGIN, Inches(3.3), Inches(11), Inches(1.3))
    run = title.paragraphs[0].add_run()
    run.text = company
    run.font.size = Pt(48)
    run.font.bold = True
    run.font.color.rgb = _INK

    subtitle = _textbox(slide, _MARGIN, Inches(4.5), Inches(11), Inches(0.6))
    run = subtitle.paragraphs[0].add_run()
    run.text = "Client Insight Brief"
    run.font.size = Pt(18)
    run.font.color.rgb = _MUTED


def _bullet_slide(slide, heading: str, items: list[str], numbered: bool = False, accent=None) -> None:
    _page_header(slide, heading)
    box = _textbox(slide, _MARGIN, Inches(1.6), _CONTENT_W, _SLIDE_H - Inches(2.2))
    box.word_wrap = True
    tf = box
    for i, item in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(14)
        prefix = f"{i + 1}.  " if numbered else "•  "
        run = p.add_run()
        run.text = f"{prefix}{item}"
        run.font.size = Pt(18)
        run.font.color.rgb = accent if accent else _INK


def _sentiment_slide(slide, brief: InsightResponse) -> None:
    _page_header(slide, "Sentiment Breakdown")
    columns = [
        ("Positive", brief.positive, _POSITIVE),
        ("Negative", brief.negative, _NEGATIVE),
        ("Immediate Attention", brief.urgent, _URGENT),
    ]
    col_width = (_CONTENT_W - Inches(0.6)) // 3
    top = Inches(1.7)

    for i, (label, items, color) in enumerate(columns):
        left = _MARGIN + i * (col_width + Inches(0.3))

        header = _textbox(slide, left, top, col_width, Inches(0.5))
        run = header.paragraphs[0].add_run()
        run.text = label.upper()
        run.font.size = Pt(14)
        run.font.bold = True
        run.font.color.rgb = color

        body = _textbox(slide, left, top + Inches(0.55), col_width, _SLIDE_H - top - Inches(1))
        body.word_wrap = True
        if items:
            for j, item in enumerate(items):
                p = body.paragraphs[0] if j == 0 else body.add_paragraph()
                p.space_after = Pt(10)
                run = p.add_run()
                run.text = f"•  {item}"
                run.font.size = Pt(13)
                run.font.color.rgb = _INK
        else:
            run = body.paragraphs[0].add_run()
            run.text = "Nothing to report."
            run.font.size = Pt(13)
            run.font.italic = True
            run.font.color.rgb = _MUTED


def _sources_slide(slide, sources) -> None:
    _page_header(slide, f"Sources ({len(sources)})")
    box = _textbox(slide, _MARGIN, Inches(1.6), _CONTENT_W, _SLIDE_H - Inches(2.2))
    box.word_wrap = True
    for i, article in enumerate(sources):
        p = box.paragraphs[0] if i == 0 else box.add_paragraph()
        p.space_after = Pt(10)
        run = p.add_run()
        label = f"{i + 1}.  {article.title}"
        if article.source:
            label += f"  ({article.source})"
        run.text = label
        run.font.size = Pt(13)
        run.font.color.rgb = _INK

        run2 = p.add_run()
        run2.text = f"\n     {article.url}"
        run2.font.size = Pt(10)
        run2.font.color.rgb = _MUTED
        run2.hyperlink.address = article.url


def _textbox(slide, left, top, width, height):
    box = slide.shapes.add_textbox(left, top, width, height)
    tf = box.text_frame
    tf.word_wrap = True
    return tf
