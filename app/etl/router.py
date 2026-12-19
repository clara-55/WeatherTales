from uuid import uuid4

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status

from app.auth.dependencies import require_admin
from app.db.mongo import db
from app.etl.jobs import ETL_JOBS

# The dependency is on the router, so every endpoint below (and any future one) is admin only
router = APIRouter(prefix="/etl", tags=["etl"], dependencies=[Depends(require_admin)])

# Where each source stores its data
SOURCE_COLLECTIONS = {
    "open-meteo": "weather_cache",
    "tmdb": "movies",
    "open-library": "books",
    "nager-date": "holidays",
}


def check_source(source: str) -> None:
    if source not in ETL_JOBS:
        raise HTTPException(404, f"Font desconeguda: {source}")


@router.post("/{source}/run", status_code=status.HTTP_202_ACCEPTED)
async def run_etl(source: str, background_tasks: BackgroundTasks):
    """Launch one ETL now, in the background, and answer at once with its run id."""
    check_source(source)
    run_id = str(uuid4())
    background_tasks.add_task(ETL_JOBS[source], run_id)
    return {"run_id": run_id, "source": source, "status": "accepted"}


@router.get("/{source}/results")
async def etl_results(
    source: str,
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
):
    """What the ETL has stored, newest first, with the summary of its last run."""
    check_source(source)
    collection = db[SOURCE_COLLECTIONS[source]]
    last_run = await db.etl_runs.find_one(
        {"source": source}, {"_id": 0}, sort=[("finished_at", -1)])
    # _id breaks ties: without it, documents with the same date could repeat or vanish between pages
    items = (
        await collection.find({}, {"_id": 0})
        .sort([("fetched_at", -1), ("_id", 1)])
        .skip(skip)
        .limit(limit)
        .to_list(None)
    )
    return {
        "source": source,
        "last_run": last_run,
        "total": await collection.count_documents({}),
        "skip": skip,
        "limit": limit,
        "items": items,
    }


@router.get("/{source}/history")
async def etl_history(
    source: str,
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
):
    """Every execution of one ETL, newest first."""
    check_source(source)
    query = {"source": source}
    runs = (
        await db.etl_runs.find(query, {"_id": 0})
        .sort("finished_at", -1)
        .skip(skip)
        .limit(limit)
        .to_list(None)
    )
    return {
        "source": source,
        "total": await db.etl_runs.count_documents(query),
        "skip": skip,
        "limit": limit,
        "runs": runs,
    }
