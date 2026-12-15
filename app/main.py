from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.auth.router import router as auth_router
from app.db.mongo import client, create_indexes
from app.etl.jobs import scheduler, start_scheduler
from app.etl.router import router as etl_router

from app.auth.router import router as auth_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    await create_indexes()
    start_scheduler()
    yield
    scheduler.shutdown(wait=False)
    await client.close()


app = FastAPI(title="WeatherTales", lifespan=lifespan)
app.include_router(auth_router)
app.include_router(etl_router)


@app.get("/health")
async def health():
    await client.admin.command("ping")
    return {"status": "ok", "database": "ok"}