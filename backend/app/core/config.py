"""Application settings, read from the environment (never hardcoded)."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(case_sensitive=True, extra="ignore")

    # Database
    DATABASE_URL: str
    TEST_DATABASE_URL: str | None = None

    # Auth: JWT_SECRET has no default, so the app refuses to start without it.
    JWT_SECRET: SecretStr = Field(min_length=32)  # HS256 wants >= 256-bit keys (RFC 7518)
    COOKIE_SECURE: bool = False

    # App
    APP_TIMEZONE: str = "UTC"
    LOG_LEVEL: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    LOG_FORMAT: Literal["json", "console"] = "json"

    # AI assistant
    LLM_PROVIDER: Literal["groq", "anthropic"] = "groq"
    GROQ_API_KEY: SecretStr | None = None
    GROQ_MODEL: str = "openai/gpt-oss-120b"
    ANTHROPIC_API_KEY: SecretStr | None = None
    LLM_MODEL: str = "claude-opus-5-5"


@lru_cache
def get_settings() -> Settings:
    return Settings()  # values come from the environment
