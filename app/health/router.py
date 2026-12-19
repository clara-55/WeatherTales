import asyncio
from datetime import datetime, timezone

from fastapi import APIRouter, Response, status
from pymongo.errors import PyMongoError

from app.db.mongo import client, db
from app.etl.jobs import ETL_INTERVALS

router = APIRouter(tags=["health"])

# A health check must answer fast: if Mongo does not reply in this time, we call it down
DB_TIMEOUT_SECONDS = 2


async def check_database() -> dict:
    """Ping Mongo, giving up after a few seconds instead of hanging."""
    try:
        await asyncio.wait_for(client.admin.command("ping"), DB_TIMEOUT_SECONDS)
        return {"status": "ok"}
    except (TimeoutError, PyMongoError) as error:
        return {"status": "down", "error": type(error).__name__}


def summarize_run(run: dict | None) -> dict | None:
    """Keep only what a client needs to know about one ETL run."""
    if run is None:
        return None
    return {
        "run_id": run.get("run_id"),  # older runs were stored before run_id existed
        "finished_at": run["finished_at"],
        "read": run["read"],
        "saved": run["saved"],
        # older runs were stored before we counted new vs updated documents
        "inserted": run.get("inserted"),
        "updated": run.get("updated"),
        "errors": run["errors"],
    }


async def check_source(source: str, now: datetime) -> dict:
    """Health of one external source, worked out from its ETL run log."""
    newest_first = [("finished_at", -1)]
    last_run = await db.etl_runs.find_one({"source": source}, sort=newest_first)
    last_success = await db.etl_runs.find_one(
        {"source": source, "errors": []}, sort=newest_first)
    last_error = await db.etl_runs.find_one(
        {"source": source, "errors": {"$ne": []}}, sort=newest_first)

    interval = ETL_INTERVALS[source]
    if last_run is None:
        state = "unknown"   # the ETL never ran
    elif last_run["errors"] and last_run["saved"] == 0:
        state = "down"      # the last run got nothing
    elif last_run["errors"]:
        state = "degraded"  # the last run got only part of the data
    elif now - last_run["finished_at"] > 2 * interval:
        state = "stale"     # it works, but it has not run for too long
    else:
        state = "ok"

    return {
        "status": state,
        "refresh_every_minutes": int(interval.total_seconds() // 60),
        "last_success": summarize_run(last_success),
        "last_error": summarize_run(last_error),
    }


@router.get("/health")
async def health(response: Response):
    """State of the database and of every external source.

    503 only when the database is down: without it the API cannot serve anything.
    A failing source gives "degraded" with 200, because we still serve the stored data.
    """
    now = datetime.now(timezone.utc)
    database = await check_database()
    if database["status"] != "ok":
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"status": "down", "checked_at": now, "database": database, "sources": {}}

    sources = {source: await check_source(source, now) for source in ETL_INTERVALS}
    all_ok = all(info["status"] == "ok" for info in sources.values())
    return {
        "status": "ok" if all_ok else "degraded",
        "checked_at": now,
        "database": database,
        "sources": sources,
    }
