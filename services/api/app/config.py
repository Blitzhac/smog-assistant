"""Pydantic-settings configuration backed by the encrypted enter-once secrets vault."""

from __future__ import annotations

import secrets
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

from .secrets_vault import LocalSecretsVault


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = "development"
    log_level: str = "INFO"
    allowed_origins: str = "http://localhost:8081,http://localhost:19006,http://localhost:3000"

    database_url: str = "postgresql+asyncpg://vayu:vayu_dev_pass@localhost:5432/vayu"
    redis_url: str = "redis://localhost:6379/0"

    gemini_model: str = "gemini-3.8-flash"
    gemini_fallback_model: str = "gemini-3.5-flash-lite"
    gemini_embed_model: str = "gemini-embedding-001"

    dev_auth_bypass: bool = True
    firebase_project_id: str = ""

    air_cache_ttl_seconds: int = 2400  # 40 minutes (within 30-60 min roadmap window)
    daily_chat_quota_per_user: int = 25

    # One-time ephemeral setup token for local write-only key onboarding endpoint
    local_setup_token: str = secrets.token_urlsafe(24)

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]

    @property
    def vault(self) -> LocalSecretsVault:
        return LocalSecretsVault()

    def get_secret(self, name: str) -> str | None:
        return self.vault.get_secret(name)


@lru_cache
def get_settings() -> Settings:
    return Settings()
