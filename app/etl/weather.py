import math
from datetime import datetime, timezone

from app.clients.http import ExternalAPIError, get_json
from app.db.mongo import db
from app.etl.runs import save_run

GRID_SIZE = 0.25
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

async def save_weather(weather: dict) -> None:
    """Insert the weather of a cell, or update it if the cell already exists"""
    await db.weather_cache.update_one(
        {"region_key": weather["region_key"]},
        {"$set": weather},
        upsert=True
    )

async def run_weather_etl(run_id: str | None = None) -> dict:
    """Refresh the weather of every place and record the execution."""
    started_at = datetime.now(timezone.utc)
    read = saved = 0
    errors = []
    for lat, lon in PLACES:
        try:
            weather = await fetch_weather(lat, lon)
            read += 1
            await save_weather(weather)
            saved += 1
        except ExternalAPIError as error:
            errors.append(str(error))
    return await save_run("open-meteo", started_at, read, saved, errors, run_id)