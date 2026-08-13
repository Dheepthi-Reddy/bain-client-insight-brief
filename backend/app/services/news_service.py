"""
Fetches recent news articles for a given company.

Primary source: GDELT's DOC 2.0 API -- public, free, no signup needed,
indexes global news within minutes of publication.

Fallback source: NewsAPI -- used when GDELT rate-limits us (its free tier
has no published quota and can throttle unpredictably on shared IPs).
Requires a free API key but no payment.

Both providers are isolated behind this one module. The rest of the app
only depends on `fetch_recent_articles`, so this fallback -- or swapping
either provider entirely -- never touches calling code.
"""
import asyncio
import logging
import re

import httpx

from app.config import get_settings
from app.models import Article

settings = get_settings()
logger = logging.getLogger(__name__)

_MAX_RETRIES = 3
_BACKOFF_SECONDS = 5

# Fetch more raw records than we plan to show. The relevance filter below
# throws away a meaningful fraction of what GDELT returns (see
# _NON_NEWS_DOMAINS), so pulling exactly `max_articles` raw and filtering
# would often leave too few -- or zero -- real results.
_RAW_FETCH_MULTIPLIER = 4
_MAX_RAW_FETCH = 50

# Domains GDELT indexes that are never actual news coverage. A company
# name matching the title on one of these is almost always a package
# name or repo name (e.g. a PyPI project literally named
# "*-tools-stripe"), not a news story about the company. Confirmed by
# testing live: an unquoted "Stripe" query surfaces PyPI package pages
# alongside real news, and the title-only filter alone lets them through
# since the company name is technically present in the title text.
_NON_NEWS_DOMAINS = {
    "pypi.org", "npmjs.com", "rubygems.org", "crates.io", "nuget.org",
    "packagist.org", "github.com", "gitlab.com", "bitbucket.org",
    "sourceforge.net", "hub.docker.com", "readthedocs.io",
    "stackoverflow.com", "stackexchange.com",
}


class NewsFetchError(Exception):
    """
    Raised when no news source (primary or fallback) could be reached.

    `rate_limited` lets the router distinguish "GDELT/NewsAPI throttled
    us" from other failures (network down, malformed response, etc.).
    This matters in practice: GDELT is keyless and rate-limits by IP,
    and free hosts like Render route many tenants through shared
    outbound IPs, so a 429 here is a real, somewhat expected occurrence
    in production -- not the same kind of problem as the API being
    unreachable. The router uses this to show a partner a clean "try
    again in a moment" message instead of a raw exception string.
    """

    def __init__(self, message: str, rate_limited: bool = False):
        super().__init__(message)
        self.rate_limited = rate_limited


def _passes_domain_filter(article: Article) -> bool:
    """Always-on floor, at every relevance tier below: package registries
    and code hosts are never news, no matter how loosely we're matching
    the title text."""
    if not article.source:
        return True
    return not any(
        article.source.lower() == d or article.source.lower().endswith(f".{d}")
        for d in _NON_NEWS_DOMAINS
    )


def _matches_strict(article: Article, company: str) -> bool:
    """
    Whole-word match in the title. A naive `"stripe" in title.lower()`
    also matches inside unrelated words like "stripes" (e.g. a fish with
    yellow and black stripes), which was confirmed live -- letting that
    kind of noise reach the LLM produces a summary that name-drops
    unrelated content. `\\b...\\b` still matches "Stripe's" (apostrophe
    is a non-word boundary) but not "stripes" (the trailing "s" keeps it
    inside one word).
    """
    return re.search(rf"\b{re.escape(company)}\b", article.title, re.IGNORECASE) is not None


def _matches_loose(article: Article, company: str) -> bool:
    """Plain substring match, no word boundary. Looser than the strict
    tier on purpose -- see _select_relevant for when this gets used."""
    return company.lower() in article.title.lower()


def _select_relevant(articles: list[Article], company: str) -> list[Article]:
    """
    Three progressively looser relevance tiers, stopping at the first
    one that finds anything, instead of a single strict filter that can
    leave a real, legitimately-covered company with zero results.

    The strict tier is what catches "stripes" and "*-tools-stripe"
    style noise (see _matches_strict/_matches_loose docstrings) -- but
    for less-covered companies, genuine news coverage may not put the
    exact company name in the headline as a clean whole word. A filter
    that's strict enough to reject noise is also strict enough to
    occasionally reject signal, and the product goal here is "always
    show something recent, even if imperfect" over "show nothing rather
    than risk an imperfect match." The domain filter (always applied,
    every tier) is what keeps that from meaning "show literal garbage."
    """
    domain_ok = [a for a in articles if _passes_domain_filter(a)]

    strict = [a for a in domain_ok if _matches_strict(a, company)]
    if strict:
        return strict

    loose = [a for a in domain_ok if _matches_loose(a, company)]
    if loose:
        return loose

    # Even our loosest title-text match found nothing. GDELT's own
    # search already required the term to appear somewhere (title or
    # body) for the article to be returned at all, so at this point
    # trust GDELT's own matching rather than surfacing an empty brief
    # for a company that may well have real, if less headline-prominent,
    # coverage.
    return domain_ok


