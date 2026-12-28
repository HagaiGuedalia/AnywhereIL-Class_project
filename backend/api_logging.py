"""Use only server-controlled metadata for HTTP request logs."""
import logging
from datetime import datetime, timezone

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

logger = logging.getLogger("uvicorn.error.api")


async def invalid_input(request: Request, exc: RequestValidationError):
    # FastAPI validation errors normally echo rejected input.
    return JSONResponse({"detail": "Invalid request"}, status_code=422)


async def log_request(request: Request, call_next):
    try:
        response = await call_next(request)
    except Exception:
        # Never forward exception text or a provider traceback to Uvicorn.
        response = JSONResponse({"detail": "Internal server error"}, status_code=500)
    route = request.scope.get("route")
    method = request.method if request.method in {
        "GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"
    } else "OTHER"
    logger.info("%s method=%s route=%s status=%d",
                datetime.now(timezone.utc).isoformat(), method,
                getattr(route, "path", "unmatched"), response.status_code)
    return response


def configure_logging():
    # Uvicorn's default access log includes raw paths and query strings.
    logging.getLogger("uvicorn.access").disabled = True
    for name in ("httpx", "httpcore"):
        logging.getLogger(name).setLevel(logging.WARNING)
