"""Tests for centralized exception handlers and uniform error envelope format."""

import pytest
from fastapi import FastAPI, status
from httpx import ASGITransport, AsyncClient
from pydantic import BaseModel, Field

from app.core.exceptions import (
    DocuMindException,
    ResourceNotFoundException,
    ValidationException,
    register_exception_handlers,
)


class SamplePayload(BaseModel):
    name: str = Field(..., min_length=3)
    age: int = Field(..., ge=18)


@pytest.fixture
def error_test_app():
    """Create test application with sample routes triggering exceptions."""
    app = FastAPI()
    register_exception_handlers(app)

    @app.post("/test/validation")
    async def validation_route(payload: SamplePayload):
        return {"data": payload.model_dump()}

    @app.get("/test/custom-not-found")
    async def custom_not_found():
        raise ResourceNotFoundException("Test document not found")

    @app.get("/test/custom-validation")
    async def custom_validation():
        raise ValidationException("Custom validation failed", details={"field": "file_type"})

    @app.get("/test/unhandled")
    async def unhandled_route():
        raise RuntimeError("Unexpected boom")

    return app


@pytest.mark.asyncio
async def test_404_not_found_standard_envelope(async_client: AsyncClient):
    """Verify standard 404 error envelope on non-existent route."""
    response = await async_client.get("/non-existent-route")
    assert response.status_code == 404

    data = response.json()
    assert data["success"] is False
    assert "error" in data
    assert data["error"]["code"] == "NOT_FOUND"
    assert "timestamp" in data


@pytest.mark.asyncio
async def test_validation_error_handler(error_test_app: FastAPI):
    """Verify Pydantic validation error produces clean 422 envelope with details."""
    transport = ASGITransport(app=error_test_app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        # Send invalid payload (name too short, age under 18)
        response = await client.post("/test/validation", json={"name": "a", "age": 10})
        assert response.status_code == 422

        data = response.json()
        assert data["success"] is False
        assert data["error"]["code"] == "VALIDATION_ERROR"
        assert isinstance(data["error"]["details"], list)
        assert len(data["error"]["details"]) == 2


@pytest.mark.asyncio
async def test_custom_domain_exceptions(error_test_app: FastAPI):
    """Verify custom DocuMindExceptions return proper status codes and codes."""
    transport = ASGITransport(app=error_test_app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        # Resource not found
        res_404 = await client.get("/test/custom-not-found")
        assert res_404.status_code == 404
        data_404 = res_404.json()
        assert data_404["error"]["code"] == "RESOURCE_NOT_FOUND"
        assert data_404["error"]["message"] == "Test document not found"

        # Custom validation exception
        res_422 = await client.get("/test/custom-validation")
        assert res_422.status_code == 422
        data_422 = res_422.json()
        assert data_422["error"]["code"] == "VALIDATION_ERROR"
        assert data_422["error"]["details"] == {"field": "file_type"}


@pytest.mark.asyncio
async def test_unhandled_exception_returns_500(error_test_app: FastAPI):
    """Verify unhandled exceptions return 500 without leaking stack trace."""
    transport = ASGITransport(app=error_test_app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.get("/test/unhandled")
        assert response.status_code == 500

        data = response.json()
        assert data["success"] is False
        assert data["error"]["code"] == "INTERNAL_SERVER_ERROR"
        assert "unexpected internal server error" in data["error"]["message"].lower()
