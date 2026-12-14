from datetime import datetime, timezone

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