"""Unit and integration tests for the /api/v1/health probe endpoint."""

from datetime import datetime


import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_health_check_returns_200_and_expected_fields(async_client: AsyncClient):
    """Verify that GET /api/v1/health returns 200 OK with proper status and timestamp."""
    response = await async_client.get("/api/v1/health")
    assert response.status_code == 200

    data = response.json()
    assert data["status"] == "healthy"
    assert data["service"] == "documind-api"
    assert "version" in data
    assert "environment" in data
    assert "timestamp" in data

    # Verify timestamp is valid ISO format
    parsed_time = datetime.fromisoformat(data["timestamp"].replace("Z", "+00:00"))
    assert isinstance(parsed_time, datetime)
