"""Unit tests for configuration loading and validation."""

import pytest
from pydantic import ValidationError
from app.core.config import Settings


def test_default_settings():
    """Verify default settings load correctly."""
    settings = Settings()
    assert settings.APP_NAME == "DocuMind AI"
    assert settings.APP_VERSION == "0.1.0"
    assert settings.ENVIRONMENT in {"development", "testing", "staging", "production"}
    assert isinstance(settings.CORS_ORIGINS, list)
    assert len(settings.CORS_ORIGINS) > 0


def test_cors_origins_json_parsing():
    """Verify CORS_ORIGINS parses JSON string formats."""
    settings = Settings(CORS_ORIGINS='["http://example.com", "https://app.example.com"]')
    assert settings.CORS_ORIGINS == ["http://example.com", "https://app.example.com"]


def test_cors_origins_comma_separated_parsing():
    """Verify CORS_ORIGINS parses comma-separated strings."""
    settings = Settings(CORS_ORIGINS="http://localhost:3000, https://mydomain.com")
    assert settings.CORS_ORIGINS == ["http://localhost:3000", "https://mydomain.com"]


def test_environment_validation_rejects_invalid_values():
    """Verify invalid ENVIRONMENT raises ValidationError."""
    with pytest.raises(ValidationError):
        Settings(ENVIRONMENT="invalid_env")


def test_log_level_validation_rejects_invalid_values():
    """Verify invalid LOG_LEVEL raises ValidationError."""
    with pytest.raises(ValidationError):
        Settings(LOG_LEVEL="TRACE")
