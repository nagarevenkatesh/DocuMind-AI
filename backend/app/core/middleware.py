"""Production-grade middleware for Request ID tracing and access latency profiling."""

import time
import uuid
from typing import Callable
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.core.logging import get_logger, request_id_ctx_var

access_logger = get_logger("access")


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
        incoming_req_id = request.headers.get("X-Request-ID") or request.headers.get("x-request-id")
        req_id = incoming_req_id.strip() if incoming_req_id and incoming_req_id.strip() else uuid.uuid4().hex

        # 2. Attach to request state and context variable
        request.state.request_id = req_id
        token = request_id_ctx_var.set(req_id)

        # 3. Time execution
        start_time = time.perf_counter()

        try:
            response: Response = await call_next(request)
        except Exception as exc:
            duration_ms = (time.perf_counter() - start_time) * 1000.0
            access_logger.error(
                f"{request.method} {request.url.path} -> 500 ERROR ({duration_ms:.2f}ms): {exc}"
            )
            raise exc
        finally:
            request_id_ctx_var.reset(token)

        duration_ms = (time.perf_counter() - start_time) * 1000.0

        # 4. Log structured access info
        access_logger.info(
            f"{request.method} {request.url.path} -> {response.status_code} ({duration_ms:.2f}ms)"
        )

        # 5. Inject response headers
        response.headers["X-Request-ID"] = req_id
        response.headers["X-Response-Time"] = f"{duration_ms:.2f}ms"

        return response
