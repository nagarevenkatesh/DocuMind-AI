"""Custom exception classes and centralized exception handlers for FastAPI."""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger("exceptions")


class DocuMindException(Exception):
    """Base exception for all application-specific errors."""

    def __init__(
        self,
        message: str,
        code: str = "INTERNAL_ERROR",
        status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR,
        details: Optional[Any] = None,
    ):
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code
        self.details = details


class ResourceNotFoundException(DocuMindException):
    """Raised when a requested resource is not found."""

    def __init__(
        self,
        message: Optional[str] = None,
        details: Optional[Any] = None,
        resource_type: Optional[str] = None,
        resource_id: Optional[str] = None,
    ):
        if not message:
            if resource_type and resource_id:
                message = f"{resource_type} with ID '{resource_id}' was not found."
            elif resource_type:
                message = f"{resource_type} not found."
            else:
                message = "Resource not found"
        super().__init__(
            message=message,
            code="RESOURCE_NOT_FOUND",
            status_code=status.HTTP_404_NOT_FOUND,
            details=details,
        )


class ValidationException(DocuMindException):
    """Raised when request payload or business logic validation fails."""

    def __init__(self, message: str = "Validation failed", details: Optional[Any] = None):
        super().__init__(
            message=message,
            code="VALIDATION_ERROR",
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            details=details,
        )


class UnsupportedFileTypeException(DocuMindException):
    """Raised when uploaded file type/extension is not supported."""

    def __init__(self, message: str = "Unsupported file type", details: Optional[Any] = None):
        super().__init__(
            message=message,
            code="UNSUPPORTED_FILE_TYPE",
            status_code=status.HTTP_400_BAD_REQUEST,
            details=details,
        )


class FileTooLargeException(DocuMindException):
    """Raised when uploaded file exceeds the maximum allowed size limit."""

    def __init__(self, message: str = "File exceeds maximum upload size", details: Optional[Any] = None):
        super().__init__(
            message=message,
            code="FILE_TOO_LARGE",
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            details=details,
        )


class EmptyDocumentException(DocuMindException):
    """Raised when uploaded file contains no extractable text."""

    def __init__(self, message: str = "Document contains no extractable text", details: Optional[Any] = None):
        super().__init__(
            message=message,
            code="EMPTY_DOCUMENT",
            status_code=status.HTTP_400_BAD_REQUEST,
            details=details,
        )


class DocumentExtractionException(DocuMindException):
    """Raised when an error occurs during text extraction from a document."""

    def __init__(self, message: str = "Failed to extract text from document", details: Optional[Any] = None):
        super().__init__(
            message=message,
            code="EXTRACTION_FAILED",
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            details=details,
        )


class CorruptedFileException(DocuMindException):
    """Raised when a file payload is corrupted or malformed."""

    def __init__(self, message: str = "File is corrupted or cannot be parsed", details: Optional[Any] = None):
        super().__init__(
            message=message,
            code="CORRUPTED_FILE",
            status_code=status.HTTP_400_BAD_REQUEST,
            details=details,
        )


class PathTraversalException(DocuMindException):
    """Raised when a suspicious or path traversal filename is detected."""

    def __init__(self, message: str = "Invalid or suspicious filename", details: Optional[Any] = None):
        super().__init__(
            message=message,
            code="INVALID_FILENAME",
            status_code=status.HTTP_400_BAD_REQUEST,
            details=details,
        )


class ConflictException(DocuMindException):
    """Raised when an entity conflict occurs, such as duplicate registration."""

    def __init__(self, message: str = "Resource conflict", details: Optional[Any] = None):
        super().__init__(
            message=message,
            code="CONFLICT",
            status_code=status.HTTP_409_CONFLICT,
            details=details,
        )


class UnauthorizedException(DocuMindException):
    """Raised when authentication fails or credentials are missing."""

    def __init__(self, message: str = "Authentication required", details: Optional[Any] = None):
        super().__init__(
            message=message,
            code="UNAUTHORIZED",
            status_code=status.HTTP_401_UNAUTHORIZED,
            details=details,
        )


class ForbiddenException(DocuMindException):
    """Raised when authenticated user lacks permission for a resource."""

    def __init__(self, message: str = "Access forbidden", details: Optional[Any] = None):
        super().__init__(
            message=message,
            code="FORBIDDEN",
            status_code=status.HTTP_403_FORBIDDEN,
            details=details,
        )



class LLMException(DocuMindException):
    """Base exception for LLM generation failures."""

    def __init__(
        self,
        message: str = "LLM generation failed",
        code: str = "LLM_GENERATION_FAILED",
        status_code: int = status.HTTP_502_BAD_GATEWAY,
        details: Optional[Any] = None,
    ):
        super().__init__(message=message, code=code, status_code=status_code, details=details)


class LLMConfigurationException(LLMException):
    """Raised when LLM provider configuration or API key is invalid or missing."""

    def __init__(self, message: str = "Invalid LLM provider configuration or missing API key", details: Optional[Any] = None):
        super().__init__(
            message=message,
            code="LLM_CONFIGURATION_ERROR",
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            details=details,
        )


