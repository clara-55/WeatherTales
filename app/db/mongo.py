from pymongo import AsyncMongoClient

from app.core.config import MONGO_DB, MONGO_URI

client = AsyncMongoClient(MONGO_URI, tz_aware=True)
db = client[MONGO_DB]


async def create_indexes():
    await db.users.create_index("email", unique=True)
    await db.weather_cache.create_index("region_key", unique=True)
    await db.movies.create_index("tmdb_id", unique=True)
    # /health and the ETL history look for the latest runs of one source
    await db.etl_runs.create_index([("source", 1), ("finished_at", -1)])