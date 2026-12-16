from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.auth.router import router as auth_router
from app.db.mongo import client, create_indexes
from app.etl.jobs import scheduler, start_scheduler
from app.etl.router import router as etl_router
from app.health.router import router as health_router
from app.recommendations.router import router as recommendations_router
from app.weather.router import router as weather_router
from app.users.router import router as users_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    await create_indexes()
    start_scheduler()
    yield
    scheduler.shutdown(wait=False)
    await client.close()


app = FastAPI(title="WeatherTales", lifespan=lifespan)
app.include_router(auth_router)
app.include_router(users_router)
app.include_router(etl_router)
app.include_router(health_router)
app.include_router(weather_router)
app.include_router(recommendations_router)
