from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.auth.router import router as auth_router
from app.db.mongo import client, create_indexes
from app.etl.jobs import scheduler, start_scheduler
from app.etl.router import router as etl_router
from app.health.router import router as health_router
from app.recommendations.router import router as recommendations_router
from app.weather.router import router as weather_router
from app.users.router import router as users_router
from app.core.errors import register_error_handlers
from app.core.logs import setup_logging
from app.core.middleware import request_logging_middleware
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import CORS_ORIGINS
from app.me.router import router as me_router
from app.analytics.router import router as analytics_router

STATIC_DIR = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    await create_indexes()
    start_scheduler()
    yield
    scheduler.shutdown(wait=False)
    await client.close()


app = FastAPI(title="WeatherTales", lifespan=lifespan)
register_error_handlers(app)
setup_logging()
app.middleware("http")(request_logging_middleware)
app.include_router(auth_router)
app.include_router(users_router)
app.include_router(etl_router)
app.include_router(health_router)
app.include_router(weather_router)
app.include_router(recommendations_router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
    expose_headers=["X-Request-ID"],
)

app.include_router(me_router)
app.include_router(analytics_router)

# The web: plain HTML/JS served by the API itself, so it calls the API on the same origin (no CORS)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/", include_in_schema=False)
async def index():
    return FileResponse(STATIC_DIR / "index.html")
