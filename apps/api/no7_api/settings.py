from functools import lru_cache
from typing import Any

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="NO7_", extra="ignore")

    environment: str = "development"
    # Defaults to enabled outside production; set NO7_EXPOSE_DOCS explicitly to override.
    expose_docs: bool | None = None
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
