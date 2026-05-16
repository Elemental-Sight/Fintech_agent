"""Application configuration via environment variables."""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "VN FinIntel MVP"
    debug: bool = False

    database_url: str = Field(
        default="postgresql+asyncpg://postgres:postgres@localhost:5432/fintel",
        description="Async SQLAlchemy URL",
    )

    redis_url: str = Field(default="redis://localhost:6379/0")

    xai_api_key: str | None = Field(default=None, description="xAI Grok API key")
    xai_base_url: str = Field(default="https://api.groq.com/openai/v1")
    xai_router_model: str = Field(default="meta-llama/llama-4-scout-17b-16e-instruct")
    xai_sentiment_model: str = Field(default="meta-llama/llama-4-scout-17b-16e-instruct")
    xai_advisory_model: str = Field(default="meta-llama/llama-4-scout-17b-16e-instruct")

    http_timeout_seconds: float = Field(default=30.0)
    yahoo_max_retries: int = Field(default=3)

    cache_ttl_ohlcv_seconds: int = Field(default=3600)
    cache_ttl_meta_seconds: int = Field(default=86400)
    cache_ttl_indicator_seconds: int = Field(default=3600)
    cache_ttl_news_seconds: int = Field(default=1800)

    rss_feed_urls: str = Field(
        default=("https://cafef.vn/rss/home.rss,https://cafef.vn/rss/chung-khoan.rss"),
        description="Comma-separated RSS URLs",
    )

    cafef_search_base: str = Field(
        default="https://cafef.vn/tim-kiem-all/",
        description="MVP: news discovery template; adapter builds query URL.",
    )

    advisory_disclaimer: str = (
        "This output is informational only and is not investment advice, "
        "an offer, or a recommendation. Past performance does not guarantee future results."
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
