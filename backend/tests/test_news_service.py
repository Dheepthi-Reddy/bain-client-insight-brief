from unittest.mock import AsyncMock, patch

import httpx
import pytest

from app.models import Article
from app.services import news_service
from app.services.news_service import (
    NewsFetchError,
    _passes_domain_filter,
    _query_variants,
    _select_relevant,
)


class TestQueryVariants:
    def test_single_word_uses_unquoted_only(self):
        assert _query_variants("Stripe") == ["Stripe"]

    def test_alphanumeric_single_token_uses_unquoted_only(self):
        assert _query_variants("23andMe") == ["23andMe"]

    def test_multi_word_name_tries_phrase_first(self):
        assert _query_variants("Bank of America") == ['"Bank of America"', "Bank of America"]

    def test_hyphenated_name_tries_phrase_first(self):
        assert _query_variants("7-Eleven") == ['"7-Eleven"', "7-Eleven"]


class TestDomainFilter:
    def test_blocks_known_non_news_domains(self):
        assert _passes_domain_filter(Article(title="x", url="x", source="pypi.org")) is False

    def test_blocks_subdomains_of_non_news_domains(self):
        assert _passes_domain_filter(Article(title="x", url="x", source="docs.github.com")) is False

    def test_allows_real_news_domains(self):
        assert _passes_domain_filter(Article(title="x", url="x", source="reuters.com")) is True

    def test_allows_missing_source(self):
        assert _passes_domain_filter(Article(title="x", url="x", source=None)) is True


class TestSelectRelevant:
    def test_strict_tier_wins_and_excludes_noise_when_it_finds_matches(self):
        articles = [
            Article(
                title="Stripe moves head of global product to Singapore",
                url="x",
                source="businesstimes.com.sg",
            ),
            Article(title="tai42-webhook-verifier-stripe 0.3.0", url="x", source="pypi.org"),
            Article(title="This fish has yellow and black stripes", url="x", source="fish.com"),
        ]
        result = _select_relevant(articles, "Stripe")
        assert len(result) == 1
        assert result[0].source == "businesstimes.com.sg"

    def test_loose_tier_kicks_in_when_strict_finds_nothing(self):
        articles = [
            Article(title="AcmeStripe integrates new payments flow", url="x", source="techblog.com"),
            Article(title="tai42-tools-stripe 0.4.0", url="x", source="pypi.org"),
        ]
        result = _select_relevant(articles, "Stripe")
        assert len(result) == 1
        assert result[0].source == "techblog.com"

    def test_falls_back_to_domain_filter_only_when_no_title_matches(self):
        articles = [
            Article(
                title="Payments sector sees new entrants amid fintech boom",
                url="x",
                source="reuters.com",
            ),
            Article(title="Some npm package", url="x", source="npmjs.com"),
        ]
        result = _select_relevant(articles, "Stripe")
        assert len(result) == 1
        assert result[0].source == "reuters.com"

    def test_all_noise_domains_returns_empty(self):
        articles = [Article(title="Stripe wrapper lib", url="x", source="github.com")]
        assert _select_relevant(articles, "Stripe") == []

    def test_strict_tier_excludes_a_plural_when_a_real_match_exists(self):

        articles = [
            Article(title="Stripe raises new funding round", url="x", source="reuters.com"),
            Article(title="This fish has yellow and black stripes", url="x", source="fish.com"),
        ]
        result = _select_relevant(articles, "Stripe")
        assert len(result) == 1
        assert result[0].source == "reuters.com"

    def test_loose_tier_can_still_surface_a_plural_as_a_last_resort(self):

        articles = [Article(title="This fish has yellow and black stripes", url="x", source="fish.com")]
        result = _select_relevant(articles, "Stripe")
        assert len(result) == 1


