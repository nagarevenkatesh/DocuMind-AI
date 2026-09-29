"""Pytest fixtures and test environment configuration."""

import os
import sys
from pathlib import Path
from typing import AsyncGenerator
import pytest
from fastapi.testclient import TestClient
from httpx import ASGITransport, AsyncClient

# Ensure backend root is on sys.path for test discovery
backend_dir = Path(__file__).resolve().parent.parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

# Set test environment variable before loading settings
os.environ["ENVIRONMENT"] = "testing"
os.environ["DEBUG"] = "false"
os.environ["LOG_LEVEL"] = "WARNING"

from app.core.config import get_settings
from app.main import create_application


@pytest.fixture(scope="session")
def app_instance():
    """Create a clean application instance for testing."""
    # Force settings refresh with test environment
    get_settings.cache_clear()
    return create_application()


@pytest.fixture
def client(app_instance):
    """Synchronous TestClient for standard endpoint tests."""
    with TestClient(app_instance) as c:
        yield c


@pytest.fixture
async def async_client(app_instance) -> AsyncGenerator[AsyncClient, None]:
    """Asynchronous HTTP client for testing endpoints."""
    transport = ASGITransport(app=app_instance)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client

