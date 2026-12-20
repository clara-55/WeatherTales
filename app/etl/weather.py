import math
from datetime import datetime, timedelta, timezone

from app.clients.http import ExternalAPIError, get_json
from app.core.places import PLACES, Place
from app.db.mongo import db
from app.etl.runs import save_run

GRID_SIZE = 0.25
# How long a cached weather reading is still good. The ETL refreshes with the same period.
WEATHER_TTL = timedelta(minutes=30)
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
CURRENT_FIELDS = "temperature_2m,weather_code"


def region_key(lat: float, lon: float) -> str:
    """
    Returns the key of the grid cell that contains the point """

    cell_lat = math.floor(lat/GRID_SIZE) * GRID_SIZE
    cell_lon = math.floor(lon/GRID_SIZE) * GRID_SIZE
    return f"{cell_lat:.2f}_{cell_lon:.2f}"

def cell_center(lat: float, lon: float) -> tuple[float, float]:
    """Returns the centre of the grid cell that contains the point."""
    cell_lat = math.floor(lat/GRID_SIZE) * GRID_SIZE
    cell_lon = math.floor(lon/GRID_SIZE) * GRID_SIZE
    return cell_lat + GRID_SIZE/2, cell_lon + GRID_SIZE/2

def clean_weather(lat: float, lon: float, current: dict) -> dict:
    """Keep only what we need from an Open-Meteo reading."""
    return {
        "region_key": region_key(lat, lon),
        "temperature": current["temperature_2m"],
        "weather_code": current["weather_code"],
        # When Open-Meteo measured it (every 15 min, in UTC), not when we asked
        "observed_at": datetime.fromisoformat(current["time"]).replace(tzinfo=timezone.utc),
        "fetched_at": datetime.now(timezone.utc),
    }


async def fetch_weather(lat: float, lon: float, **options) -> dict:
    """Ask Open-Meteo for the current weather of one point. options = attempts and timeout of get_json."""
    params = {"latitude": lat, "longitude": lon, "current": CURRENT_FIELDS}
    data = await get_json(FORECAST_URL, params=params, **options)
    return clean_weather(lat, lon, data["current"])


async def fetch_places_weather(places: list[Place]) -> list[dict]:
    """Ask Open-Meteo for the current weather of many places in a single request."""
    centers = [cell_center(place.lat, place.lon) for place in places]
    params = {
        "latitude": ",".join(str(lat) for lat, _ in centers),
        "longitude": ",".join(str(lon) for _, lon in centers),
        "current": CURRENT_FIELDS,
    }
    # The answers come in the same order as the coordinates we sent
    data = await get_json(FORECAST_URL, params=params)
    return [
        clean_weather(lat, lon, reading["current"])
        for (lat, lon), reading in zip(centers, data, strict=True)
    ]

async def save_weather(weather: dict) -> bool:
    """Store a reading: the cache keeps only the last one of each cell, the history keeps them all.

    True when the cell was new in the cache.
    """
    # The key is the cell and the time of the measure, so reading the same data twice adds nothing
    await db.weather_obs.update_one(
        {"region_key": weather["region_key"], "observed_at": weather["observed_at"]},
        {"$set": weather},
        upsert=True,
    )
    result = await db.weather_cache.update_one(
        {"region_key": weather["region_key"]},
        {"$set": weather},
        upsert=True
    )
    return result.upserted_id is not None

def with_age(weather: dict, cache: str, now: datetime) -> dict:
    """Add to a weather reading where it came from and how old it is."""
    age = now - weather["fetched_at"]
    # max(0, ...): on a miss the reading is fetched after `now`, so the age would be slightly negative
    return {**weather, "cache": cache, "age_minutes": max(0, int(age.total_seconds() // 60))}

async def get_weather(lat: float, lon: float) -> dict:
    """Weather of the cell that contains the point.

    - hit: the cell is cached and younger than the TTL, so no external call.
    - miss: not cached or expired, so ask Open-Meteo, save it and return it.
    - stale: Open-Meteo failed but we have an old copy, so serve it and say how old it is.
    Raises ExternalAPIError only when Open-Meteo fails and there is no copy at all.
    """
    now = datetime.now(timezone.utc)
    cached = await db.weather_cache.find_one({"region_key": region_key(lat, lon)}, {"_id": 0})
    if cached and now - cached["fetched_at"] < WEATHER_TTL:
        return with_age(cached, "hit", now)

    # With an old copy to fall back on, one quick try is enough: the user should not wait for the retries
    options = {"attempts": 1, "timeout": 2} if cached else {}
    try:
        # Ask for the centre of the cell, so every point of the cell gets the same reading
        weather = await fetch_weather(*cell_center(lat, lon), **options)
    except ExternalAPIError:
        if cached:
            return with_age(cached, "stale", now)
        raise

    await save_weather(weather)
    return with_age(weather, "miss", now)

async def run_weather_etl(run_id: str | None = None) -> dict:
    """Refresh the weather of every place and record the execution."""
    started_at = datetime.now(timezone.utc)
    read = saved = inserted = 0
    errors = []
    try:
        readings = await fetch_places_weather(PLACES)
        read = len(readings)
        for weather in readings:
            inserted += await save_weather(weather)
            saved += 1
    except ExternalAPIError as error:
        errors.append(str(error))
    except Exception as error:
        errors.append(f"{type(error).__name__}: {error}")
    return await save_run("open-meteo", started_at, read, saved, errors, run_id, inserted)