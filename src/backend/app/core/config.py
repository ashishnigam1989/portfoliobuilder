"""Process settings. Blank AI keys stay on the in-process gateway (M6)."""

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
    migrator_database_url: str = "postgresql+asyncpg://pb_migrator@localhost:5432/portfoliobuilder"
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
    # Proposed length while OQ-PUB-02 is Open. The studio does not display this number.
    slug_cooldown_days: int = 30
    internal_service_key: str = ""
    session_ttl_seconds: int = 1_209_600
    auth_lockout_attempts: int = 5
    auth_lockout_seconds: int = 900
    # Proposed grace while OQ-OPS-02 is Open. Configurable, not a legal decision.
    erasure_grace_days: int = 14
    # OQ-WS-02, OQ-WS-03, OQ-WS-04, OQ-B2B-04, and OQ-PROF-02 stay Open.
    additional_personal_workspaces_enabled: bool = False
    additional_profiles_enabled: bool = False
    collaborator_invites_enabled: bool = False
    organization_portal_enabled: bool = False
    profile_import_enabled: bool = False
    profile_import_ttl_days: int = 7
    media_storage_dir: str = "/tmp/portfoliobuilder-media"
    # OQ-WS-01 stays Open. An empty list makes every provider unavailable.
    oauth_enabled_providers: str = ""
    allowed_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    export_storage_dir: str = "/tmp/portfoliobuilder-exports"
    # OQ-RES-01 stays Open. DOCX is accepted by the enum and rejected unless listed here.
    enabled_resume_export_formats: str = "PDF"
    # OQ-AI-02 stays Open. These four keys are the flag-on set. Tailoring stays off.
    enabled_ai_capabilities: str = (
        "AI_IMPROVE_HEADLINE,AI_IMPROVE_SUMMARY,"
        "AI_POLISH_EXPERIENCE_BULLETS,AI_POLISH_PROJECT_DESCRIPTION"
    )
    # OQ-AI-04 stays Open. The screen shows whatever timestamp this TTL produces.
    ai_suggestion_ttl_days: int = 30
    # OQ-AI-03 stays Open. None means this process sets no commercial quota number.
    ai_monthly_request_cap: int | None = None
    ai_monthly_token_cap: int | None = None
    session_cookie_secure: bool | None = None

    def use_secure_cookie(self) -> bool:
        if self.session_cookie_secure is not None:
            return self.session_cookie_secure
        return self.app_env not in {"local", "test"}

    def session_cookie_name(self) -> str:
        """`__Host-` cookies require Secure. Local HTTP uses a dev cookie name."""

        if self.use_secure_cookie():
            return "__Host-pb_session"
        return "pb_session_dev"

    def enabled_ai_capabilities_set(self) -> frozenset[str]:
        return frozenset(
            item.strip() for item in self.enabled_ai_capabilities.split(",") if item.strip()
        )

    def enabled_resume_export_formats_set(self) -> frozenset[str]:
        return frozenset(
            item.strip().upper()
            for item in self.enabled_resume_export_formats.split(",")
            if item.strip()
        )

    def enabled_oauth_providers(self) -> frozenset[str]:
        return frozenset(
            item.strip().upper() for item in self.oauth_enabled_providers.split(",") if item.strip()
        )

    def origin_allowlist(self) -> frozenset[str]:
        return frozenset(item.strip() for item in self.allowed_origins.split(",") if item.strip())


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
