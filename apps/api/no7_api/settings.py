from functools import lru_cache
from typing import Any

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="NO7_", extra="ignore")

    environment: str = "development"
    # Defaults to enabled outside production; set NO7_EXPOSE_DOCS explicitly to override.
    expose_docs: bool | None = None
    metrics_enabled: bool | None = None
    database_host: str | None = None
    database_port: int = Field(default=5432, ge=1, le=65535)
    database_user: str | None = None
    database_password: str | None = None
    database_name: str | None = None
    redis_url: str | None = None
    oidc_issuer: str | None = None
    oidc_audience: str | None = None
    oidc_jwks_url: str | None = None
    config_path: str = "config/team.example.yaml"
    local_ollama_enabled: bool = False

    # Phase A cross-project transport is fail-closed by default. These values
    # configure only signed projection-event ingestion; they never enable an
    # agent, a worker, shell access, a source checkout, or deployment action.
    cross_project_events_enabled: bool = False
    cross_project_kanbo_key_id: str = "kanbo-v1"
    cross_project_kanbo_hmac_secret: str | None = None
    cross_project_max_clock_skew_seconds: int = Field(default=300, ge=30, le=900)

    @field_validator("redis_url", mode="before")
    @classmethod
    def redis_url_scheme(cls, value: Any) -> Any:
        # A typo such as `htp://redis:6379` would otherwise surface only as an unexplained
        # readiness failure long after the process started.
        if not isinstance(value, str):
            return value
        trimmed = value.strip()
        if not trimmed:
            return None
        if not trimmed.lower().startswith(("redis://", "rediss://")):
            raise ValueError("NO7_REDIS_URL must start with redis:// or rediss://")
        return trimmed

    @field_validator("cross_project_kanbo_key_id")
    @classmethod
    def cross_project_key_id_is_bounded(cls, value: str) -> str:
        trimmed = value.strip()
        if (
            not trimmed
            or len(trimmed) > 128
            or not all(character.isalnum() or character in "._:-" for character in trimmed)
        ):
            raise ValueError("NO7_CROSS_PROJECT_KANBO_KEY_ID is invalid")
        return trimmed

    @field_validator("cross_project_kanbo_hmac_secret", mode="before")
    @classmethod
    def blank_cross_project_secret_is_absent(cls, value: Any) -> Any:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @field_validator("expose_docs", mode="before")
    @classmethod
    def blank_means_default(cls, value: Any) -> Any:
        # Env files and shells routinely pass an empty string for "unset"; treat it as absent
        # instead of failing validation on a boolean field.
        if isinstance(value, str) and not value.strip():
            return None
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
