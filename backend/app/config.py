import re
from functools import lru_cache
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field, ValidationError, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.exc import ArgumentError
from sqlalchemy.engine import make_url


PROJECT_ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = PROJECT_ROOT / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    database_url: str
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5:7b"
    ollama_reviewer_model: str = ""
    ollama_timeout: float = Field(default=600.0, gt=0, le=1800)
    ollama_keep_alive: str = "5m"
    app_env: Literal["development", "test", "production"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"

    @field_validator("database_url")
    @classmethod
    def validate_database_url(cls, value: str) -> str:
        try:
            url = make_url(value)
        except (ArgumentError, TypeError, ValueError):
            raise ValueError("must be a valid SQLAlchemy PostgreSQL URL") from None

        if (
            url.drivername != "postgresql+psycopg"
            or not url.host
            or not url.database
        ):
            raise ValueError(
                "must use postgresql+psycopg and include a host and database"
            )
        return value

    @field_validator("ollama_base_url")
    @classmethod
    def validate_ollama_base_url(cls, value: str) -> str:
        value = value.strip().rstrip("/")
        try:
            parsed = urlsplit(value)
            valid = (
                parsed.scheme in {"http", "https"}
                and parsed.hostname is not None
                and parsed.username is None
                and parsed.password is None
                and not parsed.query
                and not parsed.fragment
            )
        except ValueError:
            valid = False

        if not valid:
            raise ValueError("must be an HTTP(S) base URL without embedded credentials")
        return value

    @field_validator("ollama_model")
    @classmethod
    def validate_ollama_model(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("must not be empty")
        return value

    @field_validator("ollama_keep_alive")
    @classmethod
    def validate_ollama_keep_alive(cls, value: str) -> str:
        value = value.strip().lower()
        if not re.fullmatch(r"(?:-1|0|\d+(?:\.\d+)?(?:ns|us|ms|s|m|h))", value):
            raise ValueError("must be -1, 0, or a duration such as 5m")
        return value

    @field_validator("app_env", mode="before")
    @classmethod
    def normalize_app_env(cls, value: str) -> str:
        return value.strip().lower() if isinstance(value, str) else value

    @field_validator("log_level", mode="before")
    @classmethod
    def normalize_log_level(cls, value: str) -> str:
        return value.strip().upper() if isinstance(value, str) else value


class ConfigurationError(RuntimeError):
    pass


@lru_cache
def get_settings() -> Settings:
    try:
        return Settings()
    except ValidationError as error:
        issues = [
            f"{'.'.join(str(part) for part in item['loc']).upper()}: {item['type']}"
            for item in error.errors(include_input=False, include_context=False)
        ]
        raise ConfigurationError(
            "Invalid application configuration: "
            + "; ".join(issues)
            + ". Configure the values in .env using .env.example."
        ) from None


settings = get_settings()
