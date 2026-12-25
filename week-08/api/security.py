"""Local-demo authentication, bounded request bodies and in-process throttling."""
import hmac
import threading
import time
from collections import deque

from fastapi import HTTPException, Security
from fastapi.security import APIKeyHeader
from starlette.responses import JSONResponse

HEADER = APIKeyHeader(name="X-MetricLoom-Key", scheme_name="MetricLoomKey", auto_error=False)


def auth_dependency(expected: str):
    def authenticate(key: str | None = Security(HEADER)):
        if not expected:
            raise HTTPException(status_code=503, detail="API authentication is not configured.")
        if not key or not hmac.compare_digest(key.encode("utf-8"), expected.encode("utf-8")):
            raise HTTPException(status_code=401, detail="Invalid or missing API key.")
    return authenticate


class RequestGuard:
    """Protect API paths against oversized streamed bodies and burst requests.

    Rate limiting is intentionally global per local process, not distributed.
    """
    def __init__(self, app, max_body=16_384, max_requests=60, window=60.0):
        self.app = app
        self.max_body = max_body
        self.max_requests = max_requests
        self.window = window
        self.hits = deque()
        self.lock = threading.Lock()

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or not scope["path"].startswith("/api/v1/"):
            await self.app(scope, receive, send)
            return
        now = time.monotonic()
        with self.lock:
            while self.hits and now - self.hits[0] >= self.window:
                self.hits.popleft()
            denied = len(self.hits) >= self.max_requests
            if not denied:
                self.hits.append(now)
        if denied:
            await JSONResponse({"detail": "Request rate exceeded."}, status_code=429,
                               headers={"Retry-After": "60"})(scope, receive, send)
            return
        headers = dict(scope.get("headers", []))
        length = headers.get(b"content-length")
        if length:
            try:
                size = int(length)
            except ValueError:
                await JSONResponse({"detail": "Invalid content length."}, status_code=400)(scope, receive, send)
                return
            if size < 0 or size > self.max_body:
                await JSONResponse({"detail": "Request body too large."}, status_code=413)(scope, receive, send)
                return
        chunks = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            if message["type"] != "http.request":
                continue
            chunks.extend(message.get("body", b""))
            if len(chunks) > self.max_body:
                await JSONResponse({"detail": "Request body too large."}, status_code=413)(scope, receive, send)
                return
            if not message.get("more_body"):
                break
        delivered = False

        async def replay():
            nonlocal delivered
            if delivered:
                return await receive()
            delivered = True
            return {"type": "http.request", "body": bytes(chunks), "more_body": False}
        await self.app(scope, replay, send)
