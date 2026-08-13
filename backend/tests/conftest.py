import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models import Article
from app.services import brief_cache


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture(autouse=True)
def clear_brief_cache():
    brief_cache._store.clear()
    yield
    brief_cache._store.clear()


@pytest.fixture
def sample_article():
    return Article(
        title="Stripe raises new funding round",
        url="https://example.com/1",
        source="reuters.com",
        published_at=None,
    )


@pytest.fixture
def sample_insights_dict():
    return {
        "positive": ["Raised a new funding round"],
        "negative": [],
        "urgent": [],
        "top_three": ["New funding round"],
        "recommendations": ["Ask about use of proceeds"],
    }


@pytest.fixture
def sample_brief_payload():
    """A full InsightResponse-shaped dict, for hitting /api/export/* endpoints."""
    return {
        "company": "Stripe",
        "positive": ["Raised a €120M funding round"],
        "negative": [],
        "urgent": [],
        "top_three": ["New funding round"],
        "recommendations": ["Ask about use of proceeds"],
        "sources": [
            {
                "title": "Stripe raises new funding",
                "url": "https://example.com/1",
                "source": "reuters.com",
                "published_at": None,
            }
        ],
    }
