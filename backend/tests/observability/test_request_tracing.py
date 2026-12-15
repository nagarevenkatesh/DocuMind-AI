"""Tests for Request ID generation, propagation, and response latency headers."""

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app


@pytest.mark.asyncio
async def test_request_id_generated_when_absent():
    """Verify that requests without X-Request-ID receive a generated UUID in response header."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/api/v1/health")
        assert response.status_code == 200
        assert "X-Request-ID" in response.headers
        req_id = response.headers["X-Request-ID"]
        assert len(req_id) >= 16


@pytest.mark.asyncio
async def test_request_id_preserved_when_provided():
    """Verify that an incoming X-Request-ID header is preserved and echoed in the response."""
    custom_id = "custom-trace-uuid-12345678"
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get(
            "/api/v1/health",
            headers={"X-Request-ID": custom_id},
        )
        assert response.status_code == 200
        assert response.headers.get("X-Request-ID") == custom_id


@pytest.mark.asyncio
async def test_invalid_request_id_is_replaced_with_safe_generated_value():
    """Unbounded or control-character request IDs must not be reflected to logs/clients."""
    supplied = "x" * 80
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/api/v1/health/live", headers={"X-Request-ID": supplied})
    assert response.status_code == 200
    assert response.headers["X-Request-ID"] != supplied
    assert len(response.headers["X-Request-ID"]) <= 64


@pytest.mark.asyncio
async def test_response_time_header_present():
    """Verify that every response contains the X-Response-Time header formatted with 'ms'."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/")
        assert response.status_code == 200
        assert "X-Response-Time" in response.headers
        resp_time = response.headers["X-Response-Time"]
        assert resp_time.endswith("ms")
