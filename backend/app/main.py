"""DocuMind AI — FastAPI Application Entrypoint with Request Tracing and Observability."""

from contextlib import asynccontextmanager
from typing import AsyncGenerator
from fastapi import FastAPI, status
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1 import api_v1_router
from app.core.config import get_settings
from app.core.database import close_database
from app.core.exceptions import register_exception_handlers
from app.core.logging import get_logger, setup_logging
from app.core.middleware import RequestTracingAndLatencyMiddleware
from app.schemas.common import RootResponse
from app.vectorstore.manager import vector_store_manager

settings = get_settings()
logger = get_logger("main")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan context manager for startup and shutdown events."""
    # Startup
    setup_logging(log_level=settings.LOG_LEVEL, environment=settings.ENVIRONMENT)
    logger.info(f"Starting {settings.APP_NAME} v{settings.APP_VERSION} in [{settings.ENVIRONMENT.upper()}] mode")

    # Initialize Vector Store Manager (loads persistent FAISS index and metadata)
    try:
        vector_store_manager.initialize()
        from app.retrieval.hybrid_retriever import hybrid_retriever
        hybrid_retriever.sync_keyword_index()
    except Exception as e:
        logger.warning(f"Vector store/BM25 initialization encountered a non-fatal issue: {e}")

    logger.info("API documentation accessible at /docs and /redoc")

    yield

    # Shutdown
    logger.info(f"Shutting down {settings.APP_NAME}...")
    try:
        await close_database()
    except Exception as err:
        logger.warning(f"Error during database shutdown cleanup: {err}")


def create_application() -> FastAPI:
    """Application factory initializing FastAPI with middleware, routers, and handlers."""
    app = FastAPI(
        title=settings.APP_NAME,
        description=(
            "**DocuMind AI** is an enterprise-grade agentic RAG-based document intelligence platform "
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
