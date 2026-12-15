from datetime import datetime, timezone
from uuid import uuid4

from app.db.mongo import db

async def save_run(source:str, started_at:datetime, read:int, saved:int, errors:list[str])->dict:
    """Store the summary of one ETL execution"""
    run = {
        "source":source,
        "started_at": started_at,
        "finished_at": datetime.now(timezone.utc),
        "read": read,
        "saved": saved,
        "errors": errors,
    }
    await db.etl_runs.insert_one(run)
    return run

async def save_run(source: str, started_at: datetime, read: int, saved: int, errors: list[str], run_id: str | None = None)->dict:
    """Store the summary of one ETL execution"""
    run = {
        "run_id": run_id or str(uuid4()),
        "source": source,
        "started_at": started_at,
        "finished_at": datetime.now(timezone.utc),
        "read": read,
        "saved": saved, 
        "errors": errors,
    }
    await db.etl_runs.insert_one(run)
    return run