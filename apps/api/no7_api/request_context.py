"""Request correlation and access logging without leaking request data.

Every response carries an ``X-Request-ID``: a client-supplied value is reused only when it
matches a strict pattern, otherwise a fresh identifier is generated. The access log records
the method, path (never the query string, which can carry secrets), status, duration and
request id; headers and bodies are never logged.
"""

import logging
import re
import time
from contextvars import ContextVar
from typing import Any
from uuid import uuid4

REQUEST_ID_HEADER = "x-request-id"
REQUEST_ID_PATTERN = re.compile(r"\A[A-Za-z0-9._-]{8,64}\Z")
access_logger = logging.getLogger("no7_api.request")

# Carries the correlation id of the request being served so that audit rows written by a
# handler can be joined back to the access-log line for the same request.
request_id_context: ContextVar[str | None] = ContextVar("no7_request_id", default=None)


def current_request_id() -> str | None:
    return request_id_context.get()


def _incoming_request_id(scope: dict[str, Any]) -> str:
    for name, value in scope.get("headers", []):
        if name.decode("latin-1").lower() == REQUEST_ID_HEADER:
            candidate = value.decode("latin-1")
            if REQUEST_ID_PATTERN.match(candidate):
                return candidate
            break
    return uuid4().hex


class RequestContextMiddleware:
    def __init__(self, app: Any, logger: logging.Logger = access_logger) -> None:
        self.app = app
        self.logger = logger

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = _incoming_request_id(scope)
        method = scope.get("method", "-")
        path = scope.get("path", "-")
        status_code = 500

        async def send_with_request_id(message: dict[str, Any]) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = message["status"]
                message["headers"] = [
                    *message.get("headers", []),
                    (REQUEST_ID_HEADER.encode("latin-1"), request_id.encode("latin-1")),
                ]
            await send(message)

        started = time.perf_counter()
        token = request_id_context.set(request_id)
        try:
            await self.app(scope, receive, send_with_request_id)
        finally:
            request_id_context.reset(token)
            duration_ms = round((time.perf_counter() - started) * 1000, 2)
            self.logger.info(
                "method=%s path=%s status=%s duration_ms=%s request_id=%s",
                method,
                path,
                status_code,
                duration_ms,
                request_id,
                extra={
                    "request_id": request_id,
                    "method": method,
                    "path": path,
                    "status": status_code,
                    "duration_ms": duration_ms,
                },
            )
