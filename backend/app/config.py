import os
from functools import lru_cache

from dotenv import load_dotenv

load_dotenv()


class Settings:

    groq_api_key: str = os.getenv("GROQ_API_KEY", "")
    groq_model: str = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")

    gdelt_base_url: str = "https://api.gdeltproject.org/api/v2/doc/doc"

    newsapi_key: str = os.getenv("NEWSAPI_KEY", "")
    newsapi_base_url: str = "https://newsapi.org/v2/everything"

    max_articles: int = int(os.getenv("MAX_ARTICLES", "10"))

    frontend_origin: str = os.getenv("FRONTEND_ORIGIN", "http://localhost:5173")


@lru_cache
def get_settings() -> Settings:
    return Settings()
