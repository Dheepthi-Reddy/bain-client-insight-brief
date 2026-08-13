import time

from app.models import InsightResponse

_TTL_SECONDS = 600  # 10 minutes
_store: dict[str, tuple[float, InsightResponse]] = {}


def get(company: str) -> InsightResponse | None:
    entry = _store.get(_normalize(company))
    if entry is None:
        return None
    expires_at, response = entry
    if time.time() > expires_at:
        _store.pop(_normalize(company), None)
        return None
    return response


def set(company: str, response: InsightResponse) -> None:
    _store[_normalize(company)] = (time.time() + _TTL_SECONDS, response)


def _normalize(company: str) -> str:
    return company.strip().lower()
