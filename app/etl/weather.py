import math
from datetime import datetime, timedelta, timezone

from app.clients.http import ExternalAPIError, get_json
from app.db.mongo import db
from app.etl.runs import save_run

GRID_SIZE = 0.25
# How long a cached weather reading is still good. The ETL refreshes with the same period.
WEATHER_TTL = timedelta(minutes=30)
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
PLACES = [
    (41.617, 0.62),     #Lleida
    (41.39, 2.17),      #Barcelona
    (40.42, -3.70),     #Madrid
]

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

async def fetch_weather(lat:float, lon:float) -> dict:
    """Ask Open-Meteo for the current weather and keep only what we need"""
    params = {
        "latitude": lat,
        "longitude": lon,
        "current": "temperature_2m,weather_code"
    }
    data = await get_json(FORECAST_URL, params=params)
    current = data["current"]
    return {
        "region_key": region_key(lat, lon),
        "temperature": current["temperature_2m"],
        "weather_code": current["weather_code"],
        "fetched_at": datetime.now(timezone.utc),
    }

async def save_weather(weather: dict) -> bool:
    """Insert the weather of a cell, or update it if the cell already exists. True when the cell was new."""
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

    try:
        # Ask for the centre of the cell, so every point of the cell gets the same reading
        weather = await fetch_weather(*cell_center(lat, lon))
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
    for lat, lon in PLACES:
        try:
            weather = await fetch_weather(lat, lon)
            read += 1
            inserted += await save_weather(weather)
            saved += 1
        except ExternalAPIError as error:
            errors.append(str(error))
    return await save_run("open-meteo", started_at, read, saved, errors, run_id, inserted)