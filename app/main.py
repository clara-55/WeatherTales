from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.db.mongo import client, create_indexes

from app.auth.router import router as auth_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    await create_indexes()
    yield
    await client.close()


app = FastAPI(title="WeatherTales", lifespan=lifespan)
app.include_router(auth_router)


@app.get("/health")
async def health():
    await client.admin.command("ping")
    return {"status": "ok", "database": "ok"}