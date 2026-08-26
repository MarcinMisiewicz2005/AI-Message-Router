"""Settings from the environment. Invalid values fail at startup, not on the first request."""

import logging
from functools import lru_cache
from urllib.parse import urlparse

from pydantic import EmailStr, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

MAX_MESSAGE_CHARS = 4000


class Settings(BaseSettings):
    """Process config from ENV (and optional .env). Unknown keys are ignored."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    ollama_base_url: str = "http://ollama:11434"
    ollama_model: str = Field(default="qwen2.5:7b", min_length=1)

    smtp_host: str = Field(default="mailhog", min_length=1)
    smtp_port: int = Field(default=1025, gt=0, lt=65536)
    mail_from: EmailStr = "message-router@example.com"

    # A 7B model on CPU needs a few seconds per tool-calling round trip.
    agent_timeout_seconds: float = Field(default=180.0, gt=0)
    max_model_requests: int = Field(default=8, ge=2)
    # Ollama serialises inference anyway; queueing beyond this only produces timeouts.
    max_concurrent_runs: int = Field(default=4, ge=1)

    log_level: str = "INFO"

    @field_validator("log_level")
    @classmethod
    def _known_log_level(cls, value: str) -> str:
        level = value.strip().upper()
        if level not in logging.getLevelNamesMapping():
            raise ValueError(f"unknown log level: {value!r}")
        return level

    @field_validator("ollama_base_url")
    @classmethod
    def _http_url(cls, value: str) -> str:
        parsed = urlparse(value)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError(f"expected an http(s) URL: {value!r}")
        return value.rstrip("/")

    @property
    def ollama_openai_url(self) -> str:
        # pydantic-ai's OllamaProvider talks to Ollama's OpenAI-compatible /v1 API.
        return f"{self.ollama_base_url}/v1"


@lru_cache
def get_settings() -> Settings:
    """Process-wide settings; tests pass Settings() into create_app instead."""
    return Settings()
