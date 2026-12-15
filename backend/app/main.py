"""DocuMind AI — FastAPI Application Entrypoint with Request Tracing and Observability."""

from contextlib import asynccontextmanager
from typing import AsyncGenerator
from fastapi import FastAPI, status
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1 import api_v1_router
from app.core.config import get_settings
from app.core.database import close_database, initialize_database
from app.core.exceptions import register_exception_handlers
from app.core.logging import get_logger, setup_logging
from app.core.middleware import RequestTracingAndLatencyMiddleware
from app.schemas.common import RootResponse

settings = get_settings()
logger = get_logger("main")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan context manager for startup and shutdown events."""
    # Startup
    setup_logging(log_level=settings.LOG_LEVEL, environment=settings.ENVIRONMENT)
    logger.info(f"Starting {settings.APP_NAME} v{settings.APP_VERSION} in [{settings.ENVIRONMENT.upper()}] mode")

    try:
        await initialize_database()
        from app.services.auth_service import auth_service
        await auth_service.ensure_demo_user()
        from app.services.document_service import document_service
        document_service.prepare_storage()
        await document_service.recover()

        from app.retrieval.hybrid_retriever import hybrid_retriever
        hybrid_retriever.sync_keyword_index()

        logger.info("API startup checks completed")
        yield
    finally:
        logger.info("Shutting down %s", settings.APP_NAME)
        try:
            from app.cache.redis_client import redis_client
            await redis_client.close()
        except Exception as err:
            logger.warning("Redis shutdown cleanup failed (%s).", type(err).__name__)
        try:
            await close_database()
        except Exception as err:
            logger.warning("PostgreSQL shutdown cleanup failed (%s).", type(err).__name__)


def create_application() -> FastAPI:
    """Application factory initializing FastAPI with middleware, routers, and handlers."""
    app = FastAPI(
        title=settings.APP_NAME,
        description=(
            "**DocuMind AI** is a document intelligence prototype "
            "providing multi-format document ingestion, semantic vector search, hybrid retrieval, "
            "citation-grounded question answering, and automated validation."
        ),
        version=settings.APP_VERSION,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    # 1. Request ID Tracing and Latency Logging Middleware
    app.add_middleware(RequestTracingAndLatencyMiddleware)

    # 2. Configure Cross-Origin Resource Sharing (CORS)
    if settings.CORS_ORIGINS:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.CORS_ORIGINS,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )

    # 3. Register centralized exception handlers
    register_exception_handlers(app)

    # 4. Register API v1 Router
    app.include_router(api_v1_router, prefix=settings.API_V1_PREFIX)

    # Root Endpoint
    @app.get(
        "/",
        response_model=RootResponse,
        status_code=status.HTTP_200_OK,
        tags=["System"],
        summary="API Service Root Identification",
        description="Returns service metadata, version, and navigation links to documentation and health probes.",
    )
    async def root() -> RootResponse:
        """Root API identification endpoint."""
        return RootResponse(
            name=settings.APP_NAME,
            version=settings.APP_VERSION,
            description="Agentic RAG-Based Document Intelligence Platform API",
            docs_url="/docs",
            health_url=f"{settings.API_V1_PREFIX}/health",
        )

    return app


app = create_application()
