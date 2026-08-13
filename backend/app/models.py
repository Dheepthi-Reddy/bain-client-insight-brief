import re

from pydantic import BaseModel, Field, field_validator


class InsightRequest(BaseModel):
    company: str = Field(..., min_length=1, description="Company name to research")

    @field_validator("company")
    @classmethod
    def company_looks_like_a_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Please enter a company name.")
        if not re.search(r"[A-Za-z]", cleaned):
            raise ValueError(
                "That doesn't look like a company name. Try something like "
                "Stripe, Unilever, or Databricks."
            )
        return cleaned


class Article(BaseModel):
    title: str
    url: str
    source: str | None = None
    published_at: str | None = None


class InsightResponse(BaseModel):
    company: str
    positive: list[str]
    negative: list[str]
    urgent: list[str]
    top_three: list[str]
    recommendations: list[str]
    sources: list[Article]
