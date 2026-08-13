import time

from app.models import InsightResponse
from app.services import brief_cache


def _sample_response(company="Stripe"):
    return InsightResponse(
        company=company,
        positive=[],
        negative=[],
        urgent=[],
        top_three=[],
        recommendations=[],
        sources=[],
    )


def test_miss_returns_none():
    assert brief_cache.get("Nonexistent Co") is None


def test_set_then_get_returns_the_same_response():
    response = _sample_response()
    brief_cache.set("Stripe", response)
    assert brief_cache.get("Stripe") == response


def test_lookup_is_case_and_whitespace_insensitive():
    response = _sample_response()
    brief_cache.set("Stripe", response)
    assert brief_cache.get("  STRIPE  ") == response


def test_different_company_is_a_cache_miss():
    brief_cache.set("Stripe", _sample_response("Stripe"))
    assert brief_cache.get("Microsoft") is None


def test_expired_entry_is_a_miss(monkeypatch):
    response = _sample_response()
    brief_cache.set("Stripe", response)

    future = time.time() + brief_cache._TTL_SECONDS + 1
    monkeypatch.setattr(brief_cache.time, "time", lambda: future)

    assert brief_cache.get("Stripe") is None
