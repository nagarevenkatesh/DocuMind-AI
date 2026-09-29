"""Comprehensive health check, liveness probe, and readiness probe endpoints."""

from datetime import datetime, timezone
from fastapi import APIRouter, Response, status

from app.cache.cache_service import cache_service
from app.core.config import get_settings
from app.core.database import check_database_health
from app.retrieval.hybrid_retriever import hybrid_retriever
from app.schemas.common import HealthResponse, LivenessResponse, ReadinessResponse
from app.vectorstore.manager import vector_store_manager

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

    services_map = {
        "api": "healthy",
        "database": db_status,
        "redis": redis_status,
        "vector_index": vector_status,
        "bm25": bm25_status,
    }

    # System is considered overall healthy if core API and vector search are operational
    overall_status = "healthy"
    if vector_status == "unhealthy":
        overall_status = "unhealthy"

    return HealthResponse(
        status=overall_status,
        service="documind-api",
        version=settings.APP_VERSION,
        environment=settings.ENVIRONMENT,
        redis=redis_status,
        database=db_status,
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
    redis_status = await cache_service.health_check()
    db_status = await check_database_health()
    vector_status = vector_store_manager.health_check().get("status", "healthy")
    bm25_status = hybrid_retriever.health_check().get("status", "healthy")

    services_map = {
        "api": "healthy",
        "database": db_status,
        "redis": redis_status,
        "vector_index": vector_status,
        "bm25": bm25_status,
    }

    # If critical index service is down, mark not ready and return 503
    is_ready = vector_status != "unhealthy"
    if not is_ready:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return ReadinessResponse(
        status="ready" if is_ready else "not_ready",
        service="documind-api",
        services=services_map,
        timestamp=datetime.now(timezone.utc),
    )