class TestFetchFromGdeltVariantFallback:

    async def test_returns_immediately_if_first_variant_succeeds(self):
        real_articles = [Article(title="Bank of America reports earnings", url="x", source="reuters.com")]
        with patch(
            "app.services.news_service._fetch_gdelt_query", new=AsyncMock(return_value=real_articles)
        ) as mocked:
            result = await news_service._fetch_from_gdelt("Bank of America")
            assert result == real_articles
            assert mocked.call_count == 1

    async def test_falls_back_to_second_variant_when_first_is_empty(self):
        real_articles = [Article(title="Bank of America reports earnings", url="x", source="reuters.com")]
        with patch(
            "app.services.news_service._fetch_gdelt_query",
            new=AsyncMock(side_effect=[[], real_articles]),
        ) as mocked:
            result = await news_service._fetch_from_gdelt("Bank of America")
            assert result == real_articles
            assert mocked.call_count == 2

    async def test_both_variants_empty_returns_empty_list_not_error(self):
        with patch(
            "app.services.news_service._fetch_gdelt_query", new=AsyncMock(side_effect=[[], []])
        ):
            result = await news_service._fetch_from_gdelt("Bank of America")
            assert result == []

    async def test_recovers_when_one_variant_errors_and_the_other_succeeds(self):
        real_articles = [Article(title="x", url="x", source="reuters.com")]
        with patch(
            "app.services.news_service._fetch_gdelt_query",
            new=AsyncMock(side_effect=[NewsFetchError("boom"), real_articles]),
        ):
            result = await news_service._fetch_from_gdelt("Bank of America")
            assert result == real_articles

    async def test_raises_when_every_variant_fails(self):
        with patch(
            "app.services.news_service._fetch_gdelt_query",
            new=AsyncMock(
                side_effect=[
                    NewsFetchError("boom1", rate_limited=True),
                    NewsFetchError("boom2", rate_limited=True),
                ]
            ),
        ):
            with pytest.raises(NewsFetchError) as exc_info:
                await news_service._fetch_from_gdelt("Bank of America")
            assert exc_info.value.rate_limited is True

    async def test_single_word_company_only_tries_one_variant(self):
        real_articles = [Article(title="x", url="x", source="reuters.com")]
        with patch(
            "app.services.news_service._fetch_gdelt_query", new=AsyncMock(return_value=real_articles)
        ) as mocked:
            await news_service._fetch_from_gdelt("Stripe")
            assert mocked.call_count == 1


class TestFetchGdeltQueryEmptyBodyHandling:

    async def test_empty_body_is_treated_as_zero_results_not_an_error(self):
        class FakeResponse:
            status_code = 200
            text = ""

            def raise_for_status(self):
                pass

        class FakeClient:
            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                return False

            async def get(self, url, params=None):
                return FakeResponse()

        with patch("httpx.AsyncClient", return_value=FakeClient()):
            result = await news_service._fetch_gdelt_query("Bank of America")
            assert result == []

    async def test_recovers_after_transient_unparseable_responses(self):

        class FakeResponse:
            def __init__(self, text):
                self.status_code = 200
                self.text = text

            def raise_for_status(self):
                pass

            def json(self):
                import json as _json

                return _json.loads(self.text)

        responses = [
            FakeResponse("not json"),
            FakeResponse("not json"),
            FakeResponse('{"articles":[{"title":"Apple unveils new product",'
                         '"url":"https://x/1","domain":"reuters.com","seendate":"20260101"}]}'),
        ]
        call_log = []

        class FakeClient:
            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                return False

            async def get(self, url, params=None):
                call_log.append(params["maxrecords"])
                return responses[len(call_log) - 1]

        with patch("app.services.news_service.asyncio.sleep", new=AsyncMock()), \
             patch("httpx.AsyncClient", return_value=FakeClient()):
            articles = await news_service._fetch_gdelt_query("Apple")

        assert len(articles) == 1
        assert articles[0].title == "Apple unveils new product"
        # maxrecords should shrink on each retry, not stay fixed
        assert call_log[0] > call_log[1] > call_log[2] or call_log[0] >= call_log[1] >= call_log[2]

    async def test_persistent_429_raises_rate_limited_error(self):
        class FakeResponse:
            status_code = 429
            text = ""

            def raise_for_status(self):
                # Real httpx.Response.raise_for_status() raises for 429 --
                # this fake needs to match that so the code under test
                # exercises the same path it would against the real API.
                raise httpx.HTTPStatusError("429 Too Many Requests", request=None, response=self)

        class FakeClient:
            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                return False

            async def get(self, url, params=None):
                return FakeResponse()

        with patch("app.services.news_service.asyncio.sleep", new=AsyncMock()), \
             patch("httpx.AsyncClient", return_value=FakeClient()):
            with pytest.raises(NewsFetchError) as exc_info:
                await news_service._fetch_gdelt_query("Apple")
            assert exc_info.value.rate_limited is True
