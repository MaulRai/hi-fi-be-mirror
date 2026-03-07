import time
from typing import Dict, List

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, limit: int = 5, window: int = 60):
        super().__init__(app)
        self.limit = limit
        self.window = window
        self.requests: Dict[str, List[float]] = {}

    async def dispatch(self, request: Request, call_next):
        forwarded_header = request.headers.get("X-Forwarded-For")
        if forwarded_header:
            client_ip = forwarded_header.split(",")[0].strip()
        else:
            client_ip = request.client.host if request.client else "127.0.0.1"

        current_time = time.time()
        window_start = current_time - self.window

        if client_ip not in self.requests:
            self.requests[client_ip] = []

        self.requests[client_ip] = [
            t for t in self.requests[client_ip] if t > window_start
        ]

        if len(self.requests[client_ip]) >= self.limit:
            return JSONResponse(
                status_code=429,
                content={"error": "Too Many Requests"},
            )

        self.requests[client_ip].append(current_time)
        return await call_next(request)
