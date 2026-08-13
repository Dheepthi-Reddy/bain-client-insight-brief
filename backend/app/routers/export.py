from fastapi import APIRouter
from fastapi.responses import Response

from app.models import InsightResponse
from app.services.docx_service import build_brief_docx
from app.services.pdf_service import build_brief_pdf
from app.services.pptx_service import build_brief_deck

router = APIRouter(prefix="/api/export", tags=["export"])


@router.post("/pdf")
async def export_pdf(brief: InsightResponse) -> Response:
    pdf_bytes = build_brief_pdf(brief)
    filename = f"{brief.company.replace(' ', '_')}_brief.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/pptx")
async def export_pptx(brief: InsightResponse) -> Response:
    
    deck_bytes = build_brief_deck(brief)
    filename = f"{brief.company.replace(' ', '_')}_brief.pptx"
    return Response(
        content=deck_bytes,
        media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/docx")
async def export_docx(brief: InsightResponse) -> Response:

    docx_bytes = build_brief_docx(brief)
    filename = f"{brief.company.replace(' ', '_')}_brief.docx"
    return Response(
        content=docx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
