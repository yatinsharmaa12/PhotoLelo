import logging
import time

from botocore.exceptions import ClientError
from fastapi import Response

attempts = {}


async def limits(request, call_next):
    if request.url.path.startswith("/api"):
        limit = 25 * 1024**2 if "/upload/" in request.url.path else 5000000
        if int(request.headers.get("content-length", 0)) > limit or (
            request.method == "POST" and "content-length" not in request.headers
        ):
            return Response('{"detail":"Request too large or missing length."}', 413)
        if request.url.path.endswith(("/auth", "/access", "/match", "/events")):
            key = (request.client.host, request.url.path.split("/")[-1])
            now = time.time()
            attempts[key] = [t for t in attempts.get(key, []) if t > now - 60]
            if len(attempts[key]) >= 20:
                return Response('{"detail":"Please wait one minute and retry."}', 429)
            attempts[key].append(now)
    result = await call_next(request)
    if request.url.path.startswith("/api"):
        result.headers["Cache-Control"] = "private, no-store"
        result.headers["X-Content-Type-Options"] = "nosniff"
    elif request.url.path in ("/", "/index.html", "/main.js", "/main.css"):
        result.headers["Cache-Control"] = "no-cache"
    return result


async def unavailable(request, exc):
    logging.error(
        "Cloud operation failed: %s",
        exc.response["Error"]["Code"]
        if isinstance(exc, ClientError)
        else type(exc).__name__,
    )
    return Response(
        '{"detail":"AWS service unavailable. Check deployment and permissions."}', 503
    )
