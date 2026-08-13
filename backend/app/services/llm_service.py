import json

import httpx

from app.config import get_settings
from app.models import Article

settings = get_settings()

GROQ_CHAT_URL = "https://api.groq.com/openai/v1/chat/completions"

SYSTEM_PROMPT = """You are helping a management consulting partner prepare \
for a client conversation. Given a company name and a list of recent news \
article titles, produce a concise, decision-useful, categorized brief.

Respond ONLY with valid JSON matching this exact shape, no other text:
{
  "positive": ["short factual bullets describing favorable developments -- growth, wins, good press"],
  "negative": ["short factual bullets describing unfavorable developments -- setbacks, controversy, risk"],
  "urgent": ["short bullets for anything time-sensitive a partner should be ready to react to immediately in the conversation -- active controversy, ongoing crisis, breaking regulatory/legal action. Leave empty if nothing rises to this level -- most companies on most days have nothing urgent."],
  "top_three": ["the 3 single most important developments a partner must know before the conversation, ranked most important first -- may restate items already captured above"],
  "recommendations": ["2-4 concrete, actionable recommendations for how the partner should approach this client conversation or advise the client, grounded in the specific news above -- not generic advice, and not just questions to ask"]
}

Rules:
- Every bullet goes in exactly one of "positive" or "negative" based on its net effect on the company -- never both, and don't invent a third bucket.
- "urgent" is a small, selective callout on top of that, not a fourth pool of unrelated items -- most runs should return few or zero urgent items.
- "recommendations" must be advisory statements ("Advise the client to...", "Position this as...", "Prepare for...") tied to a specific development above, not open-ended questions.
- If a bucket has nothing to report, return an empty list for it rather than forcing content."""


class LLMGenerationError(Exception):
    """Raised when the LLM call fails or returns something unparseable."""


async def generate_insights(company: str, articles: list[Article]) -> dict:
    if not articles:
        return {
            "positive": [],
            "negative": [],
            "urgent": [],
            "top_three": [],
            "recommendations": [],
        }

    headlines = "\n".join(f"- {a.title} ({a.source or 'unknown source'})" for a in articles)
    user_prompt = f"Company: {company}\n\nRecent headlines:\n{headlines}"

    if not settings.groq_api_key:
        raise LLMGenerationError(
            "GROQ_API_KEY is not set. Add it to your .env file -- "
            "see .env.example."
        )

    payload = {
        "model": settings.groq_model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.3,
        "response_format": {"type": "json_object"},
    }
    headers = {"Authorization": f"Bearer {settings.groq_api_key}"}

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(GROQ_CHAT_URL, json=payload, headers=headers)
            resp.raise_for_status()
    except httpx.HTTPError as exc:
        raise LLMGenerationError(f"LLM call failed: {exc}") from exc
    except Exception as exc:
        raise LLMGenerationError(f"LLM call failed: {exc}") from exc

    try:
        content = resp.json()["choices"][0]["message"]["content"]
        return json.loads(content)
    except (KeyError, IndexError, ValueError) as exc:
        raise LLMGenerationError(f"Could not parse LLM response: {exc}") from exc
