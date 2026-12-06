"""Application settings, loaded from environment variables / .env."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent
ASSETS_DIR = BASE_DIR / "assets"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # --- app ---
    app_name: str = "DABBER AI"
    app_tagline: str = "إدارتك كلها في مكان واحد، وبأسهل طريقة."
    env: Literal["development", "test", "production"] = "development"
    debug: bool = True
    log_level: str = "INFO"
    secret_key: str = "dev-only-insecure-secret-key-change-me-32chars"
    api_prefix: str = "/api/v1"

    # --- database / cache ---
    database_url: str = "sqlite:///./dabber.db"
    redis_url: str | None = None

    # --- telegram ---
    telegram_bot_token: str | None = None
    telegram_bot_username: str | None = None
    telegram_webapp_url: str | None = None
    telegram_init_data_max_age_seconds: int = 3600

    # --- auth ---
    # Google Identity Services: only the public client id is needed (ID-token flow).
    google_client_id: str | None = None
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 720
    refresh_token_days: int = 30

    # --- locale ---
    default_currency: str = "EGP"
    default_timezone: str = "Africa/Cairo"

    # --- AI provider (optional) ---
    ai_provider: Literal["none", "openai", "gemini"] = "none"
    ai_api_base_url: str | None = None
    ai_api_key: str | None = None
    ai_model: str | None = None
    ai_timeout_seconds: float = 30.0
    ai_max_tokens: int = 1024
    ai_temperature: float | None = 0.2

    # --- platform admin bootstrap ---
    admin_email: str = "admin@dabber.local"
    admin_password: str | None = None
    admin_telegram_id: int | None = None

    # --- limits ---
    rate_limit_per_minute: int = 120
    login_rate_limit: int = 10
    max_upload_mb: int = 5
    cors_origins: str = "*"

    # --- paths ---
    upload_dir: str = "uploads"

    @field_validator("ai_api_base_url", "ai_api_key", "ai_model", "google_client_id", mode="before")
    @classmethod
    def _blank_to_none(cls, v):
        if isinstance(v, str) and not v.strip():
            return None
        return v

    @property
    def ai_enabled(self) -> bool:
        """AI features need an explicit provider + key. Never assumed."""
        return self.ai_provider != "none" and bool(self.ai_api_key) and bool(self.ai_model)

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")

    @property
    def cors_origin_list(self) -> list[str]:
        if self.cors_origins.strip() == "*":
            return ["*"]
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def upload_path(self) -> Path:
        p = Path(self.upload_dir)
        if not p.is_absolute():
            p = BASE_DIR.parent / p
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def fonts_dir(self) -> Path:
        return ASSETS_DIR / "fonts"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
