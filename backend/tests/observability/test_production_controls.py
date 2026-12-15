"""Focused, database-free tests for production configuration and bounded metrics/limits."""

import secrets

import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.core.metrics import record_http_request, render_prometheus_metrics
from app.core.rate_limit_store import InProcessRateLimiter


def _valid_production_settings(**overrides) -> Settings:
    values = {
        "_env_file": None,
        "ENVIRONMENT": "production",
        "DEBUG": False,
        "JWT_SECRET_KEY": secrets.token_urlsafe(48),
        "LLM_PROVIDER": "groq",
        "LLM_API_KEY": "test-only-placeholder",
        "CORS_ORIGINS": [],
    }
    values.update(overrides)
    return Settings(**values)


def test_production_config_accepts_secure_baseline():
    settings = _valid_production_settings()
    assert settings.ENVIRONMENT == "production"
    assert not settings.DEBUG
    assert settings.CORS_ORIGINS == []


@pytest.mark.parametrize(
    "overrides",
    [
        {"DEBUG": True},
        {"CORS_ORIGINS": ["http://localhost:5173"]},
        {"LLM_PROVIDER": "none", "LLM_API_KEY": None},
        {"METRICS_ENABLED": True},
    ],
)
def test_production_config_rejects_unsafe_or_incomplete_settings(overrides):
    with pytest.raises(ValidationError):
        _valid_production_settings(**overrides)


def test_metrics_expose_low_cardinality_http_observations():
    record_http_request("GET", "/api/v1/documents/{document_id}", 200, 0.12)
    metrics = render_prometheus_metrics()
    assert 'method="GET",route="/api/v1/documents/{document_id}",status="200"' in metrics
    assert 'le="+Inf"} 1' in metrics
    assert "0.120000" in metrics


def test_per_user_limiter_enforces_sliding_window_and_isolates_keys():
    limiter = InProcessRateLimiter()
    assert limiter.check("chat", "user-a", 1, 60) is None
    assert limiter.check("chat", "user-a", 1, 60) is not None
    assert limiter.check("chat", "user-b", 1, 60) is None
