"""Tests for standardized API error envelopes, HTTP codes, and stack trace protection."""

import pytest
from uuid import uuid4
from httpx import ASGITransport, AsyncClient

from app.main import app


async def _authenticate(client: AsyncClient) -> None:
    response = await client.post(
        "/api/v1/auth/register",
        json={"email": f"error-{uuid4().hex}@example.com", "password": "SecureTestPassword123!"},
    )
    assert response.status_code == 201
    client.headers["Authorization"] = f"Bearer {response.json()['data']['access_token']}"


@pytest.mark.asyncio
async def test_404_error_standardized_envelope_with_request_id():
    """Verify that a 404 error returns standard envelope containing request_id."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/api/v1/non_existent_endpoint_xyz")
        assert response.status_code == 404
        data = response.json()
        assert data["success"] is False
        assert "error" in data
        assert data["error"]["code"] == "NOT_FOUND"
        assert "request_id" in data["error"]
        assert data["error"]["request_id"] is not None
        assert response.headers.get("X-Request-ID") == data["error"]["request_id"]


@pytest.mark.asyncio
async def test_422_validation_error_standardized_envelope():
    """Verify that a validation error returns standard envelope with field details and request_id."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        await _authenticate(client)
        # Send invalid payload to chat query (empty body)
        response = await client.post("/api/v1/chat/query", json={})
        assert response.status_code == 422
        data = response.json()
        assert data["success"] is False
        assert data["error"]["code"] == "VALIDATION_ERROR"
        assert "request_id" in data["error"]
        assert isinstance(data["error"]["details"], list)


@pytest.mark.asyncio
async def test_custom_exception_standardized_envelope():
    """Verify that custom application exceptions produce standardized envelopes with correct code."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        await _authenticate(client)
        response = await client.get("/api/v1/documents/non_existent_doc_id_99999")
        assert response.status_code == 404
        data = response.json()
        assert data["success"] is False
        assert data["error"]["code"] == "RESOURCE_NOT_FOUND"
        assert "request_id" in data["error"]
