import logging

from fastapi import APIRouter, HTTPException

from app.models import InsightRequest, InsightResponse
from app.services import brief_cache
from app.services.llm_service import LLMGenerationError, generate_insights
from app.services.news_service import NewsFetchError, fetch_recent_articles

router = APIRouter(prefix="/api", tags=["insights"])
logger = logging.getLogger(__name__)


@router.post("/insights", response_model=InsightResponse)
async def get_insights(request: InsightRequest) -> InsightResponse:

    cached = brief_cache.get(request.company)
    if cached is not None:
        logger.info("Serving cached brief for '%s'", request.company)
        return cached

    try:
        articles = await fetch_recent_articles(request.company)
    except NewsFetchError as exc:
        if exc.rate_limited:
            logger.warning("News source rate-limited for '%s': %s", request.company, exc)
            raise HTTPException(
                status_code=503,
                detail="Our news source is temporarily busy. Please try again in a minute.",
            ) from exc
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    try:
        insights = await generate_insights(request.company, articles)
    except LLMGenerationError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    response = InsightResponse(
        company=request.company,
        positive=insights.get("positive", []),
        negative=insights.get("negative", []),
        urgent=insights.get("urgent", []),
        top_three=insights.get("top_three", []),
        recommendations=insights.get("recommendations", []),
        sources=articles,
    )
    brief_cache.set(request.company, response)
    return response
