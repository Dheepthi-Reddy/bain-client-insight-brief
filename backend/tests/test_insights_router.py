from unittest.mock import AsyncMock, patch

from app.services.news_service import NewsFetchError


def test_happy_path(client, sample_article, sample_insights_dict):
    with patch(
        "app.routers.insights.fetch_recent_articles", new=AsyncMock(return_value=[sample_article])
    ), patch(
        "app.routers.insights.generate_insights", new=AsyncMock(return_value=sample_insights_dict)
    ):
        resp = client.post("/api/insights", json={"company": "Stripe"})

    assert resp.status_code == 200
    body = resp.json()
    assert body["positive"] == sample_insights_dict["positive"]
    assert body["recommendations"] == sample_insights_dict["recommendations"]
    # Fields that were deliberately removed/renamed earlier shouldn't
    # silently reappear.
    assert "summary" not in body
    assert "talking_points" not in body
    assert "key_points" not in body


def test_numeric_company_is_rejected_before_any_fetch(client):
    with patch("app.routers.insights.fetch_recent_articles", new=AsyncMock()) as fetch_mock:
        resp = client.post("/api/insights", json={"company": "123"})

    assert resp.status_code == 422
    assert "company name" in resp.json()["detail"][0]["msg"].lower()
    fetch_mock.assert_not_called()


def test_rate_limited_news_source_shows_a_clean_message(client):
    with patch(
        "app.routers.insights.fetch_recent_articles",
        new=AsyncMock(side_effect=NewsFetchError("Client error '429 Too Many Requests'", rate_limited=True)),
    ):
        resp = client.post("/api/insights", json={"company": "Google"})

    assert resp.status_code == 503
    detail = resp.json()["detail"]
    assert "429" not in detail
    assert "try again" in detail.lower()


def test_non_rate_limited_failure_shows_full_detail(client):
    """Genuine failures (not a rate limit) keep the detailed message --
    it's useful for debugging and isn't shown as a scary raw exception,
    just a specific one."""
    with patch(
        "app.routers.insights.fetch_recent_articles",
        new=AsyncMock(side_effect=NewsFetchError("Connection refused", rate_limited=False)),
    ):
        resp = client.post("/api/insights", json={"company": "Meta"})

    assert resp.status_code == 502
    assert "Connection refused" in resp.json()["detail"]


def test_no_articles_found_returns_a_normal_empty_brief_not_an_error(client):
    with patch("app.routers.insights.fetch_recent_articles", new=AsyncMock(return_value=[])), patch(
        "app.routers.insights.generate_insights",
        new=AsyncMock(
            return_value={
                "positive": [],
                "negative": [],
                "urgent": [],
                "top_three": [],
                "recommendations": [],
            }
        ),
    ):
        resp = client.post("/api/insights", json={"company": "Some Rare Co"})

    assert resp.status_code == 200
    body = resp.json()
    assert body["sources"] == []
    assert body["positive"] == []


def test_repeat_lookup_is_served_from_cache(client, sample_article, sample_insights_dict):
    """Same company, different case/whitespace, should hit the cache and
    never call the news/LLM services more than once."""
    with patch(
        "app.routers.insights.fetch_recent_articles", new=AsyncMock(return_value=[sample_article])
    ) as fetch_mock, patch(
        "app.routers.insights.generate_insights", new=AsyncMock(return_value=sample_insights_dict)
    ) as llm_mock:
        client.post("/api/insights", json={"company": "Stripe"})
        client.post("/api/insights", json={"company": "stripe"})
        client.post("/api/insights", json={"company": " Stripe "})

    assert fetch_mock.call_count == 1
    assert llm_mock.call_count == 1


def test_different_companies_are_not_conflated_by_the_cache(
    client, sample_article, sample_insights_dict
):
    with patch(
        "app.routers.insights.fetch_recent_articles", new=AsyncMock(return_value=[sample_article])
    ) as fetch_mock, patch(
        "app.routers.insights.generate_insights", new=AsyncMock(return_value=sample_insights_dict)
    ):
        client.post("/api/insights", json={"company": "Stripe"})
        client.post("/api/insights", json={"company": "Microsoft"})

    assert fetch_mock.call_count == 2
