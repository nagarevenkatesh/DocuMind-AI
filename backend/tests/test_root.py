"""Unit and integration tests for the root endpoint and OpenAPI documentation."""

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_root_endpoint_returns_200_and_valid_structure(async_client: AsyncClient):
    """Verify that GET / returns 200 OK with correct service metadata."""
    response = await async_client.get("/")
    assert response.status_code == 200

    data = response.json()
    assert "name" in data
    assert data["name"] == "DocuMind AI"
    assert "version" in data
    assert "docs_url" in data
    assert data["docs_url"] == "/docs"
    assert "health_url" in data
    assert data["health_url"] == "/api/v1/health"


@pytest.mark.asyncio
async def test_openapi_json_available(async_client: AsyncClient):
    """Verify that the OpenAPI JSON schema is accessible and contains valid metadata."""
    response = await async_client.get("/openapi.json")
    assert response.status_code == 200

    schema = response.json()
    assert "openapi" in schema
    assert schema["info"]["title"] == "DocuMind AI"
    assert "paths" in schema
    assert "/" in schema["paths"]
    assert "/api/v1/health" in schema["paths"]


@pytest.mark.asyncio
async def test_docs_page_accessible(async_client: AsyncClient):
    """Verify that Swagger UI documentation is accessible."""
    response = await async_client.get("/docs")
    assert response.status_code == 200
    assert "swagger-ui" in response.text.lower()
