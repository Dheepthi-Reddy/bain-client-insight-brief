from fpdf import FPDF

from app.models import InsightResponse

_MARGIN = 18
_INK = (20, 33, 61)  
_MUTED = (107, 101, 88) 
_LINK_COLOR = (125, 90, 44)  
_ACCENT = (203, 32, 38)  

_CHAR_REPLACEMENTS = {
    "‘": "'", "’": "'",  # curly single quotes
    "“": '"', "”": '"',  # curly double quotes
    "–": "-", "—": "--",  # en dash, em dash
    "…": "...",  # ellipsis
    "•": "-",  # bullet
    " ": " ",  # non-breaking space
    "€": "EUR", "£": "GBP", "¥": "JPY", "₹": "INR",
}


def _pdf_safe(text: str) -> str:
    for char, replacement in _CHAR_REPLACEMENTS.items():
        text = text.replace(char, replacement)

    return text.encode("latin-1", "ignore").decode("latin-1")


def build_brief_pdf(brief: InsightResponse) -> bytes:
    pdf = FPDF(format="A4")
    pdf.set_margins(_MARGIN, _MARGIN, _MARGIN)
    pdf.set_auto_page_break(auto=True, margin=_MARGIN)
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 13)
    pdf.set_text_color(*_ACCENT)
    pdf.cell(0, 8, "BAIN & COMPANY", new_x="LMARGIN", new_y="NEXT")
    pdf.set_draw_color(*_ACCENT)
    pdf.set_line_width(0.8)
    rule_y = pdf.get_y() + 1
    pdf.line(_MARGIN, rule_y, _MARGIN + 42, rule_y)
    pdf.ln(7)

    pdf.set_text_color(*_INK)
    pdf.set_font("Helvetica", "B", 20)
    pdf.multi_cell(0, 10, _pdf_safe(brief.company), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(*_MUTED)
    pdf.cell(0, 6, "Client Insight Brief", new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(*_INK)
    pdf.ln(4)

    _section(pdf, "Top 3 Insights", brief.top_three, numbered=True)
    _section(pdf, "Positive", brief.positive)
    _section(pdf, "Negative", brief.negative)
    _section(pdf, "Immediate Attention Needed", brief.urgent)
    _section(pdf, "Recommendations", brief.recommendations)

    if brief.sources:
        pdf.set_font("Helvetica", "B", 12)
        pdf.cell(0, 8, f"Sources ({len(brief.sources)})", new_x="LMARGIN", new_y="NEXT")
        pdf.ln(1)
        for i, article in enumerate(brief.sources, start=1):
            pdf.set_font("Helvetica", "", 10)
            pdf.set_text_color(*_INK)
            label = f"{i}. {article.title}"
            if article.source:
                label += f"  ({article.source})"
            pdf.multi_cell(0, 6, _pdf_safe(label), new_x="LMARGIN", new_y="NEXT")

            pdf.set_font("Helvetica", "U", 9)
            pdf.set_text_color(*_LINK_COLOR)

            pdf.multi_cell(
                0, 5, _pdf_safe(article.url), new_x="LMARGIN", new_y="NEXT", link=article.url
            )
            pdf.set_text_color(*_INK)
            pdf.ln(1)

    return bytes(pdf.output())


def _section(pdf: FPDF, title: str, items: list[str], numbered: bool = False) -> None:
    if not items:
        return
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, title, new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    for i, item in enumerate(items, start=1):
        prefix = f"{i}. " if numbered else "-  "
        pdf.multi_cell(0, 6, _pdf_safe(f"{prefix}{item}"), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)
