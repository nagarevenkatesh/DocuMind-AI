"""Common standardized Pydantic schemas for API envelopes, health probes, and error contracts."""

from datetime import datetime, timezone
from typing import Any, Dict, Generic, Optional, TypeVar
from pydantic import BaseModel, Field

T = TypeVar("T")


class HealthResponse(BaseModel):
    """Pydantic schema for the comprehensive /api/v1/health probe response."""

    status: str = Field(..., description="Overall service operational status", example="healthy")
    service: str = Field(..., description="Service identifier", example="documind-api")
    version: str = Field(..., description="Application version", example="0.1.0")
    environment: str = Field(..., description="Runtime environment", example="development")
    redis: Optional[str] = Field(None, description="Redis cache status ('healthy', 'unhealthy', 'disabled')", example="healthy")
    database: Optional[str] = Field(None, description="Database connection status ('healthy', 'unhealthy', 'disabled')", example="disabled")
    upload_storage: Optional[str] = Field(None, description="Original upload volume status", example="healthy")
    vector_index: Optional[str] = Field(None, description="FAISS vector index status", example="healthy")
    bm25: Optional[str] = Field(None, description="BM25 lexical index status", example="healthy")
    services: Optional[Dict[str, str]] = Field(None, description="Detailed dictionary of individual subsystem statuses")
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc), description="UTC ISO-8601 timestamp")


class LivenessResponse(BaseModel):
    """Pydantic schema for Kubernetes-style liveness probe (/api/v1/health/live)."""

    status: str = Field("ok", description="Liveness probe status", example="ok")
    service: str = Field("documind-api", description="Service identifier", example="documind-api")
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc), description="UTC ISO-8601 timestamp")


class ReadinessResponse(BaseModel):
    """Pydantic schema for Kubernetes-style readiness probe (/api/v1/health/ready)."""

    status: str = Field(..., description="Readiness status ('ready' or 'not_ready')", example="ready")
    service: str = Field("documind-api", description="Service identifier", example="documind-api")
    services: Dict[str, str] = Field(..., description="Subsystem availability mapping")
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc), description="UTC ISO-8601 timestamp")


class RootResponse(BaseModel):
    """Pydantic schema for root API identification."""

    name: str = Field(..., description="Application name", example="DocuMind AI")
    version: str = Field(..., description="Application version", example="0.1.0")
    description: str = Field(..., description="High-level platform description")
    docs_url: str = Field(..., description="Interactive OpenAPI documentation URL", example="/docs")
    health_url: str = Field(..., description="Health probe endpoint URL", example="/api/v1/health")


class ErrorDetail(BaseModel):
    """Structured error payload within the error response envelope."""

    code: str = Field(..., description="Machine-readable error classification code", example="VALIDATION_ERROR")
    message: str = Field(..., description="Human-readable explanation of the error")
    details: Optional[Any] = Field(None, description="Additional contextual details or field-level validation errors")
    request_id: Optional[str] = Field(None, description="Request correlation identifier for end-to-end tracing", example="a1b2c3d4e5f6")


class ErrorResponse(BaseModel):
    """Standardized top-level error response envelope."""

    success: bool = Field(False, description="Operation success flag")
    error: ErrorDetail = Field(..., description="Structured error information")
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc), description="UTC ISO-8601 error timestamp")


class GenericResponse(BaseModel, Generic[T]):
    """Standardized top-level success response envelope."""

    success: bool = Field(True, description="Operation success flag")
    data: T = Field(..., description="Result payload")
    message: Optional[str] = Field(None, description="Optional informational message")
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc), description="UTC ISO-8601 timestamp")
