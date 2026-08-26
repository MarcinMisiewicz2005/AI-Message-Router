import pytest
from pydantic import ValidationError

from app.config import Settings


def test_invalid_log_level_fails_fast() -> None:
    with pytest.raises(ValidationError):
        Settings(log_level="chatty")


def test_log_level_is_normalised() -> None:
    assert Settings(log_level="debug").log_level == "DEBUG"


@pytest.mark.parametrize("value", ["ollama:11434", "ftp://ollama:11434", ""])
def test_malformed_ollama_url_fails_fast(value: str) -> None:
    with pytest.raises(ValidationError):
        Settings(ollama_base_url=value)


def test_openai_compatible_url_is_derived_from_the_base_url() -> None:
    settings = Settings(ollama_base_url="http://ollama:11434/")

    assert settings.ollama_openai_url == "http://ollama:11434/v1"


@pytest.mark.parametrize(
    "override",
    [
        {"mail_from": "not-an-address"},
        {"smtp_port": 0},
        {"smtp_host": ""},
        {"agent_timeout_seconds": 0},
        {"max_concurrent_runs": 0},
    ],
)
def test_misconfiguration_is_rejected_at_startup(override: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        Settings(**override)