async def fetch_recent_articles(company: str) -> list[Article]:
    try:
        articles = await _fetch_from_gdelt(company)
        source_used = "GDELT"
    except NewsFetchError as gdelt_error:
        if not settings.newsapi_key:
            raise gdelt_error
        try:
            articles = await _fetch_from_newsapi(company)
            source_used = "NewsAPI (GDELT fallback)"
        except NewsFetchError as newsapi_error:
            # Only "both sides agree it's a rate limit" counts as
            # rate_limited overall -- if either failure was something
            # else (e.g. a real outage), that's a more serious problem
            # than "try again shortly" and should say so.
            raise NewsFetchError(
                f"Both news sources failed. GDELT: {gdelt_error} | "
                f"NewsAPI: {newsapi_error}",
                rate_limited=gdelt_error.rate_limited and newsapi_error.rate_limited,
            ) from newsapi_error

    relevant = _select_relevant(articles, company)[: settings.max_articles]
    logger.info(
        "News fetch for '%s' via %s: %d raw articles, %d after relevance tiering",
        company, source_used, len(articles), len(relevant),
    )
    return relevant


def _raw_fetch_count() -> int:
    return min(_MAX_RAW_FETCH, settings.max_articles * _RAW_FETCH_MULTIPLIER)


_SIMPLE_TOKEN = re.compile(r"^[A-Za-z0-9]+$")


def _query_variants(company: str) -> list[str]:
    if _SIMPLE_TOKEN.match(company):
        return [company]
    return [f'"{company}"', company]


async def _fetch_from_gdelt(company: str) -> list[Article]:
    last_error: Exception | None = None
    got_any_clean_response = False

    for variant in _query_variants(company):
        try:
            articles = await _fetch_gdelt_query(variant)
        except NewsFetchError as exc:
            last_error = exc
            continue
        got_any_clean_response = True
        if articles:
            return articles

    if not got_any_clean_response and last_error is not None:
        raise last_error

    return []


async def _fetch_gdelt_query(query: str) -> list[Article]:
    last_error: Exception | None = None
    was_transient_failure = False
    data = None

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            for attempt in range(1, _MAX_RETRIES + 1):
                maxrecords = max(10, _raw_fetch_count() // attempt)
                params = {
                    "query": query,
                    "mode": "artlist",
                    "maxrecords": str(maxrecords),
                    "sort": "datedesc",
                    "format": "json",
                }
                try:
                    resp = await client.get(settings.gdelt_base_url, params=params)
                    if resp.status_code == 429:
                        was_transient_failure = True
                        if attempt < _MAX_RETRIES:
                            await asyncio.sleep(_BACKOFF_SECONDS * attempt)
                            continue
                    resp.raise_for_status()

                    if not resp.text.strip():
                        data = {"articles": []}
                        last_error = None
                        break

                    try:
                        data = resp.json()
                        last_error = None
                        break
                    except ValueError as exc:
                        was_transient_failure = True
                        last_error = exc
                        logger.warning(
                            "GDELT returned unparseable JSON for query %r (attempt %d/%d, "
                            "maxrecords=%d): %s. Body preview: %r",
                            query, attempt, _MAX_RETRIES, maxrecords, exc, resp.text[:200],
                        )
                        if attempt < _MAX_RETRIES:
                            await asyncio.sleep(_BACKOFF_SECONDS * attempt)
                            continue
                        break
                except httpx.HTTPError as exc:
                    last_error = exc
                    if "429" in str(exc):
                        was_transient_failure = True
                        if attempt < _MAX_RETRIES:
                            await asyncio.sleep(_BACKOFF_SECONDS * attempt)
                            continue
                    break
    except Exception as exc:
        raise NewsFetchError(f"GDELT request failed: {exc}") from exc

    if data is None:
        raise NewsFetchError(
            f"GDELT request failed: {last_error}", rate_limited=was_transient_failure
        ) from last_error

    raw_articles = data.get("articles", [])

    return [
        Article(
            title=a.get("title", "Untitled"),
            url=a.get("url", ""),
            source=a.get("domain"),
            published_at=a.get("seendate"),
        )
        for a in raw_articles
        if a.get("url")
    ]


async def _fetch_from_newsapi(company: str) -> list[Article]:
    if not settings.newsapi_key:
        raise NewsFetchError("NEWSAPI_KEY is not set.")

    params = {
        "q": company,
        "sortBy": "publishedAt",
        "pageSize": _raw_fetch_count(),
        "language": "en",
        "apiKey": settings.newsapi_key,
    }

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(settings.newsapi_base_url, params=params)
            resp.raise_for_status()
    except httpx.HTTPError as exc:
        raise NewsFetchError(f"NewsAPI request failed: {exc}") from exc
    except Exception as exc:
        raise NewsFetchError(f"NewsAPI request failed: {exc}") from exc

    data = resp.json()
    raw_articles = data.get("articles", [])

    return [
        Article(
            title=a.get("title", "Untitled"),
            url=a.get("url", ""),
            source=(a.get("source") or {}).get("name"),
            published_at=a.get("publishedAt"),
        )
        for a in raw_articles
        if a.get("url")
    ]
