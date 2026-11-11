from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="NO7_", extra="ignore")

    environment: str = "development"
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


@lru_cache
def get_settings() -> Settings:
    return Settings()
