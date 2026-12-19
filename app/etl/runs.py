from datetime import datetime, timezone
from uuid import uuid4

from app.db.mongo import db

async def save_run(source: str, started_at: datetime, read: int, saved: int, errors: list[str],
                   run_id: str | None = None, inserted: int | None = None) -> dict:
    """Store the summary of one ETL execution.

    saved = every document written; inserted = how many of them were new (the rest were updates).
    An ETL can be run again and again: the upserts never duplicate anything.
    """
    run = {
        "run_id": run_id or str(uuid4()),
        "source": source,
        "started_at": started_at,
        "finished_at": datetime.now(timezone.utc),
        "read": read,
        "saved": saved,
        "inserted": inserted,
        "updated": None if inserted is None else saved - inserted,
        "errors": errors,
    }
    await db.etl_runs.insert_one(run)
    return run