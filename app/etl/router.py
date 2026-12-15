from uuid import uuid4

from fastapi import APIRouter, BackgroundTasks, HTTPException, status

from app.etl.jobs import ETL_JOBS

router = APIRouter(prefix="/etl", tags=["etl"])

@router.post("/{source}/run", status_code=status.HTTP_202_ACCEPTED)
async def run_etl(source: str, background_tasks: BackgroundTasks):
    """Launch on ETL now, in the Background, and answer at once with its run id"""
    job = ETL_JOBS.get(source)
    if job is None:
        raise HTTPException(404, f"Font desconeguda: {source}")
    run_id = str(uuid4())
    background_tasks.add_task(job, run_id)
    return {"run_id": run_id, "source": source, "status": "accepted"}