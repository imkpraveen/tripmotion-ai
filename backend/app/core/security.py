"""Authentication and per-IP sliding-window rate limiting middleware for TripMotion AI."""

from __future__ import annotations

import hmac
import threading
import time
from collections import defaultdict, deque

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import settings


class SlidingWindowRateLimiter:
    def __init__(self, max_requests: int = 180, window_seconds: int = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, client_ip: str) -> bool:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            q = self._hits[client_ip]
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= self.max_requests:
                return False
            q.append(now)
            return True


rate_limiter = SlidingWindowRateLimiter(max_requests=settings.rate_limit_per_minute)


def extract_token_from_request(request: Request) -> str:
    auth = request.headers.get("Authorization", "")
    if auth.lower().startswith("bearer "):
        return auth[7:].strip()
    header_tok = request.headers.get("X-Studio-Token", "").strip()
    if header_tok:
        return header_tok
    return request.query_params.get("token", "").strip()


def is_authorized(request: Request) -> bool:
    expected = settings.access_token.strip()
    if not expected:
        return True
    provided = extract_token_from_request(request)
    if not provided:
        return False
    return hmac.compare_digest(provided, expected)


class SecurityMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if request.method == "OPTIONS":
            return await call_next(request)

        client_ip = request.client.host if request.client else "unknown"
        if not rate_limiter.allow(client_ip):
            return JSONResponse(
                status_code=429,
                content={"detail": "Rate limit exceeded. Please wait a moment and try again."},
            )

        path = request.url.path
        # Health check is always public; /api/* and /media/* require token when TRIPMOTION_ACCESS_TOKEN is set
        if path != "/api/health" and (path.startswith("/api/") or path.startswith("/media/")):
            if not is_authorized(request):
                return JSONResponse(
                    status_code=401,
                    content={"detail": "Studio access token required."},
                )

        return await call_next(request)