class LLMProviderUnavailableException(LLMException):
    """Raised when the LLM provider service is unreachable or returns 5xx."""

    def __init__(self, message: str = "LLM provider service is currently unavailable", details: Optional[Any] = None):
        super().__init__(
            message=message,
            code="LLM_PROVIDER_UNAVAILABLE",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            details=details,
        )


class LLMTimeoutException(LLMException):
    """Raised when an LLM inference request times out."""

    def __init__(self, message: str = "LLM request timed out", details: Optional[Any] = None):
        super().__init__(
            message=message,
            code="LLM_TIMEOUT",
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            details=details,
        )


class LLMRateLimitException(LLMException):
    """Raised when the LLM provider returns a 429 rate limit error."""

    def __init__(self, message: str = "LLM provider rate limit exceeded", details: Optional[Any] = None):
        super().__init__(
            message=message,
            code="LLM_RATE_LIMIT_EXCEEDED",
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            details=details,
        )


class RAGException(DocuMindException):
    """Base exception for RAG retrieval and orchestration errors."""

    def __init__(
        self,
        message: str = "RAG pipeline processing error",
        code: str = "RAG_PIPELINE_ERROR",
        status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR,
        details: Optional[Any] = None,
    ):
        super().__init__(message=message, code=code, status_code=status_code, details=details)



from app.core.logging import get_logger, request_id_ctx_var

logger = get_logger("exceptions")


def create_error_response(
    status_code: int,
    code: str,
    message: str,
    details: Optional[Any] = None,
    request: Optional[Request] = None,
) -> JSONResponse:
    """Helper to construct standard uniform error responses."""
    req_id = None
    if request and hasattr(request, "state") and hasattr(request.state, "request_id"):
        req_id = request.state.request_id
    if not req_id:
        req_id = request_id_ctx_var.get()

    content = {
        "success": False,
        "error": {
            "code": code,
            "message": message,
            "details": details,
            "request_id": req_id,
        },
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    headers = {"X-Request-ID": req_id} if req_id else None
    return JSONResponse(status_code=status_code, content=content, headers=headers)


async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    """Handle standard FastAPI/Starlette HTTP exceptions."""
    code_map = {
        status.HTTP_400_BAD_REQUEST: "BAD_REQUEST",
        status.HTTP_401_UNAUTHORIZED: "UNAUTHORIZED",
        status.HTTP_403_FORBIDDEN: "FORBIDDEN",
        status.HTTP_404_NOT_FOUND: "NOT_FOUND",
        status.HTTP_405_METHOD_NOT_ALLOWED: "METHOD_NOT_ALLOWED",
        status.HTTP_409_CONFLICT: "CONFLICT",
        status.HTTP_422_UNPROCESSABLE_ENTITY: "UNPROCESSABLE_ENTITY",
        status.HTTP_429_TOO_MANY_REQUESTS: "RATE_LIMIT_EXCEEDED",
        status.HTTP_503_SERVICE_UNAVAILABLE: "SERVICE_UNAVAILABLE",
    }
    code = code_map.get(exc.status_code, "HTTP_ERROR")
    logger.warning(f"HTTP exception on {request.method} {request.url.path}: {exc.status_code}.")
    return create_error_response(
        status_code=exc.status_code,
        code=code,
        message=str(exc.detail),
        request=request,
    )


async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    """Handle Pydantic request validation errors cleanly."""
    errors: List[Dict[str, Any]] = []
    for err in exc.errors():
        location = " -> ".join(str(loc) for loc in err.get("loc", []))
        errors.append(
            {
                "field": location,
                "message": err.get("msg", "Invalid value"),
                "type": err.get("type", "value_error"),
            }
        )

    logger.warning("Validation error on %s %s (field_count=%s).",
                   request.method, request.url.path, len(errors))
    return create_error_response(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        code="VALIDATION_ERROR",
        message="Request validation failed. Check 'details' for field-level errors.",
        details=errors,
        request=request,
    )


async def documind_exception_handler(request: Request, exc: DocuMindException) -> JSONResponse:
    """Handle custom application-level exceptions."""
    logger.warning(f"DocuMindException on {request.method} {request.url.path}: [{exc.code}].")
    return create_error_response(
        status_code=exc.status_code,
        code=exc.code,
        message=exc.message,
        details=exc.details,
        request=request,
    )


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Catch-all handler for unexpected internal server errors."""
    settings = get_settings()
    if settings.is_development:
        logger.exception("Unhandled exception on %s %s", request.method, request.url.path)
    else:
        logger.error("Unhandled exception on %s %s (category=%s)",
                     request.method, request.url.path, type(exc).__name__)

    # In development mode, provide error string in details; in production/test, keep generic
    details = str(exc) if settings.is_development else None

    return create_error_response(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        code="INTERNAL_SERVER_ERROR",
        message="An unexpected internal server error occurred.",
        details=details,
        request=request,
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Register all centralized exception handlers with the FastAPI application."""
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    app.add_exception_handler(HTTPException, http_exception_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(DocuMindException, documind_exception_handler)
    app.add_exception_handler(Exception, unhandled_exception_handler)
