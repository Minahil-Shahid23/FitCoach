"""All configuration comes from environment variables, read once into Settings.

Keeping one class means nobody has to search the code to learn what can be configured, and
secrets never end up hard-coded.
"""

from functools import lru_cache
from typing import Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

WEAK_SECRET_MARKERS = ("change-me", "dev-only", "secret-secret")


class Settings(BaseSettings):
    """Typed view of the environment (spec section 4)."""

    # hide_input_in_errors: a bad setting must not print the secrets into the start-up log.
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)

    ENV: Literal["dev", "test", "prod"] = "dev"
    DATABASE_URL: str
    JWT_SECRET: str
    ACCESS_TOKEN_MINUTES: int = 15
    REFRESH_TOKEN_DAYS: int = 14
    CORS_ORIGINS: str = "http://localhost:3000"
    ANALYZER: Literal["dummy", "real", "aiml"] = "dummy"
    AIML_DIR: str = "./aiml"
    MODELS_DIR: str = "./models_store"
    DATASETS_DIR: str = "./datasets_store"
    CORRECT_SCORE_THRESHOLD: float = 70
    RESUME_WINDOW_MINUTES: int = 10
    WS_MAX_FPS: int = 30
    WS_IDLE_TIMEOUT_S: float = 30
    REP_DETAIL_RETENTION_DAYS: int = 90
    LLM_PROVIDER: Literal["mock", "http"] = "mock"
    LLM_API_KEY: str = ""
    LLM_BASE_URL: str = ""
    LLM_MODEL: str = ""
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    EMAIL_FROM: str = ""
    FRONTEND_URL: str = "http://localhost:3000"
    LOG_LEVEL: str = "INFO"
    BCRYPT_ROUNDS: int = 12
    DOCS_ENABLED: bool = True
    TRUST_PROXY_HEADERS: bool = False

    @property
    def cors_origin_list(self) -> list[str]:
        """CORS_ORIGINS is comma-separated because environment variables are plain strings."""
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @model_validator(mode="after")
    def refuse_weak_production_settings(self) -> "Settings":
        """Fail at start-up rather than run production with a guessable signing key."""
        if self.ENV != "prod":
            return self
        secret = self.JWT_SECRET
        if len(secret) < 32 or any(marker in secret for marker in WEAK_SECRET_MARKERS):
            raise ValueError("JWT_SECRET is weak: use at least 32 random characters in prod")
        if self.BCRYPT_ROUNDS < 12:
            raise ValueError("BCRYPT_ROUNDS must be at least 12 in prod")
        return self


@lru_cache
def get_settings() -> Settings:
    """Cached so the environment is parsed once; tests clear the cache to change values."""
    return Settings()
