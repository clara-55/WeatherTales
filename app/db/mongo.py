from pymongo import AsyncMongoClient

from app.core.config import MONGO_DB, MONGO_URI

# If no node answers in 10 s (30 by default), fail: enough for a replica set to choose a new primary
client = AsyncMongoClient(MONGO_URI, tz_aware=True, serverSelectionTimeoutMS=10_000)
db = client[MONGO_DB]


async def create_indexes():
    await db.users.create_index("email", unique=True)
    await db.weather_cache.create_index("region_key", unique=True)
    # One reading per cell and moment; it also serves the trends of one cell between two dates
    await db.weather_obs.create_index([("region_key", 1), ("observed_at", 1)], unique=True)
    await db.weather_obs.create_index("observed_at")
    await db.recommendations_precalc.create_index("region_key", unique=True)
    await db.movies.create_index("tmdb_id", unique=True)
    await db.books.create_index("ol_key", unique=True)
    # /recommendations filters the catalogues by genre
    await db.movies.create_index("genres")
    await db.books.create_index("genres")
    await db.holidays.create_index([("country", 1), ("date", 1), ("name", 1)], unique=True)
    # /health and the ETL history look for the latest runs of one source
    await db.etl_runs.create_index([("source", 1), ("finished_at", -1)])
    await db.user_feedback.create_index(
        [("user_id", 1), ("item_id", 1), ("action", 1)],
        unique=True,
    )
