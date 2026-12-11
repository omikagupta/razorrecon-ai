
import logging
import json
import re
import time
import uuid

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.error_handlers import unhandled_exception_handler

logger = logging.getLogger(__name__)
request_counts = [0, 0, 0, 0, 0, 0]
duration_seconds = 0.0


def observe(request, outcome, elapsed):
    global duration_seconds
    request_counts[outcome // 100] += 1
    duration_seconds += elapsed
    logger.info(json.dumps({
        "event": "request_completed", "request_id": request.state.request_id,
        "method": request.method, "route": getattr(request.scope.get("route"), "path", "unmatched"),
        "status": outcome, "duration_ms": round(elapsed * 1000, 2),
    }))


def get_metrics():
    counters = [
        f'razorrecon_http_requests_total{{status_class="{code}xx"}} {request_counts[code]}'
        for code in range(1, 6)
    ]
    return "\n".join([*counters, f"razorrecon_http_request_duration_seconds_sum {duration_seconds:.6f}", ""])


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """
    Log incoming HTTP requests with a unique request ID and duration.
    """

    async def dispatch(self, request: Request, call_next):
        request_id = request.headers.get("X-Request-ID", "")
        if not re.fullmatch(r"[A-Za-z0-9._-]{1,64}", request_id):
            request_id = str(uuid.uuid4())

        request.state.request_id = request_id

        start_time = time.perf_counter()

        logger.info(json.dumps({"event": "request_started", "request_id": request_id}))

        try:
            response = await call_next(request)

        except Exception as error:
            response = unhandled_exception_handler(request, error)

        response.headers["X-Request-ID"] = request_id
        observe(request, response.status_code, time.perf_counter() - start_time)
        return response

