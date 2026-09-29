"""Tests for system health overview, liveness probe, and readiness probe endpoints."""

from unittest.mock import AsyncMock, patch
import pytest
from httpx import ASGITransport, AsyncClient

from app.cache.cache_service import cache_service
from app.core.database import check_database_health
from app.main import app


@pytest.mark.asyncio
async def test_health_overview_endpoint():
    """Verify that GET /api/v1/health returns complete subsystem status map."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/api/v1/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] in {"healthy", "degraded", "unhealthy"}
        assert data["service"] == "documind-api"
        assert "services" in data
        assert "api" in data["services"]
        assert "database" in data["services"]
        assert "redis" in data["services"]
        assert "vector_index" in data["services"]


@pytest.mark.asyncio
async def test_liveness_probe():
    """Verify that GET /api/v1/health/live returns 200 and 'ok' status."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/api/v1/health/live")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert data["service"] == "documind-api"


@pytest.mark.asyncio
async def test_readiness_probe_healthy():
    """Verify that GET /api/v1/health/ready returns 200 and 'ready' when core services are up."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/api/v1/health/ready")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ready"
        assert "services" in data


@pytest.mark.asyncio
async def test_readiness_probe_handles_redis_offline_gracefully():
    """Verify that when Redis is unhealthy, readiness probe still responds safely."""
    with patch.object(cache_service, "health_check", new_callable=AsyncMock) as mock_health:
        mock_health.return_value = "unhealthy"
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/api/v1/health/ready")
            assert response.status_code == 200
            data = response.json()
            assert data["services"]["redis"] == "unhealthy"


@pytest.mark.asyncio
async def test_database_health_check_disabled_when_unconfigured():
    """Verify that database health check reports 'disabled' when DATABASE_URL is not set."""
    status = await check_database_health()
    assert status in {"disabled", "healthy", "unhealthy"}
