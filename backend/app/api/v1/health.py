"""Comprehensive health check, liveness probe, and readiness probe endpoints."""

from datetime import datetime, timezone
import hmac
from fastapi import APIRouter, Header, HTTPException, Response, status
from fastapi.responses import PlainTextResponse

from app.cache.cache_service import cache_service
from app.core.config import get_settings
from app.core.database import check_database_health
from app.core.metrics import render_prometheus_metrics
from app.retrieval.hybrid_retriever import hybrid_retriever
from app.schemas.common import HealthResponse, LivenessResponse, ReadinessResponse
from app.vectorstore.manager import vector_store_manager
from app.services.document_service import document_service

router = APIRouter(tags=["Health & Probes"])


@router.get(
    "/health",
    response_model=HealthResponse,
    status_code=status.HTTP_200_OK,
    summary="System Health Overview",
    description="Returns detailed operational status across all core and auxiliary platform subsystems.",
)
async def health_check() -> HealthResponse:
    """Perform comprehensive health check across all application subsystems."""
    settings = get_settings()

    redis_status = await cache_service.health_check()
    db_status = await check_database_health()
    vector_status = vector_store_manager.health_check().get("status", "healthy")
    bm25_status = hybrid_retriever.health_check().get("status", "healthy")
    storage_status = document_service.storage_health_check()

    services_map = {
        "api": "healthy",
        "database": db_status,
        "upload_storage": storage_status,
        "redis": redis_status,
        "vector_index": vector_status,
        "bm25": bm25_status,
    }

    # System is considered overall healthy if core API and vector search are operational
    overall_status = "healthy"
    if vector_status != "healthy" or bm25_status != "healthy" or db_status != "healthy" or storage_status != "healthy":
        overall_status = "unhealthy"

    return HealthResponse(
        status=overall_status,
        service="documind-api",
        version=settings.APP_VERSION,
        environment=settings.ENVIRONMENT,
        redis=redis_status,
        database=db_status,
        upload_storage=storage_status,
        vector_index=vector_status,
        bm25=bm25_status,
        services=services_map,
        timestamp=datetime.now(timezone.utc),
    )


@router.get(
    "/health/live",
    response_model=LivenessResponse,
    status_code=status.HTTP_200_OK,
    summary="Liveness Probe",
    description="Kubernetes/Container orchestrator liveness probe confirming the process is alive and accepting connections.",
)
async def liveness_probe() -> LivenessResponse:
    """Ultra-lightweight liveness probe checking that the application process is running."""
    return LivenessResponse(
        status="ok",
        service="documind-api",
        timestamp=datetime.now(timezone.utc),
    )


@router.get(
    "/health/ready",
    response_model=ReadinessResponse,
    status_code=status.HTTP_200_OK,
    summary="Readiness Probe",
    description="Kubernetes/Load balancer readiness probe verifying that required dependencies and index resources are ready to serve traffic.",
)
async def readiness_probe(response: Response) -> ReadinessResponse:
    """Readiness probe checking availability of database, Redis, and index resources."""
    db_status = await check_database_health()
    vector_status = vector_store_manager.health_check().get("status", "healthy")
    bm25_status = hybrid_retriever.health_check().get("status", "healthy")
    storage_status = document_service.storage_health_check()

    services_map = {
        "api": "healthy",
        "database": db_status,
        "redis": await cache_service.health_check(),
        "vector_index": vector_status,
        "bm25": bm25_status,
        "upload_storage": storage_status,
    }

    # If critical index service is down, mark not ready and return 503
    is_ready = vector_status == "healthy" and bm25_status == "healthy" and db_status == "healthy" and storage_status == "healthy"
    if not is_ready:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return ReadinessResponse(
        status="ready" if is_ready else "not_ready",
        service="documind-api",
        services=services_map,
        timestamp=datetime.now(timezone.utc),
    )


@router.get("/metrics", include_in_schema=False)
async def prometheus_metrics(authorization: str | None = Header(None)) -> PlainTextResponse:
    """Expose low-cardinality HTTP counters only when an operator token is configured."""
    settings = get_settings()
    if not settings.METRICS_ENABLED:
        raise HTTPException(status_code=404, detail="Not found")
    expected = f"Bearer {settings.METRICS_TOKEN or ''}"
    if not authorization or not hmac.compare_digest(authorization, expected):
        raise HTTPException(status_code=401, detail="Metrics authentication required")
    return PlainTextResponse(render_prometheus_metrics(), media_type="text/plain; version=0.0.4; charset=utf-8")
