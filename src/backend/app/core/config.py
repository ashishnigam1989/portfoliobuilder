"""Process settings. Blank AI and payment keys are valid through M5 (DOC-P7-02)."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

_REPO_ROOT = Path(__file__).resolve().parents[4]
_ENV_FILE = _REPO_ROOT / ".env"


class Settings(BaseSettings):
    """Environment contract for the API and worker processes.

    Session secrets may be empty in M0 because no auth route is mounted.
    M1 must reject empty session secrets before it issues cookies.
    """

    model_config = SettingsConfigDict(
        env_file=str(_ENV_FILE) if _ENV_FILE.is_file() else None,
        env_file_encoding="utf-8",
        extra="ignore",
        env_ignore_empty=True,
    )

    app_env: str = "local"
    log_level: str = "INFO"
    database_url: str = "postgresql+asyncpg://pb_app_rw@localhost:5432/portfoliobuilder"
    migrator_database_url: str = (
        "postgresql+asyncpg://pb_migrator@localhost:5432/portfoliobuilder"
    )
    redis_url: str = "redis://localhost:6379/0"
    redis_queue_url: str = "redis://localhost:6379/1"
    session_secret: str = ""
    csrf_secret: str = ""
    openai_api_key: str = ""
    anthropic_api_key: str = ""
    razorpay_key_id: str = ""
    razorpay_key_secret: str = ""
    razorpay_webhook_secret: str = ""
    stripe_secret_key: str = ""
    stripe_webhook_secret: str = ""
    otel_exporter_otlp_endpoint: str = ""
    otel_service_name: str = "portfoliobuilder-api"
    platform_domain: str = Field(default="portfoliobuilder.example")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
