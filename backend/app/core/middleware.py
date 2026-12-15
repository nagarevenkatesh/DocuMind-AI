"""Production-grade middleware for Request ID tracing and access latency profiling."""

import time
import uuid
import re
from typing import Callable
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.core.logging import get_logger, request_id_ctx_var
from app.core.metrics import record_http_request

access_logger = get_logger("access")
_REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


class RequestTracingAndLatencyMiddleware(BaseHTTPMiddleware):
    """
    Middleware that:
    1. Extracts incoming 'X-Request-ID' header or generates a unique UUID.
    2. Binds the Request ID to the async ContextVar for unified logging.
    3. Profiles end-to-end request duration using time.perf_counter().
    4. Logs structured access entries with HTTP method, path, status, and duration.
    5. Emits 'X-Request-ID' and 'X-Response-Time' HTTP response headers.
    """

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        # 1. Resolve Request ID (from header or newly generated)
        incoming_req_id = (request.headers.get("X-Request-ID") or "").strip()
        req_id = incoming_req_id if _REQUEST_ID_PATTERN.fullmatch(incoming_req_id) else uuid.uuid4().hex

        # 2. Attach to request state and context variable
        request.state.request_id = req_id
        token = request_id_ctx_var.set(req_id)

        # 3. Time execution
        start_time = time.perf_counter()

        try:
            response: Response = await call_next(request)
        except Exception as exc:
            duration_ms = (time.perf_counter() - start_time) * 1000.0
            access_logger.error("HTTP request failed", extra={
                "http_method": request.method,
                "http_route": _route_label(request),
                "http_status": 500,
                "duration_ms": round(duration_ms, 2),
                "error_category": type(exc).__name__,
            })
            record_http_request(request.method, _route_label(request), 500, duration_ms / 1000.0)
            raise exc
        else:
            duration_ms = (time.perf_counter() - start_time) * 1000.0
            route = _route_label(request)
            record_http_request(request.method, route, response.status_code, duration_ms / 1000.0)
            access_logger.info("HTTP request", extra={
                "http_method": request.method,
                "http_route": route,
                "http_status": response.status_code,
                "duration_ms": round(duration_ms, 2),
                "error_category": "none" if response.status_code < 500 else "server_error",
            })
            response.headers["X-Request-ID"] = req_id
            response.headers["X-Response-Time"] = f"{duration_ms:.2f}ms"
            return response
        finally:
            request_id_ctx_var.reset(token)


def _route_label(request: Request) -> str:
    route = request.scope.get("route")
    return getattr(route, "path", "unmatched")
