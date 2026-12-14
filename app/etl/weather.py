import math
from datetime import datetime, timezone

from app.clients.http import get_json

GRID_SIZE = 0.25
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"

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