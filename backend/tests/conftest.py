"""Pytest fixtures and test environment configuration."""

import os
import sys
from uuid import uuid4
from pathlib import Path
from typing import AsyncGenerator
import pytest
from sqlalchemy import create_engine, text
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
_test_database_url = os.environ.get("TEST_DATABASE_URL", "").strip()
if not _test_database_url:
    raise RuntimeError("TEST_DATABASE_URL must point to a dedicated PostgreSQL test database before pytest can run.")
if _test_database_url:
    if not _test_database_url.startswith(("postgresql://", "postgresql+psycopg://")):
        raise RuntimeError("TEST_DATABASE_URL must point to PostgreSQL using psycopg.")
    _database_name = _test_database_url.rsplit("/", 1)[-1].split("?", 1)[0]
    if "test" not in _database_name.lower():
        raise RuntimeError("Refusing to run tests: TEST_DATABASE_URL database name must contain 'test'.")
    os.environ["DATABASE_URL"] = _test_database_url
    os.environ["FAISS_INDEX_DIR"] = str(backend_dir / "data" / "phase2-test-faiss")
    os.environ["UPLOAD_STORAGE_DIR"] = str(backend_dir / "data" / "phase2-test-uploads")
else:
    # Never let the ordinary application DATABASE_URL turn into a test target.
    os.environ.pop("DATABASE_URL", None)

from app.core.config import get_settings
from app.main import create_application


@pytest.fixture(autouse=True)
def isolate_postgres_test_data():
    """Use only an explicitly named PostgreSQL test database; never SQLite or production DB."""
    if not _test_database_url:
        yield
        return
    sync_test_url = _test_database_url.replace("postgresql://", "postgresql+psycopg://", 1)
    engine = create_engine(sync_test_url)
    with engine.begin() as connection:
        connection.execute(text("DELETE FROM users"))
    from app.vectorstore.manager import vector_store_manager
    from app.retrieval.hybrid_retriever import hybrid_retriever
    vector_store_manager.clear()
    hybrid_retriever.sync_keyword_index()
    yield
    with engine.begin() as connection:
        connection.execute(text("DELETE FROM users"))
    engine.dispose()
    vector_store_manager.clear()
    hybrid_retriever.sync_keyword_index()
    import shutil
    shutil.rmtree(backend_dir / "data" / "phase2-test-faiss", ignore_errors=True)
    shutil.rmtree(backend_dir / "data" / "phase2-test-uploads", ignore_errors=True)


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
        response = c.post(
            "/api/v1/auth/register",
            json={"email": f"test-{uuid4().hex}@example.com", "password": "SecureTestPassword123!"},
        )
        assert response.status_code == 201
        c.headers["Authorization"] = f"Bearer {response.json()['data']['access_token']}"
        yield c


@pytest.fixture
async def async_client(app_instance) -> AsyncGenerator[AsyncClient, None]:
    """Asynchronous HTTP client for testing endpoints."""
    transport = ASGITransport(app=app_instance)
    async with app_instance.router.lifespan_context(app_instance):
        async with AsyncClient(transport=transport, base_url="http://testserver") as client:
            response = await client.post(
                "/api/v1/auth/register",
                json={"email": f"test-{uuid4().hex}@example.com", "password": "SecureTestPassword123!"},
            )
            assert response.status_code == 201
            client.headers["Authorization"] = f"Bearer {response.json()['data']['access_token']}"
            yield client


@pytest.fixture
async def user_headers(async_client: AsyncClient) -> dict[str, str]:
    """Return the unique test account header configured on the HTTP client."""
    return {"Authorization": async_client.headers["Authorization"]}

