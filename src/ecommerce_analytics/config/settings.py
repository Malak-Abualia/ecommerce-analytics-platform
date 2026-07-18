"""Centralized, environment-driven application configuration.

All configuration flows through this module via ``pydantic-settings``. Nothing
elsewhere in the codebase should call ``os.environ`` directly -- this is the
single source of truth for config, and it fails fast (at import/construction
time) if required values are missing or malformed.
"""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field, SecretStr, computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict


class DatabaseSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="POSTGRES_", extra="ignore")

    host: str = Field(default="localhost")
    port: int = Field(default=5432)
    db: str = Field(default="ecommerce")
    user: str = Field(default="ecommerce_app")
    password: SecretStr = Field(default=SecretStr("change_me_in_prod"))
    schema_: str = Field(default="public", alias="POSTGRES_SCHEMA")

    @computed_field  # type: ignore[prop-decorator]
    @property
    def sqlalchemy_url(self) -> str:
        return (
            f"postgresql+psycopg2://{self.user}:{self.password.get_secret_value()}"
            f"@{self.host}:{self.port}/{self.db}"
        )


class PipelineSettings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore")

    raw_data_dir: str = Field(default="./data/raw", alias="RAW_DATA_DIR")
    batch_size: int = Field(default=5000, alias="BATCH_SIZE")
    max_retries: int = Field(default=3, alias="MAX_RETRIES")
    retry_backoff_seconds: float = Field(default=2.0, alias="RETRY_BACKOFF_SECONDS")
    ge_data_context_root: str = Field(default="./great_expectations", alias="GE_DATA_CONTEXT_ROOT")


class ObservabilitySettings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore")

    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    log_format: str = Field(default="json", alias="LOG_FORMAT")  # "json" | "console"
    metrics_port: int = Field(default=8000, alias="METRICS_PORT")
    enable_metrics_server: bool = Field(default=True, alias="ENABLE_METRICS_SERVER")


class Settings(BaseSettings):
    """Top-level settings aggregate. Instantiate via ``get_settings()``."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = Field(default="local", alias="APP_ENV")
    app_name: str = Field(default="ecommerce-analytics-platform", alias="APP_NAME")

    database: DatabaseSettings = Field(default_factory=DatabaseSettings)
    pipeline: PipelineSettings = Field(default_factory=PipelineSettings)
    observability: ObservabilitySettings = Field(default_factory=ObservabilitySettings)

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() in {"prod", "production"}


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a process-wide cached ``Settings`` instance.

    Cached so environment parsing happens once; tests can call
    ``get_settings.cache_clear()`` to force a reload after mutating env vars.
    """
    return Settings()
