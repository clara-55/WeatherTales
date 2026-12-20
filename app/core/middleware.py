from datetime import datetime, timezone
import logging
import time
from uuid import uuid4
from fastapi import Request
from app.db.mongo import db

logger = logging.getLogger("weathertales")


async def _record_request_stat(method: str, path: str, status_code: int, duration_ms: float) -> None:
    """Acumula estadístiques d'ús per endpoint a MongoDB (sense bloquejar la petició si falla)."""
    # Evitem omplir estadístiques amb fitxers estàtics o l'esquema OpenAPI
    if path.startswith("/static") or path in ("/openapi.json", "/docs", "/redoc", "/favicon.ico"):
        return

    now = datetime.now(timezone.utc)
    is_error = 1 if status_code >= 400 else 0
    try:
        await db.request_stats.update_one(
            {"method": method, "path": path},
            {
                "$inc": {
                    "count": 1,
                    "errors": is_error,
                    "total_ms": duration_ms,
                },
                "$set": {"last_seen": now, "last_status": status_code},
            },
            upsert=True,
        )
    except Exception:
        logger.warning("no s'ha pogut guardar request_stats", extra={"fields": {"path": path}})


async def request_logging_middleware(request: Request, call_next):
    request_id = str(uuid4())
    request.state.request_id = request_id
    start = time.perf_counter()

    try:
        response = await call_next(request)
    except Exception:
        logger.exception(
            "unhandled error",
            extra={"fields": {"request_id": request_id, "method": request.method,
                              "path": request.url.path}},
        )
        raise

    duration_ms = round((time.perf_counter() - start) * 1000, 1)
    response.headers["X-Request-ID"] = request_id
    logger.info(
        "request",
        extra={"fields": {
            "request_id": request_id,
            "method": request.method,
            "path": request.url.path,
            "status": response.status_code,
            "duration_ms": duration_ms,
        }},
    )
    await _record_request_stat(request.method, request.url.path, response.status_code, duration_ms)
    return response